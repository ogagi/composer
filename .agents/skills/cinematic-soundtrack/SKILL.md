---
name: cinematic-soundtrack
description: Write, render, or revise original cinematic soundtrack cues for video and game scenes. Use for cue sheets, scoring to picture, Stable Audio 3 prompts, and selecting or revising soundtrack takes.
---

# Cinematic soundtrack

## Score the scene

1. Capture the runtime, point of view, emotional turn, and any fixed edit points. Ask about a missing detail only when it changes the deliverable. For a scene brief without picture, mark proposed timings as targets.
2. Map the score to the scene beats. Use a short cue sheet with time range, on-screen action, and musical change. Place the payoff where the story turns. Use changes in density, register, or silence to make that turn audible. Specify the ending and any decay or loop requirement.
3. Give lead, bass, harmony, and rhythm concrete jobs. Describe one memorable motif and how it develops or changes hands. Choose playing styles and entrances with a purpose. For rhythmic cues, specify the pulse, subdivisions, and the desired syncopation where they affect the scene. Use BPM, meter, and key when they help define the cue.
4. Turn the sheet into a concise prompt in playback order. For a new instrumental Stable Audio 3 cue, lead with the scene and instrumental intent, then describe the opening, escalation, turn, and ending. Make the instruments and their roles explicit. Treat tempo, key, orchestration, and section timing as generation targets. If a beat, motif, or impact must land exactly, author it as a separate stem and align it in the edit.

## Generate and revise

- For a brief or prompt request, return the cue sheet, the model-ready prompt, relevant render settings, and any elements that need placement in the edit. Render audio when requested.
- For a new complete instrumental cue, start with text-to-audio unless the brief calls for an audio reference. Use an aligned stem when the supplied hum, groove, or melody must survive intact. Generative audio-to-audio can change notes and phrasing.
- For local Stable Audio 3 Medium renders, use the repository runners as references for model loading, explicit duration and seed, chunked decoding, and FFmpeg export. Keep the accepted cues intact and use fresh paths for auditions. Record the effective generation settings and any post-processing.
- Audition candidates at similar playback loudness. Judge the cue against the picture when available. Check whether the motif reads, the score leaves room for dialogue or sound effects, the turn lands, and the ending has enough room to decay. Try different seeds to find a performance, then hold the seed and other settings fixed when comparing one prompt revision. Use timecoded listening notes when the user supplies them. Report technical checks separately from listening observations.
- Before handing off a render, check decoding, duration, channels, and signal level. Preserve the selected take with its prompt, seed, checkpoint and inference revisions, and export settings. Test reproducibility in the intended environment before claiming a match.

## Worked references

- [Hope Is Beyond prompt and runner](../../../hope-is-beyond/render.py) stages a sparse felt-piano motif, a cello-led close call, a brief beat drop, and a horn reprise. Use it for a cue with a motif that changes meaning across the scene.
- [Escape from Earth cue sheet](../../../escape-from-earth/README.md) and [prompt](../../../escape-from-earth/render_soundtrack.py) show how a four-part picture edit maps to urgency, a held breath, and a bittersweet release.
