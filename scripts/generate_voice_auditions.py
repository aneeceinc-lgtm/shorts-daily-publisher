import os
from pathlib import Path
import soundfile as sf
from kokoro import KPipeline

TEXT = (
    "You don't have to carry everything into tomorrow. "
    "Let yesterday go. Take a breath. "
    "You're allowed to begin again."
)
OUT = Path("voice-auditions")
OUT.mkdir(exist_ok=True)

pipeline = KPipeline(lang_code="b")
for voice in ("bf_emma", "bf_isabella"):
    chunks = []
    for _, _, audio in pipeline(TEXT, voice=voice, speed=0.94):
        chunks.append(audio)
    if not chunks:
        raise RuntimeError(f"No audio generated for {voice}")
    import numpy as np
    audio = np.concatenate(chunks)
    target = OUT / f"calm-life-{voice}.wav"
    sf.write(target, audio, 24000)
    if not target.exists() or target.stat().st_size < 10000:
        raise RuntimeError(f"Audio validation failed: {target}")
    print(f"Created {target} ({len(audio) / 24000:.2f}s)")
