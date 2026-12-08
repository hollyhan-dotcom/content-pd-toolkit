#!/usr/bin/env python3
"""Render every card of a design module to PNG with headless Chromium, plus a contact sheet.

Usage: python3 render.py examples/demo_design.py --out out/png
"""
import argparse
import asyncio
import os

from playwright.async_api import async_playwright

from cardlib import card_html, load_design


async def run(design, out):
    files = []
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
        pg = await br.new_page(viewport={'width': design.W, 'height': design.H})
        tmp = os.path.join(out, '_tmp.html')
        for style, fn in design.STYLES.items():
            os.makedirs(os.path.join(out, style), exist_ok=True)
            row = []
            for i, c in enumerate(design.C):
                with open(tmp, 'w', encoding='utf-8') as fh:
                    fh.write(card_html(design, fn, i, c))
                await pg.goto('file://' + os.path.abspath(tmp))
                await pg.wait_for_timeout(250)
                f = os.path.join(out, style, f'{i + 1:02d}.png')
                await pg.screenshot(path=f)
                row.append(f)
            files.append(row)
        os.remove(tmp)
        await br.close()
    return files


def contact_sheet(files, out, w, h, scale=0.25):
    from PIL import Image
    tw, th = int(w * scale), int(h * scale)
    cols = max(len(r) for r in files)
    sheet = Image.new('RGB', (cols * tw, len(files) * th), 'white')
    for y, row in enumerate(files):
        for x, f in enumerate(row):
            sheet.paste(Image.open(f).convert('RGB').resize((tw, th)), (x * tw, y * th))
    path = os.path.join(out, 'contact_sheet.jpg')
    sheet.save(path, quality=88)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('design')
    ap.add_argument('--out', default='out/png')
    a = ap.parse_args()
    design = load_design(a.design)
    os.makedirs(a.out, exist_ok=True)
    files = asyncio.run(run(design, a.out))
    print('contact sheet ->', contact_sheet(files, a.out, design.W, design.H))


if __name__ == '__main__':
    main()
