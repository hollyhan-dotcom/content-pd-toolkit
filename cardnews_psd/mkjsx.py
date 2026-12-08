#!/usr/bin/env python3
"""Turn layers.py output into a Photoshop ExtendScript that builds layered PSDs (+ flat PNGs).

Every card becomes a document with a "graphics" group (one pixel layer per element) and a
"text" group with real, editable text layers (multiple style runs, tracking, leading, alignment).

Usage:
  python3 mkjsx.py out/psd_src [--font-prefix Pretendard-] [--emoji-font AppleColorEmoji] \
      [--layer-names names.json] [--only STYLE_01]
Then in Photoshop: File > Scripts > Browse... > out/psd_src/make_psd.jsx
Output: <psd_src>/../PSD/<style>/<style>_NN.psd and <psd_src>/../PNG/<style>/<style>_NN.png
The fonts must be installed on the machine that runs Photoshop (PostScript name = prefix + weight).
"""
import argparse
import json
import os
import re

WEIGHT = {100: 'Thin', 200: 'ExtraLight', 300: 'Light', 400: 'Regular', 500: 'Medium', 600: 'SemiBold',
          700: 'Bold', 800: 'ExtraBold', 900: 'Black'}
# first CSS class of an element -> Photoshop layer name. Override with --layer-names.
LAYER_NAMES = {'bg': 'photo', 'img': 'photo', 'grad': 'gradient', 'logo': 'logo', 'lab': 'label box',
               'note': 'note box', 'chips': 'chips', 'ill': 'illustration', 'tx': 'text decoration',
               'div': 'background/overlay', 'svg': 'vector', 'grid': 'collage background'}

JSX = r"""#target photoshop
app.bringToFront();
var DATA = __DATA__;
var W = __W__, H = __H__;
var root = File($.fileName).parent;           // .../psd_src
var SRC = root;
var OUTD = root.parent + "/PSD";
function c(s){return charIDToTypeID(s);} function s(x){return stringIDToTypeID(x);}
app.preferences.rulerUnits = Units.PIXELS; app.preferences.typeUnits = TypeUnits.POINTS;
app.displayDialogs = DialogModes.NO;

function makeText(t){
  var d=new ActionDescriptor(); var r=new ActionReference(); r.putClass(s("textLayer")); d.putReference(c("null"),r);
  var td=new ActionDescriptor();
  td.putString(s("textKey"), t.s);
  var cp=new ActionDescriptor(); cp.putUnitDouble(c("Hrzn"),c("#Prc"), t.x/W*100); cp.putUnitDouble(c("Vrtc"),c("#Prc"), t.y/H*100);
  td.putObject(s("textClickPoint"), c("Pnt "), cp);
  var sl=new ActionList();
  for(var i=0;i<t.r.length;i++){
    var R=t.r[i]; var to = (i==t.r.length-1)? t.s.length+1 : R[1];
    var sr=new ActionDescriptor(); sr.putInteger(s("from"), R[0]); sr.putInteger(s("to"), to);
    var st=new ActionDescriptor();
    st.putString(s("fontPostScriptName"), R[2]);
    st.putUnitDouble(s("size"), c("#Pnt"), R[3]);
    st.putBoolean(s("autoLeading"), false); st.putUnitDouble(s("leading"), c("#Pnt"), t.ld);
    st.putInteger(s("tracking"), R[7]);
    var col=new ActionDescriptor(); col.putDouble(c("Rd  "),R[4]); col.putDouble(c("Grn "),R[5]); col.putDouble(c("Bl  "),R[6]);
    st.putObject(s("color"), s("RGBColor"), col);
    sr.putObject(s("textStyle"), s("textStyle"), st); sl.putObject(s("textStyleRange"), sr);
  }
  td.putList(s("textStyleRange"), sl);
  var pl=new ActionList(); var pr=new ActionDescriptor(); pr.putInteger(s("from"),0); pr.putInteger(s("to"),t.s.length+1);
  var ps=new ActionDescriptor(); ps.putEnumerated(s("align"), s("alignmentType"), s(t.a));
  pr.putObject(s("paragraphStyle"), s("paragraphStyle"), ps); pl.putObject(s("paragraphStyleRange"), pr);
  td.putList(s("paragraphStyleRange"), pl);
  d.putObject(c("Usng"), s("textLayer"), td);
  executeAction(c("Mk  "), d, DialogModes.NO);
  app.activeDocument.activeLayer.name = t.n;
}

var only = __ONLY__;
var done = 0, errs = [];
for (var k=0;k<DATA.length;k++){
  var C = DATA[k]; if (only && C.dir!=only) continue;
  try {
    var doc = app.documents.add(W, H, 72, C.style+"_"+C.num, NewDocumentMode.RGB, DocumentFill.WHITE);
    doc.activeLayer.name = "background";
    var gG = doc.layerSets.add(); gG.name = "graphics";
    for (var i=0;i<C.imgs.length;i++){
      var f = new File(SRC+"/"+C.dir+"/"+C.imgs[i].f);
      var src = app.open(f);
      var L = src.activeLayer.duplicate(gG, ElementPlacement.PLACEATBEGINNING);
      src.close(SaveOptions.DONOTSAVECHANGES);
      app.activeDocument = doc; L.name = C.imgs[i].n;
    }
    var gT = doc.layerSets.add(); gT.name = "text";
    for (var j=C.texts.length-1;j>=0;j--){
      doc.activeLayer = gT;
      try { makeText(C.texts[j]); } catch(e){ errs.push(C.dir+" text "+j+": "+e); }
      try { doc.activeLayer.move(gT, ElementPlacement.PLACEATEND); } catch(e2){}
    }
    var fold = new Folder(OUTD+"/"+C.style); if(!fold.exists) fold.create();
    var o = new PhotoshopSaveOptions(); o.layers = true;
    doc.saveAs(new File(fold+"/"+C.style+"_"+C.num+".psd"), o, true);
    var pf = new Folder(root.parent+"/PNG/"+C.style); if(!pf.exists) pf.create();
    var po = new PNGSaveOptions(); doc.saveAs(new File(pf+"/"+C.style+"_"+C.num+".png"), po, true);
    if (!only) doc.close(SaveOptions.DONOTSAVECHANGES);
    done++;
  } catch(e) { errs.push(C.dir+": "+e+" line "+e.line); }
}
var lf = new File(root+"/log.txt"); lf.encoding="UTF-8"; lf.open("w"); lf.writeln("done "+done); lf.writeln(errs.join("\n")); lf.close();
alert(done + " PSD file(s) done" + (errs.length? "\n" + errs.length + " error(s), see log.txt":""));
"""


def rgb(s):
    return [float(x) for x in re.findall(r'[\d.]+', s)][:3]


def is_emoji(ch):
    return ord(ch[0]) >= 0x1F000 or 0x2600 <= ord(ch[0]) <= 0x27BF


def build(manifest, font_prefix, emoji_font, names):
    cards = []
    for c in manifest['cards']:
        imgs = [{'f': x['file'], 'n': next((v for k, v in names.items() if x['name'].startswith(k)), x['name'])}
                for x in c['imgs']]
        texts = []
        for t in c['texts']:
            s, runs, u = '', [], 0  # u counts UTF-16 units, as Photoshop does
            for li, line in enumerate(t['lines']):
                if li:
                    s += '\r'
                    u += 1
                for ch in line:
                    emo = is_emoji(ch['ch'])
                    key = (round(ch['fs'], 1), -1 if emo else ch['fw'], tuple(round(x) for x in rgb(ch['color'])))
                    n = len(ch['ch'].encode('utf-16-le')) // 2
                    if runs and runs[-1]['k'] == key and runs[-1]['to'] == u:
                        runs[-1]['to'] += n
                    else:
                        runs.append({'k': key, 'from': u, 'to': u + n})
                    s += ch['ch']
                    u += n
            if not s.strip():
                continue
            tops = t['lineTops']
            lead = (tops[-1] - tops[0]) / (len(tops) - 1) if len(tops) > 1 else t['lh']
            x = {'left': t['left'], 'center': (t['boxL'] + t['boxR']) / 2, 'right': t['right']}[t['align']]
            r_out = []
            for r in runs:
                fs, fw, col = r['k']
                font = emoji_font if fw == -1 else font_prefix + WEIGHT.get(fw, 'Regular')
                r_out.append([r['from'], r['to'], font, fs, col[0], col[1], col[2], round(t['ls'] / fs * 1000)])
            texts.append({'s': s, 'x': round(x, 1), 'y': round(t['baseline'], 1), 'a': t['align'],
                          'ld': round(lead, 1), 'r': r_out, 'n': s.replace('\r', ' ')[:24]})
        cards.append({'dir': c['card'], 'style': c['style'], 'num': c['num'], 'imgs': imgs, 'texts': texts})
    return cards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src', help='layers.py output folder')
    ap.add_argument('--font-prefix', default='Pretendard-')
    ap.add_argument('--emoji-font', default='AppleColorEmoji')
    ap.add_argument('--layer-names', help='JSON {css class prefix: layer name}')
    ap.add_argument('--only', help='build a single card, e.g. fullbleed_01 (left open for inspection)')
    a = ap.parse_args()
    with open(os.path.join(a.src, 'manifest.json'), encoding='utf-8') as fh:
        manifest = json.load(fh)
    names = dict(LAYER_NAMES)
    if a.layer_names:
        with open(a.layer_names, encoding='utf-8') as fh:
            names.update(json.load(fh))
    cards = build(manifest, a.font_prefix, a.emoji_font, names)
    jsx = (JSX.replace('__DATA__', json.dumps(cards, ensure_ascii=False))
           .replace('__W__', str(manifest['w'])).replace('__H__', str(manifest['h']))
           .replace('__ONLY__', json.dumps(a.only)))
    out = os.path.join(a.src, 'make_psd.jsx')
    with open(out, 'w', encoding='utf-8-sig') as fh:  # BOM so ExtendScript reads UTF-8
        fh.write(jsx)
    print(len(cards), 'cards,', sum(len(c['texts']) for c in cards), 'text layers ->', out)


if __name__ == '__main__':
    main()
