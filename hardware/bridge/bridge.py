"""Run emulated ESP32 boards on a simulated day, into the real Verifier (task P1.8, contract C17).

    uv run python hardware/bridge/bridge.py --config experiments/configs/p1.8-hil-nodes.yaml

    plant simulator -> feed (feed.py) -> the emulated INA226 and DS18B20 -> our firmware, signing
    -> Mosquitto on this laptop -> Verifier (P1.5) -> a new store -> compared with the simulator

All boards of the config run at the same time in esp32sim, held to real time. The config (C14) has
`run_path: hil` and `hil.feed: simulator`; `hil.epoch_s` is the simulated time at power-on and
`hil.time_scale` how many times faster than the boards' own clock simulated time passes.

The Verifier gets its time from `RunClock`: the same map, but from this laptop's own timer, started
when the boards power on. It never looks at a message's `ts`, so the freshness check stays a check.
In simulated time the window is `scale` times shorter for the network than it reads, so a compressed
config widens `timestamp_window_s` by the same factor.

`hil.link_drop` cuts the boards off from the broker for a while, through a relay in this process, to
test that the firmware keeps its readings and resends them (FR-DEV-03). Mosquitto keeps running.

Pass (exit status 0): every board got `hil.readings` readings stored, nothing was rejected, no
reading was lost, and every reading taken during the day matches the simulator. Everything goes to a
new folder under experiments/runs/hil/ (gitignored): the store, the feeds, the consoles and
`run.json`.

Local broker only (hard rule 6), and only the firmware's SIM-ONLY placeholder keys, one per board.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import queue
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import paho.mqtt.client as paho
import yaml

from trusttwin.common import DEVICE_IDS, DeviceIdentity
from trusttwin.devices import reading_topic
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.verifier import Accepted, Rejection, Verifier
from trusttwin.simulator.config import experiment_from_mapping
from trusttwin.simulator.params import ParameterError, load_plant
from trusttwin.simulator.plant import simulate
from trusttwin.simulator.weather import WeatherGapError
from trusttwin.store import connect, create_schema
from trusttwin.store.records import read_readings

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def _load(name: str, path: Path) -> Any:
    """Load a script by its path (hardware/ is not a package)."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up while it runs
    spec.loader.exec_module(module)
    return module


feeds = _load("bridge_feed", HERE / "feed.py")
sim = _load("esp32sim_sim", REPO / "hardware" / "esp32sim" / "sim.py")
firmware = _load("firmware_build", REPO / "hardware" / "firmware" / "build.py")

DEFAULT_CONFIG = REPO / "experiments" / "configs" / "p1.8-hil-nodes.yaml"
WEATHER_DIR = REPO / "data" / "pvgis"
BROKER = ("127.0.0.1", 1883)
RELAY_PORT = 18830  # only for a link_drop run: the boards connect here, the relay to the broker
BOOT_S = 15  # the longest a board may take from power-on to its first reading
POWER_ON = "ROM boot"  # esp32sim prints this when the emulated chip starts


class RunError(Exception):
    """The run cannot start, with the reason to print."""


class RunClock:
    """The gateway's Clock (C3) in a bridge run: C17's time map over this laptop's own timer.

    Before `start` it stays at the epoch; no board can have published yet.
    """

    def __init__(self, time_map: Any, timer: Callable[[], float] = time.monotonic) -> None:
        self._map = time_map
        self._timer = timer
        self._started: float | None = None

    @property
    def elapsed_s(self) -> float:
        return 0.0 if self._started is None else self._timer() - self._started

    def start(self) -> None:
        """Power-on. Only the first call counts: the boards start together."""
        if self._started is None:
            self._started = self._timer()

    def now_ms(self) -> int:
        return self._map.simulated_ms(self.elapsed_s)


class Relay:
    """A TCP relay on this laptop between the boards and the broker, which can cut the link."""

    def __init__(self, port: int = RELAY_PORT, broker: tuple[str, int] = BROKER) -> None:
        self._address = ("127.0.0.1", port)
        self._broker = broker
        self._lock = threading.Lock()
        self._listener: socket.socket | None = None
        self._open: list[socket.socket] = []

    @property
    def port(self) -> int:
        if self._listener is None:
            raise RuntimeError("the relay is down")
        return self._listener.getsockname()[1]

    def up(self) -> None:
        listener = socket.create_server(self._address)
        with self._lock:
            self._listener = listener
        threading.Thread(target=self._accept, args=(listener,), daemon=True).start()

    def down(self) -> None:
        """Refuse new connections and break the open ones, as when the broker's machine goes."""
        with self._lock:
            sockets = [*self._open, *([self._listener] if self._listener else [])]
            self._open, self._listener = [], None
        for s in sockets:
            _close(s)

    def _accept(self, listener: socket.socket) -> None:
        while True:
            try:
                board, _ = listener.accept()
            except OSError:
                return  # the relay went down
            try:
                broker = socket.create_connection(self._broker, timeout=5)
                broker.settimeout(None)
            except OSError:
                _close(board)
                continue
            with self._lock:
                if self._listener is not listener:  # went down while connecting
                    _close(board)
                    _close(broker)
                    return
                self._open += [board, broker]
            for a, b in ((board, broker), (broker, board)):
                threading.Thread(target=_pump, args=(a, b), daemon=True).start()


def _pump(source: socket.socket, sink: socket.socket) -> None:
    try:
        while data := source.recv(4096):
            sink.sendall(data)
    except OSError:
        pass  # the link was cut, which is what the relay is for; the boards log it
    finally:
        _close(source)
        _close(sink)


def _close(s: socket.socket) -> None:
    try:
        s.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass  # already closed by the other side
    s.close()


class Subscriber:
    """The boards' messages from the broker, in arrival order, for the thread that owns the store.

    A stand-in for this run only: the gateway's own subscriber belongs to P2.2.
    """

    def __init__(self, nodes: list[DeviceIdentity]) -> None:
        self.messages: queue.Queue[tuple[str, bytes]] = queue.Queue()
        self._topics = [(reading_topic(n), 0) for n in nodes]  # these boards only, no wildcard
        self._ready = threading.Event()
        self._client = paho.Client(
            paho.CallbackAPIVersion.VERSION2, client_id="trusttwin-hil-gateway"
        )
        self._client.on_connect = lambda c, *_: c.subscribe(self._topics)
        self._client.on_subscribe = lambda *_: self._ready.set()
        self._client.on_message = lambda _c, _u, m: self.messages.put((m.topic, m.payload))

    def start(self) -> None:
        self._client.connect(*BROKER)
        self._client.loop_start()
        if not self._ready.wait(10):
            raise RunError("the broker did not confirm the subscription")

    def stop(self) -> None:
        self._client.disconnect()
        self._client.loop_stop()


def load_config(path: Path) -> dict[str, Any]:
    """A C14 config this runner can follow, or a RunError naming what it cannot."""
    try:
        cfg = sim.load_config(path, feed="simulator")
    except (OSError, ValueError, yaml.YAMLError) as err:
        raise RunError(str(err)) from err
    hil, problems = cfg["hil"], []
    if "temperature_c" in hil:
        problems.append("hil.temperature_c is fixed by the feed here")
    scale = hil.get("time_scale", 1)
    if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
        problems.append("hil.time_scale must be a positive integer")
    elif cfg["timestep_s"] * 1000 % scale:
        problems.append("timestep_s / hil.time_scale must be a whole number of milliseconds")
    sites = {str(n).partition("/")[0] for n in hil["nodes"]}
    if not sites <= set(cfg["sites"]):
        problems.append("hil.nodes names a site that is not in sites")
    if len(set(hil["nodes"])) != len(hil["nodes"]):
        problems.append("hil.nodes lists a node twice")
    drop = hil.get("link_drop")
    if drop is not None and not (
        isinstance(drop, dict)
        and set(drop) == {"after_s", "for_s"}
        and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in drop.values())
    ):
        problems.append("hil.link_drop needs after_s and for_s, whole seconds of the boards' clock")
    if problems:
        raise RunError(f"{path}: " + "; ".join(problems))
    return cfg


def firmware_settings(cfg: dict[str, Any]) -> dict[str, int | None]:
    """The build settings of a run: one reading per simulated step."""
    hil, scale = cfg["hil"], cfg["hil"].get("time_scale", 1)
    return {
        "TT_PERIOD_MS": cfg["timestep_s"] * 1000 // scale,
        "TT_TIME_SCALE": scale,
        "TT_TIME_EPOCH_S": hil["epoch_s"] if scale != 1 else None,
        "TT_BROKER_PORT": RELAY_PORT if "link_drop" in hil else None,
    }


def ready_firmware(nodes: list[DeviceIdentity], settings: dict, build: bool) -> list[Path]:
    """Each node's firmware folder, built if its sources changed since the last build."""
    folders = []
    for n in nodes:
        out = firmware.output_dir("esp32sim", n.site_id, n.device_id, settings)
        if build:
            cli = firmware.find_arduino_cli()
            if firmware.build(cli, "esp32sim", n.site_id, n.device_id, settings, reuse=True) != 0:
                raise RunError(f"firmware build failed for {n}")
        elif not (out / "node.ino.bin").is_file():
            raise RunError(f"--no-build, but {out.relative_to(REPO).as_posix()} has no firmware")
        folders.append(out)
    return folders


def compare(readings: list, feed: Any, time_map: Any) -> dict[str, Any]:
    """One board's stored readings against what it was fed."""
    steps = set()
    result: dict[str, Any] = {"matched": 0, "at_step_edge": 0, "outside_day": 0, "mismatches": []}
    worst: dict[str, float] = {}
    for r in readings:
        m = feeds.match(feed, time_map, r.ts_ms, r.sample)
        if m.step is None:
            result["outside_day"] += 1
        elif m.problems:
            result["mismatches"].append({"seq": r.seq, "ts_ms": r.ts_ms, **m.problems})
        else:
            result["matched"] += 1
            steps.add(m.step)
            result["at_step_edge"] += m.at_edge
            if not m.at_edge:
                for name in ("voltage_v", "current_a", "temperature_c"):
                    error = abs(getattr(r.sample, name) - getattr(feed.values[m.step], name))
                    worst[name] = max(worst.get(name, 0.0), error)
    result["steps_compared"] = len(steps)
    result["largest_error"] = {k: round(v, 6) for k, v in worst.items()}
    return result


def verdict(node: dict[str, Any], wanted: int, link_drop: bool) -> list[str]:
    """Why a board's run does not pass; empty when it does."""
    why = []
    if (
        node["esp32sim_exit"] != 0
    ):  # 1: the last reading was never sent; 124: too slow; 2: bad setup
        why.append(f"esp32sim ended with status {node['esp32sim_exit']}, see its console file")
    if node["stored"] < wanted:
        why.append(f"{node['stored']} of {wanted} readings stored")
    if node["rejected"]:
        why.append(f"rejected: {node['rejected']}")
    if node["missed"]:
        why.append(f"{node['missed']} readings lost")
    if node["mismatches"]:
        why.append(f"{len(node['mismatches'])} readings differ from the simulator")
    if not node["matched"]:
        why.append("no reading was taken during the simulated day")
    if link_drop and not node["late"]:
        why.append("the link drop left no late reading, so nothing was resent")
    return why


def _drain(process: subprocess.Popen, log: Path, on_line: Callable[[str], None]) -> None:
    with log.open("w", encoding="utf-8", newline="\n") as out:
        for line in process.stdout or ():
            out.write(line)
            on_line(line)


def run(config: Path, build: bool = True, weather_dir: Path = WEATHER_DIR) -> int:
    cfg = load_config(config)
    hil = cfg["hil"]
    nodes = [DeviceIdentity(*sim._identity(n)) for n in hil["nodes"]]
    time_map = feeds.TimeMap(hil["epoch_s"] * 1000, hil.get("time_scale", 1))
    settings = firmware_settings(cfg)
    try:
        day = simulate(experiment_from_mapping(cfg), load_plant(), weather_dir)
        fed = {n: feeds.feed_for(day, n) for n in nodes}
        scripts = {n: feeds.script_lines(fed[n], time_map) for n in nodes}
    except (ParameterError, WeatherGapError, OSError, ValueError) as err:
        raise RunError(f"simulator: {err}") from err
    if not sim._broker_is_up(*BROKER):
        raise RunError("no MQTT broker on 127.0.0.1:1883: start Mosquitto (hardware/README.md)")
    folders = ready_firmware(nodes, settings, build)

    started = datetime.now(UTC)
    out = sim.RUNS / f"{cfg['experiment']}-{started:%Y%m%dT%H%M%SZ}"
    out.mkdir(parents=True)  # a new folder, so a new store, for every run
    board_s = BOOT_S + (hil["readings"] + 1) * settings["TT_PERIOD_MS"] / 1000
    clock = RunClock(time_map)
    relay = Relay() if "link_drop" in hil else None
    subscriber = Subscriber(nodes)
    processes: list[subprocess.Popen] = []
    drains: list[threading.Thread] = []
    outcomes: dict[DeviceIdentity, Counter] = {n: Counter() for n in nodes}
    rejected: dict[str, Counter] = {str(n): Counter() for n in nodes}

    def on_line(line: str) -> None:
        if POWER_ON in line:
            clock.start()

    conn = connect(out / "store.sqlite")
    try:
        create_schema(conn)
        keys = sim.load_sim_keys()
        known = [DeviceIdentity(s, d) for s in cfg["sites"] for d in DEVICE_IDS]
        providers = [
            sim.SimKeyProvider(i.site_id, i.device_id, keys[i.site_id, i.device_id]) for i in known
        ]
        verifier = Verifier(conn, VerifierConfig.from_experiment(cfg), providers, clock)

        def handle(topic: str, payload: bytes) -> None:
            result = verifier.handle(topic, payload)
            if isinstance(result, Accepted):
                node = outcomes[result.reading.identity]
                node.update(stored=1, late=int(result.reading.late), missed=result.missed)
            elif isinstance(result, Rejection):
                rejected.setdefault(str(result.identity), Counter())[result.reason] += 1

        if relay:
            relay.up()
        subscriber.start()
        print(
            f"== {', '.join(map(str, nodes))}: {hil['readings']} readings each, one every "
            f"{cfg['timestep_s']} s of simulated time at {time_map.scale}x (about {board_s:.0f} s)"
        )
        for n, folder in zip(nodes, folders, strict=True):
            name = f"{n.site_id}-{n.device_id}"
            script = out / f"{name}.feed.txt"
            script.write_text("\n".join(scripts[n]) + "\n", encoding="utf-8", newline="\n")
            args = sim.emulator_args(folder, hil["epoch_s"], board_s)
            args += [
                "--realtime",
                "--script",
                str(script),
                "--timeout",
                f"{board_s * 1.5 + 60:.0f}s",
            ]
            # One reading more than asked for: esp32sim stops when the line is printed, before that
            # message has left the emulated network, so the last one may not arrive.
            args += ["--exit-on", f"publish: ok seq={hil['readings'] + 1} "]
            p = sim.start_emulator(args)
            processes.append(p)
            drain = threading.Thread(
                target=_drain, args=(p, out / f"{name}.console.txt", on_line), daemon=True
            )
            drain.start()
            drains.append(drain)

        cut = restored = False
        quiet_since: float | None = None
        while quiet_since is None or time.monotonic() - quiet_since < 1.0:
            if relay:
                drop = hil["link_drop"]
                if not cut and clock.elapsed_s >= drop["after_s"]:
                    relay.down()
                    cut = True
                    print(f"   link cut at {clock.elapsed_s:.1f} s")
                if cut and not restored and clock.elapsed_s >= drop["after_s"] + drop["for_s"]:
                    relay.up()
                    restored = True
                    print(f"   link back at {clock.elapsed_s:.1f} s")
            try:
                handle(*subscriber.messages.get(timeout=0.05))
                continue
            except queue.Empty:
                pass
            if quiet_since is None and all(p.poll() is not None for p in processes):
                quiet_since = time.monotonic()  # one more second for messages still on their way
        for drain in drains:
            drain.join(timeout=5)

        log: dict[str, Any] = {
            "experiment": cfg["experiment"],
            "config": config.resolve().relative_to(REPO).as_posix(),
            "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
            "seed": cfg["seed"],
            "git_commit": sim._git_commit(),
            "started_utc": started.isoformat(timespec="seconds"),
            "weather_sha256": day.weather_sha256,
            "nodes": {},
        }
        passed = True
        for n, p in zip(nodes, processes, strict=True):
            counts = outcomes[n]
            node = {
                "esp32sim_exit": p.returncode,
                **{k: counts[k] for k in ("stored", "late", "missed")},
                "rejected": dict(rejected.pop(str(n))),
                **compare(read_readings(conn, n), fed[n], time_map),
            }
            why = verdict(node, hil["readings"], relay is not None)
            log["nodes"][str(n)] = node | {"failed_because": why}
            passed = passed and not why
            print(
                f"   {n}: {node['stored']} stored ({node['late']} late), {node['matched']} match "
                f"the simulator ({node['at_step_edge']} at a step edge), {node['outside_day']} "
                f"outside the day, largest error {node['largest_error']}  {why or 'OK'}"
            )
        if any(rejected.values()):
            passed = False
            log["rejected_from_others"] = {k: dict(v) for k, v in rejected.items() if v}
            print(f"   messages from no board of this run: {log['rejected_from_others']}")
        log["passed"] = passed
    finally:
        for p in processes:
            if p.poll() is None:
                p.terminate()
        subscriber.stop()
        if relay:
            relay.down()
        conn.close()
    (out / "run.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(f"{'PASS' if passed else 'FAIL'}; run folder {out.relative_to(REPO).as_posix()}")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="C14 config")
    parser.add_argument("--no-build", action="store_true", help="use the firmware already built")
    parser.add_argument("--weather-dir", type=Path, default=WEATHER_DIR, help="PVGIS files")
    args = parser.parse_args()
    try:
        return run(args.config, not args.no_build, args.weather_dir)
    except RunError as err:
        print(err)
        return 2


if __name__ == "__main__":
    sys.exit(main())
