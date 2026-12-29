/* The English text engine. Built by tools/text/printer.py into the ROM's empty area; five of the game's functions jump here.
   No library calls, no globals: everything outside is a fixed address. Stack arguments follow the game's own calls. */

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef short s16;

#define FONT (*(const u8 *const *)0x03005650)     /* 72 bytes a glyph: 12x12, 4bpp */
#define VAR ((const s16 *)0x030059D0)             /* the script's eight variables (sixteen for places) */
#define NAME ((u16 *)0x03005890)                  /* the player's name; +18 codes: the nickname */
#define PARTNER ((const u16 *)0x030059E0)         /* the name a linked game sent */
#define SCREEN (*(const u32 *)0x03001A54)
#define RESOURCE ((const u8 *(*)(u32, u32, u32 *))0x08000B99)
#define ORDERS ((const u8 *)0x08021080)           /* six orders of three choices */

extern const u8 WIDTH[];                          /* placed by printer.py: one byte per glyph code */
extern const u16 *const BANK[];                   /* English strings by number */

enum { END = 0xFFFF, LINE = 0xFFFE, SHUFFLED = 0xFFFA, BANKED = 0xFFF9, SPEED = 0xFFF8 };

static u32 get(const u8 *p) { return p[0] | p[1] << 8; }        /* the script's strings can start at an odd address */

static int width(u32 code) {
    if (code == 0 && SCREEN == 3)                 /* the game's own exception: a narrow blank on that screen */
        return 7;
    return WIDTH[code];
}

__attribute__((section(".text.adv"))) void advance(int *pen, u32 code) { *pen += width((u16)code); }
__attribute__((section(".text.ret"))) void retreat(int *pen, u32 code) { *pen -= width((u16)code); }

/* --- windows: 16 records of 60 bytes --- */

#define WINDOW(n) ((int *)(0x03005290 + (n) * 60))
#define TILE(w) (((const u16 *)(w))[1])           /* first sprite tile: tells the windows apart */
enum { BUFFER = 3, PEN_BASE_X = 4, STRING = 14 }; /* words of a record: tile buffer, left edge, string buffer */
enum { MESSAGE = 0x303, MESSAGE_DATE = 0x35F, SPEAKER = 0x3CF, PLACE = 0x3DF };
enum { SPEAKER_X = 4, PLACE_LEFT = 146, PLACE_PAD = 7 };   /* PLACE_LEFT: screen x of the place window */
#define PLATE ((u8 *const *)0x03004CF8)           /* the place plate: three 32x16 sprites; +10: x, 9 bits */

static int *window(int word, const void *buffer) {
    for (int i = 0; i < 16; i++)
        if (*(const void **)(WINDOW(i) + word) == buffer)
            return WINDOW(i);
    return 0;
}

static int place_row(const u8 *to, int y) {       /* where a row of text really goes in its window */
    const int *w = window(BUFFER, to);
    switch (w ? TILE(w) : 0) {
    case MESSAGE:
    case MESSAGE_DATE:                            /* rows 12 px apart instead of the game's 13: room for a top margin */
        return y + 3 - (y >= 26 ? 2 : y >= 13);
    case SPEAKER:
        return y + 2;
    case PLACE:
        return y + 1;
    }
    return y;
}

/* Draw one glyph into a sprite's tile buffer. Only the glyph's own columns are written, so letters can stand closer than 12 px. */
__attribute__((section(".text.draw"))) void draw(u8 *to, int x, int y, u32 wide, u32 count, u32 code, u32 flags) {
    const u8 *glyph = FONT + (u16)code * 72;
    int w = width((u16)code), limit = wide * count * 8;
    if (limit > 256)
        limit = 256;
    y = place_row(to, y);
    for (int row = 0; row < 12; row++, glyph += 6) {
        u32 high = (u32)(y + row) >> 3 << 5, line = ((y + row) & 7) * 4;
        for (int col = 0; col < w; col++) {
            int px = x + col;
            if (px < 0 || px >= limit)
                break;
            u32 v = col < 12 ? glyph[col >> 1] >> ((col & 1) * 4) & 15 : 0;
            if (flags & 2)
                v = (4 - v) & 15;
            u32 t = high + (px >> 3), at;
            if (wide == 2)
                at = ((t & 0x3E0) >> 4) + ((t & 0x1E) << 1) + (t & 1);
            else if (wide == 4)
                at = (t & 0x3C0) + ((t & 0x20) >> 3) + ((t & 0x1C) << 1) + (t & 3);
            else if (wide == 6)
                at = ((t & 0x380) >> 3) * count + ((t & 0x60) >> 3) + ((t & 0x1C) << 2) + (t & 3);
            else if (wide == 8 && t < 0x80)
                at = ((t & 0x60) >> 2) + ((t & 0x18) << 2) + (t & 7);
            else
                at = t;
            u8 *b = to + at * 32 + line + ((px & 7) >> 1);
            *b = px & 1 ? (*b & 0x0F) | v << 4 : (*b & 0xF0) | v;
        }
    }
}

static const u8 *resolve(const u8 *from) {
    return get(from) == BANKED ? (const u8 *)BANK[get(from + 2)] : from;
}

static const u8 *table(u32 entry, int n) {        /* string n of a string table */
    u32 size;
    const u8 *p = RESOURCE(7, entry, &size);
    while (n-- > 0) {
        while (get(p) != END)
            p += 2;
        p += 2;
    }
    return p;
}

static u16 *copy(u16 *to, const u8 *from) {
    for (u32 c; (c = get(from)) != END; from += 2)
        *to++ = c;
    return to;
}

/* Expand one string, or only its line `only` when that is not negative. */
static u16 *line(u16 *to, const u8 *from, int nick, int only) {
    int at = 0;
    for (u32 c; (c = get(from)) != END; from += 2) {
        if (c == LINE && only >= 0) {
            at++;
            continue;
        }
        if (only >= 0 && at != only)
            continue;
        if (c >= 0xFFD0 && c <= 0xFFDF) {
            to = copy(to, table(0x41, VAR[c & 15] - 1));
        } else if (c >= 0xFFC8 && c <= 0xFFCF) {
            int v = VAR[c & 7], tens = 0;
            for (; v > 9; v -= 10)
                tens++;
            if (tens)
                *to++ = 0xCB + tens;
            *to++ = 0xCB + v;
        } else if (c >= 0xFFF0 && c <= 0xFFF7) {
            if (VAR[c & 7])
                to = copy(to, table(0x40, VAR[c & 7]));
        } else if (c == SPEED) {
            *to++ = c;
            from += 2;
            *to++ = get(from);
        } else if (c == 0xFFB0) {
            u16 *name = NAME + (nick ? 18 : 0);
            if (*name == 0)
                *name = END;
            to = copy(to, (const u8 *)name);
        } else if (c == 0xFFB1) {
            to = copy(to, (const u8 *)PARTNER);
        } else {
            *to++ = c;
        }
    }
    return to;
}

__attribute__((section(".text.expand"))) int expand(u16 *to, const u8 *from, int nick) {
    u16 *start = to;
    if (get(from) == SHUFFLED) {
        const u8 *order = ORDERS + get(from + 2) * 3;
        const u8 *text = resolve((const u8 *)(get(from + 4) | get(from + 6) << 16));
        for (int i = 0; i < 3; i++) {
            if (i)
                *to++ = LINE;
            to = line(to, text, nick, order[i]);
        }
    } else {
        to = line(to, resolve(from), nick, -1);
    }
    *to++ = END;
    int *w = window(STRING, start);
    if (w && TILE(w) == SPEAKER)
        w[PEN_BASE_X] = SPEAKER_X;
    if (w && TILE(w) == PLACE) {                  /* the plate shrinks to its text, against the right edge of the screen */
        int px = 2 * PLACE_PAD;
        for (u16 *c = start; *c != END; c++)
            px += width(*c);
        if (px < 40)
            px = 40;
        if (px > 96)
            px = 96;
        int left = 240 - px;
        for (int i = 0; i < 3; i++) {             /* left end, middle, right end: they overlap when it is short */
            u16 *x = (u16 *)(PLATE[i] + 10);
            int at = left + i * 32;
            *x = (*x & 0xFE00) | (at > 208 || i == 2 ? 208 : at);
        }
        w[PEN_BASE_X] = left + PLACE_PAD - PLACE_LEFT;
    }
    return (to - start) * 2;
}

/* The game copied the reordered lines into a 64-code stack buffer. Pass the order on to expand() instead. */
__attribute__((section(".text.shuffle"))) void shuffle(const u8 *from, u16 *to, int order) {
    to[0] = SHUFFLED;
    to[1] = order;
    to[2] = (u32)from;
    to[3] = (u32)from >> 16;
    to[4] = END;
}

/* --- name entry --- */

#define ASCII 0xE70                               /* glyph code of ' ' (charmap.ASCII) */
typedef struct {
    u8 state, page, field, pad;
    u16 column, row;
    u16 cursor_x, cursor_y;
    u8 length[4];
    u32 window[2];                                /* the two name windows */
    u16 *text[2];                                 /* the letters typed so far */
} Entry;
#define ENTRY ((const Entry *)0x03005A50)

/* The game's "takes two slots" test. All our letters take one. */
__attribute__((section(".text.full"))) int full(u32 code) {
    code = (u16)code;
    if (code == 0 && SCREEN == 3)
        return 0;
    return !((code >= 0x170 && code < 0x1C8) || code >= ASCII);
}

static int typed(int field, int count) {          /* pixels of the first letters of a field */
    int px = 0;
    for (int i = 0; i < count; i++)
        px += WIDTH[ENTRY->text[field][i]];
    return px;
}

/* Put the pen of a name window before letter `slot`. */
__attribute__((section(".text.slot"))) void slot(u32 number, u32 at) {
    int *w = WINDOW(number);
    at = (u8)at;
    w[5] = typed(number == ENTRY->window[1], at);
    w[8] = at * 2;
}

__attribute__((section(".text.cursor_px"), used)) int cursor_px(int count) { return typed(ENTRY->field, count); }

/* Called in the middle of a function, count in r2, answer in r0; everything else must survive. */
__attribute__((naked, section(".text.cursor"))) void cursor(void) {
    __asm__("push {r1, r3, lr}\n adds r0, r2, #0\n bl cursor_px\n pop {r1, r3}\n pop {r2}\n bx r2");
}

/* The letter under the cursor: capitals on the first page, small letters on the second, both laid out like the game's own. */
__attribute__((section(".text.key"))) u32 key(void) {
    static const char right[] = "1234567890-'";
    u32 x = ENTRY->column, y = ENTRY->row, c;
    if (x < 5) {
        u32 n = y * 5 + x;
        c = n < 26 ? (ENTRY->page ? 'a' : 'A') + n : (u32)" .!?"[n - 26];
    } else {
        u32 n = (y * 5) + x - 5;
        if (n >= 12)
            return END;
        c = right[n];
    }
    return ASCII + c - 32;
}

/* The name as eight bytes for the link cable, 0xEF after the last letter, and back. Both players need this ROM. */
__attribute__((section(".text.pack"))) void pack(u8 *to) {
    const u16 *from = NAME;
    for (int i = 0, end = 0; i < 8; i++) {
        end |= from[i] == END;
        to[i] = end ? 0xEF : from[i] >= ASCII ? from[i] - ASCII : 0;
    }
}

__attribute__((section(".text.unpack"))) void unpack(const u8 *from) {
    u16 *to = (u16 *)PARTNER;
    int i = 0;
    for (; i < 8 && from[i] != 0xEF; i++)
        to[i] = ASCII + from[i];
    to[i] = END;
}
