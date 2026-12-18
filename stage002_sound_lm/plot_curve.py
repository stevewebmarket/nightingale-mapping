"""Stage 002 chart: held-out bits per sample as the model trains.

    python plot_curve.py --preset small
Writes runs/<preset>_curve.png. Colours: Nightingale Brand Standard v1.4.
"""
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="small")
    a = ap.parse_args()
    d = json.load(open(os.path.join(HERE, "runs", f"{a.preset}_log.json")))
    steps = [r["step"] for r in d["log"]]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.axhline(8.0, color="#6B7F97", lw=1.5, ls="--")
    ax.text(steps[-1], 8.0, " knows nothing (8.000)", va="bottom", ha="right", color="#6B7F97", fontsize=12)
    ax.plot(steps, [r["train_bits"] for r in d["log"]], color="#6B7F97", lw=1.5, label="crickets it trained on")
    ax.plot(steps, [r["val_bits"] for r in d["log"]], color="#69BA77", lw=3, label="crickets it never heard")
    last = d["log"][-1]["val_bits"]
    ax.annotate(f"{last:.3f}", (steps[-1], last), textcoords="offset points", xytext=(-6, -18),
                ha="right", color="#0D3E79", fontsize=13, fontweight="bold")
    ax.set_xlabel("training steps", color="#294E78", fontsize=13)
    ax.set_ylabel("bits per sample (lower = more structure found)", color="#294E78", fontsize=13)
    ax.set_title(f"Tiny sound model learning crickets ({d['params']/1e6:.1f}M parameters)",
                 color="#0D3E79", fontsize=16, fontweight="bold", loc="left")
    ax.tick_params(colors="#294E78", labelsize=11)
    for s in ax.spines.values():
        s.set_color("#6B7F97")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#EEF4FB")
    ax.legend(frameon=False, fontsize=12, labelcolor="#294E78")
    fig.tight_layout()
    out = os.path.join(HERE, "runs", f"{a.preset}_curve.png")
    fig.savefig(out, dpi=150)
    print("wrote", out)


if __name__ == "__main__":
    main()
