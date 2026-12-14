---
name: premiere-sfx
description: Add sound effects to a finished Premiere Pro sequence via FCP7 XML (cue table -> trimmed, loudness-baked WAVs -> new XML + stem + preview). Use for "add SFX to my sequence" requests.
---

# Add sound effects to a finished Premiere sequence

Scripts live in `premiere_sfx/` of this repository. Ask before installing anything.

## Once per library
1. Ask where the user's sound-effects folder is.
2. `python3 sfx_catalog.py <sfx folder> <index folder> [--flag-rules rules.json]`.
   Ask the user which sources are licensed for their use (commercial ads need cleared sources);
   put the rest in the flag rules. Never guess a licence.

## Per sequence
1. Get the edit as MP4 and the sequence as Final Cut Pro XML.
2. Analyse: cuts and caption tracks from the XML, one frame per cut (8 fps for fast action),
   word timings from a transcript, overall loudness with ffmpeg ebur128.
3. Pick candidates with `pick_sfx.py <index> "<English scene description>" --safe --exclude <used>`.
   Rephrase the description when results miss.
4. Write `plan.json` (format in `premiere_sfx_xml.py` docstring) and run
   `premiere_sfx_xml.py --xml … --plan … --video edit.mp4 --media-dir "<abs folder on the editing machine>/v1" --out ./out/v1 --version v1`.
   Run it with `--dry-run` first to check times, gains and tracks without writing files.
5. Report a **time | scene | sound | intent** table and the preview first. Take changes by cue id.
6. Each revision: new `--version` and a new folder. Never overwrite or delete earlier versions.

## Defaults that worked (adjust per brand)
- A hook sound at 0 s and a closing sound on the CTA. Different sound for every transition; one or
  two big impacts per video at most. Repeating the same sound is only for repeated actions, and ask first.
- Align sound onset to the cut or caption frame; whooshes align their peak.
- Levels relative to narration: soft −15 LU, normal −10, accent −5, max −3. Keep the master peak below −1 dBFS.
- If a regular caption collides with an emphasis caption, disable the regular one (`--disable`).
- If nothing is heard in Premiere: solo the SFX tracks, check meters and the source waveform; as a
  fallback place the stem WAV at 00:00 on an empty track.
