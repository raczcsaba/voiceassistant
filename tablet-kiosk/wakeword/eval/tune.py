"""Pick Hey Claude targets + thresholds on a base model with zero false accepts on every negative class.

  python tune.py <base> [margin] [out.json]
Negatives: neg_* and pos_jarvis. Writes a manifest (default hey_claude.json) that reuses <base>.onnx.
Thresholds in the manifest are divided by the "very" scale, so they hold at the kiosks' sensitivity.
"""
import copy
import json
import os
import sys

import numpy as np

import eval as ev
import vsww

HERE = os.path.dirname(os.path.abspath(__file__))
CANDIDATES = [
    "heɪ klɔːd", "heɪ kɔːd", "heɪ klɔd", "heɪ kɔd", "heɪ klɑːd", "heɪ kɑːd", "heɪ klɑd", "heɪ kloʊd", "heɪ koʊd",
    "heɪ kloːd", "heɪ koːd", "heɪ klod", "heɪ kɔːn", "heɪ klɔːn", "heɪ klɔːnd", "heɪ kɹɔːd", "heɪ kəːd",
    "heɪklɔːd", "heɪkɔːd", "heɪklɔd", "hɛj kloːd", "hɛj klɔːd", "heː kloːd", "heɪ klɔː", "heɪ kɔː",
]
NEG = ["neg_conf", "neg_mid", "neg_speech", "neg_rec", "pos_jarvis"]


def tokenize(s, inv):
    ids, i = [], 0
    multi = sorted([p for p in inv if len(p) > 1 and p not in ("<pad>", "<blank>")], key=len, reverse=True)
    while i < len(s):
        for p in multi:
            if s.startswith(p, i):
                ids.append(inv.index(p))
                i += len(p)
                break
        else:
            ids.append(inv.index(s[i]))
            i += 1
    return ids


def build(base, targets):
    """targets: list of (phoneme string, max_ed, min_conf already divided by scale)."""
    man = copy.deepcopy(ev.manifest(base))
    inv = man["ctc"]["inventory"]
    c = man["ctc"]
    c["wake_word_targets"] = [tokenize(t, inv) for t, _, _ in targets]
    c["wake_word_target_phonemes"] = [[inv[i] for i in tokenize(t, inv)] for t, _, _ in targets]
    c["wake_word_target_anchors"] = [[0, len(tokenize(t, inv)) - 1] for t, _, _ in targets]
    c["target_max_edit_distance"] = [e for _, e, _ in targets]
    c["target_min_matched_confidence"] = [round(m, 2) for _, _, m in targets]
    c["max_edit_distance"] = 1
    c["min_matched_confidence"] = round(min(m for _, _, m in targets), 2)
    man["name"] = "hey_claude"
    man["wake_word"] = "Hey Claude"
    return man


def scores(base, man, cls):
    """{clip: coll[target, ed]} best mean confidence per target/edit distance, gates ignored."""
    out = {}
    for name, c in ev.cached(base, cls).items():
        _, coll = vsww.run_stream(man, c, 1.0, collect_ed=1)
        out[name] = coll if coll is not None else np.full((len(man["ctc"]["wake_word_targets"]), 2), -np.inf)
    return out


if __name__ == "__main__":
    base = sys.argv[1]
    margin = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    out_path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "hey_claude.json")
    probe = build(base, [(t, 1, -1e9) for t in CANDIDATES])
    pos = scores(base, probe, "pos")
    neg = {}
    for cls in NEG:
        neg.update({f"{cls}/{k}": v for k, v in scores(base, probe, cls).items()})
    P = np.stack(list(pos.values()))  # [clips, targets, ed]
    N = np.stack(list(neg.values()))
    # option per target: ed 0 -> score = [:, t, 0]; ed 1 -> max over ed 0..1
    options = []
    for t in range(len(CANDIDATES)):
        for ed in (0, 1):
            ps = P[:, t, : ed + 1].max(1)
            ns = N[:, t, : ed + 1].max(1)
            thr = max(ns.max() + margin, 0.5)
            options.append((t, ed, thr, set(np.nonzero(ps >= thr)[0])))
    chosen, covered = [], set()
    while True:
        best = max(options, key=lambda o: len(o[3] - covered))
        gain = len(best[3] - covered)
        if gain < 2 or len(chosen) >= 8:
            break
        chosen.append(best)
        covered |= best[3]
        options = [o for o in options if o[0] != best[0]]
    names = list(pos.keys())
    print(f"base {base} margin {margin}: covers {len(covered)}/{len(names)} positives with 0 negatives")
    for t, ed, thr, cov in chosen:
        print(f"  {CANDIDATES[t]:12s} ed{ed} thr {thr:6.2f} +{len(cov)}")
    print("  missed:", ", ".join(sorted(n for i, n in enumerate(names) if i not in covered))[:400])
    targets = [(CANDIDATES[t], ed, thr / ev.SCALE) for t, ed, thr, _ in chosen]
    man = build(base, targets)
    json.dump(man, open(out_path, "w"), ensure_ascii=False, indent=1)
    print("full stream check at 'very':")
    ev.report(man, base)
