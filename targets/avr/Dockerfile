# AVR (Arduino Uno / Nano / Mega): avr-gcc + avr-libc to build, simavr to run.
FROM debian:trixie-slim
RUN apt-get -o Acquire::Retries=20 update \
 && apt-get -o Acquire::Retries=20 install -y --no-install-recommends \
      gcc-avr avr-libc binutils-avr libsimavr-dev libelf-dev gcc libc6-dev \
 && rm -rf /var/lib/apt/lists/*
