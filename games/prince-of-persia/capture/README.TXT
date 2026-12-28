POPTUNE - choose the first tune Prince of Persia plays

1. Copy POPTUNE.EXE, LOGSTART.BAT and LOGSTOP.BAT into the game's
   folder. PMINIT.EXE must be there too, or in a folder on the PATH.
2. For each tune, for example 24:

     LOGSTART 24       (swaps the tune, starts the log, runs the game)
     Ctrl+Q            (in the game, when the tune has ended)
     LOGSTOP           (stops the log)

3. When you are done, put the original music back:

     POPTUNE OFF

POPTUNE on its own lists the tunes. Only MIDISND2.DAT changes. The
original is kept as MIDISND2.ORG, so don't delete that file.

The tune has ended when the title screen gives way to the story text.
If you wait longer, the story's own music is logged as well.
