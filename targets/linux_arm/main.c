// Benchmark program for the Raspberry Pi Linux boards (Zero 2 W, 3, 4, 5).
//   bench <steps>   checks the policy against PyTorch, then runs <steps> policy steps
// run.sh runs it under QEMU twice (0 and N steps) and counts the instructions
// in between -- emulated wall-clock time says nothing about a real Pi.
#include <stdio.h>
#include <stdlib.h>

#include "policy.h"

int main(int argc, char **argv) {
  int steps = argc > 1 ? atoi(argv[1]) : 0;
  float max_err = policy_max_error();
  float checksum = policy_run(steps);
  printf("{\"max_abs_err\": %.3g, \"ram_bytes\": %d, \"flash_bytes\": %ld, \"checksum\": %.6g}\n",
         max_err, policy_ram_bytes(), policy_flash_bytes(), checksum);
  return 0;
}
