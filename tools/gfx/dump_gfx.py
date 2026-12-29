#!/usr/bin/env python3
"""Every picture of the resource archives as PNG, with labelled contact sheets, in reference/gfx/ (gitignored).

    /usr/bin/python3 -I tools/gfx/dump_gfx.py            # everything
    /usr/bin/python3 -I tools/gfx/dump_gfx.py 6 5:3      # archive 6, and entry 3 of archive 5

png/<archive>-<entry>.png: a background as the 256x256 map draws it (blank rows below 160 cut off); a sprite file as its cells sit on
the screen. png/<archive>-<entry>-tiles.png: a sprite file's whole tile data cut into frames, tile number above each.
sheet/<archive>-NN.png: the same pictures, labelled.

Formats (u16, little endian). All start: +0 type, +2 0, +4 palette offset (always 0x18), +6 palette size, +8 tiles offset,
+A tiles size. Tiles are the GBA's own 8x8 tiles, unpacked. Palettes are BGR555.
  type 0  "HBP": 4bpp background with a palette for every scanline. +C map offset, +E map size (0x800, 32x32 GBA map entries).
          Palette block: u8 first line, u8 last line, u8 lines, u8 4, then 16 colours for each of those lines.
  type 5  4bpp background, one palette of 16 (0x20 bytes); map as above. The loader fills in the palette bank.
  type 6  8bpp background; palette of 6, 7, 10 or 15 x 16 colours, map as above. The tiles' colour numbers start
          where the screen loads the palette: colour 0, 112 (0x050000E0) or the end of the 256.
  type 8  sprites, 4bpp, 1D mapping. +10 cells offset, +12 size, +14 animations offset, +16 size.
          Cells: 'SPR ', u8 count, u8 palettes, u16 size, then 12 bytes each: OAM attributes 0 1 2, u16 0, s16 animation (-1 none), 0.
          Animations: 'ANIM', u16 count, u16 size, then {u16 frames, u16 offset from 'ANIM'} each, then frames
          {u16 tile, u8 duration, u8 flags << 4 | palette bank}.
Entries with no such header are bare palettes (2:2-13, 6:36) and are drawn as swatches; 8:0 is 16 zero bytes.
"""

import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rom'))
import game  # noqa: E402
from archive import Archives  # noqa: E402

OUT = game.REPO / 'reference' / 'gfx'
SIZES = {0: ((8, 8), (16, 16), (32, 32), (64, 64)), 1: ((16, 8), (32, 8), (32, 16), (64, 32)),
         2: ((8, 16), (8, 32), (16, 32), (32, 64))}         # OAM shape -> size
# sprite tiles the file's own cells do not reach, or reach at another size: (archive, entry) -> first tile -> size, palette bank
BACK = (255, 0, 255)                                        # behind sprites


def colours(d: bytes) -> list[tuple[int, int, int]]:
    return [tuple((c >> s & 31) * 255 // 31 for s in (0, 5, 10)) for c in struct.unpack(f'<{len(d) // 2}H', d[:len(d) & ~1])]


def tile4(t: bytes, n: int) -> list[int]:
    b = t[n * 32:n * 32 + 32].ljust(32, b'\0')
    return [x for v in b for x in (v & 15, v >> 4)]


def background(d: bytes) -> Image.Image:
    kind, _, po, ps, to, ts, mo, ms = struct.unpack_from('<8H', d)
    pal, tiles, cells = d[po:po + ps], d[to:to + ts], struct.unpack_from(f'<{ms // 2}H', d, mo)
    img = Image.new('RGB', (256, 256))
    px = img.load()
    if kind == 0:
        first, last, count, _ = pal[:4]
        lines = [colours(pal[4 + 32 * k:36 + 32 * k]) for k in range(count)]
        assert last - first + 1 == count
    else:
        flat = colours(pal)
        top = max(tiles)
        base = 0 if kind == 5 or top < len(flat) else 112 if top < 112 + len(flat) <= 256 else 256 - len(flat)
        flat = ([flat[0]] * base + flat + [flat[0]] * 256)[:256]
    for i, c in enumerate(cells):
        n = c & 1023
        t = tiles[n * 64:n * 64 + 64].ljust(64, b'\0') if kind == 6 else tile4(tiles, n)
        x0, y0 = i % 32 * 8, i // 32 * 8
        for k, v in enumerate(t):
            x, y = k % 8, k // 8
            x, y = x0 + (7 - x if c & 1024 else x), y0 + (7 - y if c & 2048 else y)
            px[x, y] = lines[min(max(y - first, 0), count - 1)][v] if kind == 0 else flat[v]
    wide, tall = (img.crop(box).getcolors(1) is None for box in ((240, 0, 256, 256), (0, 160, 256, 256)))
    return img.crop((0, 0, 256 if wide else 240, 256 if tall else 160))


def frame(tiles: bytes, n: int, size: tuple[int, int], pal: list) -> Image.Image:
    img = Image.new('RGBA', size)
    px = img.load()
    for k in range(size[0] * size[1] // 64):
        for j, v in enumerate(tile4(tiles, n + k)):
            if v:
                px[k * 8 % size[0] + j % 8, k * 8 // size[0] * 8 + j // 8] = (*pal[v % len(pal)], 255)
    return img


def sprites(d: bytes, extra: dict) -> tuple[Image.Image, Image.Image]:
    _, _, po, ps, to, ts, _, _, co, _, ao, _ = struct.unpack_from('<12H', d)
    flat, tiles = colours(d[po:po + ps]), d[to:to + ts]
    banks = [flat[k:k + 16] for k in range(0, len(flat), 16)]
    assert d[co:co + 4] == b'SPR ' and d[ao:ao + 4] == b'ANIM'
    cells = [struct.unpack_from('<4Hh', d, co + 8 + 12 * k) for k in range(d[co + 4])]
    anims = []
    for k in range(struct.unpack_from('<H', d, ao + 4)[0]):
        count, at = struct.unpack_from('<2H', d, ao + 8 + 4 * k)
        anims.append([struct.unpack_from('<H2B', d, ao + at + 4 * j) for j in range(count)])
    known, screen = {}, Image.new('RGB', (256, 256), BACK)
    for a0, a1, a2, _, anim in reversed(cells):
        size, bank = SIZES[a0 >> 14][a1 >> 14], a2 >> 12
        known[a2 & 1023] = (size, bank)
        for tile, _, flags in anims[anim] if 0 <= anim < len(anims) else ():
            known.setdefault(tile & 1023, (size, flags & 15))
        s = frame(tiles, a2 & 1023, size, banks[bank % len(banks)])
        s = s.transpose(Image.FLIP_LEFT_RIGHT) if a1 & 0x1000 else s
        s = s.transpose(Image.FLIP_TOP_BOTTOM) if a1 & 0x2000 else s
        x, y = a1 & 511, a0 & 255
        screen.paste(s, (x - 512 if x > 255 else x, y - 256 if y > 200 else y), s)
    known.update(extra)
    # every tile once, cut where the cells and animations cut it
    parts, n, how = [], 0, next(iter(known.values()), ((32, 32), 0))
    while n * 32 < len(tiles):
        how = known.get(n, how)
        step = how[0][0] * how[0][1] // 64
        stop = min([k for k in known if n < k < n + step], default=n + step)
        size = (32, 16) if step == 32 and stop - n == 8 else how[0]     # the code narrows a 64x32 cell for short words
        parts.append((n, frame(tiles[:stop * 32], n, size, banks[how[1] % len(banks)])))
        n = stop
    return screen.crop(screen_box(screen)), pack([(str(n), p) for n, p in parts], 256)


def screen_box(img: Image.Image) -> tuple[int, int, int, int]:
    from PIL import ImageChops
    return ImageChops.difference(img, Image.new('RGB', img.size, BACK)).getbbox() or (0, 0, 8, 8)


def pack(parts: list, width: int, scale: int = 1) -> Image.Image:
    """Labelled pictures in rows."""
    parts = [(label, p.resize((p.width * scale, p.height * scale), Image.NEAREST)) for label, p in parts]
    at, x, y, row = [], 0, 0, 0
    for label, p in parts:
        w = max(p.width, 6 * len(label)) + 4
        if x and x + w > width:
            x, y, row = 0, y + row, 0
        at.append((x, y))
        x, row = x + w, max(row, p.height + 15)
    out = Image.new('RGB', (width, y + row), (40, 40, 60))
    draw = ImageDraw.Draw(out)
    for (label, p), (x, y) in zip(parts, at):
        draw.text((x + 1, y), label, fill=(255, 255, 0))
        if p.mode == 'RGBA':
            out.paste(BACK, (x, y + 12, x + p.width, y + 12 + p.height))
            out.paste(p, (x, y + 12), p)
        else:
            out.paste(p, (x, y + 12))
    return out


def swatches(d: bytes) -> Image.Image:
    c = colours(d)
    img = Image.new('RGB', (128, 8 * ((len(c) + 15) // 16)))
    for k, v in enumerate(c):
        img.paste(v, (k % 16 * 8, k // 16 * 8, k % 16 * 8 + 8, k // 16 * 8 + 8))
    return img


def main() -> None:
    a = Archives(game.ROM.read_bytes())
    wanted = [tuple(int(x) for x in w.split(':')) for w in sys.argv[1:]] or [(n,) for n in game.PICTURE_ARCHIVES]
    for folder in ('png', 'sheet'):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    for w in wanted:
        n, parts = w[0], []
        for k in [w[1]] if len(w) > 1 else range(len(a.entries(n))):
            d, name = a.read(n, k), f'{n}-{k:04d}'
            kind = struct.unpack_from('<H', d)[0] if len(d) > 288 else None
            if kind == 8:
                screen, tiles = sprites(d, game.EXTRA.get((n, k), {}))
                screen.save(OUT / 'png' / f'{name}.png')
                tiles.save(OUT / 'png' / f'{name}-tiles.png')
                parts += [(f'{n}:{k}', screen), (f'{n}:{k} tiles', tiles)]
            else:
                img = background(d) if kind in (0, 5, 6) else swatches(d)
                img.save(OUT / 'png' / f'{name}.png')
                parts.append((f'{n}:{k}' + ('' if kind is not None else ' palette'), img))
        if len(w) == 1:
            for old in (OUT / 'sheet').glob(f'{n}-*.png'):
                old.unlink()
            page, number, scale = [], 0, 1 if n in (0, 1) else 2    # small lettering is read at double size
            for p in parts + [None]:
                if p is None or page and pack(page + [p], 1048, scale).height > 1100:
                    pack(page, 1048, scale).save(OUT / 'sheet' / f'{n}-{number:02d}.png')
                    page, number = [], number + 1
                if p:
                    page.append(p)
        print(f'archive {n}: {len(parts)} pictures')


if __name__ == '__main__':
    main()
