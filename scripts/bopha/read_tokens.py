"""Read Google's already-spaced Khmer text with kh-phonemizer.
Each space-separated token is one word. If our splitter can cut it into
known words (a compound like ព្រៃវែង), use those pieces; if any piece is
unknown (ទេ + [ពកោសល្យ]), read the whole token as one word instead."""
import sys, os
for _p in ('~/kh-phonemizer', '~/mnt/kh-phonemizer'):
    if os.path.isdir(os.path.expanduser(_p)):
        sys.path.insert(0, os.path.expanduser(_p)); break
from kh_phonemizer import phonemize, phonemize_word, split_words

def read_token(tok):
    pieces = split_words(tok)
    if len(pieces) > 1 and any(p.startswith('[') for p in pieces):
        return [[tok, phonemize_word(tok)]]
    return [[w, ipa] for w, ipa in phonemize(tok, with_words=True)]
