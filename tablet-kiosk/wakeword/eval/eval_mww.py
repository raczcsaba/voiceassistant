"""Score microWakeWord models on data/ the way Kiosk Satellite gates them (sliding mean > cutoff x sensitivity).

  python eval_mww.py <model.json> [<model.json> ...]
Per class: clips that fire at 'very' (x0.90) and at the manifest cutoff, plus the highest negative means.
"""
import glob
import json
import os
import sys
import wave

import numpy as np
from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = ["pos", "pos_jarvis", "neg_conf", "neg_mid", "neg_speech", "neg_rec"] + \
    sorted(os.path.basename(d) for d in glob.glob(os.path.join(HERE, "data", "user_*")))


def peak(mww, path):
    with wave.open(path) as w:
        audio = w.readframes(w.getnframes())
    audio = bytes(32000) + audio + bytes(16000)  # 1 s lead covers the 100-frame warmup
    feats = MicroWakeWordFeatures()
    mww.reset()
    best, frames = 0.0, 0
    for i in range(0, len(audio) - 319, 320):
        for f in feats.process_streaming(audio[i:i + 320]):
            frames += 1
            p = mww.process_streaming_prob(f)
            if p is not None and frames > 100:
                best = max(best, p)
    return best


for cfg in sys.argv[1:]:
    mww = MicroWakeWord.from_config(cfg)
    cut = json.load(open(cfg))["micro"]["probability_cutoff"]
    very = max(0.1, cut * 0.9)
    print(f"== {cfg}  cutoff {cut} (very {very:.3f})")
    for cls in CLASSES:
        files = sorted(glob.glob(os.path.join(HERE, "data", cls, "*.wav")))
        if not files:
            continue
        s = {os.path.basename(p): peak(mww, p) for p in files}
        v = np.array(list(s.values()))
        top = sorted(s.items(), key=lambda kv: -kv[1])[:4]
        print(f"  {cls:11s} very {int((v > very).sum()):3d}/{len(v):3d}  cutoff {int((v > cut).sum()):3d}/{len(v):3d}"
              f"  top {', '.join(f'{n}:{p:.2f}' for n, p in top)}")
