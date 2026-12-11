# ESP32 family (ESP32, ESP32-S3, ESP32-C3): ESP-IDF toolchain plus Espressif's QEMU fork.
#   docker build -t mcu-bench-esp32 mcu_bench/targets/esp32
FROM espressif/idf:v5.4.1
RUN python3 $IDF_PATH/tools/idf_tools.py --non-interactive install qemu-xtensa \
 && apt-get update \
 && apt-get -o Acquire::Retries=20 install -y --no-install-recommends libgcrypt20 libglib2.0-0 libpixman-1-0 libsdl2-2.0-0 libslirp0 \
 && rm -rf /var/lib/apt/lists/*
# RISC-V QEMU for the ESP32-C3 (the line above has the Xtensa one for ESP32 / ESP32-S3)
RUN python3 $IDF_PATH/tools/idf_tools.py --non-interactive install qemu-riscv32
