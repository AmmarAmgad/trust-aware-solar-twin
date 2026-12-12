"""The ESP32 node firmware's signing code, built for the host and checked (P0.8 step 3).

The firmware signs every reading with its own HMAC-SHA256 (`hardware/firmware/node/src/trusttwin/`).
These tests compile those exact C++ sources with g++ and

- run the C++ known-answer tests (FIPS 180 SHA-256, RFC 4231 HMAC-SHA256, the provisional canonical
  string), and
- compare the firmware's HMAC with Python's `hmac` on many fixed keys and messages, so a mistake in
  the C++ code or in a hand-copied test vector cannot hide.

g++ comes from PATH (Linux, CI) or, on Windows, from WSL (the WSL the esp32sim setup uses). Without
either the tests are skipped with the reason shown; CI has g++, so they always run there.
"""

import hashlib
import hmac
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FW_SRC = REPO / "hardware" / "firmware" / "node" / "src"
TEST_CPP = REPO / "hardware" / "firmware" / "test" / "test_signing.cpp"
GXX_FLAGS = ["-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror"]
PINNED_CANONICAL = "tt1|cairo|main|3735928559|42|1797087987123|18.250|5.4200|98.912|41.50"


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


@pytest.fixture(scope="module")
def signing_binary(tmp_path_factory: pytest.TempPathFactory) -> tuple[HostBuild, str]:
    build = _find_build()
    if build is None:
        pytest.skip("no g++ on PATH and no WSL with g++: the firmware host tests run in CI")
    out = tmp_path_factory.mktemp("fw") / "test_signing"
    sources = sorted((FW_SRC / "trusttwin").glob("*.cpp"))
    args = [build.gxx, *GXX_FLAGS, "-I", build.path(FW_SRC), build.path(TEST_CPP)]
    args += [build.path(s) for s in sources] + ["-o", build.path(out)]
    result = build.run(args)
    assert result.returncode == 0, f"firmware signing code does not build:\n{result.stderr}"
    return build, build.path(out)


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
    tampered = msg.replace(b"98.912", b"99.912")
    stdin = f"{key.hex()} {msg.hex()}\n{other.hex()} {msg.hex()}\n{key.hex()} {tampered.hex()}\n"
    result = build.run([binary, "hmac-batch"], stdin=stdin)
    assert result.returncode == 0, result.stderr
    right, wrong_key, wrong_msg = result.stdout.split()
    assert right == hmac.new(key, msg, hashlib.sha256).hexdigest()
    assert wrong_key != right
    assert wrong_msg != right


def test_firmware_canonical_string_is_pinned(signing_binary: tuple[HostBuild, str]) -> None:
    """The provisional canonical string (until P0.3) as the firmware builds it."""
    build, binary = signing_binary
    result = build.run([binary, "canonical"])
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == PINNED_CANONICAL
