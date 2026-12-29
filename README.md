# Tanbi Musou: Meine Liebe, English Patch

An English translation of *Tanbi Musou: Meine Liebe* (耽美夢想マイネリーベ), the 2001 Game Boy Advance romance game from Konami and Mobile21. The
subtitle means something like "a dream of beauty", and *Meine Liebe* is German for "my love".

This repository holds the translation's source: the English script, the text engine, the lettering for the redrawn pictures and the tools that
build an English ROM from **your own copy** of the game. It does not contain the game.

The script is translated from the Japanese and localized rather than rendered word for word, in the same house style as my other translation patches: natural dialogue, a voice for each character and short menu words,
keeping the meaning, the jokes and the tone. Everyone talks the way they do in Japanese: Ludwig gives orders like a king, Eduard drops half his
letters, Naoji is always polite, and the schoolgirls chatter. The text is drawn in a new variable-width font, and the title and other lettering
drawn as pictures are redrawn in English.

**The whole game is in English**: the story, the dates, Isaac's letters, the planner, the newspaper, the profiles, the menus and the staff roll.
It's new, though, and nobody has played it from start to finish in English yet, so there will be things I've missed. Issue reports are welcome,
whether it's a bug or a line that reads awkwardly.

# About the Game

*Tokimeki Memorial Girl's Side* is the one everybody remembers as the Tokimeki Memorial for girls. Konami had already made one a year earlier,
though, and it could hardly be more different. It takes the same system (a calendar, stats to raise, and a boy to win over before school ends)
and moves it from a Japanese high school to a boarding academy in 1935, in a little European kingdom called Kuchen, which is German for "cake".

It is very romantic and very shoujo. There are rose gardens, vineyards, evenings at the opera, duels in the courtyard and a great many capes.
The characters are by **Kaori Yuki**, who drew the gothic manga *Angel Sanctuary*, so expect long hair, heavy lashes and velvet. The people who
made it were clearly having fun, too. The box calls it a "beautiful-boy seduction simulation", which the team had put down as a joke until
somebody approved it ([interview with the director](https://game.watch.impress.co.jp/docs/20011103/mako09.htm), in Japanese).

The story: you are a new pupil at Rosenstolz Academy, where five boys, the Strahl, are being trained to run the country. Every girl in the school
has her eye on one of them. You have two years, three friends to keep happy, and a graduation ball at the end of it, where somebody might ask
you to dance.

- **Orpheus**, a duke's son with a grave manner and a sorrow he doesn't speak of.
- **Eduard**, who would rather be in the stables than in a drawing room.
- **Camus**, who lives among the flowers in the greenhouse and sees things that haven't happened yet.
- **Ludwig**, cold, brilliant and more than a little frightening.
- **Naoji**, a student from Japan, far from home and unfailingly polite.
- **Isaac**, who isn't a pupil at all, and who calls you "little lady".

It did well enough to become a small series, with *Meine Liebe: Yūbinaru Kioku* on the PlayStation 2 in 2004, *Meine Liebe II* in 2006, a manga
and two seasons of anime. This is the one that came first, and it never had an official English release.

## Screenshots

| | | | |
| --- | --- | --- | --- |
| ![Title](docs/screenshots/title.png) | ![Sunday in the planner](docs/screenshots/planner.png) | ![Orpheus at sunset](docs/screenshots/orpheus.png) | ![Ludwig](docs/screenshots/ludwig.png) |
| ![Eduard at the piano](docs/screenshots/eduard.png) | ![Camus in the greenhouse](docs/screenshots/camus.png) | ![Naoji and his bow](docs/screenshots/naoji.png) | ![Isaac](docs/screenshots/isaac.png) |
| ![Cake with the girls](docs/screenshots/cafe.png) | ![Naoji and Eduard in the library](docs/screenshots/library.png) | ![Camus and the balloons](docs/screenshots/balloons.png) | ![The newspaper](docs/screenshots/newspaper.png) |

## A few lines

> **Orpheus:** I've happened upon a lovely white lily, blooming beneath an autumn sky.

> **Eduard:** Look at 'em, all dressed up. Didn't know this school had so many pretty girls.

> **Camus:** The water in a river just keeps on flowing, doesn't it? It never stops.

> **Ludwig:** You may wither while still a bud, or you may bloom into a magnificent flower.

> **Naoji:** It was such a clear, beautiful morning that I couldn't resist picking up my bow.

> **You, on meeting Isaac:** (He looked so handsome, in a wild sort of way. How can he be so coarse and rude?)

## How to play

**The week.** You choose what to do from Monday to Saturday, and the days run by themselves. Study, Art, Sport, Grace, Home and Trivia go up
with practice. Keep an eye on Health, Looks and Stress, because too much work wears you out.

**Sundays** are yours. The items at the lower left of your room are the telephone, the newspaper and the way to the school doctor. Telephone
someone to ask them out, and look in the newspaper to see what is on in town.

**Dates.** What you wear matters, and people notice if you turn up in the same outfit twice. When somebody asks you a question, the answer that
pleases one of them can put off another.

**Clubs.** Each of the five boys belongs to one, from the Art Club to the Riding Club, and you can join it too.

**Saving.** The game saves by itself at the start of each week. *Continue* on the title menu takes you back there.

## Applying the patch

You'll need your own dump of the game (8,388,608 bytes, md5 `48faeeb4917a9a9721d3d8769f4f4fb5`) and a BPS patcher like
[Flips](https://github.com/Alcaro/Flips). Grab the `.bps` file from the
[latest release](https://github.com/moonanon/tanbi-musou-meine-liebe-en/releases/latest), open it in Flips, pick your dump, and it'll save a
patched copy. If Flips says the patch isn't intended for your file, you've got a different version of the game or a bad dump.

## Requirements

- Python 3.11 or later and the package in [`requirements.txt`](requirements.txt).
- LLVM (`clang`, `ld.lld`, `llvm-objcopy` and `llvm-nm`), which compiles the text engine.
- Your own dump of the game: `Tanbi Musou - Meine Liebe (Japan).gba`, 8,388,608 bytes, md5 `48faeeb4917a9a9721d3d8769f4f4fb5`.
- Mesen 2, only for the headless test driver (optional).

## Building

Put the dump in `roms/` under the name above, then run:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python -I tools/build.py

The English game is written to `build/` in a few seconds.

## AI disclosure

AI was used to make this translation. It translated the script from the Japanese, with direction and corrections by a human editor. It also
helped with the reverse engineering: the patch code, the redrawn lettering, the build tools, and additional tooling.

## Known issues

- The original staff roll gives the names in Japanese characters only, and several of them can be read in more than one way, so some spellings in
  the English roll are my best guess. If you know how someone on the team spells their name, please open an issue.
- It has been tested in two emulators, but not on a real Game Boy Advance.
- The link-cable modes (*Date for Two* and *Double Date*) have not been played with two consoles.

## What is where

| Path | What |
| --- | --- |
| `src/text/` | The English script. |
| `src/gfx/` | What the redrawn pictures say, and where. |
| `src/font/` | The fonts and their licences. |
| `tools/` | The build, the text engine, and the script, picture and test tools (see [`tools/README.md`](tools/README.md)). |

## Credits

*Tanbi Musou: Meine Liebe* © 2001 Konami and Mobile21. This is an unofficial fan translation, not affiliated with or endorsed by the rights
holders. Never distribute the ROM, original or patched.
