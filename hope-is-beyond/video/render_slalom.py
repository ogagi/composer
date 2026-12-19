"""Revised Hope Is Beyond cut with a readable asteroid slalom and smoother motion."""

import argparse
import json
from pathlib import Path
import subprocess

from render_video import COMFY, FFMPEG, ROOT, SHIP, graph, render_shot

# Each entry gives a render ID, its time on the soundtrack, and its shot direction.
CUT = [
    (21, 8, "Wide tracking reveal. The graphite spacecraft crosses a field of sunlit charcoal boulders and heads toward a denser belt. Strong amber edge lighting and cool blue bounce light make the rocks and ship easy to read. Deep blue star field."),
    (12, 8, None),
    (23, 7, "Forward cockpit perspective moving quickly through a dense field of small and medium boulders at several depths. Several rocks stream past the sides while a larger rock crosses the flight path. The pilot makes a decisive smooth left bank around it. Pale amber sunlight clearly lights the rocks. Restrained amber instrument reflections."),
    (24, 7, "Close rear chase camera locked behind the spacecraft. Several small boulders rush by at the edges of frame. A medium angular boulder rolls into the flight path from the left. The ship banks hard to the right around it, straightens and continues. Blue planet bounce light and honey-colored sunlight make the obstacles readable."),
    (25, 7, "Forward flight through scattered small and medium asteroids, wide view with clear depth and forward parallax. Two nearby boulders sweep across opposite sides, and the spacecraft threads the moving gap in a smooth left-right slalom. Strong amber edge light outlines each near miss, a blue star field behind the rocks."),
    (26, 8, "A close rear three-quarter tracking view. The spacecraft dips beneath a medium rotating asteroid, narrowly misses a smaller rock and climbs into a broad wedge of golden sunlight. Small debris drifts by far below. The ship and its flight path are clearly visible throughout."),
    (6, 10, None),
    (27, 10, "Quiet wide side profile of the spacecraft gliding toward a sunlit blue planetary crescent, warm gold light revealing detail on its graphite hull. A few small distant fragments drift behind, with open space in front of the ship. Slow stable camera and gentle movement."),
    (18, 10, None),
]

# Cached versions have 81 frames at 16 fps. New shots use 113 frames at 20 fps.
PAINTERLY = (
    "Painterly cinematic hard science fiction, tactile brushlike texture and believable scale, "
    "warm amber sunlight against desaturated blue shadows, readable midtones, no crushed black, "
    "clear foreground, original spacecraft design, stable temporal coherence. "
)


def motion_graph(index, direction):
    """Use a denser frame sequence and clear lighting for the new shots."""
    nodes = graph(index, direction)
    nodes["4"]["inputs"]["text"] = PAINTERLY + SHIP + " " + direction
    nodes["6"]["inputs"]["length"] = 113
    nodes["8"]["inputs"]["steps"] = 18
    nodes["10"]["inputs"]["fps"] = 20.0
    return nodes


def source_clip(index, direction):
    """Render a new shot or resolve a previously reviewed source clip."""
    if direction is not None:
        return render_shot(index, direction, graph_factory=motion_graph)
    folder = COMFY / "output" / "hope-is-beyond"
    paths = sorted(folder.glob(f"shot-{index:02}_*.mp4"))
    if not paths:
        raise FileNotFoundError(f"Missing source shot {index} in {folder}")
    return paths[-1]


def assemble(clips, output):
    """Interpolate each shot independently, then cut and mux the unchanged cue."""
    soundtrack = ROOT.parent / "Hope Is Beyond.mp3"
    command = [str(FFMPEG), "-nostdin", "-n", "-v", "error"]
    for clip in clips:
        command.extend(["-i", str(clip)])
    command.extend(["-i", str(soundtrack)])
    filters = []
    labels = []
    for i, (index, seconds, direction) in enumerate(CUT):
        source_seconds = 113 / 20 if direction is not None else 81 / 16
        grade = (
            "curves=all='0/0 0.03/0.08 0.12/0.24 0.45/0.61 1/1',"
            if index in (6, 12, 21, 23, 24, 26)
            else ""
        )
        if index == 25:
            grade = "curves=all='0/0 0.025/0.13 0.12/0.30 0.45/0.66 1/1',"
        label = f"[v{i}]"
        filters.append(
            f"[{i}:v]setpts={seconds / source_seconds}*(PTS-STARTPTS),"
            "tpad=stop_mode=clone:stop_duration=0.6,"
            "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
            f"{grade}scale=1280:704:flags=lanczos,pad=1280:720:0:8,setsar=1,"
            f"trim=duration={seconds},setpts=PTS-STARTPTS{label}"
        )
        labels.append(label)
    filters.append("".join(labels) + f"concat=n={len(clips)}:v=1:a=0[video]")
    command.extend([
        "-filter_complex_threads", "4", "-filter_complex", ";".join(filters),
        "-map", "[video]", "-map", f"{len(clips)}:a", "-c:v", "libx264",
        "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-b:a", "256k", "-t", "75", "-movflags", "+faststart", str(output),
    ])
    print("Interpolating and assembling the nine-shot edit.", flush=True)
    subprocess.run(command, check=True)
    subprocess.run(
        [str(FFMPEG), "-nostdin", "-v", "error", "-i", str(output), "-f", "null", "-"],
        check=True,
    )
    info = subprocess.check_output([
        str(FFMPEG.with_name("ffprobe.exe")), "-v", "error", "-show_streams",
        "-of", "json", str(output),
    ])
    video, audio = json.loads(info)["streams"]
    assert (video["width"], video["height"], video["avg_frame_rate"]) == (1280, 720, "24/1")
    assert abs(float(video["duration"]) - 75) < 0.05
    assert abs(float(audio["duration"]) - 75) < 0.05


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "Hope Is Beyond - Asteroid Slalom.mp4")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    assert sum(seconds for _, seconds, _ in CUT) == 75
    clips = [source_clip(index, direction) for index, _, direction in CUT]
    assemble(clips, args.output)
    print(args.output, flush=True)

