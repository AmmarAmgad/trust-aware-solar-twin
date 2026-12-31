"""The hardware bridge without the emulator (P1.8, contract C17).

What decides pass or fail is tested here on a synthetic day: the feed, the time map, the comparison
with the simulator, the run's clock, the relay and the verdict. The run with emulated boards needs
esp32sim and a broker; CI's Hardware workflow does it.
"""

import importlib.util
import math
import re
import socket
import sys
import threading
from pathlib import Path

import pytest
import yaml
from simulator_fixtures import config, write_pvgis

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.simulator.config import experiment_from_mapping
from trusttwin.simulator.params import load_plant
from trusttwin.simulator.plant import simulate

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("bridge", REPO / "hardware/bridge/bridge.py")
bridge = importlib.util.module_from_spec(_spec)
sys.modules["bridge"] = bridge
_spec.loader.exec_module(bridge)
feeds = bridge.feeds

CONFIGS = REPO / "experiments" / "configs"
MAIN, REFERENCE = DeviceIdentity("cairo", "main"), DeviceIdentity("cairo", "reference")
STEP_S = 600


@pytest.fixture(scope="module")
def day(tmp_path_factory):
    plant = load_plant()
    weather = write_pvgis(tmp_path_factory.mktemp("pvgis"), plant, sites=("cairo",))
    cfg = config(sites=["cairo"], timestep_s=STEP_S)
    return simulate(experiment_from_mapping(cfg), plant, weather)


@pytest.fixture(scope="module", params=[MAIN, REFERENCE], ids=str)
def feed(request, day):
    return feeds.feed_for(day, request.param)


def noon(feed):
    """The step with the most current: a real operating point, not a dark one."""
    return max(range(len(feed.values)), key=lambda k: feed.values[k].current_a)


def as_measured(feed, k):
    """The reading a perfect board would send for step `k`: the parts' rounding, then C1's."""
    fed = feed.values[k]

    def to(value, lsb):
        return round(value / lsb) * lsb

    v, i = to(fed.voltage_v, feed.voltage_lsb_v), to(fed.current_a, feed.current_lsb_a)
    power_lsb = 25 * feed.current_lsb_a
    return SensorSample(
        voltage_v=round(v, 3),
        current_a=round(i, 3),
        power_w=round(math.floor(abs(v * i) / power_lsb) * power_lsb, 3),
        temperature_c=round(to(round(fed.temperature_c, 2), feed.temperature_lsb_c), 2),
    )


# -- time ------------------------------------------------------------------------------------------


def test_time_map_goes_both_ways():
    m = feeds.TimeMap(1_687_216_200_000, 300)
    assert m.simulated_ms(10) == 1_687_219_200_000  # 10 s of board time are 50 simulated minutes
    assert m.board_s(m.simulated_ms(123.456)) == pytest.approx(123.456)


@pytest.mark.parametrize("args", [(0, 1), (1, 0), (-5, 300)])
def test_bad_time_map_is_refused(args):
    with pytest.raises(ValueError):
        feeds.TimeMap(*args)


def test_run_clock_follows_the_timer_from_power_on_only():
    now = [100.0]
    clock = bridge.RunClock(feeds.TimeMap(1_000_000, 60), timer=lambda: now[0])
    now[0] = 150.0
    assert clock.now_ms() == 1_000_000  # not started: no board is on yet
    clock.start()
    now[0] = 152.0
    clock.start()  # the second board's power-on does not restart it
    assert clock.now_ms() == 1_000_000 + 2 * 60 * 1000


# -- feed ------------------------------------------------------------------------------------------


def test_feed_holds_the_simulators_true_values(day):
    f = feeds.feed_for(day, MAIN)
    k = noon(f)
    truth = day.truth(MAIN, day.times_ms[k])
    assert (f.values[k].voltage_v, f.values[k].current_a) == (truth.voltage_v, truth.current_a)


def test_temperature_lags_the_panel_as_the_ds18b20_does(day):
    f = feeds.feed_for(day, MAIN)
    back = [day.truth(MAIN, t).back_temp_c for t in day.times_ms]
    warming = max(range(1, len(back)), key=lambda k: back[k] - back[k - 1])
    assert back[warming - 1] < f.values[warming].temperature_c < back[warming]


def test_boards_never_get_each_others_values(day):
    main, reference = feeds.feed_for(day, MAIN), feeds.feed_for(day, REFERENCE)
    k = noon(main)
    assert main.shunt_ohm != reference.shunt_ohm
    assert main.values[k].current_a > 5 * reference.values[k].current_a


def test_script_sets_both_sensors_at_every_step(feed):
    m = feeds.TimeMap(feed.times_ms[0] - 10_000 * 600, 600)
    lines = feeds.script_lines(feed, m)
    assert len(lines) == 2 * len(feed.times_ms)
    times = [float(line.split()[0]) for line in lines]
    assert times == sorted(times)
    # the first step from power-on, the others when simulated time reaches them
    assert times[:4] == [0, 0, 11, 11]
    k = noon(feed)
    _, part, at, volts, millivolts = lines[2 * k].split()
    assert (part, at) == ("ina226", "0:0x40")
    assert float(volts) == pytest.approx(feed.values[k].voltage_v, abs=1e-6)
    assert float(millivolts) / 1000 / feed.shunt_ohm == pytest.approx(
        feed.values[k].current_a, abs=1e-3
    )
    assert lines[2 * k + 1].split()[1:3] == ["ds18b20", "4"]


def test_script_can_start_in_the_middle_of_the_day(feed):
    m = feeds.TimeMap(feed.times_ms[70] + 5000, 1)
    lines = feeds.script_lines(feed, m)
    assert lines[0].startswith("0.000000 ") and f" {feed.values[70].voltage_v:.6f} " in lines[0]
    assert float(lines[2].split()[0]) == STEP_S - 5


def test_a_power_on_after_the_day_is_refused(feed):
    with pytest.raises(ValueError, match="after the simulated day"):
        feeds.script_lines(feed, feeds.TimeMap(feed.times_ms[-1] + STEP_S * 1000, 1))


def test_wiring_matches_the_firmware():
    header = (REPO / "hardware/firmware/node/src/config/node_config.h").read_text(encoding="utf-8")
    assert int(re.search(r"#define TT_ONEWIRE_PIN (\d+)", header)[1]) == feeds.ONEWIRE_PIN


# -- comparison ------------------------------------------------------------------------------------


def test_every_step_matches_after_the_parts_own_rounding(feed):
    for k in range(len(feed.values)):
        assert feeds.differences(feed, k, as_measured(feed, k)) == {}


@pytest.mark.parametrize("field", ["voltage_v", "current_a", "power_w", "temperature_c"])
def test_an_error_beyond_the_resolution_is_found(feed, field):
    k = noon(feed)
    good = as_measured(feed, k)
    error = {"voltage_v": 0.003, "current_a": 0.002, "power_w": 0.1, "temperature_c": 0.07}[field]
    values = {name: getattr(good, name) for name in SensorSample.__dataclass_fields__}
    for wrong in (values[field] + error, values[field] - error, math.nan):
        found = feeds.differences(feed, k, SensorSample(**values | {field: wrong}))
        assert set(found) == {field}


def test_a_reading_is_compared_with_the_step_of_its_timestamp(feed):
    m = feeds.TimeMap(feed.times_ms[0], 300)
    k = noon(feed) - 12  # late morning, where neighbouring steps differ
    middle = feed.times_ms[k] + STEP_S * 500
    assert feeds.match(feed, m, middle, as_measured(feed, k)) == feeds.Match(k, {})
    assert feeds.match(feed, m, middle, as_measured(feed, k + 1)).problems


def test_either_step_is_right_only_next_to_a_change(feed):
    m = feeds.TimeMap(feed.times_ms[0], 300)
    k = noon(feed) - 12
    change = feed.times_ms[k + 1]
    margin = round(feeds.EDGE_S * 1000 * 300)
    assert feeds.match(feed, m, change + margin - 1, as_measured(feed, k)).at_edge
    assert feeds.match(feed, m, change + margin + 1, as_measured(feed, k)).problems
    assert feeds.match(feed, m, change + margin - 1, as_measured(feed, k - 1)).problems


def test_readings_outside_the_day_are_not_compared(feed):
    m = feeds.TimeMap(feed.times_ms[0], 300)
    wrong = SensorSample(1.0, 1.0, 1.0, 1.0)
    for ts in (feed.times_ms[0] - 1, feed.times_ms[-1] + STEP_S * 1000):
        assert feeds.match(feed, m, ts, wrong) == feeds.Match(None, {})


# -- verdict and config ----------------------------------------------------------------------------

GOOD = {
    "esp32sim_exit": 0,
    "stored": 10,
    "late": 0,
    "missed": 0,
    "rejected": {},
    "matched": 9,
    "mismatches": [],
}


def test_a_complete_run_passes():
    assert bridge.verdict(GOOD, 10, link_drop=False) == []
    assert bridge.verdict(GOOD | {"late": 3}, 10, link_drop=True) == []


@pytest.mark.parametrize(
    "change",
    [
        {"esp32sim_exit": 2},
        {"stored": 9},
        {"rejected": {"bad_signature": 1}},
        {"missed": 1},
        {"mismatches": [{"seq": 4}]},
        {"matched": 0},
    ],
    ids=str,
)
def test_anything_missing_or_wrong_fails_the_run(change):
    assert len(bridge.verdict(GOOD | change, 10, link_drop=False)) == 1


def test_a_link_drop_that_delayed_nothing_fails():
    assert bridge.verdict(GOOD, 10, link_drop=True)


@pytest.mark.parametrize("name", ["p1.8-hil-nodes", "p1.8-hil-link-drop"])
def test_committed_configs_load_and_give_firmware_settings(name):
    cfg = bridge.load_config(CONFIGS / f"{name}.yaml")
    settings = bridge.firmware_settings(cfg)
    assert settings["TT_PERIOD_MS"] * settings["TT_TIME_SCALE"] == cfg["timestep_s"] * 1000
    assert (settings["TT_BROKER_PORT"] is not None) == ("link_drop" in cfg["hil"])
    # The window means the same 5 s of real time as the message spec's, whatever the compression.
    assert cfg["timestamp_window_s"] == 5 * settings["TT_TIME_SCALE"]


@pytest.mark.parametrize(
    "change",
    [{"feed": None}, {"time_scale": 0}, {"time_scale": 7}, {"temperature_c": 25.0},
     {"nodes": ["aswan/main"]}, {"nodes": ["cairo/main", "cairo/main"]}, {"link_drop": 20}],
    ids=str,
)  # fmt: skip
def test_a_config_the_bridge_cannot_follow_is_refused(tmp_path, change):
    cfg = yaml.safe_load((CONFIGS / "p1.8-hil-nodes.yaml").read_text(encoding="utf-8"))
    cfg["hil"] |= change
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(bridge.RunError):
        bridge.load_config(path)


def test_firmware_folders_differ_when_settings_differ():
    out = bridge.firmware.output_dir
    plain = out("esp32sim", "cairo", "main", {"TT_PERIOD_MS": 5000, "TT_TIME_SCALE": 1})
    assert plain.name == "esp32sim-cairo-main"  # what sim.py and CI use
    fast = {"TT_PERIOD_MS": 1000, "TT_TIME_SCALE": 300, "TT_TIME_EPOCH_S": 1687216200}
    assert out("esp32sim", "cairo", "main", fast) != plain
    assert bridge.sim.firmware_dir("cairo", "main", 1000) == out(
        "esp32sim", "cairo", "main", {"TT_PERIOD_MS": 1000}
    )


# -- relay -----------------------------------------------------------------------------------------


@pytest.fixture
def echo():
    """A stand-in broker on a free port that sends back what it gets."""
    server = socket.create_server(("127.0.0.1", 0))

    def serve():
        while True:
            try:
                peer, _ = server.accept()
            except OSError:
                return
            threading.Thread(target=answer, args=(peer,), daemon=True).start()

    def answer(peer):
        with peer:
            try:
                while data := peer.recv(1024):
                    peer.sendall(data)
            except OSError:
                return  # the relay cut the link

    threading.Thread(target=serve, daemon=True).start()
    yield server.getsockname()
    server.close()


def test_relay_passes_data_until_the_link_is_cut_and_again_after(echo):
    relay = bridge.Relay(port=0, broker=echo)
    relay.up()
    try:
        port = relay.port
        with socket.create_connection(("127.0.0.1", port), timeout=5) as board:
            board.sendall(b"reading")
            assert board.recv(100) == b"reading"
            relay.down()
            try:
                assert board.recv(100) == b""
            except ConnectionError:
                pass  # a reset is a cut link too
        with pytest.raises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=3)
        relay.up()
        with socket.create_connection(("127.0.0.1", relay.port), timeout=5) as board:
            board.sendall(b"again")
            assert board.recv(100) == b"again"
    finally:
        relay.down()
