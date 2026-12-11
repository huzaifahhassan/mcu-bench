# MCU Bench

**Can this chip run your neural network fast enough?** MCU Bench takes a small PyTorch network (an MLP, such as a
robot's control policy), exports it to plain C, and runs it on emulated Arduinos, ESP32s, the Raspberry Pi Pico
and Raspberry Pis. For each board it tells you whether the C build gives the same outputs as PyTorch, whether it fits
in memory, and whether one step finishes inside your control loop's time budget. You get the answer before buying any hardware.

![MCU Bench web page](docs/screenshot.png)

Everything runs locally in Docker. You need **Docker** and **Python 3**, and no boards.

## Quick start

```bash
git clone https://github.com/huzaifahhassan/mcu-bench.git
cd mcu-bench
python server.py          # then open http://localhost:8765
```

Click **Run all chips**. The first run of each chip family builds its emulator image, which takes a while and needs
about 18 GB of disk for all four (ESP32 ≈ 11 GB, Pico ≈ 4.4 GB, Arduino ≈ 1.2 GB, Raspberry Pi ≈ 1 GB). Later runs
take seconds to a minute or two each.

The repo comes with an example network already exported: an 8-joint biped's walking policy trained with PPO in
MuJoCo (27 inputs → 64 → 64 → 8 outputs, tanh, 125 Hz). Results for it are in `results/`.

## Example results

The bundled biped policy (6,472 weights, 25.3 KB as float32) has an 8 ms budget per step (125 Hz):

| Board | Time per step | Budget used | Verdict |
|---|---|---|---|
| Arduino Uno R3 | 140.7 ms | 1,758% | ❌ too slow, but fits in memory (28,808 of 32,256 bytes flash) |
| Arduino Nano | 140.7 ms | 1,758% | ❌ too slow, but fits in memory (28,808 of 30,720 bytes flash) |
| Arduino Mega 2560 | 146.3 ms | 1,829% | ❌ too slow, but fits in memory (28,946 of 253,952 bytes flash) |
| ESP32 | 0.38 ms | 4.7% | ✅ fast enough |
| ESP32-S3 | 0.30 ms | 3.8% | ✅ fast enough |
| ESP32-C3 | 12.4 ms | 154.9% | ❌ too slow (no FPU) |
| Raspberry Pi Pico | 8.86 ms | 110.7% | ❌ too slow at 125 MHz (5.54 ms at its certified 200 MHz fits) |
| Raspberry Pi Zero 2 W | 35 µs | 0.4% | ✅ fast enough |
| Raspberry Pi 3 B+ | 25 µs | 0.3% | ✅ fast enough |
| Raspberry Pi 4 B | 19 µs | 0.2% | ✅ fast enough |
| Raspberry Pi 5 | 9.9 µs | 0.1% | ✅ fast enough |

Every board's outputs match PyTorch to within about 1e-6.

## Test your own network

Install PyTorch and NumPy on the host (`pip install torch numpy`), save your network, and export it:

```python
torch.save(model.state_dict(), "model.pt")      # model = nn.Sequential(Linear, Tanh, Linear, ...)
```

```bash
python export_policy.py model.pt --rate-hz 100   # 100 Hz control loop -> 10 ms budget
```

Then reload the page and run the chips again. The exporter writes `generated/policy_data.h` (weights and test data)
and `generated/policy_info.json` (what the page shows).

What it accepts:

- **Any stack of `Linear` layers**, any depth or width, with `--activation tanh` (default) or `relu` between them and
  `--output-activation none|tanh|relu` after the last one.
- **A state_dict, a whole saved `nn.Module`, or a checkpoint dict** holding the weights under `"model"` or
  `"state_dict"`. If a checkpoint holds several networks (for example an actor and a critic), pick one with
  `--prefix`, e.g. `--prefix mean_net.`
- **Input normalisation**: if the checkpoint dict also has `obs_mean` and `obs_var` (or `obs_std`), as most RL
  libraries save, inputs are normalised and clipped to ±10 (`--obs-clip`) before the network, the same in C as in PyTorch.
- **Output limits**: `--action-limit 1.0`, or `--action-low` / `--action-high` with one value per output.
- **Test inputs**: by default 64 random inputs. Pass `--test-inputs inputs.npy` (shape `(N, n_inputs)`, N ≥ 64) to
  check against real data instead.
- **Labels for the diagram**: `--labels labels.json` with any of `name`, `test_inputs`, `input_groups`
  (`[["joint angles", 8], ...]`) and `outputs` (`["left hip", ...]`). See `examples/biped8/labels.json`.

Files are loaded with `torch.load(weights_only=True)`. A checkpoint with other pickled objects (NumPy arrays, custom
classes) needs `--trust-pickle`; only use that for files you trust.

To re-export the bundled example:

```bash
python export_policy.py examples/biped8/policy.pt --test-inputs examples/biped8/observations.npy \
    --labels examples/biped8/labels.json --action-limit 1.22173047 --rate-hz 125
```

## How it works

| Boards | Emulator | What is measured |
|---|---|---|
| Arduino Uno R3, Nano, Mega 2560 | [simavr](https://github.com/buserror/simavr) | CPU cycles (cycle-accurate) |
| ESP32, ESP32-S3, ESP32-C3 | [Espressif QEMU](https://github.com/espressif/qemu) | instructions, × assumed cycles per instruction |
| Raspberry Pi Pico (RP2040) | [rp2040js](https://github.com/wokwi/rp2040js) | CPU cycles |
| Raspberry Pi Zero 2 W, 3 B+, 4 B, 5 | QEMU user-mode (arm64) | exact instruction count, × assumed cycles per instruction |

For every board, the run:

1. compiles the same C code (`common/policy.c` + `generated/policy_data.h`) with that chip's real toolchain
   (avr-gcc, ESP-IDF, Pico SDK, aarch64 gcc);
2. runs the 64 test inputs and compares the outputs with PyTorch's (a difference under 0.001 counts as a match);
3. times a batch of steps and converts it to milliseconds at the chip's clock.

On Arduinos the weights stay in flash (`PROGMEM`), and a second firmware (network plus a control loop, no test data)
is built to check that it fits in the flash and RAM left after the bootloader.

**These times are estimates.** The cycle-counting emulators (Arduino, Pico) are close. The instruction-counting ones
use a typical cycles-per-instruction figure for each CPU (in `server.py`), so expect real hardware within roughly
2× of the number shown. Real hardware is the final word.

Board specs on the page are checked against each maker's datasheet or product brief, which each card links to.
The board pictures are simple drawings, not photos.

## Sharing the page

The page can be shared read-only through a tunnel, for example
`cloudflared tunnel --url http://localhost:8765`. Requests that arrive through a tunnel (with `X-Forwarded-For`,
`Cf-Connecting-Ip` or `X-Real-Ip` headers) can view results but can't start benchmarks, because those run
Docker on your computer.

## Adding a chip

1. Add a folder under `targets/` with a `Dockerfile` and a `run.sh`. It compiles `common/policy.c`, runs it in an
   emulator, and prints one line `BENCH_RESULT {...}` with either `cycles_per_step` or `instructions_per_step`, plus
   `check: {max_abs_err, ram_bytes, flash_bytes}`. The existing targets show the pattern.
2. Add an entry to `TARGETS` in `server.py` with the chip's specs, clock, emulator and the command to run.
3. Optionally add a drawing to `web/boards.js`.

## Layout

```
server.py           web server + benchmark runner (standard library only)
export_policy.py    PyTorch network -> generated/ (needs torch, numpy)
common/policy.c     the network in C, shared by every target
generated/          the exported network the benchmarks use
targets/<family>/   Dockerfile + build/run script per chip family
results/            last result per board (JSON)
web/                the page (index.html, board drawings in boards.js)
examples/biped8/    the bundled example network, test inputs and labels
```

## License

MIT. See [LICENSE](LICENSE).
