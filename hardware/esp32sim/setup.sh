#!/usr/bin/env bash
# Set up esp32sim for the scripted simulation (P0.8, decision 0010): the pinned commit, our patches, a release
# build and the ESP32-S3 boot ROM. Runs on Linux (on Windows inside WSL); `uv run python hardware/esp32sim/sim.py
# setup` calls it from either. Re-running it does nothing unless the commit or a patch changed.
#
#   ESP32SIM_DIR   where esp32sim lives (default ~/.cache/trusttwin/esp32sim)
#   ESP32SIM_JOBS  parallel compile jobs (default 2: the default job count ran out of memory in a 4 GB WSL)
set -euo pipefail

REPO_URL="https://github.com/mikroverk/esp32sim"
COMMIT="120c5ddae26da018b624fe1e2dc8afe2c1512974"   # main, 2026-12-11, after v0.4.0
HERE="$(cd "$(dirname "$0")" && pwd)"
DIR="${ESP32SIM_DIR:-$HOME/.cache/trusttwin/esp32sim}"
JOBS="${ESP32SIM_JOBS:-2}"
CARGO="$(command -v cargo || echo "$HOME/.cargo/bin/cargo")"
ROM="roms/esp32s3_rev0_rom.elf"

for tool in git curl "$CARGO"; do
  command -v "$tool" >/dev/null 2>&1 || { echo "setup: $tool not found (hardware/README.md lists what to install)"; exit 2; }
done

stamp="$COMMIT $(cat "$HERE"/patches/*.patch | sha256sum | cut -d' ' -f1)"
if [ -f "$DIR/.trusttwin-stamp" ] && [ "$(cat "$DIR/.trusttwin-stamp")" = "$stamp" ] \
   && [ -x "$DIR/target/release/esp32sim" ] && [ -f "$DIR/$ROM" ]; then
  echo "esp32sim is up to date: $DIR"
  exit 0
fi

if [ ! -d "$DIR/.git" ]; then
  echo "== fetching esp32sim into $DIR"
  mkdir -p "$DIR"
  git init --quiet "$DIR"
  git -C "$DIR" remote add origin "$REPO_URL"
fi
cd "$DIR"
# Only the pinned commit, not the whole history: ~27 MB instead of ~80.
git cat-file -e "$COMMIT^{commit}" 2>/dev/null || git fetch --quiet --depth 1 origin "$COMMIT"
echo "== checking out $COMMIT and applying $(ls "$HERE"/patches/*.patch | wc -l) patches"
git checkout --quiet --force -B trusttwin "$COMMIT"
git -c user.name=trusttwin -c user.email=trusttwin@localhost am --quiet "$HERE"/patches/*.patch

echo "== building (cargo build --release -j $JOBS; the first build takes several minutes)"
"$CARGO" build --release -j "$JOBS"

if [ ! -f "$ROM" ]; then
  echo "== fetching the boot ROMs"
  tools/fetch-rom-elfs.sh roms
fi
[ -f "$ROM" ] || { echo "setup: $ROM missing after the ROM download"; exit 1; }

echo "$stamp" > .trusttwin-stamp
echo "esp32sim is ready: $DIR/target/release/esp32sim"
