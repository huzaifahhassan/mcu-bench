# Raspberry Pi Pico (RP2040): the ARM bare-metal compiler, the Pico SDK, and
# rp2040js -- Wokwi's open-source RP2040 emulator, which counts CPU cycles.
#   docker build -t mcu-bench-pico mcu_bench/targets/pico
FROM node:22-bookworm-slim
RUN apt-get -o Acquire::Retries=20 update \
 && apt-get -o Acquire::Retries=20 install -y --no-install-recommends cmake make gcc-arm-none-eabi libnewlib-arm-none-eabi \
      libstdc++-arm-none-eabi-newlib build-essential git python3 ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch 2.1.1 https://github.com/raspberrypi/pico-sdk.git /opt/pico-sdk
RUN git clone --depth 1 https://github.com/wokwi/rp2040js.git /opt/rp2040js \
 && cd /opt/rp2040js && npm install --no-audit --no-fund
ENV PICO_SDK_PATH=/opt/pico-sdk
