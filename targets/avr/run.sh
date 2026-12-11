#!/bin/sh
# Benchmarks the policy on an AVR chip (Arduino boards) in simavr.
#   run.sh <mcu> <small|full>
#   mcu: atmega328p (Uno, Nano) or atmega2560 (Mega)
#   small: 4 recorded test steps instead of 64, so the test data fits beside
#          the weights in a 32 KB chip
set -e
MCU=$1
TESTS=$2
STEPS=8
cd /tmp
FLAGS="-mmcu=$MCU -DF_CPU=16000000UL -Os -I/work/common -I/work/generated"  # -Os: what the Arduino IDE uses

echo "compiling for $MCU with avr-gcc..."
BENCH_FLAGS="$FLAGS -DSTEPS=$STEPS"
[ "$TESTS" = small ] && BENCH_FLAGS="$BENCH_FLAGS -DPOLICY_SMALL_TESTS"
avr-gcc $BENCH_FLAGS -o bench.elf /work/targets/avr/bench.c /work/common/policy.c -lm
avr-gcc $FLAGS -DPOLICY_NO_TESTS -o deploy.elf /work/targets/avr/deploy.c /work/common/policy.c -lm
avr-size bench.elf deploy.elf

# flash = code + initialised data; static RAM = initialised data + zeroed data
set -- $(avr-size deploy.elf | awk 'NR == 2 {print $1, $2, $3}')
DEPLOY_FLASH=$(($1 + $2))
DEPLOY_RAM=$(($2 + $3))

gcc -O2 -o harness /work/targets/avr/harness.c -lsimavr -lelf
echo "running in simavr..."
./harness "$MCU" bench.elf $STEPS $DEPLOY_FLASH $DEPLOY_RAM
