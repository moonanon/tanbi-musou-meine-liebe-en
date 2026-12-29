# tools/

Run with `/usr/bin/python3 -I`. Each file's first comment says how to use it.

- `game.py`: everything specific to this game. `build.py`: the gated build. `text/checks.py`: its gates and known-problems list.
- `rom/thumb.py`: Thumb disassembly by address (needs capstone).
- `emu/drive.py` (+ `drive.lua`, `mesen.sh`), `mss.py` (read a state), `second.py` (mGBA), `playall.py`.
