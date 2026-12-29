#!/usr/bin/env python3
"""The script: read it from the ROM, dump it, put English back.

    /usr/bin/python3 -I tools/text/script.py dump       # reference/text/script-jp.tsv: id, kind, Japanese (never committed)
    /usr/bin/python3 -I tools/text/script.py check      # every string re-encodes to its own bytes, every file rebuilds exactly
    /usr/bin/python3 -I tools/text/script.py scene 12   # one event file in order, with who speaks

Ids: `e12.034` is command 34 of event file 12; `t66.005` is string 5 of string table 66. A newline is written `\\n` in the TSV.
An event file is {u16 count, u16 6, u16 start of the commands, count x u16 offsets}. Jumps are command numbers, so a string may
change length freely; a choice keeps its jump list right behind its text.
"""

import struct
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'rom')]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import archive  # noqa: E402
import charmap  # noqa: E402
import game  # noqa: E402

KIND = {0: 'line', 1: 'line', 3: 'speaker', 4: 'place', 5: 'choice', 6: 'choice'}
DUMP = game.REPO / 'reference/text/script-jp.tsv'


def commands(d: bytes) -> list[bytes]:
    n, _, start = struct.unpack_from('<3H', d)
    at = [start + o for o in struct.unpack_from(f'<{n}H', d, 6)] + [len(d)]
    return [d[a:b] for a, b in zip(at, at[1:])]


def holds_text(c: bytes) -> bool:
    return c[0] in game.TEXT_AT and len(c) > 3      # event file 28 has three stray 3-byte 06 commands with no text


def build(cmds: list[bytes]) -> bytes:
    offsets, body = [], b''
    for c in cmds:
        offsets.append(len(body))
        body += c
    if len(body) > 0xFFFF:
        raise ValueError(f'{len(body)} bytes of commands: over 64 KB')
    return struct.pack(f'<3H{len(cmds)}H', len(cmds), 6, 6 + 2 * len(cmds), *offsets) + body


def table(d: bytes) -> list[list[int]]:
    out, at = [], 0
    while at + 2 <= len(d):
        if b'\xff\xff' not in d[at:]:
            break                                           # padding after the last string
        codes, at = charmap.read(d, at)
        out.append(codes)
    return out


class Text:
    """One string: id, command byte (None in a table), Japanese codes."""

    def __init__(self, key, op, codes, who=None):
        self.key, self.op, self.codes, self.who = key, op, codes, who
        self.jp = charmap.decode(codes)
        self.kind = 'table' if op is None else KIND[op]


def texts(a: archive.Archives) -> list[Text]:
    out = []
    for f in game.EVENT_FILES:
        for i, c in enumerate(commands(a.read(game.SCRIPT_ARCHIVE, f))):
            if holds_text(c):
                out.append(Text(f'e{f:02d}.{i:04d}', c[0], charmap.read(c, game.TEXT_AT[c[0]])[0], c[1] if c[0] in (1, 6) else None))
    for f in game.TABLES:
        out += [Text(f't{f}.{i:03d}', None, codes) for i, codes in enumerate(table(a.read(game.SCRIPT_ARCHIVE, f)))]
    return out


def main() -> None:
    a, args = archive.Archives(game.ROM.read_bytes()), sys.argv[1:]
    every = texts(a)
    if args == ['dump']:
        DUMP.parent.mkdir(parents=True, exist_ok=True)
        DUMP.write_text(''.join(f'{t.key}\t{t.kind}\t' + t.jp.replace('\n', '\\n') + '\n' for t in every))
        print(f'{len(every)} strings, {len(set(t.jp for t in every))} different -> {DUMP}')
    elif args == ['check']:
        odd = [t.key for t in every if charmap.encode(t.jp) != t.codes]
        unknown = [t.key for t in every if '{x:' in t.jp]
        files = [f for f in game.EVENT_FILES if build(commands(a.read(7, f))) != a.read(7, f)]
        print(f'{len(every)} strings: {len(odd)} do not re-encode, {len(unknown)} hold unknown codes; '
              f'{len(files)} of {len(game.EVENT_FILES)} event files do not rebuild', odd[:5], unknown[:9], files[:5])
        sys.exit(bool(odd or files))
    elif args and args[0] == 'scene':
        for t in every:
            if t.key.startswith((f'e{int(args[1]):02d}.', f't{args[1]}.')):
                print(t.key, t.kind, '' if t.who is None else t.who, t.jp.replace('\n', ' / '))
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
