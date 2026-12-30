@echo off
rem POPLOG 24  - swap in tune 24, start the log and run the game
rem Press Ctrl+Q in the game when the tune has ended. This closes the log
if "%1"=="" goto list
if not exist PRINCE.EXE goto list
set POPOK=
call POPTUNE.BAT %1
if "%POPOK%"=="" goto end
set POPOK=
PMINIT /opllog 1
PRINCE
PMINIT /opllog 0
goto end
:list
call POPTUNE.BAT
:end
