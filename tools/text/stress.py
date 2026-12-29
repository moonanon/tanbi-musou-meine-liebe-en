"""Throwaway English for `build.py --stress` (never released): every string filled to the last row of its window, its id in front
so a screenshot names its source, with every code of the Japanese kept."""

import re

import game
import insert
import wrap

WORDS = 'Wow, my mammoth wardrobe must make women swoon with wonder every warm summer morning, Wim.'.split()


def grow(start: str, px: int, rows: int) -> str:
    text, k = start, 0
    while True:
        more = f'{text} {WORDS[k % len(WORDS)]}'
        done = wrap.wrap(more, px).split('\n')
        if len(done) > rows or any(wrap.width(r) > px for r in done):
            return text
        text, k = more, k + 1


def script(every) -> dict[str, str]:
    out, px = {}, insert.table_sizes(every)
    for t in every:
        tags = ''.join(re.findall(r'\{[^}]*\}', t.jp))
        plain = re.sub(r'\{[^}]*\}|[\s　]', '', t.jp)
        if not plain:
            out[t.key] = tags or ' '
        elif t.kind == 'line':
            out[t.key] = grow(f'{t.key} {tags}'.strip(), *game.LIMITS[t.op])
        elif t.kind == 'choice':
            rows = [f'{t.key[1:]}.{i} ' + ''.join(re.findall(r'\{[^}]*\}', r)) for i, r in enumerate(t.jp.split('\n'))]
            out[t.key] = '\n'.join(grow(r.strip(), game.LIMITS[t.op][0], 1) for r in rows)
        else:
            w, _ = game.LIMITS[t.op] if t.op is not None else px[t.key]
            rows = t.jp.split('\n')
            made = []
            for i, r in enumerate(rows):
                row = ''.join(re.findall(r'\{[^}]*\}', r)) + (t.key if i == 0 else 'W')
                while wrap.width(row) > w:
                    row = row[:-1]
                while wrap.width(row + 'W') <= w:
                    row += 'W'
                made.append(row)
            out[t.key] = '\n'.join(made)
    return out
