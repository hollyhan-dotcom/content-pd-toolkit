# Roadmap

Planned improvements, roughly in order. Suggestions welcome in Issues.

## premiere_sfx
- [x] Tests on the synthetic demo
- [ ] Run the tests in GitHub Actions
- [ ] `--dry-run`: print the cue table (time, file, gain, lane) without writing files
- [ ] Validate `plan.json` with clear errors (missing keys, unknown anchor, cue past the end of the sequence)
- [ ] Accept a CSV cue sheet as well as JSON
- [ ] Windows: build `pathurl` for drive-letter paths (`file://localhost/C:/...`)
- [ ] Sequence end detection when `<duration>` is missing
- [ ] DaVinci Resolve: check that the generated XML imports, document the differences
- [ ] Optional peak/attack alignment for impacts (not only onset and loudest point)

## cardnews_psd
- [ ] Run render + layers in CI with Playwright and compare the manifest to a fixture
- [ ] `--only` filtering for `layers.py` so a single edited card can be rebuilt
- [ ] Gradient and shadow fidelity checks between the HTML render and the PSD output
- [ ] Optional square (1:1) and story (9:16) presets in the demo design

## Docs
- [ ] Short GIF of the Premiere import result
- [ ] Example cue sheet for a 30-second ad
