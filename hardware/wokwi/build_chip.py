"""Build the INA226 Wokwi custom chip: chips/ina226.chip.c -> chips/ina226.chip.wasm (P0.8).

    uv run python hardware/wokwi/build_chip.py

Needs clang with the wasm32-wasi target: on Linux and in CI the apt packages
`clang lld wasi-libc libclang-rt-21-dev-wasm32`; on Windows the same packages inside WSL
(hardware/README.md), found automatically. Wokwi's API header is downloaded into
hardware/wokwi/build/ (gitignored) and must match the pinned SHA-256, so the chip always builds
against the header it was written for. The built .wasm is committed, so the live simulation runs
without this toolchain; this script reproduces it.
"""

import hashlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

WOKWI = Path(__file__).resolve().parent
CHIP_C = WOKWI / "chips" / "ina226.chip.c"
CHIP_WASM = WOKWI / "chips" / "ina226.chip.wasm"
HEADER_DIR = WOKWI / "build"
HEADER = HEADER_DIR / "wokwi-api.h"
HEADER_URL = "https://wokwi.com/api/chips/wokwi-api.h"
HEADER_SHA256 = "f72cbb878f7b54017b3eae0450a410905759934e00fbb508cad198951a016c57"
CLANG_FLAGS = [
    "--target=wasm32-unknown-wasi",
    "-O2",
    "-nostartfiles",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wl,--import-memory",
    "-Wl,--export-table",
    "-Wl,--no-entry",
]


def fetch_header() -> None:
    """Downloads wokwi-api.h once and refuses it if it is not the pinned version."""
    if not HEADER.exists():
        HEADER_DIR.mkdir(parents=True, exist_ok=True)
        # The server refuses Python's default User-Agent (HTTP 403); a generic one is accepted.
        request = urllib.request.Request(HEADER_URL, headers={"User-Agent": "chip-build/1.0"})
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed https URL
            HEADER.write_bytes(response.read())
    digest = hashlib.sha256(HEADER.read_bytes()).hexdigest()
    if digest != HEADER_SHA256:
        HEADER.unlink()
        sys.exit(
            f"wokwi-api.h changed upstream (sha256 {digest}); review it and update HEADER_SHA256"
        )


def wsl_path(p: Path) -> str:
    drive = p.drive.rstrip(":").lower()
    return f"/mnt/{drive}{p.as_posix()[len(p.drive) :]}"


def compile_command() -> list[str]:
    """clang natively when on PATH, otherwise clang inside WSL on Windows."""
    clang = shutil.which("clang")
    paths = [CHIP_C, HEADER_DIR, CHIP_WASM]
    if clang:
        c, inc, out = (str(p) for p in paths)
        return [clang, *CLANG_FLAGS, "-isystem", inc, "-o", out, c]
    wsl = shutil.which("wsl") if sys.platform == "win32" else None
    if wsl:
        c, inc, out = (wsl_path(p) for p in paths)
        return [wsl, "-e", "clang", *CLANG_FLAGS, "-isystem", inc, "-o", out, c]
    sys.exit("clang not found (and no WSL): install it as hardware/README.md says")


def main() -> int:
    fetch_header()
    cmd = compile_command()
    # Fixed tool paths and arguments built above; no shell is involved.
    result = subprocess.run(cmd, check=False)  # noqa: S603
    if result.returncode != 0:
        return result.returncode
    print(f"built {CHIP_WASM.relative_to(WOKWI.parents[1])} ({CHIP_WASM.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
