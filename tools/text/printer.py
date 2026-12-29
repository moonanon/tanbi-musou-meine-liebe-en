"""Build step: the proportional English font and the text engine (tools/engine/engine.c, built with clang and ld.lld).

Functions in HOOKS become jumps to ours. The string buffers double, and both choice handlers measure their own source text
instead of the expanded copy (their jump list sits right behind the source). Name entry's cursor follows the letters' widths."""

import json
import struct
import subprocess
import tempfile
from pathlib import Path

import archive
import charmap
import game
from PIL import Image

FONT = game.REPO / 'src/font/en-vwf'
SOURCE = game.REPO / 'tools/engine/engine.c'
TOP = 3                                     # first inked row of the font's 8x16 cells
HOOKS = {'draw': 0x8768, 'advance': 0x8954, 'retreat': 0x8978, 'expand': 0xD120, 'shuffle': 0xD9E0,
         'full': 0x8A4C, 'slot': 0x8928, 'key': 0x16118, 'pack': 0x77E0, 'unpack': 0x7868}
FIRST = {0x8768: 0xB5F0, 0x8954: 0xB510, 0x8978: 0xB510, 0xD120: 0xB5F0, 0xD9E0: 0xB5F0,
         0x8A4C: 0x0400, 0x8928: 0xB510, 0x16118: 0xB5F0, 0x77E0: 0xB570, 0x7868: 0xB570}
VENEER = 0x16128                            # in the body `key` replaced: a jump near enough to call
CURSOR = 0x156F4                            # count * 7: two instructions, now a call to `cursor`
HALFWORDS = {0x7A60: (0x0040, 0x0080),      # string buffer: 0x80 << 1 bytes -> 0x80 << 2
             0xDC94: (0x6800, 0x1C28),      # choice: measure r5, the source
             0xDF10: (0x6800, 0x1C30),      # choice in random order: measure r6
             0x155AA: (0x22A0, 0x22AF),     # name entry: the nickname starts 15 px further right, after a longer label
             0x156FA: (0x32A0, 0x32AF), 0x15700: (0x3A70, 0x3A7F),   # its cursor; the name's stays
             0x16BC6: (0x226E, 0x2278), 0x16BE2: (0x226E, 0x2278),   # confirmation: both names 10 px further right
             # planner: the figures stand 6 px apart instead of 8, and further right, so that the words before them have room
             0xC3FC: (0x3108, 0x3106), 0xC414: (0x3110, 0x310C),
             **{0x20BAC + 8 * i: (x, x + (6 if i < 3 else 5)) for i, x in enumerate((56, 56, 56, 112, 112, 160, 160, 208, 208))},
             # choices not under the cursor: 12/16 solid instead of 8/16, on every screen with a list
             **{at: (0x2008, 0x2004) for at in (0xAB62, 0xE1FA, 0xE8D8, 0xF25E, 0xF8D4, 0x10E0C, 0x1129C, 0x11A64)}}
LATIN = {**{0xCB + i: chr(48 + i) for i in range(10)}, **{0xDC + i: chr(65 + i) for i in range(26)},
         **{0xFC + i: chr(97 + i) for i in range(25)}}      # what name entry types and the game prints numbers with


def widths() -> bytes:
    """Pen advance of every glyph code."""
    table = bytearray(charmap.advance(c) for c in range(0xF00))
    en = json.loads(FONT.with_suffix('.json').read_text())['widths']
    for i, c in enumerate(charmap.LETTERS):
        table[charmap.ASCII + i] = en[c]
    for code, c in LATIN.items():
        table[code] = en[c]
    return bytes(table)


WIDTHS = widths()


def glyph(sheet: Image.Image, c: str) -> bytes:
    """The game's own look: ink is colour 4, with a shade of colour 1 on its right."""
    n, out = charmap.LETTERS.index(c), bytearray(72)
    for y in range(12):
        ink = [x < 8 and sheet.getpixel((n % 16 * 8 + x, n // 16 * 16 + TOP + y)) > 0 for x in range(9)]
        for x in range(9):
            v = 4 if ink[x] else 1 if x and ink[x - 1] else 0
            out[y * 6 + x // 2] |= v << 4 * (x & 1)
    return bytes(out)


def compile_engine() -> tuple[bytes, dict[str, int]]:
    with tempfile.TemporaryDirectory() as d:
        def run(*cmd):
            r = subprocess.run(cmd, cwd=d, capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(f'{cmd[0]}: {r.stderr}')
            return r.stdout
        run('clang', '--target=armv4t-none-eabi', '-mthumb', '-Os', '-ffreestanding', '-fno-builtin', '-fno-jump-tables', '-Wall',
            '-c', str(SOURCE), '-o', 'e.o')
        run('ld.lld', '-e', '0', f'-Ttext={0x08000000 + game.ENGINE_CODE:#x}', f'--defsym=WIDTH={0x08000000 + game.ENGINE_WIDTH:#x}',
            f'--defsym=BANK={0x08000000 + game.ENGINE_BANK:#x}', 'e.o', '-o', 'e.elf')
        run('llvm-objcopy', '-O', 'binary', '--only-section=.text', 'e.elf', 'e.bin')
        names = {n: int(v, 16) for v, _, n in (ln.split() for ln in run('llvm-nm', 'e.elf').splitlines() if len(ln.split()) == 3)}
        return (Path(d) / 'e.bin').read_bytes(), names


def jump(to: int) -> bytes:
    """bx pc; nop; (ARM) ldr ip, [pc]; bx ip; .word to|1: keeps r0-r3, which hold arguments."""
    return struct.pack('<HHIII', 0x4778, 0x46C0, 0xE59FC000, 0xE12FFF1C, to | 1)


def apply(rom: bytearray, report) -> None:
    code, names = compile_engine()
    if len(code) > game.ENGINE_BANK - game.ENGINE_CODE:
        report.fail('limit', 'engine', f'{len(code)} bytes of code')
    if any(rom[game.FREE[0]:game.FREE[1]]):
        report.fail('bytes', 'free', 'the empty area is not empty')
    rom[game.ENGINE_WIDTH:game.ENGINE_WIDTH + len(WIDTHS)] = WIDTHS
    rom[game.ENGINE_CODE:game.ENGINE_CODE + len(code)] = code
    for name, at in HOOKS.items():
        if struct.unpack_from('<H', rom, at)[0] != FIRST[at] or at % 4:
            report.fail('bytes', f'{at:#x}', f'not the start of the function {name} replaces')
        rom[at:at + 16] = jump(names[name])
    for at, (was, now) in HALFWORDS.items():
        if struct.unpack_from('<H', rom, at)[0] != was:
            report.fail('bytes', f'{at:#x}', f'not the expected {was:#06x}')
        struct.pack_into('<H', rom, at, now)
    if rom[CURSOR:CURSOR + 4] != struct.pack('<HH', 0x00D0, 0x1A80):
        report.fail('bytes', f'{CURSOR:#x}', 'not the cursor sum')
    rom[VENEER:VENEER + 16] = jump(names['cursor'])
    far = VENEER - (CURSOR + 4)
    struct.pack_into('<HH', rom, CURSOR, 0xF000 | far >> 12 & 0x7FF, 0xF800 | far >> 1 & 0x7FF)
    base = archive.Archives(bytes(rom)).entries(game.FONT_ENTRY[0])[game.FONT_ENTRY[1]][0]
    sheet = Image.open(FONT.with_suffix('.png')).convert('1')
    # the sheet's ink is whichever colour the blank cell of ' ' is not
    if sheet.getpixel((0, 0)):
        sheet = sheet.point(lambda v: 0 if v else 255)
    for c, ch in {**{charmap.ASCII + i: c for i, c in enumerate(charmap.LETTERS)}, **LATIN}.items():
        rom[base + c * 72:base + c * 72 + 72] = glyph(sheet, ch)
