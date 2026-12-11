// Benchmark firmware for AVR boards (Arduino Uno, Nano, Mega), run in simavr.
// It talks to harness.c through two spare I/O registers instead of a UART, so no
// serial or printf code is needed (that matters on a 32 KB chip):
//   GPIOR0 = 1 / 2   start / end of the timed steps (the harness notes the cycle count)
//   GPIOR1 <- bytes  the results, sent raw: max error, checksum, RAM bytes, flash bytes
//   GPIOR0 = 3       done
#include <avr/io.h>
#include <stdint.h>

#include "policy.h"

#ifndef STEPS
#define STEPS 8
#endif

static void send(const void *data, uint8_t n) {
  const uint8_t *bytes = data;
  while (n--) GPIOR1 = *bytes++;
}

int main(void) {
  float max_err = policy_max_error();
  policy_run(1);  // warm-up
  GPIOR0 = 1;
  float checksum = policy_run(STEPS);
  GPIOR0 = 2;
  uint16_t ram = (uint16_t)policy_ram_bytes();
  uint32_t flash = (uint32_t)policy_flash_bytes();
  send(&max_err, 4);
  send(&checksum, 4);
  send(&ram, 2);
  send(&flash, 4);
  GPIOR0 = 3;
  for (;;) {
  }
}
