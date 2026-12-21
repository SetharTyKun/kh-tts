"""Khmer text -> IPA (kh-phonemizer) -> audio (ONNX voice)."""
import json
import re
import unicodedata
import wave

import numpy as np
import onnxruntime as ort
from kh_phonemizer import phonemize_word, split_words

try:  # words said differently at the end of a question (kh-phonemizer 0.2.4+)
    from kh_phonemizer.phonemizer import QUESTION_FINAL
except ImportError:
    QUESTION_FINAL = {"អត់": "ʔ ɑː t"}

from .voices import voice_files

# The voice's symbols have no combining breve, so the short diphthongs use plain letters (as in training)
SWAP = {"ĕə": "ɛə", "ŏə": "ɔə", "ŭə": "ʊə"}
# Sentence ends: a longer pause and a falling voice
BREAKS = r"[។៕?!\n«»\"“”()]+"
# , ; : ៖ are a short breath like a space, but not inside numbers (1,000 or 10:30)
SOFT = r"(?<![0-9០-៩])[,;:៖]|[,;:៖](?![0-9០-៩])"


def _word_for_voice(ipa):
    syms = [SWAP.get(t, t) for t in ipa.split() if t != "."]
    return unicodedata.normalize("NFC", "".join(syms))


def _breath_groups(piece):
    # Khmer writing puts a space where the reader breathes; not the space before a number (ជាង ៤ពាន់)
    groups = []
    for w in piece.split():
        if groups and re.match(r"[0-9០-៩]", w):
            groups[-1] += " " + w
        else:
            groups.append(w)
    return groups


def _group_to_ipa(text, end, question=False):
    words = []
    pieces = [w.strip("[]") for w in split_words(text)]  # [word] = not in the word list: still read it
    for k, w in enumerate(pieces):
        ipa = phonemize_word(w)
        if question and k == len(pieces) - 1 and w in QUESTION_FINAL:
            ipa = QUESTION_FINAL[w]
        if ipa and not ipa.startswith("["):
            words.append(_word_for_voice(ipa))
    return " ".join(words) + end if words else ""


def text_to_ipa(text, breath=True):
    """Return the sentences as lists of breath groups, each an IPA string for the voice."""
    text = re.sub(SOFT, " ", text)
    out = []
    chunks = re.split("(" + BREAKS + ")", text)
    for n in range(0, len(chunks), 2):
        piece = chunks[n]
        question = n + 1 < len(chunks) and ("?" in chunks[n + 1] or "？" in chunks[n + 1])
        groups = _breath_groups(piece) if breath else [piece]
        # only the last group of a sentence ends with "." (falling voice)
        ipas = [_group_to_ipa(g, "." if k == len(groups) - 1 else "", question and k == len(groups) - 1)
                for k, g in enumerate(groups)]
        ipas = [x for x in ipas if x]
        if ipas:
            out.append(ipas)
    return out


class KhmerTTS:
    """A loaded voice. Reuse one object to read many texts quickly."""

    def __init__(self, voice=None):
        model, config = voice_files(voice)
        cfg = json.load(open(config, encoding="utf-8"))
        self.id_map = cfg["phoneme_id_map"]
        self.sample_rate = cfg["audio"]["sample_rate"]
        self.inference = cfg.get("inference", {})
        self.session = ort.InferenceSession(model, providers=["CPUExecutionProvider"])

    def _ids(self, ipa):
        m = self.id_map
        ids = m["^"] + m["_"]
        for ch in unicodedata.normalize("NFD", ipa):
            if ch in m:
                ids += m[ch] + m["_"]
        return ids + m["$"]

    def _say(self, ipa, scales):
        ids = np.array([self._ids(ipa)], dtype=np.int64)
        out = self.session.run(None, {"input": ids,
                                      "input_lengths": np.array([ids.shape[1]], dtype=np.int64),
                                      "scales": scales})[0]
        return out.squeeze().astype(np.float32)

    def synthesize(self, text, speed=1.05, rhythm=1.0, breath=0.22, pause=0.45, use_breath=True):
        """Return the audio as a float32 numpy array (use .sample_rate)."""
        inf = self.inference
        scales = np.array([inf.get("noise_scale", 0.667), inf.get("length_scale", 1.0) * speed, rhythm],
                          dtype=np.float32)
        short = np.zeros(int(self.sample_rate * breath), dtype=np.float32)
        long_ = np.zeros(int(self.sample_rate * pause), dtype=np.float32)
        parts = []
        for groups in text_to_ipa(text, use_breath):
            for k, ipa in enumerate(groups):
                parts += [self._say(ipa, scales), short if k < len(groups) - 1 else long_]
        if not parts:
            return np.zeros(0, dtype=np.float32)
        audio = np.concatenate(parts)
        peak = float(np.abs(audio).max())
        return audio / peak * 0.9 if peak > 0.01 else audio

    def save(self, audio, path):
        pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.sample_rate)
            w.writeframes(pcm.tobytes())
        return path


_cache = {}


def speak(text, out="output.wav", voice=None, **options):
    """Read Khmer text aloud and save it as a wav file. Returns the file path."""
    key = voice or "default"
    if key not in _cache:
        _cache[key] = KhmerTTS(voice)
    tts = _cache[key]
    return tts.save(tts.synthesize(text, **options), out)
