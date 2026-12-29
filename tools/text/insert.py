"""Build step: put the English of src/text/en/*.json ({id: English}) into the ROM.

An event string becomes `BANKED, number, END`, six bytes, and its text goes to the bank in the ROM's empty area, so event files only
shrink and stay where they are. String tables are read in place by the game: they are rebuilt whole and moved to fixed slots at the end of the ROM."""

import collections
import json
import re
import struct

import archive
import charmap
import checks
import game
import script
import wrap

ENGLISH = game.REPO / 'src/text/en'
GLYPHS = list(charmap.LETTERS) + ['\n'] + list('♡♪☆★○●◎→←↑↓×')


def english(report) -> dict[str, str]:
    out = {}
    for path in sorted(ENGLISH.glob('*.json')):
        for key, en in json.loads(path.read_text()).items():
            if key in out:
                report.fail('double', key, f'also in {path.name}')
            out[key] = en
    return out


def table_sizes(every) -> dict[str, tuple[int, int]]:
    """Room of each table string (px, rows): measured on screen (game.table_limit), else the widest original row and most rows of its
    table, which its window holds at least."""
    every = [t for t in every if t.op is None]
    widest = collections.defaultdict(lambda: (0, 1))
    for t in every:
        rows = t.jp.split('\n')
        px = max(sum(wrap.FILL['who'] if '{' in r else charmap.advance(c) for c in charmap.encode(r)) for r in rows)
        widest[t.key[:3]] = max(widest[t.key[:3]][0], min(px, 232)), max(widest[t.key[:3]][1], len(rows))
    return {t.key: game.table_limit(t.key) or widest[t.key[:3]] for t in every}


def apply(rom: bytearray, report, text: dict[str, str] | None = None) -> dict[str, list[int]]:
    """Insert and return {id: codes} as inserted, for walk.py to compare with what the game will read."""
    a = archive.Archives(bytes(rom))
    every = {t.key: t for t in script.texts(a)}
    text = english(report) if text is None else text
    px, done = table_sizes(every.values()), {}
    for key, en in text.items():
        if (t := every.get(key)) is None:
            report.fail('order', key, 'no such string in the game')
            continue
        checks.line(report, key, t.jp, en, GLYPHS)
        if t.op is not None and re.match(r'["“「]', en) and re.match(r'「', t.jp):
            report.fail('style', f'{key}.q', 'speech in quotation marks: the window already shows who speaks')
        try:
            en = wrap.fit(t, en)
            for i, why in enumerate(wrap.faults(t, en, px)):
                report.fail('width', f'{key}.{i}', why)
            done[key] = charmap.encode(en)
        except ValueError as e:
            report.fail('glyph', key, str(e))
        if t.kind == 'line' and '\n' in en and len(en.rpartition('\n')[2]) < 6:
            report.note(key, f'a short last row: {en.rpartition(chr(10))[2]!r}')
        if len(done.get(key, ())) > game.STRING_BUFFER - 40:
            report.fail('limit', key, f'{len(done[key])} codes in a {game.STRING_BUFFER} code buffer')
    report.count('strings with no English', len(every) - len(text.keys() & every.keys()))

    bank, order = {}, []
    for key, codes in done.items():
        if every[key].op is not None and tuple(codes) not in bank:
            bank[tuple(codes)] = len(order)
            order.append(codes)
    if len(order) > 0xFFFE:
        report.fail('limit', 'bank', f'{len(order)} strings')
    at, pointers = game.ENGINE_BANK + 4 * len(order), []
    room = game.PICTURES[0]

    def put(data: bytes) -> int:
        nonlocal at
        where, at = at, at + len(data) + (-len(data) % 4)
        if at <= room:
            rom[where:where + len(data)] = data
        return where

    for codes in order:
        pointers.append(0x08000000 + put(charmap.pack(codes)))
    rom[game.ENGINE_BANK:game.ENGINE_BANK + 4 * len(order)] = struct.pack(f'<{len(order)}I', *pointers)

    entries, base = a.entries(game.SCRIPT_ARCHIVE), a.base[game.SCRIPT_ARCHIVE]
    for f in game.EVENT_FILES:
        old = a.read(game.SCRIPT_ARCHIVE, f)
        cmds = script.commands(old)
        for i, c in enumerate(cmds):
            if (codes := done.get(f'e{f:02d}.{i:04d}')) is not None:
                head = game.TEXT_AT[c[0]]
                _, end = charmap.read(c, head)
                cmds[i] = c[:head] + struct.pack('<HHH', charmap.BANKED, bank[tuple(codes)], charmap.END) + c[end:]
        new = script.build(cmds)
        where = entries[f][0]
        if len(new) > len(old):                             # only a file of very short strings can grow
            where = put(new)
            struct.pack_into('<I', rom, base + 4 + 12 * f, where - base)
        else:
            new = new.ljust(len(old), b'\0')
            rom[where:where + len(new)] = new
        struct.pack_into('<I', rom, base + 8 + 12 * f, len(new))
    for f in game.TABLES:                                   # moved even when untranslated, so savestates fit every build
        old = script.table(a.read(game.SCRIPT_ARCHIVE, f))
        new = b''.join(charmap.pack(done.get(f't{f}.{i:03d}', codes)) for i, codes in enumerate(old))
        slot = game.TABLE_SLOTS + (f - game.TABLES[0]) * game.TABLE_SLOT
        if len(new) > game.TABLE_SLOT:
            report.fail('limit', f't{f}', f'{len(new)} bytes in a {game.TABLE_SLOT} byte slot')
        rom[slot:slot + len(new[:game.TABLE_SLOT])] = new[:game.TABLE_SLOT]
        struct.pack_into('<II', rom, base + 4 + 12 * f, slot - base, len(new))
    if at > room:
        report.fail('limit', 'space', f'the text ends at {at:#x}, the ROM at {room:#x}: {at - room} bytes over')
    print(f'text: {len(done)} of {len(every)} strings, {len(order)} in the bank, {room - at} bytes free')
    return done
