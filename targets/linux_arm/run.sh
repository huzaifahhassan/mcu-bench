#!/bin/sh
# Runs inside the mcu-bench-linux-arm image (see Dockerfile), with mcu_bench/
# mounted at /work:
#   run.sh <cpu>      e.g. cortex-a53 (Pi Zero 2 W / Pi 3), cortex-a72 (Pi 4), cortex-a76 (Pi 5)
# Prints one line:  BENCH_RESULT {...json...}
set -e
CPU=$1
STEPS=64
OUT=/tmp/bench
aarch64-linux-gnu-gcc -O2 -static -mcpu="$CPU" -I/work/common -I/work/generated \
  /work/common/policy.c /work/targets/linux_arm/main.c -lm -o $OUT

# exact instruction count: one log line per executed instruction
count() {
  qemu-aarch64 -cpu max -one-insn-per-tb -d exec,nochain -D /tmp/trace.log $OUT "$1" > /tmp/stdout.txt
  grep -c '^Trace' /tmp/trace.log
}
BASE=$(count 0)
FULL=$(count $STEPS)
RESULT=$(qemu-aarch64 -cpu max $OUT 0)
INSN=$(( (FULL - BASE) / STEPS ))
echo "BENCH_RESULT {\"instructions_per_step\": $INSN, \"binary_bytes\": $(stat -c %s $OUT), \"check\": $RESULT}"
