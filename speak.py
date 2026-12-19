"""Speak any Khmer text with Bopha, our trained Khmer voice.

Usage (from the kh-tts folder):
    python3 speak.py                        reads input.txt, saves output.wav (open it to listen)
    python3 speak.py --play                 the same, and plays it right away
    python3 speak.py "សួស្តី ខ្ញុំជាសំឡេងខ្មែរ"
    python3 speak.py "..." -o hello.wav
    python3 speak.py -f story.txt -o story.wav
    python3 speak.py "..." --speed 1.2      (bigger = slower)
    python3 speak.py --no-breath            (read straight, no short pauses at spaces)

Each run also writes output_words.txt: every word, how it was read, and NEW for words not in units.txt.

Khmer writing puts a space where the reader takes a breath, so each space becomes a short pause
and each ។ ? ! a longer one. A comma , or ៖ is a short breath too.

Steps: Khmer text -> kh-phonemizer -> IPA -> voice (.onnx) -> wav.
Needs: pip install onnxruntime numpy
"""
import argparse, json, os, re, subprocess, sys, unicodedata, wave

import numpy as np
import onnxruntime as ort

HERE = os.path.dirname(os.path.abspath(__file__))
# use the local kh-phonemizer folder, so the newest words and rules are used
for p in ("~/kh-phonemizer", "~/mnt/kh-phonemizer"):
    p = os.path.expanduser(p)
    if os.path.isdir(os.path.join(p, "kh_phonemizer")):
        sys.path.insert(0, p)
        break
from kh_phonemizer import phonemize_word, split_words
sys.path.insert(0, os.path.join(HERE, "scripts"))
from ipa2khmer import to_khmer

UNITS = set()
for p in sys.path:
    f = os.path.join(p, "kh_phonemizer", "data", "units.txt")
    if os.path.exists(f):
        UNITS = set(open(f, encoding="utf-8").read().split())
        break
REPORT = []  # (word, ipa) for output_words.txt

VOICE = os.path.join(HERE, "voices", "bopha", "km_KH-bopha-medium.onnx")
# Piper's symbols have no combining breve (same swap as in training)
SWAP = {"ĕə": "ɛə", "ŏə": "ɔə", "ŭə": "ʊə"}
# text is cut into pieces at these marks; each piece is read with a pause after it
BREAKS = r"[។៕?!\n«»\"“”()]+"
# , ; : ៖ are a short breath (like a space), not the end of a sentence; not inside numbers (1,000 or 10:30)
SOFT = r"(?<![0-9០-៩])[,;:៖]|[,;:៖](?![0-9០-៩])"


def word_for_piper(ipa):
    syms = [SWAP.get(t, t) for t in ipa.split() if t != "."]
    return unicodedata.normalize("NFC", "".join(syms))


def piece_to_ipa(text, end="."):
    words = []
    for chunk in text.split():
        for w in split_words(chunk):
            w = w.strip("[]")  # [word] = not in units.txt: still read it with the rules
            ipa = phonemize_word(w)
            REPORT.append((w, ipa))
            if ipa and not ipa.startswith("["):  # skip pieces it can't read
                words.append(word_for_piper(ipa))
    return " ".join(words) + end if words else ""


def breath_groups(piece):
    # a space is a breath, but not the space news writers put before a number (ជាង ៤ពាន់)
    groups = []
    for w in piece.split():
        if groups and re.match(r"[0-9០-៩]", w):
            groups[-1] += " " + w
        else:
            groups.append(w)
    return groups


def write_report(path):
    """One line per word: number | word | how it is read (Khmer respelling) | IPA | NEW if not in units.txt."""
    lines, seen = [], set()
    for w, ipa in REPORT:
        known = w in UNITS or w.rstrip("ៗ") in UNITS or not re.search(r"[\u1780-\u17FF]", w) or re.fullmatch(r"[០-៩0-9]+", w)
        try:
            khmer = to_khmer(ipa) if ipa and not ipa.startswith("[") else "?"
        except Exception:
            khmer = "?"
        mark = "" if known else "NEW"
        lines.append(f"{len(lines) + 1:4} | {w} | {khmer} | {ipa} | {mark}".rstrip(" |"))
        if not known:
            seen.add(w)
    open(path, "w", encoding="utf-8").write(
        "Each word Bopha read: number | word | how it is read | IPA | NEW = not in units.txt\n\n"
        + "\n".join(lines) + "\n")
    print(f"Saved {os.path.basename(path)} ({len(lines)} words, {len(seen)} not in units.txt)")
    if seen:  # collect NEW words for the next units.txt review
        inbox = os.path.join(HERE, "new_words.txt")
        have = set(open(inbox, encoding="utf-8").read().split()) if os.path.exists(inbox) else set()
        added = [w for w in sorted(seen) if w not in have]
        if added:
            with open(inbox, "a", encoding="utf-8") as f:
                f.write("".join(w + "\n" for w in added))
            print(f"Added {len(added)} NEW word(s) to new_words.txt for the next review")


def ipa_to_ids(ipa, id_map):
    # Piper "text" mode: one id per character, with a pad id after each
    ids = id_map["^"] + id_map["_"]
    for ch in unicodedata.normalize("NFD", ipa):
        if ch in id_map:
            ids += id_map[ch] + id_map["_"]
    return ids + id_map["$"]


def main():
    ap = argparse.ArgumentParser(description="Speak Khmer text")
    ap.add_argument("text", nargs="?", help="Khmer text to read")
    ap.add_argument("-f", "--file", help="read the text from a .txt file")
    ap.add_argument("-o", "--out", default=os.path.join(HERE, "output.wav"), help="output wav (default output.wav)")
    ap.add_argument("--speed", type=float, default=1.05, help="1.05 normal, 1.2 slower, 0.9 faster")
    ap.add_argument("--pause", type=float, default=0.45, help="seconds of silence after ។ ? ! and line ends")
    ap.add_argument("--breath", type=float, default=0.22, help="seconds of silence at a space (a short breath)")
    ap.add_argument("--no-breath", action="store_true", help="read straight, no pauses at spaces")
    ap.add_argument("--dot-every-breath", action="store_true", help="end every breath group with a falling voice")
    ap.add_argument("--rhythm", type=float, default=1.0, help="how much word lengths vary (0.8 = steadier)")
    ap.add_argument("--play", action="store_true", help="play the audio when it is done")
    a = ap.parse_args()
    if not a.file and not a.text:
        a.file = os.path.join(HERE, "input.txt")
        if not os.path.exists(a.file):
            open(a.file, "w", encoding="utf-8").write("សួស្តី ខ្ញុំជាសំឡេងខ្មែរ។\n")
            print("Made input.txt: put your Khmer text in it and run again.")
    text = open(a.file, encoding="utf-8").read() if a.file else a.text
    if not text.strip():
        sys.exit("input.txt is empty: put some Khmer text in it.")

    cfg = json.load(open(VOICE + ".json", encoding="utf-8"))
    id_map, rate = cfg["phoneme_id_map"], cfg["audio"]["sample_rate"]
    inf = cfg["inference"]
    sess = ort.InferenceSession(VOICE, providers=["CPUExecutionProvider"])
    noise_w = inf["noise_w"] if a.rhythm is None else a.rhythm
    scales = np.array([inf["noise_scale"], inf["length_scale"] * a.speed, noise_w], dtype=np.float32)
    gap = np.zeros(int(rate * a.pause), dtype=np.float32)
    breath = np.zeros(int(rate * a.breath), dtype=np.float32)

    def say(ipa):
        ids = np.array([ipa_to_ids(ipa, id_map)], dtype=np.int64)
        out = sess.run(None, {"input": ids, "input_lengths": np.array([ids.shape[1]], dtype=np.int64),
                              "scales": scales})[0]
        return out.squeeze()

    audio = []
    text = re.sub(SOFT, " ", text)
    for piece in re.split(BREAKS, text):
        phrases = [piece] if a.no_breath else breath_groups(piece)
        # only the last group of a sentence ends with "." (falling voice); groups in the middle
        # end without it, so the voice sounds like it goes on (unless --dot-every-breath)
        parts = [piece_to_ipa(p, "." if (k == len(phrases) - 1 or a.dot_every_breath) else "")
                 for k, p in enumerate(phrases)]
        parts = [ipa for ipa in parts if ipa]
        if not parts:
            continue
        print(" | ".join(parts))
        for k, ipa in enumerate(parts):
            audio += [say(ipa), breath if k < len(parts) - 1 else gap]
    if not audio:
        sys.exit("Nothing to read.")

    wav = np.concatenate(audio)
    wav = wav / max(0.01, float(np.abs(wav).max())) * 0.9
    with wave.open(a.out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((wav * 32767).astype(np.int16).tobytes())
    print(f"Saved {os.path.basename(a.out)} ({len(wav) / rate:.1f} s)")
    write_report(os.path.splitext(a.out)[0] + "_words.txt")
    if a.play and sys.platform == "darwin":
        subprocess.run(["afplay", a.out])


if __name__ == "__main__":
    main()
