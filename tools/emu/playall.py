#!/usr/bin/python3 -I
"""Play event files headless, side by side, and check every string the game asks for against the ROM's script.

    /usr/bin/python3 -I tools/emu/playall.py                  # every event file, from its first command
    /usr/bin/python3 -I tools/emu/playall.py --files 11,25-30 # some of them
    /usr/bin/python3 -I tools/emu/playall.py --stress         # on the stress build (build.py --stress)

Jumps into each file from the state `plan-en` or `plan-st` (made on these builds by tools/emu/states.sh) and presses A. Fails when a run hangs, gives no log, or asks for a string
at an address where the script has none. It does not judge what is on screen: look at build/drive/pa-<file>/sheet.png. Branches the
variables did not take are not reached: the report says how many of each file's strings were shown, and build/playall/seen.txt which.
"""

import argparse
import concurrent.futures
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'text'), str(HERE.parent / 'rom')]
import archive  # noqa: E402
import game  # noqa: E402
import script  # noqa: E402


def places(rom: bytes) -> dict[int, str]:
    """Bus address of every event string in this ROM -> its id."""
    a, out = archive.Archives(rom), {}
    for f in game.EVENT_FILES:
        at = 0x08000000 + a.entries(game.SCRIPT_ARCHIVE)[f][0]
        cmds = script.commands(a.read(game.SCRIPT_ARCHIVE, f))
        at += 6 + 2 * len(cmds)
        for i, c in enumerate(cmds):
            if script.holds_text(c):
                out[at + game.TEXT_AT[c[0]]] = f'e{f:02d}.{i:04d}'
            at += len(c)
    return out


def play(f: int, rom: Path, base: str, presses: int, every: int) -> tuple[int, str, list[int]]:
    name = f'pa-{f:02d}'
    r = subprocess.run([sys.executable, '-I', str(HERE / 'drive.py'), '--rom', str(rom), '--base', base, '--event', str(f), '--every', str(every),
                        '--hold', '4', '--exec', f'{game.EXPAND:08x}', '--name', name, *['a'] * presses], capture_output=True, text=True)
    lines = (r.stdout + r.stderr).splitlines()
    info = next((x for x in lines if x.startswith(('OK ', 'HANG'))), lines[-1] if lines else 'no output')
    log = game.REPO / 'build/drive' / name / 'exec.log'
    asked = [int(x, 16) for x in re.findall(r'r1=(\w+)', log.read_text())] if log.exists() else []
    return f, info, asked


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--files', default='0-62')
    ap.add_argument('--stress', action='store_true')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--presses', type=int, default=60)
    ap.add_argument('--every', type=int, default=16)
    a = ap.parse_args()
    files = [n for part in a.files.split(',') for lo, _, hi in [part.partition('-')] for n in range(int(lo), int(hi or lo) + 1)]
    rom = game.BUILT['stress' if a.stress else 'en']
    where = places(rom.read_bytes())
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        runs = sorted(pool.map(lambda f: play(f, rom, 'plan-st' if a.stress else 'plan-en', a.presses, a.every), files))
    lines, seen, bad = [], set(), 0
    for f, info, asked in runs:
        ids = {where[p] for p in asked if p in where}
        stray = {p for p in asked if p not in where and 0x08000000 <= p < 0x08000000 + game.ENGINE_WIDTH}
        ok = info.startswith('OK') and not stray
        bad += not ok
        seen |= ids
        total = sum(k.startswith(f'e{f:02d}.') for k in where.values())
        lines.append(f'{"ok  " if ok else "FAIL"} event {f:02d}: {len([i for i in ids if i.startswith(f"e{f:02d}.")])} of {total} strings shown; {info}'
                     + (f'; asked for text at {", ".join(hex(p) for p in sorted(stray)[:4])}' if stray else ''))
    lines.append(f'{len(files)} files, {bad} failed; {len(seen)} of {len(where)} event strings shown')
    out = game.REPO / 'build/playall'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'report.txt').write_text('\n'.join(lines) + '\n')
    (out / 'seen.txt').write_text('\n'.join(sorted(seen)) + '\n')
    print('\n'.join(lines))
    return 1 if bad or not runs else 0


if __name__ == '__main__':
    sys.exit(main())
