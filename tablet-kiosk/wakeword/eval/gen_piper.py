"""Test set for the Hey Claude vsWakeWord manifest, made with Piper (runs on LXC 113, not the Mac).

data/<class>/*.wav, 16 kHz mono int16, padded with silence + light noise:
  pos         "Hey Claude" (many English speakers) and "Hé/Hej Klód" (Hungarian voices)
  pos_jarvis  "Hey Jarvis" (checks the port against the shipped model)
  neg_conf    sound-alikes: hey cloud, hey Claudia, hey Klaus ...
  neg_mid     Claude / Klód inside a sentence, without "hey"
  neg_speech  ordinary English and Hungarian speech
  neg_rec     the user's own command recordings (rec/*.wav)
"""
import glob
import os
import random
import wave

import numpy as np
from piper import PiperVoice, SynthesisConfig
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data")
rnd = random.Random(7)
rng = np.random.default_rng(7)


def to16k(x, sr):
    if sr == 16000:
        return x
    g = np.gcd(sr, 16000)
    return resample_poly(x, 16000 // g, sr // g)


def save(cls, name, x):
    d = os.path.join(OUT, cls)
    os.makedirs(d, exist_ok=True)
    pre, post = rnd.uniform(0.4, 0.9), rnd.uniform(0.5, 0.9)
    x = np.concatenate([np.zeros(int(pre * 16000)), x, np.zeros(int(post * 16000))])
    x = x / max(1e-6, np.abs(x).max()) * rnd.uniform(0.25, 0.8)
    x = x + rng.normal(0, 10 ** (rnd.uniform(-60, -42) / 20), len(x))
    with wave.open(os.path.join(d, name + ".wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(np.clip(x * 32767, -32768, 32767).astype(np.int16).tobytes())


VOICES = {}


def tts(voice, text, speaker=None, length=1.0):
    if voice not in VOICES:
        VOICES[voice] = PiperVoice.load(os.path.join(HERE, "voices", voice + ".onnx"))
    v = VOICES[voice]
    cfg = SynthesisConfig(speaker_id=speaker, length_scale=length, noise_scale=rnd.uniform(0.5, 0.8),
                          noise_w_scale=rnd.uniform(0.6, 0.9))
    audio = np.concatenate([c.audio_float_array for c in v.synthesize(text, syn_config=cfg)])
    return to16k(audio.astype(np.float64), v.config.sample_rate)


EN = "en_US-libritts_r-medium"
HU = ["hu_HU-anna-medium", "hu_HU-imre-medium"]
SPK = list(range(0, 900, 7))  # 129 LibriTTS speakers
rnd.shuffle(SPK)

jobs = []
for i, s in enumerate(SPK[:70]):
    jobs.append(("pos", f"en{i}", EN, rnd.choice(["Hey Claude.", "Hey, Claude!", "Hey Claude?", "Hey Claude"]), s))
for v in HU:
    for j, t in enumerate(["Hé, Klód!", "Hej Klód.", "Hé Klód", "Hey Claude", "Héj, Klód!", "Hé Klód."]):
        for k, ls in enumerate([0.85, 1.0, 1.2]):
            jobs.append(("pos", f"{v[6:10]}{j}_{k}", v, t, None, ls))
for i, s in enumerate(SPK[70:100]):
    jobs.append(("pos_jarvis", f"en{i}", EN, rnd.choice(["Hey Jarvis.", "Hey, Jarvis!"]), s))
CONF = ["Hey cloud.", "Hey Claudia.", "Hey Klaus.", "Okay.", "Clothes.", "The claw.", "Hey Jarvis.", "Hey clod.",
        "Hey, could you?", "Hey Claire.", "Hey glad.", "Hey Lord.", "Hey Floyd.", "Hey crowd.", "Hey Claudio.",
        "Play loud.", "Hey, called it.", "Hey clown."]
for i, t in enumerate(CONF):
    for s in SPK[100:104]:
        jobs.append(("neg_conf", f"en{i}_{s}", EN, t, s))
for v in HU:
    for i, t in enumerate(["Hé, kló!", "Hej, lód!", "Hé, plód!", "Klári, hé!", "Hé, gyere ide!", "Kód."]):
        jobs.append(("neg_conf", f"{v[6:10]}{i}", v, t, None))
MID_EN = ["Ask Claude about the weather.", "I think Claude is right about that.", "Tell Claude to play some music.",
          "Did Claude answer yet?", "Claude, turn off the lights."]
MID_HU = ["Kérdezd meg Klódot az időjárásról.", "Szerintem Klód jól mondta.", "Mondd meg Klódnak, hogy indítsa el.",
          "Klód, kapcsold le a lámpát.", "Ezt a Klód intézi."]
for i, t in enumerate(MID_EN):
    for s in SPK[104:108]:
        jobs.append(("neg_mid", f"en{i}_{s}", EN, t, s))
for v in HU:
    for i, t in enumerate(MID_HU):
        jobs.append(("neg_mid", f"{v[6:10]}{i}", v, t, None))
SP_EN = ["The quick brown fox jumps over the lazy dog near the riverbank.",
         "Could you please close the window, it is getting cold in here.",
         "Tomorrow we will drive to the city and visit my grandmother.",
         "Hey, how are you doing today? I hope everything is fine.",
         "The weather forecast says it will rain all weekend long.",
         "Okay, let me check the calendar and call you back later."]
SP_HU = ["Holnap reggel elmegyünk a piacra és veszünk friss kenyeret.",
         "Kapcsold fel a lámpát a nappaliban, kérlek.", "Hé, gyere ide egy pillanatra!",
         "Milyen idő lesz holnap Kiskunmajsán?", "Indítsd el a kedvenc lejátszási listámat.",
         "Hej, de jó ez a zene, hangosítsd fel!", "Állítsd a hangerőt harminc százalékra.",
         "A kutya ugat az udvaron, mert hazajött a szomszéd."]
for i, t in enumerate(SP_EN):
    for s in SPK[108:113]:
        jobs.append(("neg_speech", f"en{i}_{s}", EN, t, s))
for v in HU:
    for i, t in enumerate(SP_HU):
        jobs.append(("neg_speech", f"{v[6:10]}{i}", v, t, None))

for job in jobs:
    cls, name, voice, text, spk = job[:5]
    ls = job[5] if len(job) > 5 else rnd.uniform(0.85, 1.15)
    save(cls, name, tts(voice, text, spk, ls))

for p in sorted(glob.glob(os.path.join(HERE, "rec", "*.wav"))):
    with wave.open(p) as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype={2: np.int16, 4: np.int32}[sw]).astype(np.float64)
    x /= 32768.0 if sw == 2 else 2147483648.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    save("neg_rec", os.path.basename(p)[:-4], to16k(x, sr))
for c in sorted(os.listdir(OUT)):
    print(c, len(os.listdir(os.path.join(OUT, c))))
