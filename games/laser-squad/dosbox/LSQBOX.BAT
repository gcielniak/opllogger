@echo off
rem LSQBOX 2  - record tune 2 of Laser Squad as a VGM file in DOSBox-VGM (Windows)
rem Change the next line to where your DOSBox-VGM is
if not defined DOSBOXVGM set "DOSBOXVGM=C:\DOSBox-VGM\dosbox.exe"

cd /d "%~dp0"
if "%~1"=="" goto usage
if not exist "%DOSBOXVGM%" goto nodosbox
if not exist LSQTUNE.EXE goto nogame
if not exist LASER.* goto nogame
if exist CAPTURE\*.VGM goto leftover
"%DOSBOXVGM%" -conf LSQBOX.CONF -c "LSQTUNE %~1" -c "if not errorlevel 1 LASER /NI"
if not exist CAPTURE\*.VGM goto nothing
if not exist VGM md VGM
for %%F in (CAPTURE\*.VGM) do move /y "%%F" "VGM\TUNE%~1.VGM" >nul
echo Saved VGM\TUNE%~1.VGM
goto end

:usage
echo LSQBOX 2  - record tune 2 (1 to 16)
goto end
:nodosbox
echo Can't find %DOSBOXVGM%. Change its place at the top of LSQBOX.BAT.
goto end
:nogame
echo Copy LSQBOX.BAT, LSQBOX.CONF and LSQTUNE.EXE into the game's folder.
goto end
:leftover
echo There is an old recording in the CAPTURE folder. Move or delete it first.
goto end
:nothing
echo No VGM file was recorded. Press Ctrl+Alt+F7 in DOSBox to start and to stop.
:end
