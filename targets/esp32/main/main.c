// ESP32-family benchmark (ESP32, ESP32-S3, ESP32-C3): check the policy against
// PyTorch, then time STEPS policy steps. Prints one BENCH_RESULT line.
//
// In QEMU both clocks the firmware can read -- the CPU cycle counter and
// esp_timer -- follow emulated time, which under -icount advances a fixed amount
// per instruction. A loop of nops (known instruction count) calibrates that, so
// the server can turn the timed steps into an instruction count.
#include <stdio.h>

#include "esp_cpu.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "policy.h"

#define STEPS 64
#define CALIB_ITERS 2000
#define CALIB_INSNS (CALIB_ITERS * 64)

#define NOP8 "nop; nop; nop; nop; nop; nop; nop; nop;"

void app_main(void) {
  // calibration: CALIB_ITERS passes of 64 nops (plus a little loop overhead)
  uint32_t c0 = esp_cpu_get_cycle_count();
  int64_t t0 = esp_timer_get_time();
  for (int i = 0; i < CALIB_ITERS; i++) __asm__ volatile(NOP8 NOP8 NOP8 NOP8 NOP8 NOP8 NOP8 NOP8);
  uint32_t calib_cycles = esp_cpu_get_cycle_count() - c0;
  int64_t calib_us = esp_timer_get_time() - t0;
  printf("calib: %lu cycle-counter ticks, %lld us for %d nops\n", (unsigned long)calib_cycles, calib_us, CALIB_INSNS);

  float max_err = policy_max_error();
  policy_run(4);  // warm up (flash cache)
  c0 = esp_cpu_get_cycle_count();
  t0 = esp_timer_get_time();
  float checksum = policy_run(STEPS);
  uint32_t cycles = esp_cpu_get_cycle_count() - c0;
  int64_t us = esp_timer_get_time() - t0;

  printf("BENCH_RESULT {\"ccount_per_step\": %lu, \"calib_ccount_per_insn\": %.4f, "
         "\"us_per_step\": %.3f, \"calib_us_per_insn\": %.7f, "
         "\"max_abs_err\": %.3g, \"ram_bytes\": %d, \"flash_bytes\": %ld, \"free_heap\": %u, \"checksum\": %.6g}\n",
         (unsigned long)(cycles / STEPS), (double)calib_cycles / CALIB_INSNS,
         (double)us / STEPS, (double)calib_us / CALIB_INSNS,
         max_err, policy_ram_bytes(), policy_flash_bytes(),
         (unsigned)heap_caps_get_free_size(MALLOC_CAP_8BIT), checksum);
  fflush(stdout);
  while (1) vTaskDelay(portMAX_DELAY);
}
