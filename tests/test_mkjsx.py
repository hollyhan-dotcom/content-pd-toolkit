"""Unit tests for mkjsx.build(): style runs, UTF-16 offsets, emoji font, alignment."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'cardnews_psd'))
import mkjsx  # noqa: E402


def ch(c, fs=30, fw=400, color='rgb(255, 255, 255)'):
    return {'ch': c, 'fs': fs, 'fw': fw, 'color': color}


def manifest(lines, align='left'):
    return {'w': 1080, 'h': 1350, 'cards': [{
        'card': 's_01', 'style': 's', 'num': '01',
        'imgs': [{'file': 'L00.png', 'name': 'bg'}, {'file': 'L01.png', 'name': 'custom'}],
        'texts': [{'align': align, 'left': 72, 'right': 500, 'boxL': 72, 'boxR': 1008, 'baseline': 900,
                   'lh': 40, 'ls': -0.6, 'lines': lines, 'lineTops': [870 + 40 * i for i in range(len(lines))]}]}]}


def build(m):
    return mkjsx.build(m, 'Pretendard-', 'AppleColorEmoji', dict(mkjsx.LAYER_NAMES))[0]


def test_runs_split_on_weight_and_colour():
    card = build(manifest([[ch('A'), ch('B', fw=700), ch('C', fw=700, color='rgb(255, 0, 0)')]]))
    runs = card['texts'][0]['r']
    assert [r[:3] for r in runs] == [[0, 1, 'Pretendard-Regular'], [1, 2, 'Pretendard-Bold'], [2, 3, 'Pretendard-Bold']]
    assert runs[2][4:7] == [255, 0, 0]


def test_emoji_uses_emoji_font_and_utf16_length():
    card = build(manifest([[ch('📌'), ch(' '), ch('x')]]))
    t = card['texts'][0]
    assert t['r'][0][:3] == [0, 2, 'AppleColorEmoji']  # one emoji = two UTF-16 units
    assert t['r'][1][0] == 2


def test_multiline_and_leading():
    card = build(manifest([[ch('a')], [ch('b')]]))
    t = card['texts'][0]
    assert t['s'] == 'a\rb'
    assert t['ld'] == 40


def test_center_alignment_uses_box_centre():
    card = build(manifest([[ch('a')]], align='center'))
    assert card['texts'][0]['x'] == 540


def test_layer_names():
    card = build(manifest([[ch('a')]]))
    assert [i['n'] for i in card['imgs']] == ['photo', 'custom']
