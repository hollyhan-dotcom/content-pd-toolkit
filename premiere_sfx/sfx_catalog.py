#!/usr/bin/env python3
"""Listen to every file in a sound-effects folder and build a catalogue + search index.

Uses earshot (MIT, https://github.com/Leonxlnx/earshot) to tag each sound with
AudioSet / CLAP and measure loudness, peak, attack and brightness.

Usage:   python3 sfx_catalog.py <sfx folder> <output folder> [--flag-rules rules.json]
Output:  sfx_catalog.csv   human-readable list
         sfx_pool.json     search pool (0.08-8 s, music beds excluded)
         sfx_pool_emb.npy  CLAP embeddings for pick_sfx.py
Install: pip install "earshot[listen] @ git+https://github.com/Leonxlnx/earshot"
         (the name `earshot` on PyPI is a different project; the first run downloads ~1.1 GB of models)

--flag-rules: JSON list of [regex, reason] pairs matched against file names. Matching files get a
"flag" column and pick_sfx.py --safe skips them. Use it to keep unlicensed or unsuitable sounds
(profanity, unknown origin, stock packs you have not cleared) out of commercial work.
"""
import argparse
import csv
import json
import os
import re
import unicodedata

import numpy as np

AUDIO = ('.wav', '.mp3', '.aac', '.m4a', '.aif', '.aiff', '.flac', '.ogg', '.mp4', '.mov')
CATEGORY = {'transitions': 'transition/whoosh', 'impacts': 'impact', 'ui': 'ui/notification',
            'keyboard': 'typing/click', 'foley': 'foley', 'water': 'water', 'nature': 'nature',
            'chimes': 'chime/sparkle', 'ambience': 'ambience', 'everyday': 'everyday object',
            'voice': 'voice/reaction', 'instruments': 'music sting', 'music_genre': 'music sting',
            'music_mood': 'music sting'}
# Example defaults. Replace with your own team's licence rules.
DEFAULT_FLAGS = [
    [r'fuck|shit', 'profanity'],
    [r'^\d{5,}__', 'Freesound: check licence'],
]


def nfc(s):
    return unicodedata.normalize('NFC', s)  # macOS file names are NFD


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('out')
    ap.add_argument('--flag-rules', help='JSON list of [regex, reason]')
    a = ap.parse_args()

    from earshot.describe import describe  # imported late so --help works without earshot
    from earshot.models import clap

    rules = DEFAULT_FLAGS
    if a.flag_rules:
        with open(a.flag_rules, encoding='utf-8') as fh:
            rules = json.load(fh)
    os.makedirs(a.out, exist_ok=True)
    files = sorted(os.path.join(d, f) for d, _, fs in os.walk(a.root) for f in fs
                   if f.lower().endswith(AUDIO) and not f.startswith('.'))
    rows, pool = [], []
    for i, p in enumerate(files):
        rel = nfc(os.path.relpath(p, a.root))
        name = os.path.splitext(os.path.basename(rel))[0]
        try:
            r = describe(p, top=5)
        except Exception as e:  # keep going; report the failure in the CSV
            rows.append([rel, name, 'analysis failed', '', '', '', '', '', '', repr(e)])
            continue
        m = r['measurements']
        tt = r.get('top_tags') or []
        aset = {x['label']: x['p'] for x in r.get('audioset') or []}
        cat = CATEGORY.get(tt[0]['category'], 'other') if tt else 'other'
        if aset.get('Music', 0) > 0.6 and m['duration'] >= 20:
            cat = 'music bed (BGM)'
        elif aset.get('Music', 0) > 0.6:
            cat = 'music sting'
        if aset.get('Speech', 0) > 0.5:
            cat = 'voice/reaction'
        flag = ' / '.join(sorted({why for pat, why in rules if re.search(pat, name, re.I)}))
        rows.append([rel, name, cat, ', '.join(t['term'] for t in tt[:3]), f"{m['duration']:.2f}",
                     m.get('lufs', ''), m.get('true_peak_dbtp', ''), m.get('attack_ms', ''),
                     m.get('brightness_hz', ''), flag])
        if 0.08 <= m['duration'] <= 8 and cat != 'music bed (BGM)':
            pool.append(dict(path=p, rel=rel, name=name, dur=m['duration'], cat=cat, flag=flag,
                             top=[t['term'] for t in tt[:3]]))
        print(f'{i + 1}/{len(files)} {rel} -> {cat}', flush=True)

    with open(os.path.join(a.out, 'sfx_catalog.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['path', 'name', 'category', 'heard (top 3)', 'duration_s', 'loudness_lufs',
                    'true_peak_dbtp', 'attack_ms', 'brightness_hz', 'flag'])
        w.writerows(sorted(rows, key=lambda r: (r[2], r[0])))
    emb = np.asarray(clap.get().embed_files([p['path'] for p in pool]))
    np.save(os.path.join(a.out, 'sfx_pool_emb.npy'), emb)
    with open(os.path.join(a.out, 'sfx_pool.json'), 'w', encoding='utf-8') as fh:
        json.dump(pool, fh, ensure_ascii=False, indent=1)
    print('catalogue', len(rows), 'search pool', len(pool))


if __name__ == '__main__':
    main()
