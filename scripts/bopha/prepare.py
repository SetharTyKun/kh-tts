"""Step 3: turn Google's Khmer recordings into training files.
- text: each space-separated word read with kh-phonemizer (read_tokens.py)
- audio: mono, 22050 Hz, silence trimmed at both ends, volume evened out
- output: dataset/wavs/<id>.wav and dataset/metadata.csv (id|speaker|khmer|ipa)
IPA format: symbols separated by spaces, " . " between syllables, " | " between words."""
import os as _os; _os.chdir(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))))  # run from the kh-tts folder
import csv, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_tokens import read_token

SRC = "data/bopha/km_kh_male"
OUT = "data/bopha/dataset"
os.makedirs(f"{OUT}/wavs", exist_ok=True)
FILTER = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,"
          "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse,"
          "loudnorm=I=-20:TP=-2:LRA=11")

def audio(fid):
    out = f"{OUT}/wavs/{fid}.wav"
    if not os.path.exists(out):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"{SRC}/wavs/{fid}.wav",
                        "-af", FILTER, "-ac", "1", "-ar", "22050", "-sample_fmt", "s16", out], check=True)
    return fid

rows, skipped = [], []
for line in open(f"{SRC}/line_index.tsv", encoding="utf-8"):
    parts = line.rstrip("\n").split("\t")
    fid, text = parts[0], parts[-1].strip()
    words = [ipa for tok in text.split() for _, ipa in read_token(tok)]
    if any("[" in w for w in words):
        skipped.append(fid); continue
    rows.append([fid, fid[4:8], text, " | ".join(words)])

with ThreadPoolExecutor(4) as ex:
    list(ex.map(audio, [r[0] for r in rows]))

with open(f"{OUT}/metadata.csv", "w", encoding="utf-8", newline="") as f:
    csv.writer(f, delimiter="|", lineterminator="\n").writerows(rows)
print("kept", len(rows), "skipped", len(skipped), skipped[:10])
