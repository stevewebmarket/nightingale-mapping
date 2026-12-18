"""Stage 002, step 2: train the sound model by predicting the next sound.

Same recipe as text AI: show it a stretch of sound, ask for a probability
for every possible next sample, score it on the sample that actually came.

The score is reported in BITS PER SAMPLE on held-out sound it never heard:
8.0 = knows nothing (uniform guessing); lower = more structure found.
That is the Nightingale definition of structure ("whatever reduces the cost
of representing the substrate"), measured directly.

Laptop smoke test (CPU, a few minutes):
    python train.py --preset tiny --steps 300
Real run (one rented GPU, ~1-3 hours):
    python train.py --preset small --steps 20000
"""
import argparse
import json
import os
import time

import numpy as np
import torch

from model import SoundGPT, bits_per_sample

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS = {
    "tiny": dict(context=512, dim=128, layers=4, heads=4, batch=16, lr=1e-3),
    "small": dict(context=4096, dim=384, layers=8, heads=8, batch=16, lr=3e-4),
}


def batches(data, context, batch, device):
    ix = np.random.randint(0, len(data) - context - 1, size=batch)
    x = np.stack([data[i:i + context] for i in ix]).astype(np.int64)
    y = np.stack([data[i + 1:i + context + 1] for i in ix]).astype(np.int64)
    return torch.from_numpy(x).to(device), torch.from_numpy(y).to(device)


@torch.no_grad()
def evaluate(model, data, cfg, device, n=20):
    model.eval()
    with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
        losses = [model(*batches(data, cfg["context"], cfg["batch"], device))[1].item() for _ in range(n)]
    model.train()
    return bits_per_sample(float(np.mean(losses)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="tiny", choices=PRESETS)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--eval-every", type=int, default=100)
    args = ap.parse_args()
    cfg = PRESETS[args.preset]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(0)
    np.random.seed(0)

    train = np.load(os.path.join(HERE, "data", "train.npy"))
    val = np.load(os.path.join(HERE, "data", "val.npy"))
    model = SoundGPT(context=cfg["context"], dim=cfg["dim"], layers=cfg["layers"],
                     heads=cfg["heads"]).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=0.01)
    # Short linear warm-up: without it one GPU run went to NaN at the start.
    warmup = 300
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / warmup))
    params = sum(p.numel() for p in model.parameters())
    print(f"device={device} preset={args.preset} params={params/1e6:.2f}M "
          f"train={len(train)/8000:.0f}s val={len(val)/8000:.0f}s")

    log = []
    t0 = time.time()
    for step in range(1, args.steps + 1):
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            _, loss = model(*batches(train, cfg["context"], cfg["batch"], device))
        opt.zero_grad(set_to_none=True)
        if not torch.isfinite(loss):
            print(f"step {step}: non-finite loss, skipped", flush=True)
            continue
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sched.step()
        if step % args.eval_every == 0 or step == args.steps:
            v = evaluate(model, val, cfg, device)
            log.append({"step": step, "train_bits": bits_per_sample(loss.item()),
                        "val_bits": v, "seconds": round(time.time() - t0)})
            print(f"step {step}: train {log[-1]['train_bits']:.3f} | "
                  f"held-out {v:.3f} bits/sample (8.000 = knows nothing)", flush=True)
            save(model, cfg, args.preset, params, log)  # saved every eval, so a stopped GPU loses little


def save(model, cfg, preset, params, log):
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    torch.save({"cfg": cfg, "state": model.state_dict()}, os.path.join(HERE, "runs", f"{preset}.pt"))
    with open(os.path.join(HERE, "runs", f"{preset}_log.json"), "w") as f:
        json.dump({"preset": preset, "params": params, "log": log}, f, indent=1)


if __name__ == "__main__":
    main()
