#!/bin/bash
# Runs inside the mcu-bench-esp32 image with mcu_bench/ mounted at /work.
#   run.sh [esp32|esp32s3|esp32c3]
# Builds the firmware for that chip, boots it in Espressif's QEMU (through
# `idf.py qemu`, which sets up each chip's flash and eFuse images), prints the
# BENCH_RESULT line.
set -e
CHIP=${1:-esp32}
. "$IDF_PATH/export.sh" > /dev/null 2>&1
for prog in qemu-system-xtensa qemu-system-riscv32; do
  dir=$(dirname "$(python3 "$IDF_PATH/tools/idf_tools.py" which $prog 2>/dev/null)" 2>/dev/null) && export PATH="$dir:$PATH"
done
BUILD=/tmp/build-$CHIP
IDF="idf.py -C /work/targets/esp32 -B $BUILD -D SDKCONFIG=$BUILD/sdkconfig -D IDF_TARGET=$CHIP"
echo "building firmware for $CHIP..."
$IDF build > /tmp/build.log 2>&1 || { tail -40 /tmp/build.log; exit 1; }
$IDF size | grep -E "Used static|Total image|Flash Code|DRAM" || true
echo "booting in QEMU..."
# -icount: QEMU advances the emulated clock by 2^shift ns per instruction, so
# timings inside the firmware count instructions rather than host speed
$IDF qemu --qemu-extra-args "-icount shift=${ICOUNT_SHIFT:-2}" < /dev/null > /tmp/qemu.log 2>&1 &
QEMU=$!
for i in $(seq 1 240); do
  grep -q BENCH_RESULT /tmp/qemu.log && break
  sleep 1
done
kill $QEMU 2>/dev/null || true
pkill -f qemu-system 2>/dev/null || true
grep -E "BENCH_RESULT|calib" /tmp/qemu.log || { echo "no result; QEMU log:"; tail -30 /tmp/qemu.log; exit 1; }
