"""What the tools need to know about this ROM. Every address and name that is only true of this game goes here."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NAME = 'Tanbi Musou - Meine Liebe (Japan)'
ROM = REPO / 'roms' / f'{NAME}.gba'
MD5, SIZE = '48faeeb4917a9a9721d3d8769f4f4fb5', 0x800000
ARCHIVES = 0x216868                                       # table of 11 archive pointers (tools/rom/archive.py)
BUILT = {'en': REPO / 'build' / f'{NAME} (en).gba', 'stress': REPO / 'build' / f'{NAME} (en stress).gba'}

# drive.py words: name -> (presses separated by commas, verified on screen?, what it shows)
ROUTES = {                                                  # 60 frames a slot, hold 8; "none" lets a fade pass: a press during one is lost
    'name': ('start,none,a,none,none,a,a,a,none,none,start,none,a,none,none,a,a,a,none,none,none,start,none,none,a,none,none,none', True,
             'title -> New Game, name and nickname typed'),
    'sign': ('none,a,none,none,a,none,none,a,none,none,none,a,none,none,none', True, 'star sign and blood type -> tarot'),
    'tarot': ('start,none,a,none,none,a,none,none,a,none,none,a,none,none,none,a,none,none,none,a,none,none,none,none,a,none,none,none,none', True,
              'tarot -> opening card'),
    'talk': (','.join(['a'] * 132), True, 'with --every 24 --hold 6: opening scenes -> School Gates (event 11), where --event works'),
}
# drive.py --cheat: name -> (ADDR=VAL,... for --set, what it does). ADDR:h=VAL / ADDR:w=VAL for 16 / 32 bits.
CHEATS: dict[str, tuple[str, str]] = {}
# playall.py: name -> drive.py arguments. Each run starts from power-on.
RUNS: dict[str, str] = {}

# --- text (tools/text/) ---
SCRIPT_ARCHIVE = 7                                          # entries 0-62 event files, 63-72 string tables
EVENT_FILES = range(63)
TABLES = range(63, 73)
FONT_ENTRY = (4, 1)
FREE = (0x6D0000, 0x800000)                                 # empty in the original
ENGINE_WIDTH, ENGINE_CODE, ENGINE_BANK = 0x6D0000, 0x6D1000, 0x6D2000   # width table, code, string pointers then strings
STRING_BUFFER = 256                                         # codes a window's string buffer holds after the patch (was 128)
# where the text starts in each message command, by its first byte: 0 the girl or narration, 1 someone else (command, person,
# variable), 3 name plate, 4 place, 5 choice (command, count), 6 choice in random order (command, person, variable, count)
TEXT_AT = {0: 1, 1: 3, 3: 1, 4: 1, 5: 2, 6: 4}
# widest line and most rows, from the widest original line and the windows' sizes
LIMITS = {0: (226, 3), 1: (226, 3), 3: (58, 1), 4: (88, 1), 5: (226, 3), 6: (226, 3)}


def table_limit(key: str) -> tuple[int, int] | None:
    """Room (px, rows) of a table string whose window was measured on screen. None: not measured."""
    table, n = int(key[1:3]), int(key[4:])
    if table == 70:                                         # newspaper: a headline beside the photo, then three listings
        return (132, 2) if n % 4 == 0 else (146, 1)
    return {64: (58, 1), 65: (88, 1), 66: (226, 3), 67: (94, 1), 71: (124, 1)}.get(table)   # {who} and name plate; {place} and place plate;
    # message box; each profile field; tarot card


TABLE_SLOTS, TABLE_SLOT = 0x7F6000, 0x1000                  # fixed homes of the string tables: the game copies their addresses to RAM
# The running event: pointer to its file, command number, command already started (FFFF: none). drive.py --event writes these.
EVENT_POINTER, EVENT_COMMAND, EVENT_STARTED = 0x03005790, 0x03005794, 0x03005796
EXPAND = 0x0800D120                                         # every string passes here: r1 = where it is in the ROM

# --- pictures (tools/gfx/) ---
PICTURE_ARCHIVES = (0, 1, 2, 3, 5, 6, 8, 9, 10)             # 4 is the font, 7 the script
EXTRA = {(2, 16): {97: ((32, 64), 1), 129: ((32, 64), 1), 161: ((32, 64), 2), 193: ((8, 8), 0),
                   **{194 + 16 * k: ((32, 32), 2) for k in range(5)}, 274: ((32, 32), 1)},
         (6, 113): {497: ((16, 32), 0)},
         (6, 116): {480 + 8 * k: ((32, 16), 0) for k in range(4)}, (6, 117): {384 + 8 * k: ((32, 16), 0) for k in range(4)}}
PICTURES = (0x7EA000, 0x7F6000)                             # room for redrawn pictures that pack larger than the originals
PICTURE_ROOM = {'6:99': 480, '5:2': 256, '5:6': 256, '0:140': 480, '0:159': 480,   # tiles before the map in video memory;
                **{f'5:{k}': 384 for k in range(9, 18)}}    # 224 for every other 8bpp screen
