# MCU bench: will a neural network run fast enough on a microcontroller?
#
#   python server.py            # then open http://localhost:8765
#   python server.py --port 9000
#
# Each target (Arduinos, ESP32s, Pi Pico, the Raspberry Pi boards) is benchmarked inside
# its own Docker container with an emulator of that chip. Every run:
#   1. builds the shared C network (common/policy.c) for that chip,
#   2. checks its outputs against PyTorch's on the exported test inputs,
#   3. measures the cost of one policy step -- cycles where the emulator counts
#      them (Arduino, Pico), instruction counts elsewhere -- and converts it to milliseconds
#      at the chip's clock, to compare with the time budget set at export (--rate-hz).
# Emulators don't reproduce real timing exactly, so times are labelled as
# estimates; a real board is the final word.
#
# Standard library only. Needs Docker Desktop running.
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, "results")
PORT = 8765

# Every spec below is checked against the maker's own documents (see "sources").
#   family:  section the board is listed under in the UI
#   kind:    "mcu" = bare-metal microcontroller, "linux" = Raspberry Pi running Linux
#   cpi:     assumed cycles per instruction, used only where the emulator counts
#            instructions rather than cycles (rough figures for this kind of float loop)
#   usable_flash_bytes / usable_ram_bytes: what's left for a sketch on an Arduino
#            (Arduino's boards.txt upload.maximum_size / maximum_data_size); the
#            policy must fit in these
#   alt_clock_mhz: an officially supported faster clock that isn't the default
#   art:     which board drawing web/boards.js shows
ESP_DATASHEET = "https://documentation.espressif.com/{}_datasheet_en.pdf"
ARDUINO_DATASHEET = "https://docs.arduino.cc/resources/datasheets/{}-datasheet.pdf"
ARDUINO_BOARDS_TXT = "https://github.com/arduino/ArduinoCore-avr/blob/master/boards.txt"
PI_BRIEF = "https://datasheets.raspberrypi.com/{}"
ESP32_COMMON = {"family": "ESP32", "kind": "mcu", "measure": "instructions", "image": "mcu-bench-esp32",
                "dockerfile": "targets/esp32", "flash": "external SPI flash (4 MB on most dev boards)"}
AVR_COMMON = {"family": "Arduino", "kind": "mcu", "measure": "cycles", "clock_mhz": 16,
              "fpu": "no FPU (floats in software)", "emulator": "simavr (cycle-accurate)",
              "image": "mcu-bench-avr", "dockerfile": "targets/avr"}
PI_COMMON = {"family": "Raspberry Pi", "kind": "linux", "fpu": "FPU + NEON", "measure": "instructions",
             "flash": "microSD card", "emulator": "QEMU user-mode (arm64)",
             "image": "mcu-bench-linux-arm", "dockerfile": "targets/linux_arm"}

TARGETS = [
    {**AVR_COMMON, "id": "uno", "name": "Arduino Uno R3", "chip": "ATmega328P", "cpu": "AVR 8-bit, 1 core",
     "ram": "2 KB SRAM", "flash": "32 KB flash (31.5 KB free after the bootloader)",
     "usable_flash_bytes": 32256, "usable_ram_bytes": 2048, "art": "uno",
     "command": ["sh", "/work/targets/avr/run.sh", "atmega328p", "small"],
     "sources": [["Arduino Uno R3 datasheet", ARDUINO_DATASHEET.format("A000066")],
                 ["Arduino boards.txt", ARDUINO_BOARDS_TXT]]},
    {**AVR_COMMON, "id": "nano", "name": "Arduino Nano", "chip": "ATmega328P", "cpu": "AVR 8-bit, 1 core",
     "ram": "2 KB SRAM", "flash": "32 KB flash (30 KB free after the bootloader)",
     "usable_flash_bytes": 30720, "usable_ram_bytes": 2048, "art": "nano",
     "command": ["sh", "/work/targets/avr/run.sh", "atmega328p", "small"],
     "sources": [["Arduino Nano datasheet", ARDUINO_DATASHEET.format("A000005")],
                 ["Arduino boards.txt", ARDUINO_BOARDS_TXT]]},
    {**AVR_COMMON, "id": "mega", "name": "Arduino Mega 2560", "chip": "ATmega2560", "cpu": "AVR 8-bit, 1 core",
     "ram": "8 KB SRAM", "flash": "256 KB flash (248 KB free after the bootloader)",
     "usable_flash_bytes": 253952, "usable_ram_bytes": 8192, "art": "mega",
     "command": ["sh", "/work/targets/avr/run.sh", "atmega2560", "full"],
     "sources": [["Arduino Mega 2560 Rev3 datasheet", ARDUINO_DATASHEET.format("A000067")],
                 ["Arduino boards.txt", ARDUINO_BOARDS_TXT]]},
    {**ESP32_COMMON, "id": "esp32", "name": "ESP32", "chip": "ESP32", "cpu": "Xtensa LX6, 2 cores", "clock_mhz": 240,
     "ram": "520 KB SRAM", "fpu": "single-precision FPU", "cpi": 1.5, "art": "esp32",
     "emulator": "Espressif QEMU (esp32)", "command": ["bash", "/work/targets/esp32/run.sh", "esp32"],
     "sources": [["ESP32 datasheet", ESP_DATASHEET.format("esp32")]]},
    {**ESP32_COMMON, "id": "esp32s3", "name": "ESP32-S3", "chip": "ESP32-S3", "cpu": "Xtensa LX7, 2 cores",
     "clock_mhz": 240, "ram": "512 KB SRAM", "fpu": "single-precision FPU", "cpi": 1.2, "art": "esp32s3",
     "emulator": "Espressif QEMU (esp32s3)", "command": ["bash", "/work/targets/esp32/run.sh", "esp32s3"],
     "sources": [["ESP32-S3 datasheet", ESP_DATASHEET.format("esp32-s3")]]},
    {**ESP32_COMMON, "id": "esp32c3", "name": "ESP32-C3", "chip": "ESP32-C3", "cpu": "RISC-V 32-bit, 1 core",
     "clock_mhz": 160, "ram": "400 KB SRAM", "fpu": "no FPU (floats in software)", "cpi": 1.2, "art": "esp32c3",
     "emulator": "Espressif QEMU (esp32c3)", "command": ["bash", "/work/targets/esp32/run.sh", "esp32c3"],
     "sources": [["ESP32-C3 datasheet", ESP_DATASHEET.format("esp32-c3")],
                 ["ESP-IDF: floats are emulated on ESP32-C3",
                  "https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-guides/performance/speed.html"]]},
    {"id": "pico", "name": "Raspberry Pi Pico", "family": "Raspberry Pi Pico", "kind": "mcu", "chip": "RP2040",
     "cpu": "Arm Cortex-M0+, 2 cores", "clock_mhz": 125, "alt_clock_mhz": 200,
     "clock_note": "the Pico SDK's default; certified up to 200 MHz since SDK 2.1.1",
     "ram": "264 KB SRAM", "flash": "2 MB flash", "fpu": "no FPU (floats in software)", "art": "pico",
     "emulator": "rp2040js (Wokwi)", "measure": "cycles",
     "image": "mcu-bench-pico", "dockerfile": "targets/pico", "command": ["bash", "/work/targets/pico/run.sh"],
     "sources": [["Raspberry Pi Pico datasheet", PI_BRIEF.format("pico/pico-datasheet.pdf")],
                 ["Pico SDK 2.1.1 release notes", "https://github.com/raspberrypi/pico-sdk/releases/tag/2.1.1"]]},
    {**PI_COMMON, "id": "pi_zero2", "name": "Raspberry Pi Zero 2 W", "chip": "RP3A0 (BCM2710A1)",
     "cpu": "Arm Cortex-A53, 4 cores", "clock_mhz": 1000, "ram": "512 MB LPDDR2", "cpi": 1.0, "art": "pizero",
     "command": ["sh", "/work/targets/linux_arm/run.sh", "cortex-a53"],
     "sources": [["Raspberry Pi Zero 2 W product brief", PI_BRIEF.format("rpizero2/raspberry-pi-zero-2-w-product-brief.pdf")]]},
    {**PI_COMMON, "id": "pi3", "name": "Raspberry Pi 3 B+", "chip": "BCM2837B0",
     "cpu": "Arm Cortex-A53, 4 cores", "clock_mhz": 1400, "ram": "1 GB", "cpi": 1.0, "art": "pi3",
     "command": ["sh", "/work/targets/linux_arm/run.sh", "cortex-a53"],
     "sources": [["Raspberry Pi 3 B+ product brief", PI_BRIEF.format("rpi3/raspberry-pi-3-b-plus-product-brief.pdf")]]},
    {**PI_COMMON, "id": "pi4", "name": "Raspberry Pi 4 B", "chip": "BCM2711",
     "cpu": "Arm Cortex-A72, 4 cores", "clock_mhz": 1800, "ram": "1, 2, 3, 4 or 8 GB LPDDR4", "cpi": 0.7, "art": "pi4",
     "command": ["sh", "/work/targets/linux_arm/run.sh", "cortex-a72"],
     "sources": [["Raspberry Pi 4 product brief", PI_BRIEF.format("rpi4/raspberry-pi-4-product-brief.pdf")]]},
    {**PI_COMMON, "id": "pi5", "name": "Raspberry Pi 5", "chip": "BCM2712",
     "cpu": "Arm Cortex-A76, 4 cores", "clock_mhz": 2400, "ram": "1, 2, 4, 8 or 16 GB LPDDR4X", "cpi": 0.5,
     "art": "pi5", "command": ["sh", "/work/targets/linux_arm/run.sh", "cortex-a76"],
     "sources": [["Raspberry Pi 5 product brief", PI_BRIEF.format("rpi5/raspberry-pi-5-product-brief.pdf")]]},
]
TARGETS_BY_ID = {t["id"]: t for t in TARGETS}

jobs = {}             # target id -> {"state", "log", "started", "finished", "result", "error"}
jobs_lock = threading.Lock()
image_locks = {}      # one build at a time per Docker image
run_slots = threading.Semaphore(2)  # benchmarks running at once ("Run all" queues the rest)


docker_status = {"ok": None}   # refreshed in the background so /api/state never waits on Docker


def watch_docker():
    while True:
        try:
            ok = subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        docker_status["ok"] = ok
        time.sleep(10)


def policy_info():
    path = os.path.join(HERE, "generated", "policy_info.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def load_result(target_id):
    path = os.path.join(RESULTS_DIR, f"{target_id}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None


def summarise(target, raw, info):
    """Turn a container's BENCH_RESULT into what the UI shows."""
    check = raw.get("check", raw)
    if "ccount_per_step" in raw:
        # Espressif QEMU's clocks follow emulated time, not real cycles: the
        # firmware's nop calibration says how much one instruction advances them,
        # which turns the timed steps into an instruction count. Prefer the CPU
        # cycle counter; fall back to esp_timer if the emulator doesn't run it.
        if raw.get("calib_ccount_per_insn", 0) > 0.01:
            raw["instructions_per_step"] = round(raw["ccount_per_step"] / raw["calib_ccount_per_insn"])
        else:
            raw["instructions_per_step"] = round(raw["us_per_step"] / raw["calib_us_per_insn"])
    if target["measure"] == "cycles":
        cycles = raw["cycles_per_step"]
        note = f"cycles counted by {target['emulator'].split(' (')[0]}"
    else:
        cycles = raw["instructions_per_step"] * target["cpi"]
        how = "instructions counted in QEMU (calibrated)" if "ccount_per_step" in raw else "exact instruction count from QEMU"
        note = f"{how} x {target['cpi']} cycles per instruction (assumed)"
    ms = cycles / (target["clock_mhz"] * 1000.0)
    budget = info["budget_ms"] if info else 8.0
    result = {
        "target": target["id"],
        "time_ms": ms,
        "budget_ms": budget,
        "budget_used": ms / budget,
        "fast_enough": ms < budget,
        "cycles_per_step": cycles,
        "instructions_per_step": raw.get("instructions_per_step"),
        "timing_note": note,
        "max_abs_err": check["max_abs_err"],
        "matches_pytorch": check["max_abs_err"] < 1e-3,
        "ram_bytes": check["ram_bytes"],
        "flash_bytes": check["flash_bytes"],
        "fits_memory": True,
        "network": info.get("name") if info else None,
        "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
        "raw": raw,
    }
    if "usable_flash_bytes" in target:
        # an Arduino: does the smallest deployable firmware (policy + control loop) fit?
        result.update(deploy_flash_bytes=raw["deploy_flash_bytes"], deploy_ram_bytes=raw["deploy_ram_bytes"],
                      usable_flash_bytes=target["usable_flash_bytes"], usable_ram_bytes=target["usable_ram_bytes"],
                      fits_memory=raw["deploy_flash_bytes"] <= target["usable_flash_bytes"]
                      and raw["deploy_ram_bytes"] <= target["usable_ram_bytes"])
    if "alt_clock_mhz" in target:
        result["alt_clock_mhz"] = target["alt_clock_mhz"]
        result["alt_time_ms"] = cycles / (target["alt_clock_mhz"] * 1000.0)
    return result


def log(target_id, line):
    with jobs_lock:
        jobs[target_id]["log"].append(line.rstrip())
        del jobs[target_id]["log"][:-200]


def run_streaming(target_id, command):
    """Run a command, stream its output into the job log, return (exit code, all output)."""
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")
    output = []
    for line in process.stdout:
        output.append(line)
        log(target_id, line)
    return process.wait(), "".join(output)


def ensure_image(target_id, target):
    lock = image_locks.setdefault(target["image"], threading.Lock())
    with lock:
        exists = subprocess.run(["docker", "image", "inspect", target["image"]],
                                capture_output=True).returncode == 0
        if exists:
            return
        log(target_id, f"building Docker image {target['image']} (first run only, can take a while)...")
        code, _ = run_streaming(target_id, ["docker", "build", "-t", target["image"],
                                            os.path.join(HERE, target["dockerfile"])])
        if code != 0:
            raise RuntimeError(f"docker build failed for {target['image']}")


def run_job(target_id):
    target = TARGETS_BY_ID[target_id]
    try:
        info = policy_info()
        if info is None:
            raise RuntimeError("no exported network -- run export_policy.py first")
        ensure_image(target_id, target)
        if not run_slots.acquire(blocking=False):
            log(target_id, "waiting for another benchmark to finish...")
            run_slots.acquire()
        try:
            log(target_id, f"running {target['name']} benchmark in {target['emulator']}...")
            command = ["docker", "run", "--rm", "-v", f"{HERE}:/work", target["image"]] + target["command"]
            code, output = run_streaming(target_id, command)
        finally:
            run_slots.release()
        match = re.search(r"BENCH_RESULT (\{.*\})", output)
        if not match:
            raise RuntimeError(f"benchmark finished (exit {code}) without a BENCH_RESULT line")
        result = summarise(target, json.loads(match.group(1)), info)
        os.makedirs(RESULTS_DIR, exist_ok=True)
        with open(os.path.join(RESULTS_DIR, f"{target_id}.json"), "w") as f:
            json.dump(result, f, indent=2)
        with jobs_lock:
            jobs[target_id].update(state="done", result=result, finished=time.time())
    except Exception as error:  # report any failure to the UI instead of dying
        log(target_id, f"ERROR: {error}")
        with jobs_lock:
            jobs[target_id].update(state="failed", error=str(error), finished=time.time())


def start_job(target_id):
    with jobs_lock:
        if jobs.get(target_id, {}).get("state") == "running":
            return False
        jobs[target_id] = {"state": "running", "log": [], "started": time.time(),
                           "finished": None, "result": None, "error": None}
    threading.Thread(target=run_job, args=(target_id,), daemon=True).start()
    return True


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(HERE, "web"), **kwargs)

    def log_message(self, *args):  # keep the console quiet
        pass

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def is_remote(self):
        # a visitor through a tunnel (cloudflared, ngrok) rather than this computer:
        # tunnels forward requests from localhost but add these headers. Remote
        # visitors can look but not start benchmarks, which run Docker on this machine.
        return any(self.headers.get(h) for h in ("Cf-Connecting-Ip", "X-Forwarded-For", "X-Real-Ip"))

    def do_GET(self):
        if self.path == "/api/state":
            with jobs_lock:
                job_view = {tid: {k: v for k, v in job.items()} for tid, job in jobs.items()}
            targets = []
            for target in TARGETS:
                job = job_view.get(target["id"])
                targets.append({
                    **{k: v for k, v in target.items() if k not in ("command", "dockerfile")},
                    "job": job,
                    "result": (job or {}).get("result") or load_result(target["id"]),
                })
            return self.send_json({"policy": policy_info(), "docker_ok": docker_status["ok"],
                                   "can_run": not self.is_remote(),
                                   "targets": targets})
        return super().do_GET()

    def do_POST(self):
        if self.is_remote():
            return self.send_json({"error": "view only: benchmarks can only be started on the host computer"}, 403)
        match = re.fullmatch(r"/api/run/(\w+)", self.path)
        if match and match.group(1) in TARGETS_BY_ID:
            return self.send_json({"started": start_job(match.group(1))})
        if self.path == "/api/run-all":
            return self.send_json({"started": [t["id"] for t in TARGETS if start_job(t["id"])]})
        return self.send_json({"error": "not found"}, 404)


def main():
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else PORT
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        print("warning: Docker isn't reachable -- start Docker Desktop before running benchmarks")
    if policy_info() is None:
        print("warning: no exported network yet -- run `python export_policy.py model.pt` first")
    threading.Thread(target=watch_docker, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"MCU bench at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
