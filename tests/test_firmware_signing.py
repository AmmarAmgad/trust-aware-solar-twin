"""The ESP32 node firmware's signing code, built for the host and checked (P0.8 step 3).

The firmware signs every reading with its own HMAC-SHA256 (`hardware/firmware/node/src/trusttwin/`).
These tests compile those exact C++ sources with g++ and

- run the C++ known-answer tests (FIPS 180 SHA-256, RFC 4231 HMAC-SHA256, message format v1's
  canonical string and both of its test vectors),
- check the firmware's payloads for those vectors against docs/message-spec.md and P0.3's
  reference (scripts/message_vector.py), byte for byte, and
- compare the firmware's HMAC with Python's `hmac` on many fixed keys and messages, so a mistake in
  the C++ code or in a hand-copied test vector cannot hide.

g++ comes from PATH (Linux, CI) or, on Windows, from WSL (the WSL the esp32sim setup uses). Without
either the tests are skipped with the reason shown; CI has g++, so they always run there.
"""

import hashlib
import hmac
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FW_SRC = REPO / "hardware" / "firmware" / "node" / "src"
FW_TESTS = REPO / "hardware" / "firmware" / "test"
SIM_KEYS_H = FW_SRC / "config" / "sim_keys.h"
GXX_FLAGS = ["-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror"]
SPEC = REPO / "docs" / "message-spec.md"
PINNED_CANONICAL = (
    "v=1\nsite_id=cairo\ndevice_id=main\nboot_id=deadbeef00c0ffee\nseq=42\nts=1797087987123\n"
    "voltage_v=18.250\ncurrent_a=5.420\npower_w=98.912\ntemperature_c=41.50"
)

_mv_spec = importlib.util.spec_from_file_location(
    "message_vector", REPO / "scripts" / "message_vector.py"
)
message_vector = importlib.util.module_from_spec(_mv_spec)
_mv_spec.loader.exec_module(message_vector)


def _run(cmd: list[str], stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """The one place these tests start a program: g++, the built test binary, or WSL around them.

    S603 flags every subprocess call without a shell; it cannot be satisfied by the code's shape.
    Here the programs are full paths found by shutil.which or built by this test, and the arguments
    are built here, never taken from outside input.
    """
    return subprocess.run(  # noqa: S603 - see docstring: fixed programs, arguments built here
        cmd, input=stdin, capture_output=True, text=True, timeout=300, check=False
    )


class HostBuild:
    """Runs g++ and the built test program natively, or inside WSL on Windows."""

    def __init__(self, gxx: str, wsl: str | None) -> None:
        self.gxx = gxx
        self.wsl = wsl

    def path(self, p: Path) -> str:
        """A path as the compiler sees it: unchanged natively, /mnt/<drive>/... inside WSL."""
        if not self.wsl:
            return str(p)
        drive = p.drive.rstrip(":").lower()
        return f"/mnt/{drive}{p.as_posix()[len(p.drive) :]}"

    def run(self, args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess[str]:
        return _run([self.wsl, "-e", *args] if self.wsl else args, stdin)


def _find_build() -> HostBuild | None:
    gxx = shutil.which("g++") or shutil.which("c++")
    if gxx:
        return HostBuild(gxx, None)
    wsl = shutil.which("wsl") if sys.platform == "win32" else None
    if wsl:
        probe = _run([wsl, "-e", "sh", "-c", "command -v g++"])
        if probe.returncode == 0 and probe.stdout.strip():
            return HostBuild(probe.stdout.strip(), wsl)
    return None


def _test_bytes(label: str, n: int) -> bytes:
    """`n` fixed pseudo-random test bytes (SHA-256 in counter mode): the same every run."""
    out = b""
    counter = 0
    while len(out) < n:
        out += hashlib.sha256(f"{label}/{counter}".encode()).digest()
        counter += 1
    return out[:n]


def _compile(build: HostBuild, test_name: str, out_dir: Path) -> str:
    """Builds hardware/firmware/test/<test_name>.cpp with the host-buildable firmware sources."""
    out = out_dir / test_name
    sources = sorted((FW_SRC / "trusttwin").glob("*.cpp"))
    args = [
        build.gxx,
        *GXX_FLAGS,
        "-I",
        build.path(FW_SRC),
        build.path(FW_TESTS / f"{test_name}.cpp"),
    ]
    args += [build.path(s) for s in sources] + ["-o", build.path(out)]
    result = build.run(args)
    assert result.returncode == 0, f"{test_name} does not build:\n{result.stderr}"
    return build.path(out)


@pytest.fixture(scope="module")
def host_build() -> HostBuild:
    build = _find_build()
    if build is None:
        pytest.skip("no g++ on PATH and no WSL with g++: the firmware host tests run in CI")
    return build


@pytest.fixture(scope="module")
def signing_binary(
    host_build: HostBuild, tmp_path_factory: pytest.TempPathFactory
) -> tuple[HostBuild, str]:
    return host_build, _compile(host_build, "test_signing", tmp_path_factory.mktemp("fw"))


@pytest.fixture(scope="module")
def node_binary(
    host_build: HostBuild, tmp_path_factory: pytest.TempPathFactory
) -> tuple[HostBuild, str]:
    return host_build, _compile(host_build, "test_node_logic", tmp_path_factory.mktemp("fw"))


def _sim_keys() -> dict[tuple[str, str], bytes]:
    """The placeholder keys of the emulated boards, read from the firmware's own header."""
    text = SIM_KEYS_H.read_text(encoding="utf-8")
    found = re.findall(r'\{"([a-z]+)", "([a-z]+)", "(SIM-ONLY-NOT-A-REAL-KEY[^"]*)"\}', text)
    return {(site, device): key.encode() for site, device, key in found}


def _fields(one_line: str) -> dict[str, str]:
    """The fields of a payload the firmware printed on one line (its LFs as spaces)."""
    return dict(line.split("=", 1) for line in one_line.split(" "))


def test_firmware_known_answer_tests_pass(signing_binary: tuple[HostBuild, str]) -> None:
    build, binary = signing_binary
    result = build.run([binary])
    assert result.returncode == 0, result.stdout + result.stderr
    assert ", 0 failed" in result.stdout


def test_firmware_hmac_matches_python(signing_binary: tuple[HostBuild, str]) -> None:
    build, binary = signing_binary
    cases = []
    # Lengths around the 64-byte block are where padding and long-key hashing go wrong.
    for key_len in (0, 1, 32, 63, 64, 65, 131, 200):
        for msg_len in (0, 1, 55, 56, 63, 64, 65, 119, 120, 300):
            tag = f"{key_len}/{msg_len}"
            cases.append((_test_bytes(f"key/{tag}", key_len), _test_bytes(f"msg/{tag}", msg_len)))
    for i in range(100):
        sizes = _test_bytes(f"sizes/{i}", 2)
        cases.append((_test_bytes(f"k{i}", sizes[0] % 160), _test_bytes(f"m{i}", sizes[1] * 2)))

    stdin = "".join(f"{k.hex() or '-'} {m.hex() or '-'}\n" for k, m in cases)
    result = build.run([binary, "hmac-batch"], stdin=stdin)
    assert result.returncode == 0, result.stderr
    got = result.stdout.split()
    want = [hmac.new(k, m, hashlib.sha256).hexdigest() for k, m in cases]
    assert len(got) == len(want)
    mismatches = [i for i, (g, w) in enumerate(zip(got, want, strict=True)) if g != w]
    assert not mismatches, f"{len(mismatches)} of {len(want)} differ, first case {mismatches[0]}"


def test_firmware_detects_a_wrong_key(signing_binary: tuple[HostBuild, str]) -> None:
    """A MAC made with another key, or over a changed message, never matches (negative case)."""
    build, binary = signing_binary
    key, other = _test_bytes("key-main", 32), _test_bytes("key-reference", 32)
    msg = PINNED_CANONICAL.encode()
    tampered = msg.replace(b"power_w=98.912", b"power_w=99.912")
    stdin = f"{key.hex()} {msg.hex()}\n{other.hex()} {msg.hex()}\n{key.hex()} {tampered.hex()}\n"
    result = build.run([binary, "hmac-batch"], stdin=stdin)
    assert result.returncode == 0, result.stderr
    right, wrong_key, wrong_msg = result.stdout.split()
    assert right == hmac.new(key, msg, hashlib.sha256).hexdigest()
    assert wrong_key != right
    assert wrong_msg != right


def test_firmware_canonical_string_is_pinned(signing_binary: tuple[HostBuild, str]) -> None:
    """Message format v1's canonical string as the firmware builds it: ten lines, LF-joined."""
    build, binary = signing_binary
    result = build.run([binary, "canonical"])
    assert result.returncode == 0, result.stderr
    assert result.stdout.removesuffix("\n") == PINNED_CANONICAL
    fields = dict(line.split("=", 1) for line in PINNED_CANONICAL.split("\n"))
    assert message_vector.canonical_string(fields) == PINNED_CANONICAL


def test_firmware_reproduces_the_spec_vectors(signing_binary: tuple[HostBuild, str]) -> None:
    """P0.8's "done when": the firmware's payloads for the spec's vectors (three since the gate P0
    review) equal, byte for byte, P0.3's reference and the signatures in docs/message-spec.md."""
    build, binary = signing_binary
    result = build.run([binary, "c1-vectors"])
    assert result.returncode == 0, result.stderr
    firmware = [line.replace(" ", "\n") for line in result.stdout.splitlines()]
    reference = [item["payload"] for item in message_vector.vector_report()]
    assert firmware == reference
    spec = SPEC.read_text(encoding="utf-8")
    vectors = spec[
        spec.index("## Test vectors") : spec.index("\n## ", spec.index("## Test vectors") + 1)
    ]
    spec_sigs = re.findall(r"^sig=([0-9a-f]{64})$", vectors, re.MULTILINE)
    assert [p.rsplit("sig=", 1)[1] for p in firmware] == spec_sigs


def test_firmware_node_logic_tests_pass(node_binary: tuple[HostBuild, str]) -> None:
    """INA226 settings and conversions, message and topic, per-identity placeholder keys."""
    build, binary = node_binary
    result = build.run([binary])
    assert result.returncode == 0, result.stdout + result.stderr
    assert ", 0 failed" in result.stdout


def test_sim_keys_are_placeholders_one_per_identity() -> None:
    """Hard rules 2 and 3 on the firmware's key table itself (runs without g++)."""
    keys = _sim_keys()
    sites, devices = ("cairo", "aswan", "alexandria"), ("main", "reference")
    assert set(keys) == {(s, d) for s in sites for d in devices}
    assert len(set(keys.values())) == len(keys), "two identities share a key"
    assert all(k.startswith(b"SIM-ONLY-NOT-A-REAL-KEY") for k in keys.values())


@pytest.mark.parametrize("site, device", [("cairo", "main"), ("aswan", "reference")])
def test_python_verifies_a_firmware_message(
    node_binary: tuple[HostBuild, str], site: str, device: str
) -> None:
    """A message signed by the firmware verifies in Python, and only with its own node's key."""
    build, binary = node_binary
    result = build.run([binary, "message", site, device])
    assert result.returncode == 0, result.stderr
    fields = _fields(result.stdout.strip())
    assert list(fields) == [*message_vector.FIELDS, "sig"]
    assert (fields["site_id"], fields["device_id"]) == (site, device)

    keys = _sim_keys()
    own = message_vector.sign(fields, keys[(site, device)])
    assert hmac.compare_digest(own, fields["sig"])
    other_device = "reference" if device == "main" else "main"
    other = message_vector.sign(fields, keys[(site, other_device)])
    assert not hmac.compare_digest(other, fields["sig"]), "the other node's key must not verify it"
