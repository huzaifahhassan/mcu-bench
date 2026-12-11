// Runs the Pico benchmark firmware in rp2040js (Wokwi's RP2040 emulator, which
// counts CPU cycles) and prints the BENCH_RESULT line.
//   tsx harness.ts <firmware.hex>
// The firmware prints BENCH_START / BENCH_END around the timed steps; rp2040js
// hands over each UART byte the moment the firmware writes it, so the cycle
// counter read at each marker brackets exactly the timed work.
import * as fs from 'fs';
import { Simulator } from '/opt/rp2040js/src/simulator.js';
import { bootromB1 } from '/opt/rp2040js/demo/bootrom.js';
import { loadHex } from '/opt/rp2040js/demo/intelhex.js';

const MAX_CYCLES = 3e9;
const simulator = new Simulator();
const mcu = simulator.rp2040;
mcu.loadBootrom(bootromB1);
loadHex(fs.readFileSync(process.argv[2], 'utf-8'), mcu.flash, 0x10000000);

let line = '';
let start = 0;
let end = 0;
let data: Record<string, number> | null = null;
mcu.uart[0].onByte = (value: number) => {
  const ch = String.fromCharCode(value);
  if (ch !== '\n') {
    line += ch;
    return;
  }
  if (line.startsWith('BENCH_START')) start = mcu.core.cycles;
  else if (line.startsWith('BENCH_END')) end = mcu.core.cycles;
  else if (line.startsWith('BENCH_DATA ')) data = JSON.parse(line.slice('BENCH_DATA '.length));
  console.log(line.trim());
  line = '';
};

// the same loop as Simulator.execute(), but synchronous: run until the
// firmware has reported, then stop
const cycleNanos = 1e9 / 125_000_000;
mcu.core.PC = 0x10000000;
while (!data && mcu.core.cycles < MAX_CYCLES) {
  if (mcu.core.waiting) {
    simulator.clock.tick(simulator.clock.nanosToNextAlarm);
  } else {
    simulator.clock.tick(mcu.core.executeInstruction() * cycleNanos);
  }
}
if (!data) {
  console.error(`firmware didn't report within ${MAX_CYCLES} cycles`);
  process.exit(1);
}
const { steps, ...check } = data as Record<string, number>;
console.log('BENCH_RESULT ' + JSON.stringify({ cycles_per_step: (end - start) / steps, steps, check }));
