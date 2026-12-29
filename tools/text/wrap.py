"""Widths and line breaks. One model for the build, the checks and the stress text: the widths printer.py puts in the ROM."""

import re
from functools import lru_cache

import charmap
import game
import printer

# room kept for what the game fills in: 8 letters of a typed name, the longest person and place, two digits
FILL = {'you': 48, 'partner': 48, 'who': 58, 'place': 88, 'num': 12, 'speed': 0}


@lru_cache(maxsize=None)
def width(text: str) -> int:
    """Pixels of one row. ValueError for a character with no glyph."""
    n = 0
    for part in re.split(r'(\{[^}]*\})', text):
        if part.startswith('{x:'):
            n += 13
        elif part.startswith('{'):
            n += FILL[re.match(r'\{([a-z]+)', part)[1]]
        else:
            n += sum(printer.WIDTHS[c] for c in charmap.encode(part))
    return n


def wrap(text: str, px: int) -> str:
    """Break each paragraph of `text` at spaces to rows of at most px pixels. A break written by hand stays."""
    rows = []
    for para in text.split('\n'):
        row, used = '', 0
        for word in para.split(' ') if para.strip() else [para]:
            grown = used + width(' ') + width(word) if row else width(word)
            if row and grown > px:
                rows.append(row)
                row, used = word, width(word)
            else:
                row, used = f'{row} {word}' if row else word, grown
        rows.append(row)
    return '\n'.join(rows)


def fit(t, en: str) -> str:
    """The English as it goes into the ROM: message boxes wrap, choices and tables keep their own rows, centred where the original is."""
    if t.op is None and '\n' not in en.strip() and (m := re.match(r'(\n*)(　+)(.*)', t.jp)):
        return m[1] + centre(m[2], m[3].strip(), en.strip())
    return wrap(en, game.LIMITS[t.op][0]) if t.kind == 'line' else en


def centre(lead: str, jp: str, en: str) -> str:
    """The original centres a table row with wide spaces: as many of ours put the middle of the English where its middle was."""
    px = [sum(charmap.advance(c) for c in charmap.encode(s)) for s in (lead, jp)]
    return ' ' * max(0, round((px[0] + px[1] / 2 - width(en) / 2) / width(' '))) + en


def faults(t, en: str, table_px: dict) -> list[str]:
    """What does not fit. table_px: insert.table_sizes."""
    rows = en.split('\n')
    px, most = game.LIMITS[t.op] if t.op is not None else table_px[t.key]
    out = [f'row {i + 1} is {width(r)} px, the window has {px}' for i, r in enumerate(rows) if width(r) > px]
    if t.kind == 'choice' and len(rows) != t.jp.count('\n') + 1:
        out.append(f'{len(rows)} choices, the original has {t.jp.count(chr(10)) + 1}')
    elif len(rows) > most:
        out.append(f'{len(rows)} rows, the window has {most}')
    return out
