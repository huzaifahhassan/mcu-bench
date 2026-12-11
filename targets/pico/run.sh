#!/bin/bash
# Runs inside the mcu-bench-pico image with mcu_bench/ mounted at /work.
# Builds the firmware with the Pico SDK and runs it in rp2040js.
set -e
BUILD=/tmp/build
echo "building firmware with the Pico SDK..."
# PICO_NO_PICOTOOL: the emulator loads a .hex, so skip the UF2 tool (which the SDK would otherwise download)
cmake -S /work/targets/pico -B $BUILD -DPICO_BOARD=pico -DPICO_NO_PICOTOOL=1 -DCMAKE_BUILD_TYPE=Release > /tmp/build.log 2>&1 \
  && make -C $BUILD -j4 >> /tmp/build.log 2>&1 || { tail -40 /tmp/build.log; exit 1; }
arm-none-eabi-size $BUILD/policy_bench.elf
arm-none-eabi-objcopy -O ihex $BUILD/policy_bench.elf $BUILD/policy_bench.hex
echo "running in rp2040js..."
cd /opt/rp2040js && node_modules/.bin/tsx /work/targets/pico/harness.ts $BUILD/policy_bench.hex
