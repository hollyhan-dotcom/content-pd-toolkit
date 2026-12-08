#!/usr/bin/env python3
"""Build a tiny synthetic demo: a 10 s 30 fps sequence XML, two generated SFX and a plan.json.

    python3 examples/make_demo.py demo
    python3 premiere_sfx_xml.py --xml demo/sequence.xml --plan demo/plan.json \
        --media-dir "$PWD/demo/out" --out demo/out --ref-lufs -18

No real media is used: the sounds are generated noise bursts and tones.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

SR = 48000
XML = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="4">
 <sequence id="sequence-1">
  <name>Demo</name>
  <duration>300</duration>
  <rate><timebase>30</timebase><ntsc>FALSE</ntsc></rate>
  <media>
   <video>
    <track><enabled>TRUE</enabled><locked>FALSE</locked></track>
   </video>
   <audio>
    <track><enabled>TRUE</enabled><locked>FALSE</locked></track>
    <track><enabled>TRUE</enabled><locked>FALSE</locked></track>
   </audio>
  </media>
 </sequence>
</xmeml>
"""


def main(d):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'sequence.xml'), 'w', encoding='utf-8') as fh:
        fh.write(XML)
    t = np.arange(int(0.6 * SR)) / SR
    hit = np.concatenate([np.zeros(int(0.05 * SR)), np.random.default_rng(0).normal(0, 0.5, len(t)) * np.exp(-t * 12)])
    chime = np.concatenate([np.zeros(int(0.12 * SR)), 0.4 * np.sin(2 * np.pi * 1568 * t) * np.exp(-t * 5)])
    sf.write(os.path.join(d, 'hit.wav'), np.stack([hit, hit], 1), SR)
    sf.write(os.path.join(d, 'chime.wav'), np.stack([chime, chime], 1), SR)
    plan = [
        {"id": "E01", "label": "hook", "src": os.path.abspath(os.path.join(d, 'hit.wav')),
         "t": 0.0, "anchor": "onset", "maxlen": 0.5, "rel": -5},
        {"id": "E02", "label": "product name", "src": os.path.abspath(os.path.join(d, 'chime.wav')),
         "t": 4.2, "anchor": "onset", "maxlen": 0.6, "rel": -15},
        {"id": "E03", "label": "CTA", "src": os.path.abspath(os.path.join(d, 'chime.wav')),
         "t": 4.4, "anchor": "onset", "maxlen": 0.6, "rel": -10},
    ]
    with open(os.path.join(d, 'plan.json'), 'w', encoding='utf-8') as fh:
        json.dump(plan, fh, indent=1)
    print('demo written to', d)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'demo')
