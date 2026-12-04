"""Evaluate vsWakeWord manifests on data/ with the Python port (vsww.py).

  python eval.py validate                 shipped hey_jarvis on pos_jarvis + negatives
  python eval.py decode <base>            greedy phonemes of positives for a base model
  python eval.py score <base> <manifest>  per-class scores / fires for a manifest using <base>.onnx
Window logits are cached per base model in cache/.
"""
import copy
import glob
import json
import os
import pickle
import sys
import wave

import numpy as np

import vsww

HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = vsww.SCALES["very"]  # the kiosks run sensitivity "very"
CLASSES = ["pos", "pos_jarvis", "neg_conf", "neg_mid", "neg_speech", "neg_rec"]


def load(p):
    with wave.open(p) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def manifest(base):
    return json.load(open(os.path.join(HERE, "models", base + ".json")))


def cached(base, cls):
    os.makedirs(os.path.join(HERE, "cache"), exist_ok=True)
    cp = os.path.join(HERE, "cache", f"{base}_{cls}.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    m = vsww.Model(manifest(base), os.path.join(HERE, "models", base + ".onnx"))
    out = {}
    for p in sorted(glob.glob(os.path.join(HERE, "data", cls, "*.wav"))):
        x = np.concatenate([load(p), np.zeros(16000, np.float32)])
        out[os.path.basename(p)] = m.window_logits(x)
    pickle.dump(out, open(cp, "wb"))
    return out


def fires(man, base, cls, scale=SCALE):
    res = {}
    for name, c in cached(base, cls).items():
        f, _ = vsww.run_stream(man, c, scale)
        res[name] = f
    return res


def report(man, base, classes=CLASSES, show=6):
    for cls in classes:
        r = fires(man, base, cls)
        hit = [n for n, f in r.items() if f]
        print(f"  {cls:11s} {len(hit):3d}/{len(r):3d} fired", end="")
        if cls.startswith("neg") and hit:
            print("  e.g.", "; ".join(f"{n}:{r[n][0][1:]}" for n in hit[:show]), end="")
        if cls.startswith("pos") and len(hit) < len(r):
            miss = [n for n in r if not r[n]]
            print("  missed e.g.", ", ".join(miss[:show]), end="")
        print()


def decode(base, cls="pos", n=40):
    man = manifest(base)
    for name, (outs, news, rmss, louds, ends) in list(cached(base, cls).items())[:n]:
        best = max(outs, key=lambda o: (o.argmax(1) > 2).sum())
        print(f"  {name:14s} {vsww.phonemes(man, best)}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "validate":
        report(manifest("hey_jarvis"), "hey_jarvis")
    elif cmd == "decode":
        decode(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "pos", int(sys.argv[4]) if len(sys.argv) > 4 else 40)
    elif cmd == "score":
        man = json.load(open(sys.argv[3]))
        report(man, sys.argv[2])
