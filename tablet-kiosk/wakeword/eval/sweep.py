import glob, os, sys, json
sys.argv = [sys.argv[0]] + sys.argv[1:]
models = sys.argv[1:]; sys.argv = [sys.argv[0]]
sys.path.insert(0, "/opt/voice/train/vsww")
import eval_mww as E
from pymicro_wakeword import MicroWakeWord
CUTS = [0.80, 0.85, 0.90, 0.93, 0.95, 0.97, 0.98, 0.99]
for cfg in models:
    mww = MicroWakeWord.from_config(cfg)
    print("==", cfg.split("claude-mww/")[1]); print("%-13s" % "class", " ".join("%5.2f" % c for c in CUTS))
    out = {}
    for cls in E.CLASSES:
        ps = sorted(glob.glob(os.path.join(E.HERE, "data", cls, "*.wav")))
        pk = [E.peak(mww, p) for p in ps]
        out[cls] = dict(zip([os.path.basename(p) for p in ps], pk))
        print("%-13s" % cls, " ".join("%5d" % sum(v > c for v in pk) for c in CUTS), "/", len(pk))
    json.dump(out, open(cfg.replace(".json", ".peaks.json"), "w"))
