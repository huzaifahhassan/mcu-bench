// Raspberry Pi Pico benchmark: check the policy against PyTorch, then run
// STEPS policy steps between two UART markers. The emulator harness
// (harness.ts) reads the CPU's cycle counter when each marker arrives.
#include <stdio.h>

#include "pico/stdlib.h"
#include "policy.h"

#define STEPS 16

int main(void) {
  stdio_init_all();
  float max_err = policy_max_error();
  policy_run(1);  // warm up
  printf("BENCH_START\n");
  float checksum = policy_run(STEPS);
  printf("BENCH_END\n");
  printf("BENCH_DATA {\"steps\": %d, \"max_abs_err\": %.3g, \"ram_bytes\": %d, \"flash_bytes\": %ld, \"checksum\": %.6g}\n",
         STEPS, max_err, policy_ram_bytes(), policy_flash_bytes(), checksum);
  while (true) tight_loop_contents();
}
