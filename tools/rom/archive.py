#!/usr/bin/env python3
"""The ROM's 11 resource archives (pointer table at game.ARCHIVES): list, unpack, compress.

    /usr/bin/python3 -I tools/rom/archive.py ls [N]          # every entry: offset, packed size, type, unpacked size
    /usr/bin/python3 -I tools/rom/archive.py get N ENTRY OUT # one entry, unpacked
    /usr/bin/python3 -I tools/rom/archive.py check           # every entry unpacks; our packer's output unpacks to the same

An archive is `FJ`, u16 count, then {u32 offset from the archive's start, u32 size, u8 packed, 3 x FF}. A packed entry is a GBA
BIOS stream: 0x10 LZ77, or 0x2n Huffman holding LZ77. The game's loader (08000BD0) looks at the first byte, so plain LZ77 may
replace Huffman anywhere, at any address in the ROM.
"""

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402


def unlz(d: bytes) -> bytes:
    assert d[0] == 0x10, 'not LZ77'
    size, out, i = int.from_bytes(d[1:4], 'little'), bytearray(), 4
    while len(out) < size:
        flags = d[i]
        i += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags << bit & 0x80:
                n, back = (d[i] >> 4) + 3, ((d[i] & 15) << 8 | d[i + 1]) + 1
                i += 2
                assert back <= len(out), 'LZ77 reaches before the start'
                for _ in range(n):
                    out.append(out[-back])
            else:
                out.append(d[i])
                i += 1
    return bytes(out[:size])


def unhuff(d: bytes) -> bytes:
    bits, size = d[0] & 15, int.from_bytes(d[1:4], 'little')
    assert d[0] >> 4 == 2 and bits in (4, 8), 'not Huffman'
    root, at = 5, 4 + (d[4] + 1) * 2
    out, half, node = bytearray(), None, root
    while len(out) < size:
        word = int.from_bytes(d[at:at + 4], 'little')
        at += 4
        for k in range(31, -1, -1):
            b = word >> k & 1
            v = d[node]
            child = (node & ~1) + (v & 0x3F) * 2 + 2 + b
            if v & (0x40 if b else 0x80):
                x = d[child]
                if bits == 8:
                    out.append(x)
                elif half is None:
                    half = x
                else:
                    out.append(half | x << 4)
                    half = None
                node = root
                if len(out) >= size:
                    break
            else:
                node = child
    return bytes(out[:size])


def unpack(d: bytes) -> bytes:
    return unlz(unhuff(d) if d[0] >> 4 == 2 else d)


def lz(data: bytes) -> bytes:
    """Greedy LZ77 the BIOS can also write to VRAM (no distance of 1)."""
    out, i, heads = bytearray(b'\x10' + len(data).to_bytes(3, 'little')), 0, {}
    while i < len(data):
        flag_at, flags = len(out), 0
        out.append(0)
        for bit in range(8):
            if i >= len(data):
                break
            best, where = 0, 0
            for j in reversed(heads.get(data[i:i + 3], [])[-64:]):
                if i - j > 0x1000:
                    break
                if i - j < 2:
                    continue
                n = 3
                while n < 18 and i + n < len(data) and data[j + n] == data[i + n]:
                    n += 1
                if n > best:
                    best, where = n, j
                    if n == 18:
                        break
            step = best or 1
            if best:
                flags |= 0x80 >> bit
                out += struct.pack('>H', (best - 3) << 12 | (i - where - 1))
            else:
                out.append(data[i])
            for k in range(i, i + step):
                heads.setdefault(data[k:k + 3], []).append(k)
            i += step
        out[flag_at] = flags
    return bytes(out) + b'\0' * (-len(out) % 4)


class Archives:
    def __init__(self, rom: bytes):
        self.rom = rom
        self.base = [p - 0x08000000 for p in struct.unpack_from('<11I', rom, game.ARCHIVES)]

    def entries(self, n: int) -> list[tuple[int, int, int]]:
        """(ROM offset, size, packed) of every entry."""
        b = self.base[n]
        magic, count = struct.unpack_from('<2sH', self.rom, b)
        assert magic == b'FJ', f'archive {n} has no FJ'
        return [(b + o, s, p) for o, s, p in (struct.unpack_from('<IIB', self.rom, b + 4 + 12 * k) for k in range(count))]

    def raw(self, n: int, k: int) -> bytes:
        o, s, _ = self.entries(n)[k]
        return self.rom[o:o + s]

    def read(self, n: int, k: int) -> bytes:
        o, s, packed = self.entries(n)[k]
        return unpack(self.rom[o:o + s]) if packed else self.rom[o:o + s]


def main() -> None:
    a, args = Archives(game.ROM.read_bytes()), sys.argv[1:] or ['ls']
    if args[0] == 'ls':
        for n in [int(args[1])] if len(args) > 1 else range(11):
            e = a.entries(n)
            print(f'archive {n} at {a.base[n]:#x}: {len(e)} entries')
            for k, (o, s, p) in enumerate(e) if len(args) > 1 else ():
                print(f'  {k:4d} {o:#08x} {s:7d} {"packed %02x" % a.rom[o] if p else "plain    "} {len(a.read(n, k)) if s else 0:7d}')
    elif args[0] == 'get':
        Path(args[3]).write_bytes(a.read(int(args[1]), int(args[2])))
    elif args[0] == 'check':
        for n in range(11):
            for k, (o, s, p) in enumerate(a.entries(n)):
                data = a.read(n, k) if s else b''
                if k % 16 == 0 and p:
                    assert unlz(lz(data)) == data, f'{n}:{k}'
            print(f'archive {n}: ok')


if __name__ == '__main__':
    main()
