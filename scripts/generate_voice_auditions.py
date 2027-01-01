from pathlib import Path
import numpy as np
import soundfile as sf
from kokoro import KPipeline

TEXT = (
    "You don't have to carry everything into tomorrow. "
    "Let yesterday go. Take a breath. "
    "You're allowed to begin again."
)
OUT = Path("voice-auditions")
OUT.mkdir(exist_ok=True)

# Compare voices across accents; naturalness matters more than nationality.
VOICE_GROUPS = {
    "a": ("af_heart", "af_bella", "af_nicole", "af_sarah"),
    "b": ("bf_emma", "bf_isabella"),
}

for language, voices in VOICE_GROUPS.items():
    pipeline = KPipeline(lang_code=language)
    for voice in voices:
        chunks = [
            audio for _, _, audio in pipeline(TEXT, voice=voice, speed=0.94)
        ]
        if not chunks:
            raise RuntimeError(f"No audio generated for {voice}")
        audio = np.concatenate(chunks)
        target = OUT / f"calm-life-{voice}.wav"
        sf.write(target, audio, 24000)
        if not target.exists() or target.stat().st_size < 10000:
            raise RuntimeError(f"Audio validation failed: {target}")
        print(f"Created {target} ({len(audio) / 24000:.2f}s)")
