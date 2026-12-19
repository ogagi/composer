# Escape from Earth

A 60-second instrumental and cinematic first cut. A small ship climbs away from Earth’s upper atmosphere, accelerates past the bright atmospheric rim, then turns far enough back for one last view of home. The music moves from urgency to a quiet release.

| Cue time | Picture | Soundtrack target |
| --- | --- | --- |
| 0:00–0:12 | Low-orbit establishing view and a tight view of the ship | Low pulse, distant piano, and a restrained beat |
| 0:12–0:29 | Throttle rises and the camera follows the climb | Syncopated kick, short strings, and pulsing bass |
| 0:29–0:43 | Exterior view opens to the Earth limb | A brief drop followed by rising harmony |
| 0:43–1:00 | The camera looks back at the receding planet and sunrise | Broad horn and sustained strings, then piano decay |

The score is a fresh Stable Audio 3 Medium render from a text brief. See [render_soundtrack.py](render_soundtrack.py) for the exact prompt and seed. The visual cut follows the preferred *Hope Is Beyond* Eevee workflow. The ship rig is adapted from that project's procedural scene. The planet, land, city lights, sky, and textures are procedural artwork. They represent an imagined Earth from orbit. No model weights are packaged into the video.

## Rerun locally

PowerShell from this folder. Keep the sibling `hope-is-beyond` project and its cinematic Blender scene installed.

```powershell
& 'C:\git\stable-audio-3\.venv\Scripts\python.exe' -B .\render_soundtrack.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' -b --python-exit-code 1 --python .\render_escape.py
```

The audio script protects existing MP3s. The Blender script writes `frames\frame-0001.png` through `frame-1440.png` and saves an editable scene. Encode at 24 fps, composite a 1280 × 720 matte, and mux the 60-second soundtrack.
