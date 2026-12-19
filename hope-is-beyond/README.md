# Hope Is Beyond

A 75-second instrumental cue for a spaceship crossing an asteroid belt. The arrangement moves from sparse felt piano and a low engine pulse, through a close call scored with cello and metallic percussion, to a release led by French horn and warm strings. Section timings and the shift from D minor to F major were prompt targets.

## Reproduce the render

Use PowerShell from `C:\git\soundtrack`. The existing Stable Audio virtual environment supplies CUDA PyTorch and the model code. The Medium checkpoint is loaded from the local Hugging Face cache, and FFmpeg must be on PATH.

```powershell
& 'C:\git\stable-audio-3\.venv\Scripts\python.exe' '.\hope-is-beyond\render.py'
```

The script writes `Hope Is Beyond.mp3` next to itself. Use `--output` with a different filename for another render.

## Render settings

- Stable Audio 3 Medium, checkpoint revision `d4d3579395a8ac0df4ab13b5b1d7138ce7290f81`
- Inference code revision `4007b6f2987bcb760626c2b4ae3e3541753984e9`
- RTX 5060 Ti, PyTorch 2.7.1 with CUDA 12.8, seed 72019, eight default diffusion steps, chunked decoding
- Stereo at 44.1 kHz, peak scaled to 0.89, MP3 at 320 kbps
- The complete generation prompt is in [render.py](render.py)
- Original approved take is in the local OneDrive folder at `C:\Users\User\OneDrive\Hope Is Beyond.mp3`

## Lessons from the soundtrack tests

- For a complete instrumental cue, specify the scene and an emotional turn, then assign concrete roles to the lead, bass, rhythm, and harmony. Keep enough room in the prompt for the model to develop the motif.
- The dry text-to-audio brief for this cue worked better for the listener than the earlier attempts to transform a hum into a band or synth performance. Effects can preserve the take. Generative audio-to-audio can change notes and phrasing. When a rhythm or motif must land exactly, author it as a separate guide stem and keep it aligned in the final mix.
- Aim emotional transitions at edit points. Treat the requested timing, tempo, key changes, and instruments as prompt targets until checked by listening.
- Keep the accepted MP3 with its prompt, checkpoint revision, seed, and export settings. The saved script reproduced this cue byte-for-byte on the same machine.

## Audio provenance

The cue was generated locally from the authored text prompt using Stable Audio 3 Medium. The render used no reference audio, samples, or voice recording. A game cutscene can ship the pre-rendered result as audio. Commercial use of the model carries registration and revenue terms. If publishing on Steam, disclose AI-created audio that ships with the game under pre-generated AI content. See the [checkpoint license](https://huggingface.co/stabilityai/stable-audio-3-medium/blob/d4d3579395a8ac0df4ab13b5b1d7138ce7290f81/LICENSE.md) and [Steamworks Content Survey](https://partner.steamgames.com/doc/gettingstarted/contentsurvey).
