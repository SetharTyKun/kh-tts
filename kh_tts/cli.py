"""Command line: kh-tts "ខ្មែរ text" -o out.wav"""
import argparse
import sys

from . import __version__
from .tts import KhmerTTS, text_to_ipa


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kh-tts", description="Khmer text to speech")
    ap.add_argument("text", nargs="?", help="Khmer text to read")
    ap.add_argument("-f", "--file", help="read the text from a UTF-8 .txt file")
    ap.add_argument("-o", "--out", default="output.wav", help="output wav file (default output.wav)")
    ap.add_argument("--voice", default=None, help="voice name (default bopha) or path to a .onnx voice")
    ap.add_argument("--speed", type=float, default=1.05, help="bigger = slower (default 1.05)")
    ap.add_argument("--rhythm", type=float, default=1.0, help="how much word lengths vary (default 1.0)")
    ap.add_argument("--breath", type=float, default=0.22, help="pause at a space or comma, seconds")
    ap.add_argument("--pause", type=float, default=0.45, help="pause after ។ ? ! or a line end, seconds")
    ap.add_argument("--no-breath", action="store_true", help="no pauses at spaces")
    ap.add_argument("--ipa", action="store_true", help="only print the IPA, make no audio")
    ap.add_argument("--version", action="version", version=f"kh-tts {__version__}")
    a = ap.parse_args(argv)
    text = open(a.file, encoding="utf-8").read() if a.file else a.text
    if not text:
        text = sys.stdin.read() if not sys.stdin.isatty() else ""
    if not text.strip():
        ap.error("give some Khmer text, -f file.txt, or pipe text in")
    if a.ipa:
        for groups in text_to_ipa(text, not a.no_breath):
            print(" | ".join(groups))
        return
    tts = KhmerTTS(a.voice)
    audio = tts.synthesize(text, speed=a.speed, rhythm=a.rhythm, breath=a.breath, pause=a.pause,
                           use_breath=not a.no_breath)
    tts.save(audio, a.out)
    print(f"Saved {a.out} ({len(audio) / tts.sample_rate:.1f} s)")


if __name__ == "__main__":
    main()
