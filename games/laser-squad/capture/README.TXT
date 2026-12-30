LSQTUNE - play any Laser Squad tune on the title screen

First make the TUNES folder on a modern PC, from your copy of the game:

  python make-tunes.py C:\GAMES\LASER

Copy that TUNES folder and the three .BAT files into the game's folder on
the DOS PC. If LSQTUNE.EXE is there from before, delete it: DOS would run
it first. PMINIT.EXE must be in that folder too, or in the PATH.

  LSQTUNE        list the 16 tunes and their lengths
  LSQTUNE 2      play tune 2 in place of the title music
  LSQTUNE OFF    put the original title music back

  LSQLOG 2       swap in tune 2, log it, and close the log when you quit
  LSQALL         do this for all 16 tunes, then put the title music back

For each tune:

1. Press 1 for ADLIB. The tune starts from its beginning right away.
2. Don't touch anything while it plays. The game waits at the language
   choice, and the tune goes on. For a looping VGM, let it play for its
   whole length and at least 30 seconds more.
3. Press Ctrl+Esc at the language choice to quit to DOS. This closes the
   log. It does nothing during the opening credits.

If the music sounds wrong on a fast PC, use fix-delays.py: see README.md.

Only FRONTEND.ETD is changed. The original is kept as FRONTEND.ORG.
Made for the game files of Laser-Squad_DOS_EN.zip.
