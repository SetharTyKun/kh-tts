"""Quality numbers for every training file: noise level, clipping, speed.
Prints a summary and saves the most suspicious files to audio_report.csv."""
import os as _os; _os.chdir(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))))  # run from the kh-tts folder
import csv, glob, wave, numpy as np
meta = {r[0]: r for r in csv.reader(open("data/bopha/dataset/metadata.csv", encoding="utf-8"), delimiter="|")}
rows = []
for fid, r in meta.items():
    w = wave.open(f"data/bopha/dataset/wavs/{fid}.wav"); sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    dur = len(x) / sr
    fr = x[: len(x) // 441 * 441].reshape(-1, 441)            # 20 ms frames
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    noise = np.percentile(db, 10); speech = np.percentile(db, 90)
    clip = int((np.abs(x) > 0.99).sum())
    phones = len([t for t in r[3].split() if t not in ("|", ".")])
    rows.append([fid, r[1], round(dur, 2), round(noise, 1), round(speech - noise, 1), clip, round(phones / dur, 1)])
a = np.array([[x[2], x[3], x[4], x[5], x[6]] for x in rows])
print("files", len(rows))
print("length   s : min %.1f  median %.1f  max %.1f" % (a[:,0].min(), np.median(a[:,0]), a[:,0].max()))
print("noise   dB : median %.0f  (lower = quieter background; below -50 is very clean)" % np.median(a[:,1]))
print("voice over noise dB : median %.0f  (higher = cleaner; above 35 is very good)" % np.median(a[:,2]))
print("files with clipping:", int((a[:,3] > 0).sum()))
rate = a[:,4]; lo, hi = np.percentile(rate, 1), np.percentile(rate, 99)
print("speed phones/s : median %.1f  (1%% slowest %.1f, 1%% fastest %.1f)" % (np.median(rate), lo, hi))
sus = [x + [why] for x in rows for why in [", ".join(
        w for w, c in [("noisy", x[3] > -40), ("low voice/noise", x[4] < 25), ("clipping", x[5] > 0),
                       ("too slow for text", x[6] < lo), ("too fast for text", x[6] > hi)] if c)] if why]
with open("data/bopha/audio_report.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([["id", "speaker", "seconds", "noise_db", "voice_over_noise_db", "clipped", "phones_per_s", "why"]] + sus)
print("suspicious files:", len(sus), "-> audio_report.csv")
