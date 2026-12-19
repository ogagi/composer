"""Render the Escape from Earth cue with the local Stable Audio 3 environment."""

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

DURATION = 60
SEED = 43172
PROMPT = 'TrackType: Music, VocalType: Instrumental. Original cinematic score for a small spaceship leaving Earth. 112 BPM, 4/4, E minor opening into G major. At first a low analog engine pulse, a single faraway felt piano figure and a dry sparse kick. The ship commits to the climb: build syncopated electronic drums, pulsing analog bass and urgent short cello strokes. Pull the drums out briefly as the ship clears the atmosphere. Open into an expansive, bittersweet melody led by French horn and supported by sustained strings and warm analog pads. The original piano figure returns as the planet disappears into distance. Suspense, resolve, and the ache of leaving home. Instrumental only, cinematic dynamics and a quiet final decay.'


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
        raise RuntimeError("Expected a finite 60-second stereo render.")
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
                "-metadata", "title=Escape from Earth", str(mp3),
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
        "--output", type=Path, default=Path(__file__).with_name("Escape from Earth.mp3")
    )
    options = parser.parse_args()
    render(options.output)
    print(options.output.resolve())
