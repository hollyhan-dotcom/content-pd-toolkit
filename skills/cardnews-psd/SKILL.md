---
name: cardnews-psd
description: Make social carousel cards (e.g. Instagram 4:5) as HTML/CSS in a chosen reference style and deliver layered PSDs with editable text plus PNGs. Use for "make card news / carousel", "give me Photoshop files".
---

# Carousel cards -> layered PSD + PNG

Scripts live in `cardnews_psd/` of this repository.

1. **Copy**: write the script from facts the user provides (product docs, notes). Flag claims that
   advertising rules in the user's market may not allow (guaranteed effects, medical wording).
   Default flow for 9 cards: hook -> problems -> reframe -> product -> points -> comparison + CTA.
2. **Reference analysis**: for each reference style note photo placement, text position, devices
   (labels, boxes, chips, icons), logo position and colours. Borrow the layout grammar only, never the
   reference brand's logo or copy.
3. **Design module**: write `W, H, BASE, C, STYLES` (see `examples/demo_design.py`). Render with
   `render.py` and show the contact sheet.
4. **Right after the first layout, always ask for** the real photo folder and the real logo files
   (black/white PNG). Never ship a typed imitation of a logo.
5. **PSD**: `layers.py` -> `mkjsx.py` -> run `make_psd.jsx` in Photoshop (File > Scripts > Browse…).
   Keep working paths ASCII-only; non-ASCII paths are hard to type into the open dialog.
6. Deliver both PSD and PNG, and regenerate both after every change.
