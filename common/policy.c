// The exported network as plain C, shared by every target (ESP32s, Pi Pico, Arduinos, Linux Pis).
// Same maths as export_policy.py's PyTorch reference: normalise the input (if the
// checkpoint had a normaliser), run the Linear layers with the activation between
// them, clip the outputs (if limits were given).
#include <math.h>

// The weights are constant data. Most chips read constants straight from flash,
// but an AVR (Arduino Uno/Nano/Mega) has separate program and data memories: its
// 2-8 KB of RAM can't hold tens of KB of weights, so they stay in flash (PROGMEM)
// and are fetched with pgm_read_float.
#if defined(__AVR__)
#include <avr/pgmspace.h>
#define POLICY_CONST PROGMEM
#define LOADF(p) pgm_read_float(p)
#else
#define POLICY_CONST
#define LOADF(p) (*(p))
#endif

#include "policy.h"
#include "policy_data.h"

static float x[OBS_SIZE], buf_a[MAX_WIDTH], buf_b[MAX_WIDTH];

static float activate(float v, int kind) {
  if (kind == 1) return tanhf(v);
  if (kind == 2) return v > 0.0f ? v : 0.0f;
  return v;
}

static void dense(const float *w, const float *b, const float *in, int n_in, float *out, int n_out, int kind) {
  const float *row = w;
  for (int o = 0; o < n_out; o++, row += n_in) {
    float sum = LOADF(&b[o]);
    for (int i = 0; i < n_in; i++) sum += LOADF(&row[i]) * in[i];
    out[o] = activate(sum, kind);
  }
}

// Layer l reads x (first layer) or the buffer the previous layer wrote, and writes
// buf_a / buf_b alternately, or the output for the last layer. All constants, so
// each expands to a plain dense() call with fixed sizes.
#define LAYER_IN(l) ((l) == 0 ? x : ((l) % 2 ? buf_a : buf_b))
#define LAYER_OUT(l) ((l) == N_LAYERS - 1 ? action : ((l) % 2 ? buf_b : buf_a))
#define RUN_LAYER(l, n_in, n_out, w_off, b_off, kind) \
  dense(WEIGHTS + (w_off), BIASES + (b_off), LAYER_IN(l), n_in, LAYER_OUT(l), n_out, kind);

void policy_step(const float *obs, float *action) {
  for (int i = 0; i < OBS_SIZE; i++) {
#if HAS_NORMALISER
    float v = (obs[i] - LOADF(&OBS_MEAN[i])) * LOADF(&OBS_INV_STD[i]);
    if (OBS_CLIP > 0.0f) v = v > OBS_CLIP ? OBS_CLIP : (v < -OBS_CLIP ? -OBS_CLIP : v);
    x[i] = v;
#else
    x[i] = obs[i];
#endif
  }
  POLICY_LAYERS(RUN_LAYER)
#if HAS_ACTION_LIMITS
  for (int a = 0; a < ACTION_SIZE; a++) {
    float low = LOADF(&ACTION_LOW[a]), high = LOADF(&ACTION_HIGH[a]);
    if (action[a] < low) action[a] = low;
    if (action[a] > high) action[a] = high;
  }
#endif
}

#ifndef POLICY_NO_TESTS
// copies test input t into RAM (it may live in flash)
static void load_test_obs(int t, float *obs) {
  for (int i = 0; i < OBS_SIZE; i++) obs[i] = LOADF(&TEST_OBS[(long)t * OBS_SIZE + i]);
}

float policy_max_error(void) {
  float obs[OBS_SIZE], action[ACTION_SIZE], worst = 0.0f;
  for (int t = 0; t < N_TESTS; t++) {
    load_test_obs(t, obs);
    policy_step(obs, action);
    for (int a = 0; a < ACTION_SIZE; a++) {
      float err = fabsf(action[a] - LOADF(&TEST_ACTIONS[(long)t * ACTION_SIZE + a]));
      if (err > worst) worst = err;
    }
  }
  return worst;
}

float policy_run(int steps) {
  // `steps` network steps over the test inputs; returns a checksum so the
  // compiler can't drop the work
  float obs[OBS_SIZE], action[ACTION_SIZE], checksum = 0.0f;
  for (int s = 0; s < steps; s++) {
    load_test_obs(s % N_TESTS, obs);
    policy_step(obs, action);
    checksum += action[s % ACTION_SIZE];
  }
  return checksum;
}
#endif

int policy_ram_bytes(void) { return (int)(sizeof(x) + sizeof(buf_a) + sizeof(buf_b)); }

long policy_flash_bytes(void) {
  // the network only: weights, biases, normaliser, limits (not the test data)
  long bytes = (long)(sizeof(WEIGHTS) + sizeof(BIASES));
#if HAS_NORMALISER
  bytes += (long)(sizeof(OBS_MEAN) + sizeof(OBS_INV_STD));
#endif
#if HAS_ACTION_LIMITS
  bytes += (long)(sizeof(ACTION_LOW) + sizeof(ACTION_HIGH));
#endif
  return bytes;
}
