# content-pd-toolkit

Small, scriptable tools for short-form video and social-card production, written by a working
ad/content producer. Two independent parts:

| Part | What it does |
|---|---|
| [`premiere_sfx/`](premiere_sfx) | Adds sound effects to a **finished Adobe Premiere Pro sequence** through FCP7 XML: trims each sound to its onset, bakes loudness into versioned WAVs, writes a new XML on empty track pairs, plus a stem and a preview. Also catalogues a sound-effects folder by *listening* to it and lets you search it in plain English. |
| [`cardnews_psd/`](cardnews_psd) | Turns HTML/CSS card designs (e.g. a 4:5 Instagram carousel) into **layered Photoshop files** with real, editable text layers, plus PNGs. |

Each folder also has a matching [Claude Code skill](skills) so an agent can drive the workflow.

한국어 설명은 [README.ko.md](README.ko.md)에 있습니다.

---

## premiere_sfx

### Why
Placing 15–30 small cues per short-form ad by hand is slow, and Premiere has a few traps when you
generate XML for it. This tool encodes the fixes:

* **Gain is baked into the WAV, never added as a Gain filter.** Imported clips with a negative Gain
  filter played back silent in the timeline (fine in the Source monitor).
* **Every version gets new file names and a new folder** (`E01_hook_v2.wav`). Re-using a name makes
  Premiere play a stale cached file.
* **Cues land on the frame, not before it.** The source is cut at its onset so sound starts on the first
  sample (leading silence > 10 ms is reported). Whooshes can align their loudest point instead.
* 16-bit / 48 kHz stereo, L/R clips linked on an **empty stereo track pair**; original tracks are never
  touched. Overlapping cues get an extra track pair automatically.
* `pathurl` is NFD-normalised and percent-encoded, as macOS file names require.

### Requirements
`ffmpeg` on PATH, Python 3.9+, `pip install numpy soundfile lxml`.
For the catalogue/search scripts: Python 3.10+ and
`pip install "earshot[listen] @ git+https://github.com/Leonxlnx/earshot"` (MIT; the PyPI package named
`earshot` is a different project; the first run downloads about 1.1 GB of CLAP/AST models).

### Quick start (synthetic demo, no media needed)
```bash
cd premiere_sfx
python3 examples/make_demo.py demo
python3 premiere_sfx_xml.py --xml demo/sequence.xml --plan demo/plan.json \
    --media-dir "$PWD/demo/out" --out demo/out --ref-lufs -18
```
Output: `E01_hook_v1.wav …`, `sfx_v1.xml`, `sfx_stem_v1.wav`, `plan_v1.json`
(and `preview_v1.mp4` when you pass `--video`).

### Real use
1. In Premiere: *File › Export › Final Cut Pro XML* for the finished sequence; also export the edit as MP4.
2. Write a cue plan (`plan.json`):
   ```json
   [{"id": "E01", "label": "hook", "src": "/path/impact.wav", "t": 0.0, "anchor": "onset", "maxlen": 0.5, "rel": -5},
    {"id": "E02", "label": "transition", "src": "/path/whoosh.wav", "t": 3.37, "anchor": "peak", "maxlen": 0.8, "rel": -10}]
   ```
   `rel` is loudness in LU relative to the narration (soft −15, normal −10, accent −5, max −3).
3. Run with `--video edit.mp4` (reference loudness and preview) and `--media-dir` set to the absolute
   folder where the WAVs will sit on the editing machine. Copy the output folder there, then import the XML.
4. Revisions: bump `--version v2` and use a new folder. Keep old versions.

Add `--dry-run` to check the plan first: it prints each cue's time, frame, length, gain, track pair and
file name, and writes nothing (`--media-dir` and `--out` are not needed).

`--disable V3:426` turns off (does not delete) a video clip, e.g. a regular subtitle that collides with
a big emphasis caption.

### Find sounds by describing them
```bash
python3 sfx_catalog.py ~/SFX ./sfx_index --flag-rules examples/flag_rules.example.json
python3 pick_sfx.py ./sfx_index "a soft cloth landing on a table" "a bright magical sparkle" --safe
```
`sfx_catalog.csv` lists category, what is heard, duration, LUFS, peak, attack and brightness.
`--flag-rules` marks files you must not use in commercial work (unknown origin, uncleared stock,
profanity); `--safe` skips them. **You are responsible for the licences of your own sound library.**

### Tested
`pytest tests` runs `premiere_sfx_xml.py` end-to-end on the synthetic demo (WAV format, onset within 10 ms, every `pathurl` resolves, no Gain filter, overlapping cues get a new track pair, `--dry-run` matches the real run and writes nothing) and unit-tests the Photoshop text-run builder.
The same XML structure was imported into Premiere Pro on macOS in real projects. The catalogue/search
scripts depend on earshot models and were run on a private library, not in CI.

---

## cardnews_psd

Design cards in HTML/CSS (fast to iterate, easy for an agent to write), then hand a designer real PSDs.

```bash
pip install playwright pillow && playwright install chromium   # or set CHROME_PATH to an installed Chrome
cd cardnews_psd
python3 render.py examples/demo_design.py --out out/png          # PNGs + contact_sheet.jpg
python3 layers.py examples/demo_design.py --out out/psd_src       # per-element PNG layers + text specs
python3 mkjsx.py out/psd_src --font-prefix Pretendard-            # writes out/psd_src/make_psd.jsx
```
In Photoshop: *File › Scripts › Browse…* and pick `make_psd.jsx`. It writes `out/PSD/<style>/*.psd` and
`out/PNG/<style>/*.png`, and `log.txt` with any errors.

How it works:
* every direct child of the card root `<div class="c">` is captured as its own transparent PNG layer
  (children of a `.grid` collage become one layer each), with all text hidden;
* every text block is measured per character in the browser (line breaks, baseline, size, weight, colour,
  tracking, alignment) and rebuilt in Photoshop as **one editable text layer with style runs**;
* emoji become text in an emoji font (`--emoji-font`, default `AppleColorEmoji`), not pasted pixels;
* elements marked `data-keep` (e.g. a logotype) stay as pixels.

A design module defines `W`, `H`, `BASE` (CSS; name your main font family `P`), `C` (content) and
`STYLES` (functions returning `css, html`). See [`examples/demo_design.py`](cardnews_psd/examples/demo_design.py).
Fonts used in the PSD must be installed where Photoshop runs. The demo is set up for
[Pretendard](https://github.com/orioncactus/pretendard) (SIL OFL), but any font works.

Tested: render → layers → jsx on the demo with Chrome on macOS. The generated ExtendScript was used in
Photoshop (macOS) on real projects; the demo `.jsx` itself has not been run in CI.

---

## Contributing
Issues and PRs welcome, especially: other NLEs (DaVinci Resolve / FCPX XML), Windows paths,
non-Latin font handling in Photoshop. Please never include sound files, footage or brand assets
in issues or PRs.

## License
MIT. See [LICENSE](LICENSE). Third-party tools keep their own licences (earshot: MIT; its models: see
their model cards; Pretendard: SIL OFL 1.1).
