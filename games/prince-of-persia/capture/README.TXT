POPTUNE - choose the first tune Prince of Persia plays

First make the TUNES folder on a modern PC, from your copy of the game:

  python make-tunes.py C:\GAMES\PRINCE

Copy that TUNES folder and the three .BAT files into the game's folder on
the DOS PC. If POPTUNE.EXE is there from before, delete it: DOS would run
it first. PMINIT.EXE must be in that folder too, or in the PATH.

  POPTUNE        list the 22 tunes and their lengths
  POPTUNE 24     play tune 24 in place of the main theme
  POPTUNE OFF    put the original music back

  POPLOG 24      swap in tune 24, log it, and close the log when you quit
  POPALL         do this for all 22 tunes, then put the original music back

For each tune:

1. The tune starts by itself with the title screen.
2. Wait until it has ended, and don't press anything. If you wait until
   the story text, the story's own music is logged as well. That does no
   harm, as make-pack.py leaves it out.
3. Press Ctrl+Q to quit to DOS. This closes the log.

Only MIDISND2.DAT is changed. The original is kept as MIDISND2.ORG, so
don't delete that file.
