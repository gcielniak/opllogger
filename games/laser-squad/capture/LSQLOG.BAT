@echo off
rem LSQLOG 2  - swap in tune 2, start the log and run the game without its intros
rem Press 1 for AdLib, let the tune play, then quit with Ctrl+Esc
call LSQTUNE.BAT %1
if not exist TUNES\%1.ETD goto end
if not exist FRONTEND.ORG goto end
PMINIT /opllog 1
LASER /NI
PMINIT /opllog 0
:end
