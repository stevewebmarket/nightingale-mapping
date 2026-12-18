"""Stage 002, step 3: the test. Play the model a few seconds of crickets
it has never heard, and let it carry on.

Writes runs/<preset>_prompt.wav (what it heard), runs/<preset>_continued.wav
(prompt + what it made up) and runs/<preset>_continued.png (waveform and
spectrogram, with a line where the model takes over).

    python continue_sound.py --preset tiny --prompt-seconds 0.5 --seconds 0.5
    python continue_sound.py --preset small --prompt-seconds 3 --seconds 7
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
import torch

from model import SoundGPT
from prepare_data import mulaw_decode

HERE = os.path.dirname(os.path.abspath(__file__))
RATE = 8000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="tiny")
    ap.add_argument("--prompt-seconds", type=float, default=0.5)
    ap.add_argument("--seconds", type=float, default=0.5)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--start", type=int, default=0, help="start sample in val.npy")
    args = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"

    ck = torch.load(os.path.join(HERE, "runs", f"{args.preset}.pt"), map_location=device)
    c = ck["cfg"]
    model = SoundGPT(context=c["context"], dim=c["dim"], layers=c["layers"], heads=c["heads"]).to(device)
    model.load_state_dict(ck["state"])
    model.eval()

    val = np.load(os.path.join(HERE, "data", "val.npy"))
    n_prompt = int(args.prompt_seconds * RATE)
    prompt = torch.from_numpy(val[args.start:args.start + n_prompt].astype(np.int64))[None].to(device)
    out = model.generate(prompt, int(args.seconds * RATE), args.temperature)[0].cpu().numpy()

    audio = mulaw_decode(out)
    base = os.path.join(HERE, "runs", args.preset)
    sf.write(base + "_prompt.wav", mulaw_decode(out[:n_prompt]), RATE)
    sf.write(base + "_continued.wav", audio, RATE)

    t = np.arange(len(audio)) / RATE
    fig, ax = plt.subplots(2, 1, figsize=(10, 5), sharex=True)
    ax[0].plot(t, audio, lw=0.4)
    ax[0].set_ylabel("amplitude")
    ax[1].specgram(audio, Fs=RATE, NFFT=256, noverlap=192, cmap="magma")
    ax[1].set_ylabel("frequency (Hz)")
    ax[1].set_xlabel("seconds")
    for a in ax:
        a.axvline(args.prompt_seconds, color="#69BA77", lw=2)
    ax[0].set_title("Crickets: real sound (left of green line), model's continuation (right)")
    fig.tight_layout()
    fig.savefig(base + "_continued.png", dpi=120)
    print("wrote", base + "_continued.wav", "and .png")


if __name__ == "__main__":
    main()
