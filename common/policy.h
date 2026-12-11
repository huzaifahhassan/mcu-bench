#pragma once

// One network step: raw input (OBS_SIZE floats) -> output (ACTION_SIZE floats).
void policy_step(const float *obs, float *action);

// Runs every test input; returns the largest |C - PyTorch| output difference.
float policy_max_error(void);

// Runs `steps` policy steps (the timed part of every benchmark); returns a checksum.
float policy_run(int steps);

// Working memory (activations) and the network's constant data, in bytes.
int policy_ram_bytes(void);
long policy_flash_bytes(void);
