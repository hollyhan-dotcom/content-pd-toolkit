"""End-to-end tests for premiere_sfx_xml.py on the synthetic demo (needs ffmpeg)."""
import json
import os
import shutil
import subprocess
import sys
import unicodedata
from urllib.parse import unquote

import numpy as np
import pytest
import soundfile as sf
from lxml import etree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, 'premiere_sfx')
sys.path.insert(0, PKG)
import premiere_sfx_xml  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='ffmpeg not installed')


@pytest.fixture()
def demo(tmp_path):
    subprocess.run([sys.executable, os.path.join(PKG, 'examples', 'make_demo.py'), str(tmp_path)], check=True)
    out = tmp_path / 'out'
    premiere_sfx_xml.main(['--xml', str(tmp_path / 'sequence.xml'), '--plan', str(tmp_path / 'plan.json'),
                           '--media-dir', str(out), '--out', str(out), '--ref-lufs', '-18', '--no-nfd'])
    return tmp_path, out


def test_outputs_exist(demo):
    _, out = demo
    for name in ('sfx_v1.xml', 'sfx_stem_v1.wav', 'plan_v1.json', 'E01_hook_v1.wav'):
        assert (out / name).exists(), name


def test_wav_format_and_onset(demo):
    _, out = demo
    for cue in json.load(open(out / 'plan_v1.json')):
        info = sf.info(out / cue['file'])
        assert (info.samplerate, info.channels, info.subtype) == (48000, 2, 'PCM_16')
        assert cue['lead_ms'] <= 10, 'sound must start within 10 ms of the cue'
        x, _ = sf.read(out / cue['file'])
        assert np.abs(x).max() <= 1.0


def test_xml_paths_resolve_and_no_gain_filter(demo):
    _, out = demo
    tree = ET.parse(str(out / 'sfx_v1.xml'))
    urls = [p.text for p in tree.iter('pathurl')]
    assert len(urls) == 3
    for u in urls:
        assert os.path.exists(unquote(u.replace('file://localhost', '')))
    assert not list(tree.iter('filter')), 'gain must be baked into the WAV, not added as a filter'


def test_overlapping_cues_get_new_track_pair(demo):
    _, out = demo
    tree = ET.parse(str(out / 'sfx_v1.xml'))
    counts = [len(t.findall('clipitem')) for t in tree.find('sequence/media/audio').findall('track')]
    # demo: E02 (4.2 s) and E03 (4.4 s) overlap, so a second stereo pair is added
    assert counts == [2, 2, 1, 1]


def test_versioned_names(demo):
    _, out = demo
    assert all(f.endswith('_v1.wav') for f in os.listdir(out) if f.endswith('.wav'))


def test_path_url_nfd():
    url = premiere_sfx_xml.path_url('/Users/me/효과음', 'a b.wav', nfd=True)
    assert url.startswith('file://localhost/Users/me/')
    assert unquote(url).endswith(unicodedata.normalize('NFD', '효과음') + '/a b.wav')
    assert '%20' in url


def test_dry_run_prints_table_and_writes_nothing(demo, capsys):
    """The table must match what a real run produces, without touching the disk."""
    tmp_path, out = demo
    before = sorted(str(p) for p in tmp_path.rglob('*'))
    xml_before = (tmp_path / 'sequence.xml').read_bytes()
    capsys.readouterr()
    premiere_sfx_xml.main(['--xml', str(tmp_path / 'sequence.xml'), '--plan', str(tmp_path / 'plan.json'),
                           '--ref-lufs', '-18', '--dry-run'])
    text = capsys.readouterr().out
    assert sorted(str(p) for p in tmp_path.rglob('*')) == before
    assert (tmp_path / 'sequence.xml').read_bytes() == xml_before

    rows = {line.split()[0]: line for line in text.splitlines() if line.startswith('E0')}
    with open(out / 'plan_v1.json', encoding='utf-8') as fh:
        real = json.load(fh)
    assert len(rows) == len(real) == 3
    for cue in real:
        row = rows[cue['id']]
        assert f"{cue['start']:.2f}s" in row
        assert f"{cue['gain_baked']:+.1f}dB" in row
        assert cue['file'] in row
        assert ('A1/A2' if cue['lane'] == 0 else 'A3/A4 (new)') in row
    assert 'A3/A4 (new)' in rows['E03']


def test_real_run_still_needs_output_folders(tmp_path, capsys):
    with pytest.raises(SystemExit):
        premiere_sfx_xml.main(['--xml', 'x.xml', '--plan', 'p.json'])
    err = capsys.readouterr().err
    assert '--media-dir' in err and '--out' in err


def test_assign_lanes_skips_used_tracks_and_reuses_free_ones():
    used = '<track><clipitem/></track>'
    tracks = ET.fromstring(f'<audio>{used}<track/><track/></audio>').findall('track')
    cues = [dict(start=0.0, dur=1.0), dict(start=0.5, dur=1.0), dict(start=1.0, dur=1.0)]
    assert premiere_sfx_xml.assign_lanes(cues, tracks, 30) == [(1, 2), (3, 4)]
    assert [c['lane'] for c in cues] == [0, 1, 0]
