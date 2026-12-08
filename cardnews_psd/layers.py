#!/usr/bin/env python3
"""Decompose each rendered card into image layers + editable-text specs for Photoshop.

For every card the visual elements are captured one by one as transparent PNGs (with all text
hidden), and every text block is measured per character: lines, x/baseline, size, weight,
colour, letter-spacing, alignment. mkjsx.py turns that into a Photoshop script.

Usage: python3 layers.py examples/demo_design.py --out out/psd_src
"""
import argparse
import asyncio
import json
import os

from PIL import Image
from playwright.async_api import async_playwright

from cardlib import card_html, load_design

JS_PREP = r"""
() => {
  // mark layer targets: direct children of .c, but grid children individually
  const c = document.querySelector('.c');
  const targets = [];
  for (const el of c.children) {
    if (el.classList.contains('grid')) { for (const k of el.children) targets.push(k); }
    else targets.push(el);
  }
  targets.forEach((el, i) => el.setAttribute('data-L', i));
  // elements marked data-keep stay as pixels (logotypes etc.)
  return targets.map(el => (el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className) || el.tagName.toLowerCase());
}
"""

JS_TEXT = r"""
() => {
  // baseline ratio of the main font (font-family P)
  const probe = document.createElement('div');
  probe.style.cssText = 'position:absolute;left:0;top:0;font-family:P;font-size:100px;line-height:1;white-space:nowrap';
  probe.innerHTML = '<span id=pa>가</span><span id=pb style="display:inline-block;width:1px;height:0;vertical-align:baseline"></span>';
  document.body.appendChild(probe);
  const ra = document.getElementById('pa').getClientRects()[0];
  const rb = document.getElementById('pb').getBoundingClientRect();
  const BR = (rb.top - ra.top) / 100;
  probe.remove();

  const isBlock = el => { const d = getComputedStyle(el).display; return !d.startsWith('inline') || d === 'inline-block' || d === 'inline-flex'; };
  const blocks = new Map();
  const walker = document.createTreeWalker(document.querySelector('.c'), NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    if (!n.nodeValue.trim()) continue;
    const p = n.parentElement;
    if (p.closest('[data-keep]') || p.closest('svg')) continue;
    let b = p; while (!isBlock(b)) b = b.parentElement;
    if (!blocks.has(b)) blocks.set(b, []);
    blocks.get(b).push(n);
  }
  const out = [];
  for (const [b, nodes] of blocks) {
    const bs = getComputedStyle(b);
    const chars = [];
    for (const tn of nodes) {
      const st = getComputedStyle(tn.parentElement);
      const txt = tn.nodeValue;
      for (let i = 0; i < txt.length; ) {
        const cp = txt.codePointAt(i); const len = cp > 0xffff ? 2 : 1; const ch = String.fromCodePoint(cp);
        const r = document.createRange(); r.setStart(tn, i); r.setEnd(tn, i + len); i += len;
        const rects = r.getClientRects(); if (!rects.length) continue;
        const rc = rects[0];
        chars.push({ch: ch, x: rc.left, top: rc.top, bottom: rc.bottom, w: rc.width,
          fs: parseFloat(st.fontSize), fw: parseInt(st.fontWeight), color: st.color});
      }
    }
    if (!chars.length) continue;
    // group into lines
    const lines = [];
    for (const c of chars) {
      const mid = (c.top + c.bottom) / 2;
      let L = lines.find(l => Math.abs(l.mid - mid) < c.fs * 0.5);
      if (!L) { L = {mid, chars: []}; lines.push(L); }
      L.chars.push(c);
    }
    lines.sort((a, b) => a.mid - b.mid);
    let lh = parseFloat(bs.lineHeight); if (isNaN(lh)) lh = parseFloat(bs.fontSize) * 1.2;
    const L0 = lines[0].chars;
    const fs0 = Math.max(...L0.map(c => c.fs));
    const c0 = L0.find(c => c.fs === fs0);
    const baseline = c0.top + BR * c0.fs;
    const br = b.getBoundingClientRect();
    out.push({
      align: bs.textAlign === 'center' ? 'center' : (bs.textAlign === 'right' || bs.textAlign === 'end') ? 'right' : 'left',
      left: Math.min(...lines.map(l => l.chars[0].x)),
      right: Math.max(...lines.map(l => { const c = l.chars[l.chars.length-1]; return c.x + c.w; })),
      boxL: br.left, boxR: br.right,
      baseline, lh, ls: parseFloat(bs.letterSpacing) || 0,
      lines: lines.map(l => {
        const s = l.chars.sort((a, b) => a.x - b.x);
        // trim spaces at line ends
        while (s.length && s[0].ch === ' ') s.shift();
        while (s.length && s[s.length-1].ch === ' ') s.pop();
        return s.map(c => ({ch: c.ch, fs: c.fs, fw: c.fw, color: c.color}));
      }),
      lineTops: lines.map(l => Math.min(...l.chars.map(c => c.top + BR * c.fs)))
    });
  }
  return out;
}
"""

HIDE_TEXT = "*:not([data-keep]):not([data-keep] *){color:transparent !important;text-shadow:none !important}"


async def run(design, out):
    os.makedirs(out, exist_ok=True)
    manifest = []
    tmp = os.path.join(out, '_tmp.html')
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
        pg = await br.new_page(viewport={'width': design.W, 'height': design.H})
        for sname, fn in design.STYLES.items():
            for i, c in enumerate(design.C):
                with open(tmp, 'w', encoding='utf-8') as fh:
                    fh.write(card_html(design, fn, i, c, extra_style=True))
                await pg.goto('file://' + os.path.abspath(tmp))
                await pg.wait_for_timeout(250)
                names = await pg.evaluate(JS_PREP)
                texts = await pg.evaluate(JS_TEXT)
                card = f'{sname}_{i + 1:02d}'
                os.makedirs(os.path.join(out, card), exist_ok=True)
                await pg.add_style_tag(content='html,body{background:transparent !important}')
                imgs = []
                for k, nm in enumerate(names):
                    hide = ''.join(f"[data-L='{j}']{{visibility:hidden !important}}" for j in range(len(names)) if j != k)
                    await pg.evaluate("css => document.getElementById('x').textContent = css",
                                      HIDE_TEXT + hide + '.grid{background:transparent !important}')
                    f = os.path.join(out, card, f'L{k:02d}.png')
                    await pg.screenshot(path=f, omit_background=True)
                    im = Image.open(f)
                    if im.getbbox() is None or im.split()[-1].getbbox() is None:  # empty layer
                        os.remove(f)
                        continue
                    imgs.append({'file': f'L{k:02d}.png', 'name': str(nm).split(' ')[0] or 'layer'})
                if await pg.evaluate("!!document.querySelector('.grid')"):  # gaps between collage cells
                    await pg.evaluate("css => document.getElementById('x').textContent = css",
                                      HIDE_TEXT + '[data-L]{visibility:hidden !important}')
                    await pg.screenshot(path=os.path.join(out, card, 'grid.png'), omit_background=True)
                    imgs.insert(0, {'file': 'grid.png', 'name': 'grid'})
                manifest.append({'card': card, 'style': sname, 'num': f'{i + 1:02d}', 'imgs': imgs, 'texts': texts})
        await br.close()
    os.remove(tmp)
    with open(os.path.join(out, 'manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump({'w': design.W, 'h': design.H, 'cards': manifest}, fh, ensure_ascii=False)
    print(len(manifest), 'cards;', sum(len(m['texts']) for m in manifest), 'text layers;',
          sum(len(m['imgs']) for m in manifest), 'image layers')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('design')
    ap.add_argument('--out', default='out/psd_src')
    a = ap.parse_args()
    asyncio.run(run(load_design(a.design), a.out))


if __name__ == '__main__':
    main()
