#!/usr/bin/env python3
"""Place sound effects into a finished Premiere Pro sequence (FCP7 XML / xmeml).

Given an exported sequence XML and a cue plan, this script:
  * trims each source so sound starts on the first sample (or aligns the peak, for whooshes),
  * bakes the loudness into a 16-bit / 48 kHz stereo WAV (no Gain filter in the XML),
  * writes a new XML with the cues on empty stereo track pairs (original tracks untouched),
  * writes a full SFX stem WAV and, optionally, a preview MP4 (edit audio + stem).

Usage:
  python3 premiere_sfx_xml.py --xml sequence.xml --plan plan.json \
      --media-dir "/Users/me/Projects/MySequence/sfx/v1" --out ./out/v1 --version v1 \
      [--video edit.mp4] [--ref-lufs -18] [--disable V3:426]

  Add --dry-run to print the cue table (time, track, gain, file) without writing anything;
  --media-dir and --out are not needed then.

plan.json is a list of cues:
  {"id": "E01", "label": "hook", "src": "/path/to/sfx.wav",
   "t": 0.0,            # time (s) in the sequence to align to
   "anchor": "onset",   # onset: sound start lands on t; peak: loudest point lands on t (whooshes)
   "maxlen": 0.6,       # max length (s)
   "rel": -10,          # LU relative to the reference loudness (soft -15, normal -10, accent -5, max -3)
   "lufs": null,        # absolute target LUFS instead of rel
   "gain": null}        # explicit dB instead of rel/lufs

Why the rules (all learned the hard way in Premiere):
  * A negative Gain filter in imported XML played back silent in the timeline -> bake gain into the WAV.
  * Re-using a file name makes Premiere read a stale cache -> every version gets new file names/folder.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import quote

import numpy as np
import soundfile as sf
from lxml import etree as ET

SR = 48000


def load(path, ch=2):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', str(ch), '-ar', str(SR),
                          '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, ch).copy()


def loudness(x):
    """Integrated loudness (LUFS) and true peak (dBTP) via ffmpeg ebur128."""
    fd, f = tempfile.mkstemp(suffix='.wav')
    os.close(fd)
    try:
        sf.write(f, x, SR)
        o = subprocess.run(['ffmpeg', '-nostats', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                           capture_output=True, text=True).stderr
    finally:
        os.remove(f)
    lines = o.splitlines()
    i_val = float([l for l in lines if ' I:' in l][-1].split()[1])
    peak = float([l for l in lines if 'Peak:' in l][-1].split()[1])
    return i_val, peak


def safe(s):
    s = re.sub(r'[^\w\s.-]', '', s.replace('%', 'pct')).strip().replace(' ', '_')
    return s[:24]


def path_url(media_dir, name, nfd):
    p = media_dir.rstrip('/') + '/' + name
    if nfd:  # macOS stores names decomposed; Premiere matches pathurl byte-for-byte
        p = unicodedata.normalize('NFD', p)
    return 'file://localhost' + quote(p, safe='/')


def render_cues(plan, ref, seq_end, out_dir, version):
    """Trim and level every cue. With out_dir=None nothing is written (dry run)."""
    total = int(math.ceil(seq_end * SR))
    stem = np.zeros((total, 2))
    out = []
    for o in plan:
        x = load(o['src'])
        mono = np.abs(x).max(1)
        pk = mono.max()
        if pk <= 0:
            raise SystemExit(f"{o['id']}: source is silent: {o['src']}")
        on = int(np.argmax(mono > pk * 0.1))
        fr = 480
        n = len(mono) // fr
        rms = np.sqrt((mono[:n * fr].reshape(n, fr) ** 2).mean(1)) if n else np.array([0.0])
        pkt = int(rms.argmax()) * fr
        if o.get('anchor', 'onset') == 'onset':
            s0 = on
            anc = on  # cut right at the onset; never pre-roll
        else:
            s0 = max(on - int(0.005 * SR), pkt - int(min(0.8, o['maxlen'] * 0.6) * SR))
            anc = pkt
        seg = x[s0:s0 + int(o['maxlen'] * SR)].copy()
        st = o['t'] - (anc - s0) / SR
        if st < 0:
            seg = seg[int(-st * SR):]
            st = 0.0
        if st + len(seg) / SR > seq_end:
            seg = seg[:int((seq_end - st) * SR)]
        fo = min(len(seg), int(0.08 * SR))
        seg[-fo:] *= np.linspace(1, 0, fo)[:, None]
        fi = min(len(seg), int(0.002 * SR))
        seg[:fi] *= np.linspace(0, 1, fi)[:, None]
        lead = int(np.argmax(np.abs(seg).max(1) > np.abs(seg).max() * 0.1)) / SR * 1000  # leading silence, ms
        i_val, tp = loudness(seg)
        if o.get('gain') is not None:
            g = o['gain']
        else:
            tgt = o['lufs'] if o.get('lufs') is not None else ref + o.get('rel', -10)
            g = min(tgt - i_val, -3 - tp)
        seg = np.clip(seg * 10 ** (g / 20), -1, 1)
        fn = f"{o['id']}_{safe(o.get('label', ''))}_{version}.wav"
        out.append(dict(o, file=fn, start=st, dur=len(seg) / SR, gain_baked=round(g, 1), lead_ms=round(lead, 1)))
        if out_dir is None:
            continue
        sf.write(os.path.join(out_dir, fn), seg, SR, subtype='PCM_16')
        s = int(st * SR)
        stem[s:s + len(seg)] += seg[:total - s]
        warn = '  <- leading silence > 10 ms, re-trim the source' if o.get('anchor', 'onset') == 'onset' and lead > 10 else ''
        print(f"{o['id']} {st:6.2f}s {len(seg)/SR:4.2f}s gain {g:+.1f}dB lead {lead:.0f}ms "
              f"{os.path.basename(o['src'])}{warn}")
    if out_dir is not None:
        sf.write(os.path.join(out_dir, f'sfx_stem_{version}.wav'), np.clip(stem, -1, 1), SR, subtype='PCM_16')
    return out


def frame_span(cue, fps):
    """Start and end frame of a rendered cue on the timeline."""
    st = int(round(cue['start'] * fps))
    return st, st + max(1, int(math.floor(cue['dur'] * fps)))


def assign_lanes(cues, audio_tracks, fps):
    """Set cue['lane'] and return the (L, R) track indexes of every lane.

    Lanes are the empty track pairs of the sequence. Cues that overlap on all of them get a new
    pair, whose indexes point past the existing tracks.
    """
    empty = [i for i, t in enumerate(audio_tracks) if not t.findall('clipitem')]
    lanes = [(empty[i], empty[i + 1]) for i in range(0, len(empty) - 1, 2)]
    lane_end = [-1] * len(lanes)
    total = len(audio_tracks)
    for o in cues:
        st, en = frame_span(o, fps)
        li = next((i for i, e in enumerate(lane_end) if e <= st), None)
        if li is None:
            li = len(lanes)
            lanes.append((total, total + 1))
            lane_end.append(-1)
            total += 2
        lane_end[li] = en
        o['lane'] = li
    return lanes


def print_cue_table(cues, audio_tracks, fps):
    """Dry-run report: what would land where, and how loud."""
    lanes = assign_lanes(cues, audio_tracks, fps)
    print(f"{'id':<6}{'time':>8}{'frame':>7}{'length':>8}{'gain':>9}  {'tracks':<14}file <- source")
    for o in cues:
        left, right = lanes[o['lane']]
        tracks = f'A{left + 1}/A{right + 1}' + (' (new)' if left >= len(audio_tracks) else '')
        late = o.get('anchor', 'onset') == 'onset' and o['lead_ms'] > 10
        print(f"{o['id']:<6}{o['start']:>7.2f}s{frame_span(o, fps)[0]:>7}{o['dur']:>7.2f}s{o['gain_baked']:>+7.1f}dB"
              f"  {tracks:<14}{o['file']} <- {os.path.basename(o['src'])}"
              + ('  <- leading silence > 10 ms, re-trim the source' if late else ''))
    print(f'dry run: {len(cues)} cues, nothing written')


def write_xml(tree, seq, cues, tb, ntsc, fps, media_dir, nfd, disable, version, xml_out):
    audio = seq.find('media/audio')
    lanes = assign_lanes(cues, audio.findall('track'), fps)
    while len(audio.findall('track')) <= max((r for _, r in lanes), default=-1):
        t = ET.SubElement(audio, 'track')  # overlapping cues: extra empty tracks after the existing ones
        ET.SubElement(t, 'enabled').text = 'TRUE'
        ET.SubElement(t, 'locked').text = 'FALSE'
    atr = audio.findall('track')

    def sub(p, tag, text=None, **kw):
        e = ET.SubElement(p, tag, **kw)
        if text is not None:
            e.text = str(text)
        return e

    def rate(p):
        r = sub(p, 'rate')
        sub(r, 'timebase', tb)
        sub(r, 'ntsc', 'TRUE' if ntsc else 'FALSE')

    for k, o in enumerate(cues, 1):
        st, en = frame_span(o, fps)
        n = en - st
        ids = [f'clipitem-sfx-{k}-L', f'clipitem-sfx-{k}-R']
        tracks = lanes[o['lane']]
        url = path_url(media_dir, o['file'], nfd)
        for ch, (ti, cid) in enumerate(zip(tracks, ids), 1):
            trk = atr[ti]
            c = ET.Element('clipitem', id=cid, premiereChannelType='stereo')
            sub(c, 'masterclipid', f'masterclip-sfx-{k}')
            sub(c, 'name', o['file'][:-4])
            sub(c, 'enabled', 'TRUE')
            sub(c, 'duration', n)
            rate(c)
            sub(c, 'start', st)
            sub(c, 'end', en)
            sub(c, 'in', 0)
            sub(c, 'out', n)
            f = sub(c, 'file', id=f'file-sfx-{k}')
            if ch == 1:
                sub(f, 'name', o['file'])
                sub(f, 'pathurl', url)
                rate(f)
                sub(f, 'duration', n)
                m = sub(sub(f, 'media'), 'audio')
                sc = sub(m, 'samplecharacteristics')
                sub(sc, 'depth', 16)
                sub(sc, 'samplerate', SR)
                sub(m, 'channelcount', 2)
            s_ = sub(c, 'sourcetrack')
            sub(s_, 'mediatype', 'audio')
            sub(s_, 'trackindex', ch)
            for tid, tix in zip(ids, tracks):
                link = sub(c, 'link')
                sub(link, 'linkclipref', tid)
                sub(link, 'mediatype', 'audio')
                sub(link, 'trackindex', tix + 1)
                sub(link, 'clipindex', sum(1 for x in trk if x.tag == 'clipitem') + 1)
                sub(link, 'groupindex', 1)
            trk.insert(sum(1 for x in trk if x.tag == 'clipitem'), c)

    vtr = seq.find('media/video').findall('track')
    for d in disable:  # e.g. V3:426 -> disable the clip on video track 3 that starts at frame 426
        tn, start_frame = d.upper().lstrip('V').split(':')
        for c in vtr[int(tn) - 1].findall('clipitem'):
            if c.findtext('start') == start_frame:
                c.find('enabled').text = 'FALSE'
                print('disabled clip:', c.findtext('name'))
    seq.find('name').text = (seq.findtext('name') or 'Sequence') + f' (SFX {version})'
    tree.write(xml_out, encoding='UTF-8', xml_declaration=True, doctype='<!DOCTYPE xmeml>')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--xml', required=True, help='sequence exported via File > Export > Final Cut Pro XML')
    ap.add_argument('--plan', required=True, help='cue plan JSON')
    ap.add_argument('--media-dir',
                    help='absolute folder where the WAVs will live on the editing machine (written into pathurl)')
    ap.add_argument('--out', help='local output folder')
    ap.add_argument('--version', default='v1')
    ap.add_argument('--video', help='rendered edit; used for the reference loudness and the preview MP4')
    ap.add_argument('--ref-lufs', type=float, help='reference loudness (narration). Defaults to the whole --video')
    ap.add_argument('--no-nfd', action='store_true', help='do not NFD-normalise pathurl (non-macOS media paths)')
    ap.add_argument('--disable', action='append', default=[], help='video clip to disable, TRACK:START_FRAME (e.g. V3:426)')
    ap.add_argument('--dry-run', action='store_true',
                    help='print the cue table (time, tracks, gain, file) and write nothing')
    a = ap.parse_args(argv)
    if not a.dry_run:
        missing = [n for n, v in (('--media-dir', a.media_dir), ('--out', a.out)) if not v]
        if missing:
            ap.error('the following arguments are required: ' + ', '.join(missing))
        os.makedirs(a.out, exist_ok=True)

    tree = ET.parse(a.xml)
    seq = tree.getroot().find('sequence')
    if seq is None:
        raise SystemExit('No <sequence> at the top level. Export a single sequence as Final Cut Pro XML.')
    tb = int(seq.findtext('rate/timebase'))
    ntsc = seq.findtext('rate/ntsc') == 'TRUE'
    fps = tb * 1000 / 1001 if ntsc else tb
    seq_end = int(seq.findtext('duration')) / fps
    with open(a.plan, encoding='utf-8') as fh:
        plan = json.load(fh)

    ref = a.ref_lufs
    if ref is None and a.video:
        ref = loudness(load(a.video))[0]
    if ref is None and any(o.get('gain') is None and o.get('lufs') is None for o in plan):
        raise SystemExit('Cues with "rel" need --ref-lufs or --video.')
    if ref is not None:
        print(f'reference loudness {ref:.1f} LUFS')

    if a.dry_run:
        print_cue_table(render_cues(plan, ref, seq_end, None, a.version), seq.findall('media/audio/track'), fps)
        return
    cues = render_cues(plan, ref, seq_end, a.out, a.version)
    xml_out = os.path.join(a.out, f'sfx_{a.version}.xml')
    write_xml(tree, seq, cues, tb, ntsc, fps, a.media_dir, not a.no_nfd, a.disable, a.version, xml_out)
    with open(os.path.join(a.out, f'plan_{a.version}.json'), 'w', encoding='utf-8') as fh:
        json.dump(cues, fh, ensure_ascii=False, indent=1)
    print('XML ->', xml_out)

    if a.video:  # preview: edit audio + SFX stem
        prev = os.path.join(a.out, f'preview_{a.version}.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.video,
                        '-i', os.path.join(a.out, f'sfx_stem_{a.version}.wav'),
                        '-filter_complex', '[0:a][1:a]amix=inputs=2:normalize=0:duration=first[a]',
                        '-map', '0:v', '-map', '[a]', '-vf', 'scale=720:-2', '-c:v', 'libx264', '-preset', 'veryfast',
                        '-crf', '23', '-c:a', 'aac', '-b:a', '192k', prev], check=True)
        print('preview ->', prev)


if __name__ == '__main__':
    sys.exit(main())
