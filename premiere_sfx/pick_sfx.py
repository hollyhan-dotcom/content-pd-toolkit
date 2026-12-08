#!/usr/bin/env python3
"""Find sound-effect candidates from a plain-English scene description (CLAP text->audio search).

Usage:   python3 pick_sfx.py <sfx_catalog.py output folder> "a magical sparkle chime" ["a soft whoosh" ...]
Options: --safe            skip files flagged by sfx_catalog.py --flag-rules
         --exclude a,b     skip files whose name contains any of these (e.g. already used)
         --top N           results per query (default 6)
"""
import argparse
import json
import os

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('queries', nargs='+')
    ap.add_argument('--safe', action='store_true')
    ap.add_argument('--exclude', default='')
    ap.add_argument('--top', type=int, default=6)
    a = ap.parse_args()

    from earshot.models import clap

    with open(os.path.join(a.dir, 'sfx_pool.json'), encoding='utf-8') as fh:
        pool = json.load(fh)
    emb = np.load(os.path.join(a.dir, 'sfx_pool_emb.npy'))
    emb = emb / np.linalg.norm(emb, axis=1, keepdims=True)
    exclude = [e for e in a.exclude.split(',') if e]
    q = np.asarray(clap.get().embed_text(a.queries))
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    for query, scores in zip(a.queries, q @ emb.T):
        print('==', query)
        k = 0
        for i in np.argsort(-scores):
            p = pool[i]
            if (a.safe and p.get('flag')) or any(e in p['name'] for e in exclude):
                continue
            print(f"  {scores[i]:.3f}  {p['dur']:5.2f}s  {p['rel']}  | {p['top'][0] if p['top'] else ''}")
            k += 1
            if k >= a.top:
                break


if __name__ == '__main__':
    main()
