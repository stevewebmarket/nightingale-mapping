#!/usr/bin/env bash
# Stage 002 real run on one rented GPU (e.g. a RunPod RTX 4090 pod with a PyTorch image).
#   git clone -b stage002-sound-lm https://github.com/stevewebmarket/nightingale-mapping
#   cd nightingale-mapping/stage002_sound_lm && bash run_gpu.sh
# Then download runs/ and STOP THE POD (billing runs until it is stopped).
set -euo pipefail
pip install -q numpy soundfile scipy matplotlib
python prepare_data.py
python train.py --preset small --steps "${STEPS:-20000}" --eval-every 500 | tee runs/small_train.txt
python plot_curve.py --preset small
python continue_sound.py --preset small --prompt-seconds 3 --seconds 7
tar czf results_small.tgz runs/small_log.json runs/small_curve.png runs/small_prompt.wav \
    runs/small_continued.wav runs/small_continued.png runs/small_train.txt
echo "DONE: download results_small.tgz, then stop the pod."
