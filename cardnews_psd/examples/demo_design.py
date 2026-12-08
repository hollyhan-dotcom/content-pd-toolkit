"""Demo design: 3 cards x 2 styles for a fictional product. No external images needed.

Set FONT_DIR to a folder of Pretendard-<Weight>.woff2 files (SIL OFL, github.com/orioncactus/pretendard)
for the intended look; otherwise a system sans-serif is used.
"""
import os

W, H = 1080, 1350  # Instagram 4:5

FONT_DIR = os.environ.get('FONT_DIR')
if FONT_DIR:
    FONTS = ''.join(
        f"@font-face{{font-family:P;font-weight:{w};src:url('file://{FONT_DIR}/Pretendard-{n}.woff2')}}"
        for w, n in [(400, 'Regular'), (500, 'Medium'), (700, 'Bold'), (800, 'ExtraBold')])
else:
    FONTS = "@font-face{font-family:P;src:local('Helvetica Neue'),local('Arial'),local('DejaVu Sans')}"

BASE = FONTS + """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;overflow:hidden;font-family:P,sans-serif;letter-spacing:-0.02em;word-break:keep-all}
.c{position:relative;width:1080px;height:1350px;overflow:hidden}
.bg{position:absolute;inset:0}
"""

# Fictional content. Replace with your own copy and photos (<img class="bg" src="file://...">).
C = [
    dict(k='Everyday carry', t='Still carrying a<br><em>leaky</em> bottle?', b='Most bottles fail at the lid, not the body.',
         bg='linear-gradient(160deg,#9fb8c9,#3d5566)'),
    dict(k='Point 1 · Lid', t='One twist,<br>fully sealed', b='A single gasket, no small parts to lose.',
         bg='linear-gradient(160deg,#d8c3a5,#7a6249)'),
    dict(k='Compare', t='Time to<br><em>switch</em>', b='Example Bottle · 3 colours · 500 ml',
         bg='linear-gradient(160deg,#b7c9a8,#4c6040)'),
]


def fullbleed(i, c):
    css = """
.grad{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 40%,rgba(0,0,0,.7))}
.tx{position:absolute;left:72px;right:72px;bottom:170px;color:#fff}
.k{font-size:26px;font-weight:500;opacity:.85;margin-bottom:22px}
.t{font-size:68px;font-weight:700;line-height:1.25;margin-bottom:26px}.t em{font-style:normal;color:#ffe7a8}
.b{font-size:31px;line-height:1.6}
.logo{position:absolute;bottom:70px;width:100%;text-align:center;color:#fff;font-size:30px;font-weight:700;letter-spacing:.2em}
"""
    return css, f'''<div class="c"><div class="bg" style="background:{c['bg']}"></div><div class="grad"></div>
<div class="tx"><div class="k">{c['k']}</div><div class="t">{c['t']}</div><div class="b">{c['b']}</div></div>
<div class="logo" data-keep>EXAMPLE</div></div>'''


def labelbox(i, c):
    css = """
.lab{position:absolute;background:#ff3b7f;color:#fff;padding:28px 32px;width:660px}
.lab .k{font-size:22px;font-weight:500;margin-bottom:8px}
.lab .t{font-size:42px;font-weight:800;line-height:1.3;margin-bottom:12px}.lab .t em{font-style:normal}
.lab .b{font-size:25px;line-height:1.6}
"""
    pos = 'left:70px;bottom:90px' if i % 2 else 'right:70px;bottom:90px'
    return css, f'''<div class="c"><div class="bg" style="background:{c['bg']}"></div>
<div class="lab" style="{pos}"><div class="k">📌 {c['k']}</div><div class="t">{c['t']}</div><div class="b">{c['b']}</div></div></div>'''


STYLES = {'fullbleed': fullbleed, 'labelbox': labelbox}
