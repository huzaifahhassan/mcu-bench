# Raspberry Pi Linux boards: an ARM64 cross-compiler plus QEMU's user-mode
# emulator, which runs the ARM program on this x86 machine and can log every
# instruction it executes.
#   docker build -t mcu-bench-linux-arm mcu_bench/targets/linux_arm
FROM debian:trixie-slim
RUN apt-get -o Acquire::Retries=20 update \
 && apt-get -o Acquire::Retries=20 install -y --no-install-recommends gcc-aarch64-linux-gnu libc6-dev-arm64-cross qemu-user \
 && rm -rf /var/lib/apt/lists/*
