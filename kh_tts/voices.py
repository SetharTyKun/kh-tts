"""Find a voice: a local .onnx file, or a named voice downloaded once from Hugging Face."""
import os
import shutil
import urllib.request

VOICES = {
    # name: (Hugging Face repo, file name, voice version)
    # Raise the version when the voice on Hugging Face is updated: users then download it again.
    "bopha": ("sethartykun/kh-tts-bopha", "km_KH-bopha-medium.onnx", "2"),
}
DEFAULT_VOICE = "bopha"


def cache_dir():
    d = os.environ.get("KH_TTS_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "kh-tts")
    os.makedirs(d, exist_ok=True)
    return d


def _download(url, dest):
    tmp = dest + ".part"
    print(f"kh-tts: downloading {os.path.basename(dest)} (first time only)...")
    with urllib.request.urlopen(url) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(tmp, dest)


def voice_files(voice=None):
    """Return (model.onnx, model.onnx.json) for a voice name or a path to an .onnx file."""
    voice = voice or DEFAULT_VOICE
    if voice.endswith(".onnx") or os.path.sep in voice:
        model = voice if voice.endswith(".onnx") else voice + ".onnx"
        if not os.path.exists(model):
            raise FileNotFoundError(model)
        config = model + ".json"
        if not os.path.exists(config):
            raise FileNotFoundError(config + " (the voice needs its .onnx.json next to it)")
        return model, config
    if voice not in VOICES:
        raise ValueError(f"Unknown voice {voice!r}. Known voices: {', '.join(VOICES)}")
    repo, name, version = VOICES[voice]
    folder = os.path.join(cache_dir(), voice, "v" + version)
    os.makedirs(folder, exist_ok=True)
    files = []
    for fname in (name, name + ".json"):
        dest = os.path.join(folder, fname)
        if not os.path.exists(dest):
            _download(f"https://huggingface.co/{repo}/resolve/main/{fname}", dest)
        files.append(dest)
    return files[0], files[1]
