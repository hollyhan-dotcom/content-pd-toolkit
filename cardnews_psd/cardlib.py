"""Shared helpers: load a card design module and build the HTML for one card.

A design module is a plain Python file that defines:
    W, H     canvas size in px (e.g. 1080, 1350 for a 4:5 Instagram carousel)
    BASE     CSS shared by every card. Declare your main font as font-family "P"
             (the text extractor measures the baseline with it).
    C        list of card contents (anything your style functions understand)
    STYLES   {"style_name": fn(index, content) -> (css, html)}
             The html must have one root <div class="c">. Each direct child becomes one
             Photoshop layer (children of a .grid element become one layer each).
             The first class name of a child is used as the layer name.
             Add data-keep to text you want kept as pixels (e.g. a logotype), not as editable text.
"""
import importlib.util
import os


def load_design(path):
    spec = importlib.util.spec_from_file_location('card_design', os.path.abspath(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ('BASE', 'C', 'STYLES'):
        if not hasattr(mod, name):
            raise SystemExit(f'{path}: design module must define {name}')
    mod.W = getattr(mod, 'W', 1080)
    mod.H = getattr(mod, 'H', 1350)
    return mod


def card_html(design, fn, i, content, extra_style=False):
    css, html = fn(i, content)
    x = '<style id=x></style>' if extra_style else ''
    return (f'<!doctype html><html><head><meta charset=utf-8><style>{design.BASE}{css}</style>{x}</head>'
            f'<body>{html}</body></html>')
