#!/usr/bin/env python3
"""Draw the English lettering of src/gfx/lettering.json into the game's pictures. build.py calls apply().

    /usr/bin/python3 -I tools/gfx/redraw.py [6:66 ...]    # PNGs of the redrawn pictures in reference/gfx/en/ (gitignored)

Nothing of the game's art is stored: the letters are erased from the player's own copy and English is set in fonts from src/font/.

lettering.json: "archive:entry" -> list of steps, done in order.
  Sprite files:  {"tile": first tile, "size": [w, h], "text": ..., "style": ..., "align": "center"|"left", "x", "y"}  clears the
                 cell and draws. "clear": [x0, y0, x1, y1] clears only that box, to colour "fill"; "copy": tile takes another cell instead.
                 {"frames": [[first tile, width], ...]} cuts the words of animation 0 anew; the total must not grow.
  Backgrounds:   {"erase": [x0, y0, x1, y1]} fills the letters with the background beside them, row by row ("ink": how far a colour must
                 be from its row's usual one to count as a letter; "flat": the whole box takes the usual colour, looked for in columns "usual" among
                 colours whose sum is under "dark"; "solid": one colour for all rows; "letters": over a drawing, take only white and black away); {"at": [x, y], "text", "style", "width": most px, "align": left, center or right} draws.
                 {"wipe": box} makes a box see-through; "clear": 1 beside "at" lets letters stand on see-through ground (the staff roll).
                 {"logo": text, "at", "size", "keep": first row that stays, "plate": box made solid}: the title. A picture with a palette for every scanline takes
                 "erase" (pale letters off a drawing), "oval" (centre, radii, first row, columns) and "at".
Text too wide for its room is tried in the style's smaller sizes, and stops the build when none fits.
"""

import collections
import json
import math
import struct
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / 'rom')]
import archive  # noqa: E402
import dump_gfx  # noqa: E402
import game  # noqa: E402

SPEC = game.REPO / 'src/gfx/lettering.json'
FONT = {'serif': 'Alegreya.ttf', 'italic': 'Alegreya-Italic.ttf', 'sans': 'AlegreyaSans-ExtraBold.ttf', 'narrow': 'NimbusSansNarrow-Bold.otf',
        'black': 'UnifrakturMaguntia-Book.ttf'}
WEIGHT = {'serif': 800, 'italic': 800}                      # of the variable fonts
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
# font, sizes to try, ink, shadow colour (None: none), outline?
STYLE = {
    'heading': ('serif', (16, 15, 14, 13), WHITE, (16, 8, 32), True),
    'name': ('sans', (15, 14, 13, 12), WHITE, BLACK, True),
    'label': ('sans', (14, 13, 12), WHITE, (16, 8, 32), True),
    'small': ('sans', (13, 12, 11, 10), WHITE, (16, 8, 32), False),
    'small10': ('sans', (12, 11, 10), WHITE, (16, 8, 32), False),
    'grey': ('sans', (14, 13), (131, 123, 148), (24, 8, 49), False),
    'menu': ('italic', (16, 15, 14), WHITE, (24, 16, 16), True),
    'tag': ('sans', (12, 11), (41, 28, 16), None, False),
    'spot': ('sans', (14, 13, 12, 11), WHITE, BLACK, True),
    'key': ('sans', (16,), WHITE, (8, 0, 24), True),
    'digit': ('narrow', (15,), WHITE, (8, 0, 24), True),
    'nick': ('narrow', (10,), WHITE, (16, 8, 32), False),
    'value': ('sans', (14, 13, 12, 11), WHITE, (8, 8, 8), True),
    'help': ('sans', (13, 12, 11), WHITE, (16, 8, 32), True),
    'box': ('serif', (16, 15, 14), BLACK, None, False),
    'card': ('italic', (15, 14, 13), WHITE, (24, 24, 160), True),
    'ending': ('serif', (14,), WHITE, (16, 8, 32), True),
    'motto': ('italic', (14, 13), (106, 49, 160), None, False),
    'stat': ('sans', (11,), WHITE, (16, 8, 32), False),
    'figure': ('narrow', (12,), WHITE, (16, 8, 32), False),
    'day': ('sans', (12,), WHITE, (115, 8, 8), True),
    'credit': ('sans', (15, 14, 13), WHITE, None, False),
    'studio': ('sans', (13, 12), WHITE, None, False),
}


@lru_cache(maxsize=None)
def font(name: str, size: int):
    f = ImageFont.truetype(str(game.REPO / 'src/font' / FONT[name]), size, layout_engine=ImageFont.Layout.BASIC)
    if name in WEIGHT:
        f.set_variation_by_axes([WEIGHT[name]])
    return f


def lettering(text: str, style: str, room: int, canvas: tuple[int, int], x: int, base: int, align: str = 'left'):
    """Ink and shadow coverage (two 'L' pictures the size of the canvas). `base` is the baseline; room the widest it may be."""
    face, sizes, _, shade, outline = STYLE[style]
    for size in sizes:
        f = font(face, size)
        words, wide = [], 0
        for w in text.split(' '):                           # the font's own space closes up at these sizes
            words.append((wide, w))
            wide += round(f.getlength(w)) + max(3, round(size / 4)) + outline
        wide += (2 if outline else 1 if shade else 0) - max(3, round(size / 4)) - outline
        if wide <= room:
            break
    else:
        raise ValueError(f'{text!r} is {wide} px at its smallest, the room is {room}')
    if align != 'left':
        x += (room - wide + 1) // 2 if align == 'center' else room - wide
    ink, dark = Image.new('L', canvas), Image.new('L', canvas)
    around = [(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j] if outline else [(1, 1), (1, 0)] if shade else []
    for w, word in words:
        ImageDraw.Draw(ink).text((x + w + outline, base), word, font=f, fill=255, anchor='ls')
    if style == 'figure':                                   # full strokes: too small for soft edges
        ink = ink.point(lambda v: 255 * (v > 90))
    for dx, dy in around:
        one = Image.new('L', canvas)
        one.paste(ink, (dx, dy))
        dark = ImageChops.lighter(dark, one)
    return ink, dark


def mix(a, b, t: float) -> tuple:
    return tuple(p * t + q * (1 - t) for p, q in zip(a, b))


class Palette:
    """Nearest colour, among the numbers a picture may use."""

    def __init__(self, colours: dict[int, tuple]):
        self.colours, self.known = colours, {}

    def near(self, c) -> int:
        c = tuple(round(v) for v in c)
        if c not in self.known:
            self.known[c] = min(self.colours, key=lambda k: sum(w * (p - q) ** 2 for w, p, q in zip((3, 6, 1), self.colours[k], c)))
        return self.known[c]


def put4(tiles: bytearray, first: int, size: tuple[int, int], cell: list[list[int]]) -> None:
    w, h = size
    for y in range(h):
        for x in range(w):
            at, v = (first + y // 8 * (w // 8) + x // 8) * 32 + y % 8 * 4 + x % 8 // 2, cell[y][x]
            tiles[at] = tiles[at] & 0x0F | v << 4 if x & 1 else tiles[at] & 0xF0 | v


def get4(tiles: bytes, first: int, size: tuple[int, int]) -> list[list[int]]:
    w, h = size
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            v = tiles[(first + y // 8 * (w // 8) + x // 8) * 32 + y % 8 * 4 + x % 8 // 2]
            out[y][x] = v >> 4 if x & 1 else v & 15
    return out


def sprite(d: bytes, steps: list, bank_of: dict) -> bytes:
    h = struct.unpack_from('<12H', d)
    flat, tiles = dump_gfx.colours(d[h[2]:h[2] + h[3]]), bytearray(d[h[4]:h[4] + h[5]])
    for s in steps:
        if 'frames' in s:                                   # new first tiles and widths (32x16 or 64x32) for the frames of animation 0
            at = h[10] + struct.unpack_from('<H', d, h[10] + 10)[0]
            d = bytearray(d)
            for j, (tile, w) in enumerate(s['frames']):
                struct.pack_into('<H', d, at + 4 * j, tile)
                d[at + 4 * j + 3] = d[at + 4 * j + 3] & 0x0F | (0xD0 if w == 64 else 0x90)
            d = bytes(d)
            continue
        size, first = tuple(s.get('size', (64, 32))), s['tile']
        bank = s.get('bank', bank_of.get(first, 0))
        pal = Palette({k: c for k, c in enumerate(flat[bank * 16:bank * 16 + 16]) if k})
        cell = get4(tiles, s.get('copy', first), size)
        if 'cut' in s:                                      # a piece of a redrawn background
            n, k, x, y = s['cut']
            other = a_background(n, k)
            for j in range(size[1]):
                for i in range(size[0]):
                    c = other[1].get(other[0][y + j][x + i]) if other[0][y + j][x + i] else None
                    cell[j][i] = pal.near(c) if c else 0
        if 'copy' not in s and 'text' in s or 'clear' in s:
            x0, y0, x1, y1 = s.get('clear', (0, 0, *size))
            fill = s.get('fill', 0)
            for y in range(y0, y1):
                for x in range(x0, x1):
                    cell[y][x] = fill
        for t in s['text'] if isinstance(s.get('text'), list) else [s] if 'text' in s else []:
            style = t.get('style', s.get('style', 'name'))
            _, _, ink, shade, _ = STYLE[style]
            x = t.get('x', 0)
            a, b = lettering(t['text'], style, t.get('width', size[0] - x), size, x, t.get('y', 12), t.get('align', s.get('align', 'center')))
            for y in range(size[1]):
                for x in range(size[0]):
                    i, k = a.getpixel((x, y)) / 255, b.getpixel((x, y)) / 255
                    under = cell[y][x]
                    if under:                                               # on a painted ground (a tag, a button)
                        ground = pal.colours[under]
                        c = mix(ink, mix(shade, ground, k) if shade else ground, i)
                        cell[y][x] = pal.near(c) if i or k else under
                    elif i > .3 or k > .45:
                        cell[y][x] = pal.near(mix(ink, shade or BLACK, min(1, i * 1.15)))
        put4(tiles, first, size, cell)
    return d[:h[4]] + bytes(tiles) + d[h[4] + h[5]:]


def ground(d: bytes):
    """A background as colour numbers, 256x256, its palette, and the bits above each cell's tile number."""
    h = struct.unpack_from('<8H', d)
    wide = h[0] == 6
    tiles, cells = d[h[4]:h[4] + h[5]], struct.unpack_from(f'<{h[7] // 2}H', d, h[6])
    flat = dump_gfx.colours(d[h[2]:h[2] + h[3]])
    if not h[0]:                                            # a palette for every scanline
        return h, wide, tiles, cells, [dict(enumerate(dump_gfx.colours(d[h[2] + 4 + 32 * k:h[2] + 36 + 32 * k]))) for k in range(d[h[2] + 2])]
    top = max(tiles)
    base = 0 if not wide or top < len(flat) else 112 if top < 112 + len(flat) <= 256 else 256 - len(flat)
    return h, wide, tiles, cells, {base + k: c for k, c in enumerate(flat) if base + k}


def letter(c: tuple, slack: int = 0) -> bool:
    """White or black: what the game's lettering is made of."""
    return min(c) > 215 - slack or max(c) < 40 + slack // 2


def tile_at(tiles: bytes, n: int, wide: bool) -> tuple:
    return tuple(tiles[n * 64:n * 64 + 64]) if wide else tuple(dump_gfx.tile4(tiles, n))


def flip(t: tuple, bits: int) -> tuple:
    rows = [t[k:k + 8] for k in range(0, 64, 8)]
    if bits & 2:
        rows = rows[::-1]
    return tuple(v for r in rows for v in (r[::-1] if bits & 1 else r))


def background(d: bytes, steps: list, name: str) -> bytes:
    h, wide, tiles, cells, colours = ground(d)
    pal, count = Palette(colours) if isinstance(colours, dict) else None, len(tiles) // (64 if wide else 32)
    px = [[0] * 256 for _ in range(256)]
    for i, c in enumerate(cells):
        t = flip(tile_at(tiles, c & 1023, wide), c >> 10 & 3)
        for k, v in enumerate(t):
            px[i // 32 * 8 + k // 8][i % 32 * 8 + k % 8] = v
    before = [r[:] for r in px]
    lines = colours if isinstance(colours, list) else None
    first = d[h[2]] if lines else 0
    if not lines:
        colours = {0: BLACK, **colours}
    if lines:
        line_steps(px, lines, first, steps)
    for s in () if lines else steps:
        if 'logo' in s:
            logo(px, colours, pal, s)
            continue
        if 'wipe' in s:
            x0, y0, x1, y1 = s['wipe']
            for y in range(y0, y1):
                px[y][x0:x1] = [0] * (x1 - x0)
        if 'erase' in s:
            x0, y0, x1, y1 = s['erase']
            far, usual = s.get('ink', 60), []
            if s.get('letters'):
                erase_letters(px, colours, s['erase'])
                continue
            if s.get('solid'):
                a, b = s['usual']
                usual = collections.Counter(v for y in range(y0, y1) for v in px[y][a:b] if v and sum(colours[v]) < s['dark']).most_common(1)
                for y in range(y0, y1):
                    px[y][x0:x1] = [usual[0][0]] * (x1 - x0)
                continue
            for y in range(y0, y1):
                a, b = s.get('usual', (max(0, x0 - 8), min(256, x1 + 24)))
                ok = [v for v in px[y][a:b] if v and (sum(colours[v]) < s['dark'] if 'dark' in s else not letter(colours[v]))]
                usual = collections.Counter(ok).most_common(1) or usual
                u = colours[usual[0][0]]
                bad = [sum(abs(p - q) for p, q in zip(colours[px[y][x]], u)) > far for x in range(x0, x1)]
                bad = [any(bad[max(0, k - 1):k + 2]) for k in range(len(bad))]
                if s.get('flat'):
                    bad = [True] * len(bad)
                clean = [x for x in range(a, b) if px[y][x] and (not x0 <= x < x1 or not bad[x - x0])
                         and sum(abs(p - q) for p, q in zip(colours[px[y][x]], u)) <= far]
                for x in range(x0, x1):
                    if bad[x - x0] and px[y][x]:
                        px[y][x] = px[y][min(clean, key=lambda c: abs(c - x))] if clean and not s.get('flat') else usual[0][0]
        if 'text' in s:
            style, (x, y) = s['style'], s['at']
            _, _, ink, shade, _ = STYLE[style]
            a, b = lettering(s['text'], style, s['width'], (256, 256), x, y, s.get('align', 'left'))
            box = ImageChops.lighter(a, b).getbbox()
            for yy in range(box[1], box[3]):
                for xx in range(box[0], box[2]):
                    i, k = a.getpixel((xx, yy)) / 255, b.getpixel((xx, yy)) / 255
                    if s.get('clear') and not px[yy][xx]:
                        if i > .25:
                            px[yy][xx] = pal.near(mix(ink, BLACK, i))
                    elif i or k:
                        if not px[yy][xx]:
                            raise ValueError(f'{s["text"]!r} runs onto the clear part of the picture at {xx},{yy}')
                        under = colours[px[yy][xx]]
                        px[yy][xx] = pal.near(mix(ink, mix(shade, under, k) if shade else under, i))
    # cells that did not change keep their tile; the others take a tile that is there already, a freed one, or a new one
    new, changed = list(cells), []
    have = {}
    for i, c in enumerate(cells):
        x, y = i % 32 * 8, i // 32 * 8
        if all(px[y + k][x:x + 8] == before[y + k][x:x + 8] for k in range(8)):
            for bits in range(4):
                have.setdefault(flip(tile_at(tiles, c & 1023, wide), bits), (c & 1023, bits))
        else:
            changed.append((i, tuple(v for k in range(8) for v in px[y + k][x:x + 8])))
    kept = {c & 1023 for i, c in enumerate(cells) if i not in {j for j, _ in changed}}
    size = 64 if wide else 32
    free, out = [n for n in range(count) if n not in kept and any(c & 1023 == n for c in cells)], bytearray(tiles)
    for i, t in changed:
        if t not in have:
            n = free.pop(0) if free else len(out) // size
            data = bytes(t) if wide else bytes(t[k] | t[k + 1] << 4 for k in range(0, 64, 2))
            out[n * size:n * size + size] = data
            for bits in range(4):
                have.setdefault(flip(t, bits), (n, bits))
        n, bits = have[t]
        new[i] = cells[i] & 0xF000 | bits << 10 | n
    room = max(count, game.PICTURE_ROOM.get(name, 224 if wide else 0))
    if wide and room < len(out) // size <= room + 8:
        squeeze(out, new, len(out) // size - room, colours)
    if len(out) // size > room:
        raise ValueError(f'{len(out) // size} tiles, there is room for {room}')
    head = list(h)
    grown = len(out) - len(tiles)
    head[5] += grown
    if h[6] > h[4]:
        head[6] += grown
    body = bytearray(d[:h[4]] + bytes(out) + d[h[4] + h[5]:])
    struct.pack_into('<8H', body, 0, *head)
    struct.pack_into(f'<{len(new)}H', body, head[6], *new)
    for k, line in enumerate(lines or ()):
        struct.pack_into('<16H', body, h[2] + 4 + 32 * k, *(c[0] * 31 // 255 | c[1] * 31 // 255 << 5 | c[2] * 31 // 255 << 10 for c in line.values()))
    return bytes(body)


def erase_letters(px: list, colours: dict, box: list, slack: int = 60) -> None:
    """Over a drawing: only white and black go, each to its nearest neighbour."""
    x0, y0, x1, y1 = box
    bad = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if px[y][x] and letter(colours[px[y][x]], slack)}
    bad = {(x + i, y + j) for x, y in bad for i in (-1, 0, 1) for j in (-1, 0, 1) if x0 <= x + i < x1 and y0 <= y + j < y1 and px[y + j][x + i]}
    fill = {}
    for x, y in bad:
        near = [(i * i + 3 * j * j, x + i, y + j) for i in range(-9, 10) for j in range(-6, 7)
                if y0 - 6 <= y + j < y1 and 0 <= x + i < 256 and px[y + j][x + i] and (x + i, y + j) not in bad
                and not letter(colours[px[y + j][x + i]], slack)]
        if near:
            _, i, j = min(near)
            fill[x, y] = px[j][i]
    for (x, y), v in fill.items():
        px[y][x] = v


def line_steps(px: list, lines: list, first: int, steps: list) -> None:
    """A picture with a palette for every scanline: work in true colour, then choose each changed row's 15 colours again."""
    rows = {y: [lines[y - first][v] if v else None for v in px[y]] for y in range(first, first + len(lines))}
    changed, held = set(), collections.defaultdict(set)
    for s in steps:
        if 'erase' in s:                                    # pale letters with a dark shadow to the lower right
            x0, y0, x1, y1 = s['erase']
            pale = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if min(rows[y][x] or BLACK) > 120 and max(rows[y][x]) - min(rows[y][x]) < 60}
            bad = {(x + i, y + j) for x, y in pale for i in (-1, 0, 1, 2) for j in (-1, 0, 1, 2) if x0 <= x + i < x1 and y0 <= y + j < y1}
            fill = {}
            for x, y in bad:
                near = min(((i * i + 2 * j * j, x + i, y + j) for i in range(-12, 13) for j in range(-8, 9)
                            if y + j in rows and 0 <= x + i < 256 and (x + i, y + j) not in bad and rows[y + j][x + i]), default=None)
                if near:
                    fill[x, y] = rows[near[2]][near[1]]
            for (x, y), c in fill.items():
                rows[y][x] = c
                changed.add(y)
        elif 'oval' in s:                                   # finish an oval vignette whose foot was under the letters
            cx, cy, rx, ry, y0, (x0, x1) = s['oval']
            for y in range(y0, y0 + s['rows']):
                for x in range(x0, x1):
                    far = math.hypot((x - cx) / rx, (y - cy) / ry)
                    src = rows[y0 - 1 - (y - y0) // 3][x] if far < 1 else None
                    rows[y][x] = mix(src, BLACK, min(1, max(0, (1 - far) / .2))) if src else BLACK
                changed.add(y)
        else:
            style, (x, y) = s['style'], s['at']
            _, _, ink, shade, _ = STYLE[style]
            a, b = lettering(s['text'], style, s['width'], (256, 256), x, y, s.get('align', 'left'))
            box = ImageChops.lighter(a, b).getbbox()
            for yy in range(box[1], box[3]):
                changed.add(yy)
                held[yy] |= {ink, shade}
                for xx in range(box[0], box[2]):
                    i, k = a.getpixel((xx, yy)) / 255, b.getpixel((xx, yy)) / 255
                    if i or k:
                        rows[yy][xx] = mix(ink, mix(shade, rows[yy][xx] or BLACK, k), i)
    for y in changed:
        rows[y] = [c and (BLACK if max(c) < 12 else tuple(round(v) for v in c)) for c in rows[y]]
        solid = [c for c in rows[y] if c]
        if solid.count(BLACK) > 30:
            held[y].add(BLACK)
        solid = sorted(set(solid) - held[y]) or [BLACK]     # each colour once: the plain ground must not crowd out the drawing
        strip = Image.new('RGB', (len(solid), 1))
        strip.putdata(solid)
        q = strip.quantize(15 - len(held[y]), Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        found = q.getpalette()[:3 * len(q.getcolors())]
        colours = sorted(held[y]) + [tuple(found[i:i + 3]) for i in range(0, len(found), 3)]
        line = {k + 1: c for k, c in enumerate(colours)}
        pal = Palette(line)
        px[y] = [pal.near(c) if c else 0 for c in rows[y]]
        lines[y - first] = {0: BLACK, **line, **{k: BLACK for k in range(len(line) + 1, 16)}}


def logo(px: list, colours: dict, pal: Palette, s: dict) -> None:
    """The title: the game's ornament and the ground below it stay, its lettering goes, ours stands above in the same blues."""
    keep, pale = s['keep'], (246, 246, 246)
    for y in range(256):
        for x in range(256):
            c = colours[px[y][x]]
            if y < keep:
                px[y][x] = 0
            elif px[y][x] and (c[0] < 130 and c[2] > 150 and c[2] - c[0] > 70 and c[1] < 150):
                px[y][x] = pal.near(pale)
    x0, y0, x1, y1 = s['plate']                             # ground of the line of small text
    for j in range(y0, y1):
        for i in range(x0, x1):
            if px[j][i] or 90 < i < 165:
                px[j][i] = pal.near(pale)
    f, (x, y) = ImageFont.truetype(str(game.REPO / 'src/font' / FONT['black']), s['size'], layout_engine=ImageFont.Layout.BASIC), s['at']
    ink = Image.new('L', (256, 256))
    ImageDraw.Draw(ink).text((x, y), s['logo'], font=f, fill=255, anchor='ms', stroke_width=0)
    edge = Image.new('L', (256, 256))
    for i, j in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        edge = ImageChops.lighter(edge, ImageChops.offset(ink, i, j))
    halo = {(i, j) for i in range(-6, 7) for j in range(-6, 7) if i * i + j * j <= 36}
    near = {(i, j) for i, j in halo if i * i + j * j <= 20}
    solid = [(i, j) for j in range(256) for i in range(256) if ink.getpixel((i, j)) > 100]
    wide, tight = ({(i + p, j + q) for i, j in solid for p, q in shape} for shape in (halo, near))
    for j in {j for _, j in tight}:                         # no picture between the two words
        row = sorted(i for i, q in tight if q == j)
        if j > y - s['size'] // 2:
            tight |= {(i, j) for p, q in zip(row, row[1:]) if 1 < q - p < 24 for i in range(p, q)}
    for i, j in wide | tight:
        if (i, j) in tight or (i + j) % 2:                  # a ragged rim, like the original's
            if not px[j][i] or j < keep + 4:
                px[j][i] = pal.near(pale if (i, j) in tight else (213, 226, 240))
    low, high = y - s['size'] * 3 // 4, y
    for j in range(256):
        blue = mix((40, 48, 180), (82, 135, 226), min(1, max(0, (j - low) / (high - low))))
        for i in range(256):
            v, e = ink.getpixel((i, j)) / 255, edge.getpixel((i, j)) / 255
            if v or e:
                px[j][i] = pal.near(mix(blue, mix((150, 158, 190), pale, e), v))


def squeeze(tiles: bytearray, cells: list, over: int, colours: dict) -> None:
    """Lose `over` 8bpp tiles: the two most alike become one, `over` times. Only for differences nobody can see."""
    for _ in range(over):
        n = len(tiles) // 64
        t = [[colours[v] for v in tiles[k * 64:k * 64 + 64]] for k in range(n)]
        mean = [tuple(sum(c[i] for c in x) / 64 for i in range(3)) for x in t]
        best = (1 << 30, 0, 0)
        for i in range(n):
            for j in range(i):
                if sum(abs(p - q) for p, q in zip(mean[i], mean[j])) < 12:
                    best = min(best, (sum(abs(p - q) for c, e in zip(t[i], t[j]) for p, q in zip(c, e)), i, j))
        far, gone, stays = best
        if far > 64 * 12:
            raise ValueError(f'the closest two tiles differ by {far // 64} a pixel: too much to merge')
        last = n - 1
        cells[:] = [c & 0xFC00 | (stays if c & 1023 == gone else gone if c & 1023 == last else c & 1023) for c in cells]
        tiles[gone * 64:gone * 64 + 64] = tiles[last * 64:]
        del tiles[last * 64:]


def a_background(n: int, k: int) -> tuple[list, dict]:
    """Pixels and palette of a background after our own steps."""
    d = background(archive.Archives(game.ROM.read_bytes()).read(n, k), json.loads(SPEC.read_text())[f'{n}:{k}'], f'{n}:{k}')
    _, wide, tiles, cells, colours = ground(d)
    px = [[0] * 256 for _ in range(256)]
    for i, c in enumerate(cells):
        for q, v in enumerate(flip(tile_at(tiles, c & 1023, wide), c >> 10 & 3)):
            px[i // 32 * 8 + q // 8][i % 32 * 8 + q % 8] = v
    return px, colours


def redrawn(a: archive.Archives, wanted=None):
    """(archive, entry, new file) of every picture in the list."""
    for name, steps in json.loads(SPEC.read_text()).items():
        if name.startswith('_') or wanted and name not in wanted:
            continue
        n, k = map(int, name.split(':'))
        d = a.read(n, k)
        try:
            if struct.unpack_from('<H', d)[0] == 8:
                co = struct.unpack_from('<H', d, 16)[0]
                banks = {}
                for q in range(d[co + 4]):
                    t = struct.unpack_from('<H', d, co + 8 + 12 * q + 4)[0]
                    banks.setdefault(t & 1023, t >> 12)
                yield n, k, sprite(d, steps, banks)
            else:
                yield n, k, background(d, steps, name)
        except (ValueError, KeyError) as e:
            raise ValueError(f'{name}: {e}') from e


def apply(rom: bytearray, report) -> None:
    """Put them in the ROM: in the original's place when they fit, else in the room the other redrawn pictures leave, else in PICTURES."""
    a = archive.Archives(bytes(rom))
    spare, homeless, drawn, done = [list(game.PICTURES)], [], {}, 0
    for n, k, new in redrawn(a):
        where, size, flag = a.entries(n)[k]
        drawn[n, k] = new
        packed = archive.lz(new) if flag else new + bytes(-len(new) % 4)   # the staff roll reads its pages straight from the ROM
        if flag and archive.unlz(packed) != new:
            report.fail('picture', f'{n}:{k}', 'does not unpack to what was drawn')
        room = size + -size % 4
        if len(packed) <= room:
            place(rom, a, n, k, where, packed)
        else:
            spare.append([where, where + room])
            homeless.append((len(packed), n, k, packed))
        done += 1
    spare.sort()
    joined = []
    for s in spare:
        if joined and joined[-1][1] == s[0]:
            joined[-1][1] = s[1]
        else:
            joined.append(s)
    for size, n, k, packed in sorted(homeless, reverse=True):
        fits = [s for s in joined if s[1] - s[0] >= size and s[0] >= a.base[n]]   # offsets count up from the archive
        if not fits:
            report.fail('picture', f'{n}:{k}', f'no room for {size} bytes')
            continue
        s = min(fits, key=lambda s: s[1] - s[0])
        place(rom, a, n, k, s[0], packed)
        s[0] += size
    built = archive.Archives(bytes(rom))
    for (n, k), new in drawn.items():
        if built.read(n, k)[:len(new)] != new:
            report.fail('picture', f'{n}:{k}', 'the game would not read back what was drawn')
    print(f'pictures: {done} redrawn, {len(homeless)} moved')


def place(rom: bytearray, a: archive.Archives, n: int, k: int, where: int, packed: bytes) -> None:
    rom[where:where + len(packed)] = packed
    struct.pack_into('<II', rom, a.base[n] + 4 + 12 * k, where - a.base[n], len(packed))


def main() -> None:
    out = game.REPO / 'reference/gfx/en'
    out.mkdir(parents=True, exist_ok=True)
    for n, k, d in redrawn(archive.Archives(game.ROM.read_bytes()), set(sys.argv[1:])):
        if struct.unpack_from('<H', d)[0] == 8:
            screen, tiles = dump_gfx.sprites(d, game.EXTRA.get((n, k), {}))
            tiles.save(out / f'{n}-{k:04d}-tiles.png')
        else:
            dump_gfx.background(d).save(out / f'{n}-{k:04d}.png')
        print(f'{n}:{k}')


if __name__ == '__main__':
    main()
