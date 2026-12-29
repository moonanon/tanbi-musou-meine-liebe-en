"""Build gate: read the finished ROM the way the game does and compare every string with what was inserted or, untranslated, with
the original. Also checks that a choice still finds its jump list and that no other command changed."""

import struct

import archive
import charmap
import game
import script


def check(rom: bytes, original: bytes, done: dict[str, list[int]], report) -> None:
    a, was = archive.Archives(rom), archive.Archives(original)

    def resolve(d: bytes, at: int) -> tuple[list[int], int]:
        codes, end = charmap.read(d, at)
        if codes and codes[0] == charmap.BANKED:
            p = struct.unpack_from('<I', rom, game.ENGINE_BANK + 4 * codes[1])[0] - 0x08000000
            return charmap.read(rom, p)[0], end
        return codes, end

    for f in game.EVENT_FILES:
        old, new = script.commands(was.read(7, f)), script.commands(a.read(7, f))
        if len(old) != len(new):
            report.fail('walk', f'e{f:02d}', f'{len(new)} commands, was {len(old)}')
            continue
        for i, (o, n) in enumerate(zip(old, new)):
            key = f'e{f:02d}.{i:04d}'
            if not script.holds_text(o):
                same = n[:len(o)] == o and not any(n[len(o):])  # the last command keeps the file's padding
            else:
                at = game.TEXT_AT[o[0]]
                codes, end = resolve(n, at)
                want, tail = charmap.read(o, at)
                same = n[:at] == o[:at] and codes == done.get(key, want) and n[end:].startswith(o[tail:])
            if not same:
                report.fail('walk', key, 'the ROM does not read back as inserted')
    for f in game.TABLES:
        old, new = script.table(was.read(7, f)), script.table(a.read(7, f))
        if len(old) != len(new):
            report.fail('walk', f't{f}', f'{len(new)} strings, was {len(old)}')
        for i, (o, n) in enumerate(zip(old, new)):
            if n != done.get(f't{f}.{i:03d}', o):
                report.fail('walk', f't{f}.{i:03d}', 'the ROM does not read back as inserted')
