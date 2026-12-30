@echo off
rem SALOG 2  - swap in tune 2, start the log and run the game
rem Let the tune play, then press Esc in the menu to quit
if "%1"=="" goto list
if not exist STONEAGE.BAT goto list
set SAOK=
call SATUNE.BAT %1
if "%SAOK%"=="" goto end
set SAOK=
PMINIT /opllog 1
call STONEAGE.BAT
cls
PMINIT /opllog 0
goto end
:list
call SATUNE.BAT
:end
