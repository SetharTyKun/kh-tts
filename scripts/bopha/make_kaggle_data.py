"""Build the upload for Kaggle: speaker 6753 only, flagged files left out.
metadata.csv: <file>.wav|<IPA for Piper>  (Piper's "text" phoneme mode: one id per character)
test_sentences.csv: name|khmer|IPA, new sentences to listen to after training."""
import os as _os; _os.chdir(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))))  # run from the kh-tts folder
import csv, os, shutil, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_tokens import read_token

SPEAKER = "6753"
OUT = "data/bopha/kaggle_upload/khmer-tts-6753"
# Piper's symbol list has no combining breve: write the short diphthongs with letters it has
SWAP = {"ĕə": "ɛə", "ŏə": "ɔə", "ŭə": "ʊə"}

def word_for_piper(ipa):
    syms = [SWAP.get(t, t) for t in ipa.split() if t != "."]
    return unicodedata.normalize("NFC", "".join(syms))

def sentence_for_piper(word_ipas):
    return " ".join(word_for_piper(w) for w in word_ipas) + "."

flagged = {r[0] for r in csv.reader(open("data/bopha/audio_report.csv", encoding="utf-8"))}
os.makedirs(f"{OUT}/wavs", exist_ok=True)
rows = []
for fid, spk, khmer, ipa in csv.reader(open("data/bopha/dataset/metadata.csv", encoding="utf-8"), delimiter="|"):
    if spk != SPEAKER or fid in flagged:
        continue
    shutil.copy(f"data/bopha/dataset/wavs/{fid}.wav", f"{OUT}/wavs/{fid}.wav")
    rows.append([f"{fid}.wav", sentence_for_piper(ipa.split(" | "))])
with open(f"{OUT}/metadata.csv", "w", encoding="utf-8", newline="") as f:
    csv.writer(f, delimiter="|", lineterminator="\n").writerows(rows)

tests = ["សួស្តី ខ្ញុំ ជា សំឡេង ខ្មែរ",
         "ថ្ងៃ នេះ អាកាសធាតុ ល្អ ណាស់",
         "ខ្ញុំ ទៅ ផ្សារ ទិញ បន្លែ និង ផ្លែឈើ",
         "កម្ពុជា ជា ប្រទេស ដ៏ ស្រស់ស្អាត",
         "សូម អរគុណ ច្រើន"]
with open(f"{OUT}/test_sentences.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="|", lineterminator="\n")
    for n, t in enumerate(tests, 1):
        ipas = [ipa for tok in t.split() for _, ipa in read_token(tok)]
        w.writerow([f"test{n}", t, sentence_for_piper(ipas)])
shutil.copy("data/bopha/LICENSE-google.txt", f"{OUT}/LICENSE-google-data.txt")
print("clips", len(rows))
