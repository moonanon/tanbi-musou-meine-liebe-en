#!/usr/bin/env python3
"""Build the English ROM from the original in roms/ and the English in src/text/.

    /usr/bin/python3 -I tools/build.py                    # stops, and leaves no ROM, on any problem not listed as known
    /usr/bin/python3 -I tools/build.py --accept REASON    # record the current problems and counts as the baseline
    /usr/bin/python3 -I tools/build.py --stress           # the same game with every window filled with dummy text, to test the engine

Checks the original (size and md5), patches the text engine (text/printer.py), inserts the English (text/insert.py), reads every string
back (text/walk.py), draws the English pictures (gfx/redraw.py) and writes the ROM. Needs clang, ld.lld and llvm (nm, objcopy), and Pillow. Every fault goes to one report (tools/text/checks.py); a new one means no ROM. The ledger fails
the build when two steps change the same byte, and lists every changed range in build/changes.txt.

No game files are committed; roms/ and build/ are gitignored.
"""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / 'text'), str(HERE / 'rom'), str(HERE / 'gfx')]
import archive  # noqa: E402
import checks  # noqa: E402
import game  # noqa: E402
import insert  # noqa: E402
import printer  # noqa: E402
import redraw  # noqa: E402
import script  # noqa: E402
import stress  # noqa: E402
import walk  # noqa: E402

BUILD = game.REPO / 'build'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--accept', metavar='REASON', default='')
    ap.add_argument('--stress', action='store_true')
    a = ap.parse_args()
    if not game.ROM.exists():
        raise SystemExit(f'put the original ROM in roms/: missing {game.ROM.name}')
    original = game.ROM.read_bytes()
    if len(original) != game.SIZE or hashlib.md5(original).hexdigest() != game.MD5:
        raise SystemExit(f'{game.ROM.name}: not the original dump (want {game.SIZE} bytes, md5 {game.MD5})')
    BUILD.mkdir(exist_ok=True)
    out = game.BUILT['stress' if a.stress else 'en']
    out.unlink(missing_ok=True)                             # a failed build leaves no ROM
    rom, report = bytearray(original), checks.Report()
    ledger = checks.Ledger('rom', rom)
    printer.apply(rom, report)
    ledger.step('engine', rom, report)
    text = stress.script(script.texts(archive.Archives(original))) if a.stress else None
    done = insert.apply(rom, report, text)
    ledger.step('text', rom, report)
    redraw.apply(rom, report)
    ledger.step('pictures', rom, report)
    walk.check(bytes(rom), original, done, report)
    ledger.write(BUILD / ('changes-stress.txt' if a.stress else 'changes.txt'))
    if a.accept:
        report.accept(a.accept)
    if not report.finish(stop=not a.stress):
        print('no ROM written')
        return 1
    out.write_bytes(rom)
    changed = 'the original' if rom == original else 'changed'
    print(f'OK  {out.name}, md5 {hashlib.md5(rom).hexdigest()} ({changed})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
