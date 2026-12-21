# kh-tts

[![PyPI](https://img.shields.io/pypi/v/kh-tts)](https://pypi.org/project/kh-tts/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Demo on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Demo-Hugging%20Face-yellow)](https://huggingface.co/spaces/sethartykun/kh-tts)
[![Voice on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Voice-Bopha-orange)](https://huggingface.co/sethartykun/kh-tts-bopha)

**Khmer text to speech.** Type Khmer, get audio.

A Khmer (Cambodian) TTS for Python: it turns Khmer text into speech on your own computer, offline,
with a small voice that runs on the CPU. Use it to read Khmer text aloud, make audio for apps and videos,
or build Khmer voice tools. Code under the MIT license.

**Try it in your browser, no install needed:** [kh-tts demo on Hugging Face](https://huggingface.co/spaces/sethartykun/kh-tts)

```
pip install kh-tts
kh-tts "សួស្តី ខ្ញុំជាសំឡេងខ្មែរ។" -o hello.wav
```

kh-tts reads Khmer text with [kh-phonemizer](https://github.com/SetharTyKun/kh-phonemizer) (Khmer text to IPA,
following Chuon Nath's dictionary), then speaks the IPA with a neural voice that runs on your computer
(ONNX, no internet needed after the first download).

> **Preview.** **Bopha** is the first voice. Most words are read correctly;
> the sound can be a little robotic. Better voices are coming.

## Use it

```
kh-tts "ថ្ងៃនេះ អាកាសធាតុល្អណាស់។"           # saves output.wav
kh-tts -f story.txt -o story.wav             # read a whole text file (many sentences)
kh-tts "..." --speed 1.2                      # slower (bigger = slower, 0.9 = faster)
kh-tts "..." --pause 0.8                      # longer pause between sentences (seconds)
kh-tts "..." --breath 0.3                     # longer breath at spaces (seconds)
kh-tts "..." --no-breath                      # read straight, no pauses at spaces
kh-tts "..." --ipa                            # only show the IPA, no audio
kh-tts --version
```

In Python:

```python
from kh_tts import speak
speak("សូមអរគុណច្រើន។", "thanks.wav")
```

Read a text file:

```python
from kh_tts import speak
text = open("story.txt", encoding="utf-8").read()
speak(text, "story.wav", speed=1.1)
```

For many texts, load the voice once (faster than calling `speak` again and again):

```python
from kh_tts import KhmerTTS
tts = KhmerTTS()
audio = tts.synthesize("ខ្ញុំទៅផ្សារ ទិញបន្លែ និងផ្លែឈើ។")   # numpy array, tts.sample_rate Hz
tts.save(audio, "market.wav")
```

## How it reads

Write normal Khmer. kh-tts follows the way Khmer is written:

| You write | The voice does |
|---|---|
| a space, `,` or `៖` | a short breath, the voice goes on |
| `។` `?` `!` or a new line | a longer pause, the voice falls |
| a space before a number (`ជាង ៤ពាន់`) | no pause |
| `ៗ` | says the word twice |

Numbers, dates and English words in Latin letters are read by kh-phonemizer.

## Voices

| Voice | About | License |
|---|---|---|
| `bopha` (default) | female, trained on Google's Khmer speaker 6753 | CC BY-SA 4.0 |

The voice is downloaded once (about 64 MB) from
[huggingface.co/sethartykun/kh-tts-bopha](https://huggingface.co/sethartykun/kh-tts-bopha) into `~/.cache/kh-tts`
(change it with the `KH_TTS_HOME` environment variable). You can also pass your own Piper-style voice:
`kh-tts "..." --voice path/to/voice.onnx` (with its `.onnx.json` next to it).

## Tools in this repo

These are in the GitHub repo, not in the pip package:

| File | What it does |
|---|---|
| `speak.py` | test tool: reads `input.txt`, saves `output.wav` and `output_words.txt` (every word, how it was read, and NEW for words kh-phonemizer does not know yet). Run `python3 speak.py --help` for the options. |
| `recording/record.py` | a local recording page (`http://localhost:8765`) for recording a voice sentence by sentence, with level checks. Put your sentences in `recording/script.txt`, one per line as `id|Khmer`. |
| `recording/coverage.py` | checks which Khmer sounds a reading script covers: `python3 recording/coverage.py recording/script.txt` |
| `scripts/bopha/` | how Google's data was prepared for Bopha |

## Licenses

- **kh-tts code:** MIT (see LICENSE).
- **Bopha voice:** CC BY-SA 4.0. Trained on Google's *High quality TTS data for Khmer* (OpenSLR 42, CC BY-SA 4.0).
  If you share audio made with Bopha or a changed version of the voice, credit Google and keep the same license.

## Links

| | |
|---|---|
| Code | [github.com/SetharTyKun/kh-tts](https://github.com/SetharTyKun/kh-tts) |
| Package | [pypi.org/project/kh-tts](https://pypi.org/project/kh-tts/) |
| Demo | [huggingface.co/spaces/sethartykun/kh-tts](https://huggingface.co/spaces/sethartykun/kh-tts) |
| Voice | [huggingface.co/sethartykun/kh-tts-bopha](https://huggingface.co/sethartykun/kh-tts-bopha) |
| Khmer → IPA | [kh-phonemizer](https://github.com/SetharTyKun/kh-phonemizer) |

## Credits

- Voice data: Google, *High quality TTS data for Khmer* ([OpenSLR 42](https://openslr.org/42)), CC BY-SA 4.0.
- Training: [Piper](https://github.com/OHF-Voice/piper1-gpl), starting from its public-domain LJ Speech voice.
- Khmer to IPA: [kh-phonemizer](https://github.com/SetharTyKun/kh-phonemizer).
