POPTUNE - choose the first tune Prince of Persia plays

1. Copy POPTUNE.EXE into the game's folder.
2. For each tune, for example 24:

     POPTUNE 24
     PMINIT /opllog 1
     PRINCE            (wait for the tune to end, then Ctrl+Q)
     PMINIT /opllog 0

3. When you are done, put the original music back:

     POPTUNE OFF

POPTUNE on its own lists the tunes. Only MIDISND2.DAT changes. The
original is kept as MIDISND2.ORG, so don't delete that file.

The tune has ended when the title screen gives way to the story text.
If you wait longer, the story's own music is logged as well.
