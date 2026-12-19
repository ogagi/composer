"""Generate and edit the Hope Is Beyond music video using a local ComfyUI server."""

import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
COMFY = Path(r"C:\git\ComfyUI")
SERVER = "http://127.0.0.1:8188"
FFMPEG = Path(r"C:\Users\User\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin\ffmpeg.exe")
SHIP = "Small original spacecraft with a graphite wedge hull, paired cyan ion engines and one amber navigation lamp."
STYLE = "Cinematic photoreal hard sci-fi, realistic vacuum lighting, tactile basalt craters, crisp silhouettes, readable foreground detail, stable coherent motion."
SHOTS = [
    (8, "Extreme wide establishing shot. " + SHIP + " Slowly approaches a dense asteroid belt around a distant blue planet. Huge foreground rocks drift gently across the frame."),
    (8, "Medium-wide rear three-quarter tracking shot, spacecraft centered and filling a third of the frame. " + SHIP + " Fly past the sunlit face of a cratered asteroid toward the gap ahead. Strong cream sunlight on the top of the hull, blue bounce light on rock, exposure retains distinct spacecraft and terrain detail."),
    (9, "Forward cockpit point of view through a frameless window. Unreadable dim amber instruments along the bottom. The ship banks left around an immense cratered cliff, fragments slide past the canopy. No people."),
    (9, "Fast lateral tracking shot, spacecraft centered. " + SHIP + " Banks around a gray asteroid with strong sunlight across its textured surface. Passing rock fills the foreground and the ship remains clearly visible against a luminous blue planetary background. Clear parallax and readable detail."),
    (11, "Tense shadowed close pass. " + SHIP + " Slips between two looming rock walls, blue engines barely visible in the cold dark, then a pinpoint of golden sunlight appears in the gap ahead."),
    (10, "Camera follows behind as the ship clears the final asteroid. " + SHIP + " The rock face slides out of view into golden dawn and a vast clear star field, quiet and expansive."),
    (10, "Wide side profile in open space. " + SHIP + " Glides toward the bright crescent of a blue planet, amber sunrise grazing the hull, sparse distant rocks drifting behind."),
    (10, "Bright golden sunrise over a vivid blue planet fills the lower half of the frame, with sunlit white cloud bands clearly visible. " + SHIP + " The ship is small but fully visible in the center, gliding steadily away from the camera into the illuminated horizon. Clear warm rim light, an uplifting reveal, no foreground obstruction."),
]
NEGATIVE = "text, labels, subtitles, logo, watermark, distorted craft, morphing, duplicate ships, shaky camera, cartoon, blurry, crash, explosion"


def api(path, payload=None):
    """Send a JSON request to the local ComfyUI server."""
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(SERVER + path, data=body, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=35) as response:
        return json.load(response)


def graph(index, description):
    """Build a Wan 2.2 text-to-video graph for one shot."""
    def node(class_type, **inputs):
        return {"class_type": class_type, "inputs": inputs}

    style = STYLE if index in (12, 14, 18) else STYLE.replace('tactile basalt craters, crisp silhouettes, readable foreground detail', 'deep blacks, tactile basalt craters, crisp silhouettes, restrained contrast')
    return {
        "1": node("UNETLoader", unet_name="wan2.2_ti2v_5B_fp16.safetensors", weight_dtype="default"),
        "2": node("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default"),
        "3": node("VAELoader", vae_name="wan2.2_vae.safetensors"),
        "4": node("CLIPTextEncode", text=style + " " + description, clip=["2", 0]),
        "5": node("CLIPTextEncode", text=NEGATIVE, clip=["2", 0]),
        "6": node("Wan22ImageToVideoLatent", vae=["3", 0], width=640, height=352, length=81, batch_size=1),
        "7": node("ModelSamplingSD3", model=["1", 0], shift=8.0),
        "8": node("KSampler", model=["7", 0], seed=72019 + index, steps=16, cfg=5.0,
                  sampler_name="euler", scheduler="simple", positive=["4", 0],
                  negative=["5", 0], latent_image=["6", 0], denoise=1.0),
        "9": node("VAEDecode", samples=["8", 0], vae=["3", 0]),
        "10": node("CreateVideo", images=["9", 0], fps=16.0),
        "11": node("SaveVideo", video=["10", 0], filename_prefix=f"hope-is-beyond/shot-{index:02}", format="mp4"),
    }


def render_shot(index, description, graph_factory=graph):
    """Queue a shot and return the verified file when the job finishes."""
    prefix = f"shot-{index:02}_"
    existing = sorted((COMFY / "output" / "hope-is-beyond").glob(prefix + "*.mp4"))
    if existing:
        return existing[-1]
    prompt_id = api("/prompt", {"prompt": graph_factory(index, description)})["prompt_id"]
    print(f"Generating shot {index} ({prompt_id})", flush=True)
    deadline = time.monotonic() + 1800
    while time.monotonic() < deadline:
        entry = api("/history/" + prompt_id).get(prompt_id)
        if entry:
            if entry["status"]["status_str"] != "success":
                raise RuntimeError(entry["status"]["messages"])
            for items in entry["outputs"]["11"].values():
                for item in items:
                    path = COMFY / "output" / item["subfolder"] / item["filename"]
                    if path.is_file():
                        print(f"Finished shot {index}: {path}", flush=True)
                        return path
            raise RuntimeError(f"No video file for shot {index}.")
        time.sleep(4)
    raise TimeoutError(f"Shot {index} exceeded 30 minutes.")


def edit(clips):
    """Fit each shot to its cue interval and mux the soundtrack."""
    audio = ROOT.parent / "Hope Is Beyond.mp3"
    output = ROOT / "Hope Is Beyond - Final Cut.mp4"
    command = [str(FFMPEG), "-nostdin", "-n", "-v", "error"]
    for clip in clips:
        command.extend(["-i", str(clip)])
    command.extend(["-i", str(audio)])
    filters = []
    labels = []
    for i, (seconds, _) in enumerate(SHOTS):
        label = f"[v{i}]"
        grade = "curves=all='0/0 0.03/0.10 0.12/0.26 0.45/0.65 1/1'," if i in (0, 2, 4) else ""
        filters.append(
            f"[{i}:v]setpts={seconds / 5.0625}*(PTS-STARTPTS),fps=24,"
            f"{grade}scale=1280:704:flags=lanczos,pad=1280:720:0:8,setsar=1,"
            f"tpad=stop_mode=clone:stop_duration=1,trim=duration={seconds}{label}"
        )
        labels.append(label)
    filters.append("".join(labels) + f"concat=n={len(clips)}:v=1:a=0[video]")
    command.extend([
        "-filter_complex", ";".join(filters), "-map", "[video]", "-map", f"{len(clips)}:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-t", "75", "-movflags", "+faststart", str(output),
    ])
    subprocess.run(command, check=True)
    subprocess.run([str(FFMPEG), "-nostdin", "-v", "error", "-i", str(output), "-f", "null", "-"], check=True)
    print(output, flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-shot", action="store_true")
    options = parser.parse_args()
    if options.test_shot:
        render_shot(1, SHOTS[0][1])
    else:
        edit([render_shot(index + 10 if index in (2, 4, 8) else index, description) for index, (_, description) in enumerate(SHOTS, start=1)])




