// Runs bench.c's firmware in simavr (cycle-accurate AVR simulator) and prints
// the BENCH_RESULT line.
//   harness <mcu> <firmware.elf> <steps> <deploy flash bytes> <deploy RAM bytes>
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <simavr/sim_io.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GPIOR0_ADDR 0x3E  // data-space addresses, the same on the ATmega328P and ATmega2560
#define GPIOR1_ADDR 0x4A
#define MAX_CYCLES 4000000000ULL

static avr_cycle_count_t t_start, t_end;
static int done;
static uint8_t data[16];
static int n_data;

static void on_marker(avr_t *avr, avr_io_addr_t addr, uint8_t v, void *param) {
  if (v == 1) t_start = avr->cycle;
  if (v == 2) t_end = avr->cycle;
  if (v == 3) done = 1;
}

static void on_data(avr_t *avr, avr_io_addr_t addr, uint8_t v, void *param) {
  if (n_data < (int)sizeof(data)) data[n_data++] = v;
}

int main(int argc, char **argv) {
  if (argc != 6) {
    fprintf(stderr, "usage: harness <mcu> <firmware.elf> <steps> <deploy flash> <deploy ram>\n");
    return 2;
  }
  elf_firmware_t firmware;
  memset(&firmware, 0, sizeof(firmware));
  if (elf_read_firmware(argv[2], &firmware) != 0) {
    fprintf(stderr, "can't read %s\n", argv[2]);
    return 1;
  }
  avr_t *avr = avr_make_mcu_by_name(argv[1]);
  if (!avr) {
    fprintf(stderr, "simavr doesn't know %s\n", argv[1]);
    return 1;
  }
  avr_init(avr);
  avr->frequency = 16000000;
  avr_load_firmware(avr, &firmware);
  avr_register_io_write(avr, GPIOR0_ADDR, on_marker, NULL);
  avr_register_io_write(avr, GPIOR1_ADDR, on_data, NULL);

  int state = cpu_Running;
  while (!done && state != cpu_Done && state != cpu_Crashed && avr->cycle < MAX_CYCLES) state = avr_run(avr);
  if (!done || n_data != 14) {
    fprintf(stderr, "firmware didn't finish (state %d, %d result bytes)\n", state, n_data);
    return 1;
  }

  float max_err, checksum;
  uint16_t ram;
  uint32_t flash;
  memcpy(&max_err, data, 4);  // AVR and x86 are both little-endian IEEE-754
  memcpy(&checksum, data + 4, 4);
  memcpy(&ram, data + 8, 2);
  memcpy(&flash, data + 10, 4);
  int steps = atoi(argv[3]);
  printf("BENCH_RESULT {\"cycles_per_step\": %.1f, \"steps\": %d, \"deploy_flash_bytes\": %s, "
         "\"deploy_ram_bytes\": %s, \"check\": {\"max_abs_err\": %.3g, \"ram_bytes\": %u, "
         "\"flash_bytes\": %u, \"checksum\": %.6g}}\n",
         (double)(t_end - t_start) / steps, steps, argv[4], argv[5], max_err, ram, (unsigned)flash, checksum);
  return 0;
}
