"""Hey Claude vs meme model race: per clip, frame where each first crosses its threshold (earlier wins, tie -> Claude)."""
import glob, os, sys, wave
from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures
HEY = MicroWakeWord.from_config("/opt/voice/train/vsww/mww/andrey/hey_claude_run3.json"); HEY_T = 0.83 * 0.9
CL = MicroWakeWord.from_config(sys.argv[1]); CUTS = [0.90, 0.95, 0.97]
def trace(path):
    with wave.open(path) as w: audio = w.readframes(w.getnframes())
    audio = bytes(32000) + audio + bytes(16000)
    f = MicroWakeWordFeatures(); HEY.reset(); CL.reset(); h, c, n = [], [], 0
    for i in range(0, len(audio) - 319, 320):
        for x in f.process_streaming(audio[i:i + 320]):
            n += 1
            ph, pc = HEY.process_streaming_prob(x), CL.process_streaming_prob(x)
            h.append(ph if n > 100 and ph is not None else 0); c.append(pc if n > 100 and pc is not None else 0)
    return h, c
def first(s, t): return next((i for i, v in enumerate(s) if v > t), None)
sets = {"hey_synth": "/opt/voice/train/vsww/data/pos/*.wav", "hey_user_all": "/opt/voice/train/claude-mww/user/r1/*_hey.wav",
        "user_pos_ho": "/opt/voice/train/vsww/data/user_pos_ho/*.wav", "user_pos_mid": "/opt/voice/train/vsww/data/user_pos_mid/*.wav"}
for name, g in sets.items():
    ps = sorted(glob.glob(g)); res = {t: [0, 0, 0] for t in CUTS}  # meme wins, hey wins, neither
    for p in ps:
        h, c = trace(p); fh = first(h, HEY_T)
        for t in CUTS:
            fc = first(c, t)
            if fc is not None and (fh is None or fc <= fh): res[t][0] += 1
            elif fh is not None: res[t][1] += 1
            else: res[t][2] += 1
    print(f"{name:13s} n={len(ps):3d} " + "  ".join(f"@{t}: meme {r[0]} hey {r[1]} none {r[2]}" for t, r in res.items()))
