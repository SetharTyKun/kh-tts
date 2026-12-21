"""Speak any Khmer text with one of our Khmer voices.

Voices (change DEFAULT_VOICE below, or use --voice):
    sethar   Sethar's own voice on Kokoro-82M (voices/sethar/)   needs: pip install kokoro soundfile
    bopha    Bopha, the Piper voice trained on Google's data (voices/bopha/)

Usage (from the kh-tts folder):
    python3 speak.py                        reads input.txt, saves output.wav (open it to listen)
    python3 speak.py --play                 the same, and plays it right away
    python3 speak.py "សួស្តី ខ្ញុំជាសំឡេងខ្មែរ"
    python3 speak.py "..." -o hello.wav
    python3 speak.py -f story.txt -o story.wav
    python3 speak.py "..." --speed 1.2      (bigger = slower)
    python3 speak.py --no-breath            (read straight, no short pauses at spaces)
    python3 speak.py --voice bopha          (use the other voice this time)

Each run also writes output_words.txt: every word, how it was read, and NEW for words not in units.txt.

Khmer writing puts a space where the reader takes a breath, so each space becomes a short pause
and each ។ ? ! a longer one. A comma , or ៖ is a short breath too.

Steps: Khmer text -> kh-phonemizer -> IPA -> voice -> wav.
Needs: pip install numpy, plus onnxruntime (bopha) or kokoro soundfile (sethar)
"""
import argparse, json, os, re, subprocess, sys, unicodedata, wave

import numpy as np

# ── Which voice to use when you don't say --voice ──
DEFAULT_VOICE = "bopha"    # "bopha" or "sethar"

HERE = os.path.dirname(os.path.abspath(__file__))
# use the local kh-phonemizer folder, so the newest words and rules are used
for p in ("~/kh-phonemizer", "~/mnt/kh-phonemizer"):
    p = os.path.expanduser(p)
    if os.path.isdir(os.path.join(p, "kh_phonemizer")):
        sys.path.insert(0, p)
        break
from kh_phonemizer import phonemize_word, split_words
try:
    from kh_phonemizer.phonemizer import QUESTION_FINAL
except ImportError:
    QUESTION_FINAL = {"អត់": "ʔ ɑː t"}
sys.path.insert(0, os.path.join(HERE, "scripts"))
from ipa2khmer import to_khmer

UNITS = set()
for p in sys.path:
    f = os.path.join(p, "kh_phonemizer", "data", "units.txt")
    if os.path.exists(f):
        UNITS = set(open(f, encoding="utf-8").read().split())
        break
REPORT = []  # (word, ipa) for output_words.txt

BOPHA = os.path.join(HERE, "voices", "bopha", "km_KH-bopha-medium.onnx")
SETHAR = os.path.join(HERE, "voices", "sethar")
# Piper's symbols have no combining breve (same swap as in training)
SWAP = {"ĕə": "ɛə", "ŏə": "ɔə", "ŭə": "ʊə"}
# Kokoro also has no ɓ ɗ (same swap as in its training labels, scripts/kokoro/kokoro_prep.py)
SWAP_KOKORO = dict(SWAP, **{"ɓ": "b", "ɗ": "d"})
# text is cut into pieces at these marks; each piece is read with a pause after it
BREAKS = r"[។៕?!\n«»\"“”()]+"
# , ; : ៖ are a short breath (like a space), not the end of a sentence; not inside numbers (1,000 or 10:30)
SOFT = r"(?<![0-9០-៩])[,;:៖]|[,;:៖](?![0-9០-៩])"


def word_for_piper(ipa):
    syms = [SWAP.get(t, t) for t in ipa.split() if t != "."]
    return unicodedata.normalize("NFC", "".join(syms))


def fix_weight_names(path):
    """The training recipe saves weight-norm layers as '...parametrizations.weight.original0/1';
    the official kokoro package expects '...weight_g/weight_v' and silently skips other names
    (that gives noise). Same numbers, new names: rename once, in place."""
    import torch
    sd = torch.load(path, map_location="cpu", weights_only=True)
    if not any(".parametrizations.weight.original" in k for part in sd.values() for k in part):
        return
    out = {}
    for part, d in sd.items():
        out[part] = {k.replace(".parametrizations.weight.original0", ".weight_g")
                      .replace(".parametrizations.weight.original1", ".weight_v"): v for k, v in d.items()}
    torch.save(out, path + ".tmp")
    os.replace(path + ".tmp", path)
    print("Fixed the weight names in", os.path.basename(path), "(only needed once)")


def word_for_kokoro(ipa):
    s = unicodedata.normalize("NFC", "".join(SWAP_KOKORO.get(t, t) for t in ipa.split() if t != "."))
    for a, b in SWAP_KOKORO.items():
        s = s.replace(a, b)
    return s


WORD = word_for_piper  # set in main() for the chosen voice


def piece_to_ipa(text, end=".", question=False):
    words = []
    pieces = [w.strip("[]") for chunk in text.split() for w in split_words(chunk)]
    for k, w in enumerate(pieces):  # [word] = not in units.txt: still read it with the rules
        if True:
            ipa = phonemize_word(w)
            if question and k == len(pieces) - 1 and w in QUESTION_FINAL:
                ipa = QUESTION_FINAL[w]
            REPORT.append((w, ipa))
            if ipa and not ipa.startswith("["):  # skip pieces it can't read
                words.append(WORD(ipa))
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
        "Each word read: number | word | how it is read | IPA | NEW = not in units.txt\n\n"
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
    ap.add_argument("--voice", choices=["sethar", "bopha"], default=DEFAULT_VOICE, help="which voice (default: %(default)s)")
    ap.add_argument("--speed", type=float, default=None, help="1.0 normal, 1.2 slower, 0.9 faster (bopha's normal is 1.05)")
    ap.add_argument("--pause", type=float, default=0.45, help="seconds of silence after ។ ? ! and line ends")
    ap.add_argument("--breath", type=float, default=0.22, help="seconds of silence at a space (a short breath)")
    ap.add_argument("--no-breath", action="store_true", help="read straight, no pauses at spaces")
    ap.add_argument("--dot-every-breath", action="store_true", help="end every breath group with a falling voice")
    ap.add_argument("--rhythm", type=float, default=1.0, help="bopha only: how much word lengths vary (0.8 = steadier)")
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

    global WORD
    breath_s, pause_s = a.breath, a.pause
    if a.voice == "bopha":
        import onnxruntime as ort
        WORD = word_for_piper
        speed = a.speed or 1.05
        cfg = json.load(open(BOPHA + ".json", encoding="utf-8"))
        id_map, rate = cfg["phoneme_id_map"], cfg["audio"]["sample_rate"]
        inf = cfg["inference"]
        sess = ort.InferenceSession(BOPHA, providers=["CPUExecutionProvider"])
        noise_w = inf["noise_w"] if a.rhythm is None else a.rhythm
        scales = np.array([inf["noise_scale"], inf["length_scale"] * speed, noise_w], dtype=np.float32)

        def say(ipa):
            ids = np.array([ipa_to_ids(ipa, id_map)], dtype=np.int64)
            out = sess.run(None, {"input": ids, "input_lengths": np.array([ids.shape[1]], dtype=np.int64),
                                  "scales": scales})[0]
            return out.squeeze()
    else:
        try:
            import torch
            from kokoro import KModel
        except ImportError:
            sys.exit("Sethar's voice needs Kokoro: pip install kokoro soundfile   (or use --voice bopha)")
        try:  # Kokoro prints every step; keep only warnings
            from loguru import logger
            logger.remove(); logger.add(sys.stderr, level="WARNING")
        except ImportError:
            pass
        WORD = word_for_kokoro
        speed = a.speed or 1.0
        rate = 24000
        fix_weight_names(os.path.join(SETHAR, "kokoro_sethar.pth"))
        model = KModel(repo_id="hexgrad/Kokoro-82M", config=os.path.join(SETHAR, "config.json"),
                       model=os.path.join(SETHAR, "kokoro_sethar.pth")).eval()
        pack = torch.load(os.path.join(SETHAR, "sethar.pt"), map_location="cpu", weights_only=True)

        def say(ipa):
            ipa = ipa[:500]  # Kokoro reads at most 510 symbols at once
            with torch.no_grad():
                return model(ipa, pack[len(ipa) - 1], speed=1 / speed).numpy()
    gap = np.zeros(int(rate * pause_s), dtype=np.float32)
    breath = np.zeros(int(rate * breath_s), dtype=np.float32)

    audio = []
    text = re.sub(SOFT, " ", text)
    chunks = re.split("(" + BREAKS + ")", text)
    for n in range(0, len(chunks), 2):
        piece = chunks[n]
        question = n + 1 < len(chunks) and "?" in chunks[n + 1]
        phrases = [piece] if a.no_breath else breath_groups(piece)
        # only the last group of a sentence ends with "." (falling voice); groups in the middle
        # end without it, so the voice sounds like it goes on (unless --dot-every-breath)
        parts = [piece_to_ipa(p, "." if (k == len(phrases) - 1 or a.dot_every_breath) else "",
                              question and k == len(phrases) - 1)
                 for k, p in enumerate(phrases)]
        parts = [ipa for ipa in parts if ipa]
        if not parts:
            continue
        if a.voice == "sethar":
            # Kokoro learned whole sentences with "," at each breath, so read the sentence in one go
            mark = chunks[n + 1] if n + 1 < len(chunks) else ""
            end = "?" if "?" in mark else "!" if "!" in mark else "."
            sentence = (" " if a.no_breath else ", ").join(p.rstrip(".") for p in parts) + end
            print(sentence)
            if len(sentence) <= 500:
                audio += [say(sentence), gap]
            else:  # very long sentence: one breath group at a time
                for k, ipa in enumerate(parts):
                    audio += [say(ipa.rstrip(".") + ("," if k < len(parts) - 1 else end)),
                              breath if k < len(parts) - 1 else gap]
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
