# Composer

Composer is a collection of original cinematic cues and their video edits. It includes finished audio, render scripts, and editable Blender scenes. The scores were generated locally with Stable Audio 3 Medium.

| Cue | Scene and score | Files |
| --- | --- | --- |
| **Hope Is Beyond** · 75 seconds | A small ship crosses an asteroid belt. A felt-piano motif gives way to a close call scored with cello and metallic percussion, then returns in French horn. | [MP3](hope-is-beyond/Hope%20Is%20Beyond.mp3) · [Cinematic cut](hope-is-beyond/video/cinematic/Hope%20Is%20Beyond%20-%20Cinematic.mp4) · [Project notes](hope-is-beyond/README.md) |
| **Escape from Earth** · 60 seconds | An urgent climb opens into a quiet look back at Earth, with syncopated drums giving way to horn, strings, and a final piano decay. | [MP3](escape-from-earth/Escape%20from%20Earth.mp3) · [Video](escape-from-earth/Escape%20from%20Earth.mp4) · [Project notes](escape-from-earth/README.md) |

## Make a soundtrack

Open this repository in Codex and invoke [`$cinematic-soundtrack`](.agents/skills/cinematic-soundtrack/SKILL.md). The skill turns a scene, rough cut, or edit map into a cue sheet and generation prompt. Include any timing, instrumentation, or mix requirements that must survive into the final edit.

> $cinematic-soundtrack Write a 60-second instrumental for a ship leaving Earth. Build urgency through the climb, pull the drums out when the ship clears the atmosphere, then let a single melody carry the last look back. End with a piano decay. Give me a cue sheet and a Stable Audio 3 Medium prompt.

Start with the scene's emotional turn and give the lead, bass, rhythm, and harmony distinct jobs. Audition the cue against picture. When a motif or impact needs to land on a specific frame, place an authored stem in the edit. [Blind Test 01](Blind%20Soundtrack%20Test%2001.md) builds tension by adding layers. [Blind Test 02](Blind%20Soundtrack%20Test%2002.md) builds it by shortening the gaps between phrases.

## Render a take locally

The two audio runners expect a CUDA-enabled Stable Audio 3 Python environment, the Medium checkpoint in the local Hugging Face cache, and FFmpeg on `PATH`. Run the examples from the repository root in PowerShell using the Python executable from your environment. Each command writes a new audition file.

```powershell
& 'C:\git\stable-audio-3\.venv\Scripts\python.exe' .\hope-is-beyond\render.py --output "$env:TEMP\hope-is-beyond-audition.mp3"
& 'C:\git\stable-audio-3\.venv\Scripts\python.exe' .\escape-from-earth\render_soundtrack.py --output "$env:TEMP\escape-from-earth-audition.mp3"
```

See the [Hope Is Beyond video notes](hope-is-beyond/video/README.md) and [Escape from Earth project notes](escape-from-earth/README.md) for the picture workflows. Generated frame sequences can be rebuilt from the scenes and render scripts.
