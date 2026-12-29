"""Glyph code <-> character for the game's font (archive 4, entry 1: 3,840 glyphs of 12x12, 72 bytes each).

The order is JIS row order, squeezed: the last cell of some rows was dropped (z, omega, Cyrillic ya have no glyph) and katakana has
half-width shapes. Codes 0x170-0x1C7 are 7 px wide, everything else 13 (the game's own test, 08008A4C). Kanji are JIS level 1 only."""

import re
import struct

ROW1 = ('　、。，．・：；？！゛゜´｀¨＾￣＿ヽヾゝゞ〃仝々〆〇ー―‐／＼～∥｜…‥‘’“”（）〔〕［］｛｝〈〉《》「」『』【】＋－±×÷'
        '＝≠＜＞≦≧∞∴♂♀°′″℃￥＄￠￡％＃＆＊＠§☆★○●◎◇◆□■△▲▽▼※〒→←↑↓〓')
SPANS = [(0x000, ROW1), (0x077, '∈∋⊆⊇⊂⊃∪∩'), (0x087, '∧∨￢⇒⇔∀∃'), (0x099, '∠⊥⌒∂∇≡≒≪≫√∽∝∵∫∬'), (0x0AF, 'Å‰♯♭♪†‡¶'), (0x0BB, '◯'),
         (0x0CB, '０１２３４５６７８９'), (0x0DC, [chr(0xFF21 + i) for i in range(26)]), (0x0FC, [chr(0xFF41 + i) for i in range(25)]),
         (0x115, [chr(0x3041 + i) for i in range(83)]), (0x173, [chr(0x30A1 + i) for i in range(79)]), (0x1C2, 'ｰヱヲンヴヵ♡'),
         (0x26E, [chr(0x2460 + i) for i in range(20)]), (0x282, [chr(0x2160 + i) for i in range(10)]),
         (0x2CC, [bytes((0xA0 + r, 0xA0 + c)).decode('euc_jp') for r in range(16, 48) for c in range(1, 95) if r < 47 or c <= 51])]
# 0x1C2 is the half-width long-vowel bar (written ｰ here; the full-width ー is 0x1B)
CHARS = {start + i: c for start, span in SPANS for i, c in enumerate(span)}
CODES = {c: k for k, c in reversed(CHARS.items())}
HALF = range(0x170, 0x1C8)


ASCII = 0xE70                                   # our glyphs sit in the font's blank tail (0xE61-0xEFF), in the order of LETTERS
LETTERS = ''.join(map(chr, range(32, 127))) + 'éèêàâçäöüßÉÄÖÜ'
END, LINE, SPEED, BANKED = 0xFFFF, 0xFFFE, 0xFFF8, 0xFFF9
# codes the game replaces while it runs: {you} name, {nick}, {partner}, {who0}-{who7} a person, {num0}-{num7}, {place0}-{place15}
TAGS = {0xFFB0: 'you', 0xFFB1: 'partner', **{0xFFF0 + i: f'who{i}' for i in range(8)},
        **{0xFFC8 + i: f'num{i}' for i in range(8)}, **{0xFFD0 + i: f'place{i}' for i in range(16)}}
BY_TAG = {v: k for k, v in TAGS.items()}


def advance(code: int) -> int:
    """Pen advance in the original game."""
    return 7 if code in HALF else 13


def read(d: bytes, at: int) -> tuple[list[int], int]:
    """The codes of the string at `at` without its end mark, and where the next thing starts."""
    codes = []
    while (c := d[at] | d[at + 1] << 8) != END:
        codes.append(c)
        at += 2
        if c == SPEED:
            codes.append(d[at] | d[at + 1] << 8)
            at += 2
    return codes, at + 2


def decode(codes: list[int]) -> str:
    out, i = '', 0
    while i < len(codes):
        c = codes[i]
        if c == SPEED:
            i += 1
            out += '{speed:%d}' % codes[i]
        elif c in TAGS:
            out += '{%s}' % TAGS[c]
        elif ASCII <= c < ASCII + len(LETTERS):
            out += LETTERS[c - ASCII]
        else:
            out += '\n' if c == LINE else CHARS.get(c) or '{x:%x}' % c
        i += 1
    return out


def encode(text: str) -> list[int]:
    """Codes for English or Japanese text. ValueError names what has no glyph."""
    out = []
    for m in re.finditer(r'\{([^}]*)\}|(.)', text, re.S):
        tag, c = m.groups()
        if tag is None:
            code = LINE if c == '\n' else ASCII + LETTERS.index(c) if c in LETTERS else CODES.get(c)
            if code is None:
                raise ValueError(f'no glyph for {c!r}')
            out.append(code)
        elif tag in BY_TAG:
            out.append(BY_TAG[tag])
        elif tag.startswith('speed:'):
            out += [SPEED, int(tag[6:])]
        elif tag.startswith('x:'):
            out.append(int(tag[2:], 16))
        else:
            raise ValueError(f'unknown code {{{tag}}}')
    return out


def pack(codes: list[int]) -> bytes:
    return struct.pack(f'<{len(codes) + 1}H', *codes, END)
