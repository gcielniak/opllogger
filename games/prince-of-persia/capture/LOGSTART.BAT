@echo off
rem LOGSTART 24  - swap in tune 24, start the log and run the game
POPTUNE %1
if errorlevel 1 goto end
PMINIT /opllog 1
PRINCE
:end
