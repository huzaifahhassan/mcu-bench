# Exports a PyTorch MLP (a stack of Linear layers) to plain C for the benchmarks,
# plus test inputs and PyTorch's outputs for them, so every chip's C build can be
# checked against PyTorch.
#
#   python export_policy.py model.pt                       # any saved MLP
#   python export_policy.py examples/biped8/policy.pt \
#       --test-inputs examples/biped8/observations.npy --labels examples/biped8/labels.json \
#       --action-limit 1.22173047 --rate-hz 125            # the bundled example
#
# model.pt can be a state_dict, a checkpoint dict holding one under "model" or
# "state_dict", or a whole saved nn.Module. Every 2-D "*.weight" with a matching
# "*.bias" is taken as a Linear layer, in order; use --prefix to pick one network
# out of a checkpoint that holds several (e.g. --prefix mean_net. for an actor).
# If the checkpoint also has obs_mean and obs_var (or obs_std), inputs are
# normalised with them first, as most RL libraries do.
#
# Writes generated/policy_data.h (weights + test data, read by common/policy.c)
# and generated/policy_info.json (sizes and labels, shown by the web page).
import argparse
import json
import os

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
N_TESTS = 64        # test inputs embedded in the firmware
N_TESTS_SMALL = 4   # what fits beside the weights on a 32 KB Arduino (built with -DPOLICY_SMALL_TESTS)
ACTIVATIONS = {"none": 0, "tanh": 1, "relu": 2}


def c_float(v):
    text = f"{v:.9g}"  # 9 significant digits round-trip a float32 exactly
    if not any(c in text for c in ".e"):
        text += ".0"   # "1" -> "1.0": C needs a point or exponent before the f suffix
    return text + "f"


def c_values(values, per_line=8):
    values = np.asarray(values, dtype=np.float32).ravel()
    return ",\n  ".join(", ".join(c_float(v) for v in values[i:i + per_line])
                         for i in range(0, len(values), per_line))


def c_array(name, values):
    # POLICY_CONST puts the data in flash on chips that need it (PROGMEM on AVR)
    n = np.asarray(values).size
    return f"static const float {name}[{n}] POLICY_CONST = {{\n  {c_values(values)}\n}};\n"


def c_test_array(name, rows):
    # the first N_TESTS_SMALL rows always, the rest unless POLICY_SMALL_TESTS
    rows = np.asarray(rows, dtype=np.float32)
    return (f"static const float {name}[N_TESTS * {rows.shape[1]}] POLICY_CONST = {{\n  {c_values(rows[:N_TESTS_SMALL])}\n"
            f"#if N_TESTS > {N_TESTS_SMALL}\n  , {c_values(rows[N_TESTS_SMALL:])}\n#endif\n}};\n")


def as_array(value):
    return np.asarray(value.detach().cpu().numpy() if torch.is_tensor(value) else value, dtype=np.float32)


def load_checkpoint(path, trust_pickle):
    try:
        return torch.load(path, map_location="cpu", weights_only=True)
    except Exception as error:
        if not trust_pickle:
            raise SystemExit(f"{path} can't be loaded safely ({type(error).__name__}). If you made this file "
                             "yourself, rerun with --trust-pickle (it can run code stored in the file).")
        return torch.load(path, map_location="cpu", weights_only=False)


def find_layers(checkpoint, prefix):
    """The checkpoint's Linear layers in order, as [(weight, bias)] numpy arrays."""
    if isinstance(checkpoint, torch.nn.Module):
        state = checkpoint.state_dict()
    elif isinstance(checkpoint, dict) and isinstance(checkpoint.get("model"), torch.nn.Module):
        state = checkpoint["model"].state_dict()
    elif isinstance(checkpoint, dict):
        state = checkpoint.get("model", checkpoint.get("state_dict", checkpoint))
    else:
        raise SystemExit(f"don't know how to read a {type(checkpoint).__name__}")
    layers = []
    for key, value in state.items():
        bias_key = key[:-len("weight")] + "bias"
        if (key.startswith(prefix) and key.endswith("weight") and torch.is_tensor(value) and value.dim() == 2
                and bias_key in state):
            layers.append((key[:-len(".weight")] or "(top)", as_array(value), as_array(state[bias_key])))
    if not layers:
        raise SystemExit(f"no Linear layers found{' under ' + repr(prefix) if prefix else ''}")
    for (name_a, w_a, _), (name_b, w_b, _) in zip(layers, layers[1:]):
        if w_a.shape[0] != w_b.shape[1]:
            found = ", ".join(f"{n} {w.shape[1]}->{w.shape[0]}" for n, w, _ in layers)
            raise SystemExit(f"layers don't chain ({name_a} -> {name_b}). Found: {found}. "
                             "If the file holds several networks, pick one with --prefix.")
    return [(w, b) for _, w, b in layers]


def find_normaliser(checkpoint, size):
    if not isinstance(checkpoint, dict) or "obs_mean" not in checkpoint:
        return None
    f64 = lambda v: np.asarray(v.detach().cpu().numpy() if torch.is_tensor(v) else v, dtype=np.float64).ravel()
    mean = f64(checkpoint["obs_mean"])
    if "obs_std" in checkpoint:
        std = f64(checkpoint["obs_std"])
    else:
        std = np.sqrt(f64(checkpoint["obs_var"]) + float(checkpoint.get("obs_epsilon", 1e-8)))
    if mean.size != size or std.size != size:
        raise SystemExit(f"obs_mean/obs_var have {mean.size} values but the network takes {size} inputs")
    return mean.astype(np.float32), (1.0 / std).astype(np.float32)  # in float64, then rounded once


def limits(values, size, name):
    if values is None:
        return None
    values = np.asarray(values, dtype=np.float32)
    if values.size == 1:
        values = np.full(size, values.item(), dtype=np.float32)
    if values.size != size:
        raise SystemExit(f"{name} needs 1 or {size} values, got {values.size}")
    return values


def main():
    parser = argparse.ArgumentParser(description="Export a PyTorch MLP to C for the MCU benchmarks.")
    parser.add_argument("checkpoint", help=".pt file with the network")
    parser.add_argument("--prefix", default="", help="only layers whose names start with this, e.g. mean_net.")
    parser.add_argument("--activation", choices=["tanh", "relu"], default="tanh", help="between layers (default tanh)")
    parser.add_argument("--output-activation", choices=list(ACTIVATIONS), default="none", help="after the last layer")
    parser.add_argument("--obs-clip", type=float, default=10.0,
                        help="clip normalised inputs to +-this (only with a normaliser; 0 = off)")
    parser.add_argument("--action-limit", type=float, help="clip outputs to +-this")
    parser.add_argument("--action-low", type=float, nargs="+", help="clip outputs below these (1 or one per output)")
    parser.add_argument("--action-high", type=float, nargs="+", help="clip outputs above these")
    parser.add_argument("--rate-hz", type=float, default=100.0, help="how often the network must run (sets the time budget)")
    parser.add_argument("--test-inputs", help=".npy of real inputs, shape (N, n_inputs); default: random inputs")
    parser.add_argument("--labels", help="JSON with optional name, test_inputs, input_groups [[label, count], ...], outputs [labels]")
    parser.add_argument("--trust-pickle", action="store_true", help="allow full pickle loading (only for files you trust)")
    parser.add_argument("--out", default=os.path.join(HERE, "generated"))
    args = parser.parse_args()

    checkpoint = load_checkpoint(args.checkpoint, args.trust_pickle)
    layers = find_layers(checkpoint, args.prefix)
    sizes = [layers[0][0].shape[1]] + [w.shape[0] for w, _ in layers]
    n_in, n_out = sizes[0], sizes[-1]
    normaliser = find_normaliser(checkpoint, n_in)
    obs_clip = args.obs_clip if normaliser is not None and args.obs_clip > 0 else 0.0
    if args.action_limit is not None:
        low, high = limits(-args.action_limit, n_out, "--action-limit"), limits(args.action_limit, n_out, "--action-limit")
    else:
        low, high = limits(args.action_low, n_out, "--action-low"), limits(args.action_high, n_out, "--action-high")
    if (low is None) != (high is None):
        raise SystemExit("give both --action-low and --action-high (or --action-limit)")
    labels = {}
    if args.labels:
        with open(args.labels) as f:
            labels = json.load(f)
        if "input_groups" in labels and sum(n for _, n in labels["input_groups"]) != n_in:
            raise SystemExit(f"labels: input_groups add up to {sum(n for _, n in labels['input_groups'])}, network takes {n_in}")
        if "outputs" in labels and len(labels["outputs"]) != n_out:
            raise SystemExit(f"labels: {len(labels['outputs'])} outputs listed, network has {n_out}")

    # PyTorch's answer for each test input: the reference every chip is checked against
    act = {"none": lambda x: x, "tanh": torch.tanh, "relu": torch.relu}

    def reference(obs):
        x = torch.as_tensor(obs, dtype=torch.float32)
        if normaliser is not None:
            x = (x - torch.as_tensor(normaliser[0])) * torch.as_tensor(normaliser[1])
            if obs_clip:
                x = x.clamp(-obs_clip, obs_clip)
        with torch.no_grad():
            for i, (w, b) in enumerate(layers):
                x = torch.nn.functional.linear(x, torch.as_tensor(w), torch.as_tensor(b))
                x = act[args.activation if i < len(layers) - 1 else args.output_activation](x)
        if low is not None:
            x = torch.minimum(torch.maximum(x, torch.as_tensor(low)), torch.as_tensor(high))
        return x.numpy()

    if args.test_inputs:
        test_obs = np.load(args.test_inputs).astype(np.float32)
        if test_obs.ndim != 2 or test_obs.shape[1] != n_in or len(test_obs) < N_TESTS:
            raise SystemExit(f"--test-inputs must have shape (>= {N_TESTS}, {n_in}), got {test_obs.shape}")
        test_obs = test_obs[:N_TESTS]
        test_note = f"{N_TESTS} inputs from {os.path.basename(args.test_inputs)}"
    else:
        rng = np.random.default_rng(0)
        test_obs = rng.standard_normal((N_TESTS, n_in)).astype(np.float32)
        if normaliser is not None:  # spread like real inputs
            test_obs = (test_obs / normaliser[1] + normaliser[0]).astype(np.float32)
        test_note = f"{N_TESTS} random inputs"
    test_actions = np.stack([reference(row[None])[0] for row in test_obs])  # one at a time, as a controller runs it

    weights = np.concatenate([w.ravel() for w, _ in layers])  # each layer [out][in], row-major
    biases = np.concatenate([b for _, b in layers])
    header = [
        "// generated by export_policy.py -- do not edit",
        f"// from: {os.path.basename(args.checkpoint)}",
        "#pragma once",
        f"#define OBS_SIZE {n_in}",
        f"#define ACTION_SIZE {n_out}",
        f"#define N_LAYERS {len(layers)}",
        f"#define MAX_WIDTH {max(sizes[1:])}",
        f"#define HIDDEN_ACTIVATION {ACTIVATIONS[args.activation]}  // 0 none, 1 tanh, 2 relu",
        f"#define OUTPUT_ACTIVATION {ACTIVATIONS[args.output_activation]}",
        f"#define HAS_NORMALISER {int(normaliser is not None)}",
        f"#define OBS_CLIP {c_float(obs_clip)}  // 0 = no clipping",
        f"#define HAS_ACTION_LIMITS {int(low is not None)}",
        "#ifndef POLICY_CONST",
        "#define POLICY_CONST",
        "#endif",
        "",
        "// one entry per layer: LAYER(index, inputs, outputs, weight offset, bias offset, activation).",
        "// Sizes are compile-time constants so the compiler can optimise each layer's loops.",
        "#define POLICY_LAYERS(LAYER) \\",
        *[f"  LAYER({i}, {sizes[i]}, {sizes[i + 1]}, {sum(sizes[j] * sizes[j + 1] for j in range(i))}, "
          f"{sum(sizes[1:i + 1])}, {'HIDDEN_ACTIVATION' if i < len(layers) - 1 else 'OUTPUT_ACTIVATION'})"
          + (" \\" if i < len(layers) - 1 else "") for i in range(len(layers))],
        "",
        c_array("WEIGHTS", weights),
        c_array("BIASES", biases),
    ]
    if normaliser is not None:
        header += [c_array("OBS_MEAN", normaliser[0]), c_array("OBS_INV_STD", normaliser[1])]
    if low is not None:
        header += [c_array("ACTION_LOW", low), c_array("ACTION_HIGH", high)]
    header += [
        "// test inputs and PyTorch's outputs, for checking the C build (left out of deployable builds)",
        "#ifndef POLICY_NO_TESTS",
        "#ifdef POLICY_SMALL_TESTS",
        f"#define N_TESTS {N_TESTS_SMALL}",
        "#else",
        f"#define N_TESTS {N_TESTS}",
        "#endif",
        c_test_array("TEST_OBS", test_obs),
        c_test_array("TEST_ACTIONS", test_actions),
        "#endif",
    ]
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "policy_data.h"), "w", newline="\n") as f:
        f.write("\n".join(header) + "\n")

    n_weights = int(weights.size + biases.size)
    info = {
        "name": labels.get("name", os.path.splitext(os.path.basename(args.checkpoint))[0]),
        "source": os.path.basename(args.checkpoint),
        "test_inputs": labels.get("test_inputs", test_note),
        "layers": [int(s) for s in sizes],
        "activation": args.activation,
        "output_activation": args.output_activation,
        "input_groups": labels.get("input_groups"),
        "outputs": labels.get("outputs"),
        "parameters": n_weights,
        "weights_kb_float32": round(n_weights * 4 / 1024, 1),
        "weights_kb_int8": round(n_weights / 1024, 1),
        "macs_per_step": int(sum(w.size for w, _ in layers)),
        "activations_per_step": int(sum(sizes[1:-1])),
        "n_tests": N_TESTS,
        "control_rate_hz": round(args.rate_hz, 3),
        "budget_ms": round(1000.0 / args.rate_hz, 3),
    }
    with open(os.path.join(args.out, "policy_info.json"), "w", newline="\n") as f:
        json.dump(info, f, indent=2)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
