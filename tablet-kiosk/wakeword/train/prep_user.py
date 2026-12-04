"""Turn the user's tablet recordings (wakerec, user/r*/) into microWakeWord training clips + a held-out eval set.

Runs on LXC 113 in /opt/voice/train/claude-mww with venv/bin/python.
- Where "Claude" ends: the speech offset when the sentence ends on it (or is just "Claude"/"Hey Claude"); the end of
  the first voiced chunk for "Claude, ..." / "Hey Claude, ..." (comma pause). Mid-sentence clips can't be cut reliably
  (subsequence DTW and whisper word times were tried: off by up to 1.4 s), so they become eval-only (user_pos_mid).
- pos/hey clips are cut so the word ends 0.12..0.25 s before the clip end (as gen_clips.py does for piper clips),
  N variants each with different lead/tail -> data/clips/user_pos, user_hey (hey = hard negatives).
- neg clips are kept whole, N copies (feat.py augments each copy differently) -> data/clips/user_neg.
- Every 5th source clip per class is held out (never trained on) -> /opt/voice/train/vsww/data/user_*_ho for eval_mww.py.
"""
import glob
import os
import random
import re
import shutil
import sys

import numpy as np
import soundfile as sf

BASE = "/opt/voice/train/claude-mww"
CLIPS = os.path.join(BASE, "data", "clips")
EVAL = "/opt/voice/train/vsww/data"
SR = 16000
N_POS, N_HEY, N_NEG = 25, 12, 8
rng = random.Random(7)


def load(p):
    x, sr = sf.read(p, dtype="float32")
    assert sr == SR
    return x


def energy_span(x):
    """(first, last) voiced sample using 10 ms frame RMS against the clip's own noise floor."""
    r = np.sqrt(np.convolve(x ** 2, np.ones(160) / 160, "same")[::160] + 1e-12)
    floor = np.percentile(r, 10)
    thr = max(floor * 6, r.max() * 0.06)
    v = np.nonzero(r > thr)[0]
    return v[0] * 160, (v[-1] + 1) * 160


def segments(x, gap=0.07):
    """Voiced segments [(a, b)] in samples, merging gaps shorter than `gap` s."""
    r = np.sqrt(np.convolve(x ** 2, np.ones(160) / 160, "same")[::160] + 1e-12)
    thr = max(np.percentile(r, 10) * 6, r.max() * 0.06)
    v = r > thr
    segs, i = [], 0
    while i < len(v):
        if v[i]:
            j = i
            while j < len(v) and v[j]:
                j += 1
            if segs and (i - segs[-1][1]) * 0.01 < gap:
                segs[-1][1] = j
            else:
                segs.append([i, j])
            i = j
        else:
            i += 1
    return [(a * 160, b * 160) for a, b in segs if b - a >= 5]


def main():
    rows = {}
    for idx in sorted(glob.glob(os.path.join(BASE, "user", "r*", "index.tsv"))):
        d = os.path.dirname(idx)
        for line in open(idx, encoding="utf-8"):
            name, text, kind = line.rstrip("\n").split("\t")[:3]
            p = os.path.join(d, name)
            if os.path.exists(p):
                rows[p] = (text, kind)  # last take wins
    bare = {p for p, (t, k) in rows.items() if k == "pos" and re.sub(r"[^a-z]", "", t.lower()) == "claude"}
    ends_on = {p for p, (t, k) in rows.items() if k == "pos" and re.search(r"claude[.!?]*$", t.lower())}
    shutil.rmtree(os.path.join(EVAL, "user_pos_mid"), ignore_errors=True)
    for k in ("user_pos", "user_hey", "user_neg"):
        shutil.rmtree(os.path.join(CLIPS, k), ignore_errors=True)
        os.makedirs(os.path.join(CLIPS, k))
        shutil.rmtree(os.path.join(EVAL, k), ignore_errors=True)  # old all-clips eval dirs
        shutil.rmtree(os.path.join(EVAL, k + "_ho"), ignore_errors=True)
        os.makedirs(os.path.join(EVAL, k + "_ho"))
    counts = {"pos": [0, 0], "hey": [0, 0], "neg": [0, 0]}
    for kind in ("pos", "hey", "neg"):
        ps = sorted(p for p, (_, k) in rows.items() if k == kind)
        for i, p in enumerate(ps):
            text = rows[p][0]
            tag = os.path.basename(os.path.dirname(p)) + "_" + os.path.basename(p)[:-4]
            if i % 5 == 2:  # held out
                shutil.copy(p, os.path.join(EVAL, f"user_{kind}_ho", tag + ".wav"))
                counts[kind][1] += 1
                continue
            x = load(p)
            if kind == "neg":
                for v in range(N_NEG):
                    sf.write(os.path.join(CLIPS, "user_neg", f"{tag}_{v}.wav"), x, SR, subtype="PCM_16")
                counts[kind][0] += 1
                continue
            a, b = energy_span(x)
            t = text.lower()
            if p in bare or p in ends_on or (kind == "hey" and re.fullmatch(r"h\w+ claude[.!?]*", t)):
                end = b
            elif re.match(r"(hey |hé )?claude,", t):
                sg = segments(x)
                lo, hi = (0.25, 0.9) if kind == "pos" else (0.45, 1.3)
                if not sg or not lo <= (sg[0][1] - sg[0][0]) / SR <= hi:
                    print(f"skip {tag} (first chunk {(sg[0][1] - sg[0][0]) / SR if sg else 0:.2f}s)  {text}")
                    shutil.copy(p, os.path.join(EVAL, f"user_{kind}_ho", tag + ".wav"))
                    continue
                end = sg[0][1]
            else:  # "Claude" mid-sentence: not locatable reliably -> extra eval only
                os.makedirs(os.path.join(EVAL, "user_pos_mid"), exist_ok=True)
                shutil.copy(p, os.path.join(EVAL, "user_pos_mid", tag + ".wav"))
                counts[kind][1] += 1
                continue
            for v in range(N_POS if kind == "pos" else N_HEY):
                tail = int(rng.uniform(0.12, 0.25) * SR)
                lead = int(rng.uniform(0.9, 1.9) * SR)
                seg = x[max(0, end - lead): end + tail]
                if end + tail > len(x):
                    seg = np.concatenate([seg, np.zeros(end + tail - len(x), np.float32)])
                sf.write(os.path.join(CLIPS, f"user_{kind}", f"{tag}_{v}.wav"), seg, SR, subtype="PCM_16")
            counts[kind][0] += 1
            print(f"{kind} {tag} end {end / SR:.2f}s of {len(x) / SR:.2f}s  {text}")
    print("sources train/heldout:", counts)


if __name__ == "__main__":
    main()
