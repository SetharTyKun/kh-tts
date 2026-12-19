"""IPA (kh-phonemizer style) -> a Khmer respelling a native reader can sound out.
s aː . m ŭə ɲ -> សា-មញ ; p r ɔ . h ŭə h -> ព្រ-ហោះ
"""
import re

AW = {"k": "ក", "kʰ": "ខ", "c": "ច", "cʰ": "ឆ", "ɗ": "ដ", "t": "ត", "tʰ": "ថ", "ɓ": "ប", "p": "ប៉",
      "pʰ": "ផ", "s": "ស", "h": "ហ", "ʔ": "អ", "l": "ឡ", "n": "ណ", "m": "ម៉", "ŋ": "ង៉", "ɲ": "ញ៉",
      "j": "យ៉", "r": "រ៉", "ʋ": "វ៉", "f": "ហ្វ", "w": "វ៉", "ɡ": "ហ្គ", "g": "ហ្គ"}
OW = {"k": "គ", "kʰ": "ឃ", "c": "ជ", "cʰ": "ឈ", "ɗ": "ឌ", "t": "ទ", "tʰ": "ធ", "ɓ": "ប៊", "p": "ព",
      "pʰ": "ភ", "s": "ស៊", "h": "ហ៊", "ʔ": "អ៊", "l": "ល", "n": "ន", "m": "ម", "ŋ": "ង", "ɲ": "ញ",
      "j": "យ", "r": "រ", "ʋ": "វ", "f": "ហ្វ៊", "w": "វ", "ɡ": "ហ្គ៊", "g": "ហ្គ៊"}
# plain letters to write under ្ (no ៉/៊)
SUB = {"k": "ក", "kʰ": "ខ", "c": "ច", "cʰ": "ឆ", "ɗ": "ដ", "t": "ត", "tʰ": "ថ", "ɓ": "ប", "p": "ព",
       "pʰ": "ផ", "s": "ស", "h": "ហ", "l": "ល", "n": "ន", "m": "ម", "ŋ": "ង", "ɲ": "ញ", "j": "យ",
       "r": "រ", "ʋ": "វ", "ʔ": "អ"}
SUB_OW = {"k": "គ", "kʰ": "ឃ", "c": "ជ", "cʰ": "ឈ", "t": "ទ", "tʰ": "ធ", "p": "ព", "pʰ": "ភ"}
SONOR = set("ŋ ɲ n m j r l ʋ w".split())
FINAL = {"k": "ក", "ŋ": "ង", "c": "ច", "ɲ": "ញ", "t": "ត", "n": "ន", "p": "ប", "m": "ម", "j": "យ",
         "l": "ល", "w": "វ", "h": "ស", "s": "ស", "f": "ហ្វ", "r": "រ"}
# vowel -> (series, sign, needs ់ when closed)
V = {"aː": ("aw", "ា", 0), "iə": ("ow", "ា", 0), "ɑː": ("aw", "", 0), "ɔː": ("ow", "", 0),
     "ɑ": ("aw", "", 1), "ɔ": ("ow", "", 0), "a": ("aw", "ា", 1), "ŏə": ("ow", "ា", 1),
     "ĕə": ("ow", "ា", 1), "ŭə": ("ow", "", 0), "əj": ("aw", "ី", 0), "iː": ("ow", "ី", 0),
     "e": ("aw", "ិ", 0), "ə": ("aw", "ឹ", 0), "i": ("ow", "ិ", 0), "ɨ": ("ow", "ឹ", 0),
     "eː": ("ow", "េ", 0), "ae": ("aw", "ែ", 0), "ɛː": ("ow", "ែ", 0), "aj": ("aw", "ៃ", 0),
     "ɨj": ("ow", "ៃ", 0), "ao": ("aw", "ោ", 0), "oː": ("ow", "ោ", 0), "aw": ("aw", "ៅ", 0),
     "ɨw": ("ow", "ៅ", 0), "əw": ("aw", "ូវ", 0), "o": ("aw", "ុ", 0), "u": ("ow", "ុ", 0),
     "ou": ("aw", "ូ", 0), "uː": ("ow", "ូ", 0), "uə": ("aw", "ួ", 0), "ɨə": ("aw", "ឿ", 0),
     "əɨ": ("aw", "ឺ", 0), "ɨː": ("ow", "ឺ", 0), "aə": ("aw", "ើ", 0), "əː": ("ow", "ើ", 0)}
ALIASES = {"ɔə": "ŏə", "ei": "eː"}
CONS = sorted(set(AW) | {"w"}, key=len, reverse=True)
SYMS = sorted(set(V) | set(ALIASES) | set(AW), key=len, reverse=True)


def tokens(s):
    """Cut a run of IPA (spaces optional) into symbols, longest first."""
    s = s.replace(" ", "")
    out = []
    while s:
        for sym in SYMS:
            if s.startswith(sym):
                out.append(ALIASES.get(sym, sym))
                s = s[len(sym):]
                break
        else:
            out.append(s[0])
            s = s[1:]
    return out


def syllabify(toks):
    """No dots (khmerphonemizer): split before the last consonant ahead of each vowel."""
    nuc = [i for i, t in enumerate(toks) if t in V]
    if not nuc:
        return [toks]
    cuts = [0]
    for a, b in zip(nuc, nuc[1:]):
        mid = list(range(a + 1, b))
        if not mid:
            cuts.append(b)
        elif len(mid) == 1:
            cuts.append(mid[0])
        else:
            # first consonant closes the syllable if it can, the rest start the next one
            first = toks[mid[0]]
            cuts.append(mid[1] if (first in FINAL or first == "ʔ") else mid[0])
    cuts.append(len(toks))
    return [toks[x:y] for x, y in zip(cuts, cuts[1:])]


def syllable(toks):
    vi = next((i for i, t in enumerate(toks) if t in V), None)
    if vi is None:
        return "".join(toks)
    onset, vowel, coda = toks[:vi], toks[vi], toks[vi + 1:]
    series, sign, short = V[vowel]
    # onset letters
    if not onset:
        onset = ["ʔ"]
    if len(onset) == 1:
        head = (AW if series == "aw" else OW).get(onset[0], onset[0])
    else:
        c1, c2 = onset[0], onset[1]
        if c2 in SONOR:      # series comes from the first letter
            head = (AW if series == "aw" else OW).get(c1, c1).rstrip("៉៊") + "្" + SUB.get(c2, c2)
            if series == "aw" and c1 in ("p",):
                head = "ប្" + SUB.get(c2, c2)
            elif series == "ow" and AW.get(c1) and OW.get(c1, "").endswith("៊"):
                head = SUB.get(c1, c1) + "្" + SUB.get(c2, c2) + "៊"
        else:                # series comes from the subscript
            sub = (SUB_OW.get(c2) if series == "ow" else None) or SUB.get(c2, c2)
            head = SUB.get(c1, c1) + "្" + sub
            if c1 == "p":
                head = "ប្" + sub
            if series == "ow" and c2 not in SUB_OW:
                head += "៊"                    # ខ្ស៊ៀ: no 2nd-series letter for this sound
    # coda
    fin = ""
    glottal = False
    for c in coda:
        if c == "ʔ":
            glottal = True
        else:
            fin += FINAL.get(c, c)
    if glottal and not fin:
        if vowel in ("a", "ɑ"):
            return head + "ៈ" if series == "aw" else head + "៉ៈ"
        if vowel in ("ĕə", "ɔ", "ŏə"):
            return head + "ៈ"
        return head + sign + "ៈ"
    if coda == ["h"] and vowel in ("a", "ĕə"):
        return head + "ះ"
    if coda == ["h"] and vowel in ("ŭə", "ɑ"):
        return head + "ោះ"
    if coda == ["h"] and vowel in ("e", "i"):
        return head + "ិះ"
    if coda == ["h"] and vowel in ("o", "u"):
        return head + "ុះ"
    if coda == ["m"] and vowel in ("ɑ", "o", "u", "a", "ŏə"):
        return head + {"ɑ": "ំ", "o": "ុំ", "u": "ុំ", "a": "ាំ", "ŏə": "ាំ"}[vowel]   # កំ ចុំ ជុំ ចាំ នាំ
    if vowel == "ŏə" and not fin:
        return head + "័"                    # ល័ = l ŏə
    if vowel == "ŭə" and fin and fin != "ប":
        return head + fin + "់"              # រង់ = rŭəŋ, លក់ = lŭək (inherent alone would read ɔː)
    if vowel == "ŭə" and fin == "ប":
        return head + "ួប"
    if vowel in ("ĕə",) and fin in ("ក", "ង"):
        return head + "ា" + fin + "់"
    if vowel == "ĕə" and fin:
        return head + "ា" + fin + "់"
    out = head + sign + fin
    if short and fin:
        out += "់"
    return out


def to_khmer(ipa, dotted=True):
    if dotted:
        sylls = [s.split() for s in ipa.split(" . ")]
        sylls = [tokens(" ".join(s)) for s in sylls]
    else:
        sylls = syllabify(tokens(ipa))
    return "-".join(syllable(s) for s in sylls if s)
