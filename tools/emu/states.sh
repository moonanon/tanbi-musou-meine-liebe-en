#!/bin/bash
# Remake the states every check starts from, on the present builds (about a minute): title, plan (a new game at the School Gates).
# Needed after EVERY build that moves pictures: the archive addresses are copied to RAM at power-on, so an older state shows garbage.
cd "$(dirname "$0")/../.." || exit 1
one() {
  local rom=$1 v=$2
  d() { /usr/bin/python3 -I tools/emu/drive.py --rom "$rom" --hold 8 --every 60 "$@" > "build/drive/states-$v.log" 2>&1 || { echo "FAILED $v: $*"; return 1; }; }
  d --base boot --wait 1890 --name st-t-$v --save title-$v start none none &
  d --base boot --wait 1830 --name st-1-$v --save sign-$v name && d --base sign-$v --name st-2-$v --save tarot-$v sign &&
    d --base tarot-$v --name st-3-$v --save card-$v tarot && d --base card-$v --name st-4-$v --every 24 --hold 6 --save plan-$v talk
  wait; echo "$v done"
}
one "build/Tanbi Musou - Meine Liebe (Japan) (en).gba" en &
one "build/Tanbi Musou - Meine Liebe (Japan) (en stress).gba" st &
wait
