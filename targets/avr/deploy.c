// The smallest firmware that could actually drive the robot: the policy plus a
// control loop, with no test data. It is only compiled and measured, never run:
// its size says whether the policy fits the board's flash and RAM at all.
// Real firmware adds sensor and servo code on top of this.
#include <avr/io.h>

#include "policy.h"
#ifndef POLICY_NO_TESTS
#define POLICY_NO_TESTS
#endif
#include "policy_data.h"  // for OBS_SIZE / ACTION_SIZE; the unused arrays here are dropped by the compiler

static volatile float sensors[OBS_SIZE], motors[ACTION_SIZE];  // stand-ins for the robot's I/O

int main(void) {
  float obs[OBS_SIZE], action[ACTION_SIZE];
  for (;;) {
    for (int i = 0; i < OBS_SIZE; i++) obs[i] = sensors[i];
    policy_step(obs, action);
    for (int a = 0; a < ACTION_SIZE; a++) motors[a] = action[a];
  }
}
