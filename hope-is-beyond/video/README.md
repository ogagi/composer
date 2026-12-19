# Hope Is Beyond music video

Eight Wan 2.2 5B shots render locally through ComfyUI. Cuts land at 0, 8, 16, 25, 34, 45, 55, and 65 seconds. The soundtrack is the sibling project’s 75-second MP3. Shots render at 640 × 352 and are slowed to fit the cut before export at 1280 × 720.

Start ComfyUI from PowerShell.

```powershell
Set-Location C:\git\ComfyUI
& .\.venv\Scripts\python.exe -u main.py --listen 127.0.0.1 --port 8188 --disable-all-custom-nodes --disable-metadata --extra-model-paths-config C:\git\soundtrack\hope-is-beyond\video\model_paths.yaml
```

In a second PowerShell window, run the saved storyboard. The script resumes from shot files in the local ComfyUI output folder and refuses to overwrite the final video.

```powershell
Set-Location C:\git\soundtrack\hope-is-beyond\video
& C:\git\ComfyUI\.venv\Scripts\python.exe -u -B render_video.py
```

## Asteroid Slalom revision

`render_slalom.py` keeps the 75-second soundtrack and reuses selected shots from the first cut. The middle runs through four closer avoidance shots from 0:16 to 0:45. New shots use 113 frames at 20 fps. The edit stretches them to fit and interpolates motion within each shot before exporting at 24 fps.

With the same local ComfyUI server running, use PowerShell from this folder.

```powershell
& C:\git\ComfyUI\.venv\Scripts\python.exe -u -B render_slalom.py
```

## Approved visual reference

The **Cinematic cut** in [cinematic](cinematic) is the preferred look. The later Cycles proof was a comparison. Retain the composition and motion of the Eevee cut as the baseline for new clips.

| Technique | Result |
| --- | --- |
| Wan 2.2 text-to-video | Painterly atmosphere and some useful references. Independent generations produced inconsistent geometry, flight paths, and exposure across shots. |
| Slowed shots with motion interpolation | Reduced repeated frames. Interpolation did not repair changing geometry or implausible flight paths. |
| Native Blender animation | The ship and rocks retain their shape. A continuous route, eased throttle, bank from the current direction, and camera-clearance checks make the avoidance sequence readable. |
| Cinematic Eevee edit | Wide establishing shots, pilot-eye motion, side-tracking views, and a restrained final pullback improved scale and clarity. Use 24 rendered frames per second, directional light, and shadow detail. |
| Cycles proof | Procedural nozzle and rock detail benefited from path-traced shading. The user preferred the earlier Eevee cut. Use short matched shots to test expensive changes before a full render. |

## Reuse on the next clip

- Start with the music arc and cut points. Render every frame from one continuous scene, keyframe the camera separately, and check for camera and ship collisions.
- Design the scene so close and distant objects remain readable. Use highlight direction, depth, and foreground parallax to show speed. Preserve a clear visual payoff at the end.
- Save the editable scene and generating script. Treat earlier renders as references. The preferred cut keeps all geometry, materials, and sky procedural. It contains no Wan footage, downloaded models, or stock textures.
- Inspect key frames and run a full decode, frame count, duration check, and a near-black check inside the matte. The remote phone viewer failed on a roughly 24 MB file. Keep a separate H.264/AAC fast-start version near 4–5 MB.
