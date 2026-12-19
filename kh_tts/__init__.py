"""kh-tts: Khmer text to speech.

    from kh_tts import speak
    speak("សួស្តី ខ្ញុំជាសំឡេងខ្មែរ។", "hello.wav")

Khmer text -> kh-phonemizer (IPA) -> voice model (ONNX) -> audio.
"""
from .tts import KhmerTTS, speak, text_to_ipa

__version__ = "0.1.1"
__all__ = ["KhmerTTS", "speak", "text_to_ipa", "__version__"]
