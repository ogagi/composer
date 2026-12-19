"""Render the Hope Is Beyond cue with the local Stable Audio 3 environment."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")

import numpy as np
import soundfile as sf
import torch
from stable_audio_3 import StableAudioModel

DURATION = 75
SEED = 72019
PROMPT = (
    "TrackType: Music, VocalType: Instrumental. Original cinematic sci-fi score for a small spaceship crossing an asteroid belt. "
    "98 BPM, 6/8, D minor opening into F major. First 16 seconds: distant bowed bass, a deep motor-like synth pulse, "
    "and a fragile rising four-note felt-piano motif with space between phrases. "
    "From 16 to 45 seconds the pilot dodges debris: syncopated low electronic kicks, short cello ostinato, "
    "isolated metallic hits, tense rising strings. Strip the beat away briefly at the narrowest escape. "
    "From 45 seconds, open into a vast star field: solo French horn answers the piano motif in F major, "
    "warm violins and a wide analog pad bloom beneath it. Let the last piano note ring over a quiet engine pulse. "
    "Despair and resolve in the same cue, restrained and human. Clear instrument roles, wide dynamics, no voice."
)


def render(output_path: Path) -> None:
    """Generate, encode, and verify the cue locally before saving the MP3."""
    if output_path.exists():
        raise FileExistsError(output_path)
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for this render.")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg must be on PATH.")

    model = StableAudioModel.from_pretrained("medium", device="cuda")
    audio = model.generate(
        prompt=PROMPT, duration=DURATION, seed=SEED, chunked_decode=True
    )[0].float().cpu().numpy()
    rate = model.model_config["sample_rate"]
    if audio.shape != (2, DURATION * rate) or not np.isfinite(audio).all():
        raise RuntimeError("Expected a finite 75-second stereo render.")
    peak = float(np.abs(audio).max())
    if peak <= 0.01:
        raise RuntimeError("The render is unexpectedly quiet.")

    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp) / "hope-is-beyond.wav"
        mp3 = Path(temp) / "hope-is-beyond.mp3"
        sf.write(wav, (audio * (0.89 / peak)).T, rate)
        subprocess.run(
            [
                ffmpeg, "-nostdin", "-v", "error", "-i", str(wav),
                "-c:a", "libmp3lame", "-b:a", "320k",
                "-metadata", "title=Hope Is Beyond", str(mp3),
            ],
            check=True,
        )
        subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-i", str(mp3), "-f", "null", "-"],
            check=True,
        )
        with mp3.open("rb") as source, output_path.open("xb") as output:
            shutil.copyfileobj(source, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).with_name("Hope Is Beyond.mp3")
    )
    options = parser.parse_args()
    render(options.output)
    print(options.output.resolve())
