"""How well does a reading script cover the sounds of Khmer?

Usage (from the kh-tts folder):
    python3 recording/coverage.py recording/script.txt

The target list of sound parts comes from real Khmer words: units.txt and Google's 2,905 sentences.
Each word is read with kh-phonemizer and cut into syllables; each syllable gives:
  onset (first consonants), vowel, final (last consonant), onset+vowel, vowel+final.
A part counts as covered when the script has it at least MIN times.
"Common ones" = parts found at least COMMON times in the Khmer words: cover those first.
script.txt: one sentence per line, "id|Khmer" or just Khmer.
"""
import collections, csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("~/kh-phonemizer", "~/mnt/kh-phonemizer"):
    p = os.path.expanduser(p)
    if os.path.isdir(os.path.join(p, "kh_phonemizer")):
        sys.path.insert(0, p)
        KP = p
        break
from kh_phonemizer import phonemize_word, split_words

MIN = 3
COMMON = 10  # a part found at least this often in Khmer words counts as common
VOWEL = re.compile(r"[aeiouɑɔəɨɛ]")


def syllable_parts(ipa):
    """'k ɑ m . p u . c iə' -> [(onset, vowel, final), ...]"""
    out = []
    for syl in ipa.split(" . "):
        toks = syl.split()
        vi = [i for i, t in enumerate(toks) if VOWEL.search(t)]
        if not vi:
            continue
        i = vi[0]
        onset = "".join(toks[:i]) or "-"
        vowel = toks[i]
        final = "".join(toks[i + 1:]) or "-"
        out.append((onset, vowel, final))
    return out


def parts_of_text(text):
    words = []
    for chunk in re.findall(r"[\u1780-\u17FF]+", text):
        words += [w.strip("[]") for w in split_words(chunk)]
    return words


def count(words):
    c = collections.Counter()
    for w in words:
        ipa = phonemize_word(w)
        if not ipa or ipa.startswith("["):
            continue
        for on, v, fi in syllable_parts(ipa):
            c[("onset", on)] += 1
            c[("vowel", v)] += 1
            c[("final", fi)] += 1
            c[("onset+vowel", on + " " + v)] += 1
            c[("vowel+final", v + " " + fi)] += 1
    return c


def target():
    words = open(os.path.join(KP, "kh_phonemizer", "data", "units.txt"), encoding="utf-8").read().split()
    meta = os.path.join(ROOT, "data", "dataset", "metadata.csv")
    if os.path.exists(meta):
        for row in csv.reader(open(meta, encoding="utf-8"), delimiter="|"):
            words += parts_of_text(row[2])
    return count(words)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "script.txt")
    lines = [l.split("|")[-1].strip() for l in open(path, encoding="utf-8") if l.strip()]
    have = count([w for l in lines for w in parts_of_text(l)])
    want = target()
    kinds = ["onset", "vowel", "final", "onset+vowel", "vowel+final"]
    print(f"{len(lines)} sentences\n")
    missing_all = {}
    for k in kinds:
        items = [key for key in want if key[0] == k]
        ok = [key for key in items if have[key] >= MIN]
        missing = sorted((key for key in items if have[key] < MIN), key=lambda key: -want[key])
        missing_all[k] = missing
        common = [key for key in items if want[key] >= COMMON]
        okc = [key for key in common if have[key] >= MIN]
        print(f"{k:12} {len(ok):4}/{len(items):<4} covered ({100 * len(ok) / max(1, len(items)):.0f}%)"
              f"   common ones: {len(okc):4}/{len(common):<4} ({100 * len(okc) / max(1, len(common)):.0f}%)")
    print("\nMissing or rare (most common in Khmer first, script count in brackets):")
    for k in kinds:
        if missing_all[k]:
            print(f"  {k}: " + ", ".join(f"{key[1]} [{have[key]}]" for key in missing_all[k][:40]))
    out = os.path.join(HERE, "coverage_missing.txt")
    with open(out, "w", encoding="utf-8") as f:
        for k in kinds:
            for key in missing_all[k]:
                f.write(f"{k}\t{key[1]}\t{have[key]}\t{want[key]}\n")
    print(f"\nFull list: {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
