@echo off
rem LSQBOX 2  - record tune 2 of Laser Squad as a VGM file in DOSBox-VGM (Windows)
rem Change the next line to where your DOSBox-VGM is
if not defined DOSBOXVGM set "DOSBOXVGM=C:\DOSBox-VGM\dosbox.exe"

cd /d "%~dp0"
if "%~1"=="" goto usage
if not exist "%DOSBOXVGM%" goto nodosbox
if not exist LSQTUNE.BAT goto nogame
if not exist TUNES\1.ETD goto notunes
if not exist "TUNES\%~1.ETD" goto usage
if not exist LASER.* goto nogame
if exist CAPTURE\*.VGM goto leftover
"%DOSBOXVGM%" -conf LSQBOX.CONF -c "call LSQTUNE %~1" -c "LASER /NI"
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
echo Copy LSQBOX.BAT, LSQBOX.CONF and LSQTUNE.BAT into the game's folder.
goto end
:notunes
echo Make the TUNES folder first: python make-tunes.py, then the game's folder
goto end
:leftover
echo There is an old recording in the CAPTURE folder. Move or delete it first.
goto end
:nothing
echo No VGM file was recorded. Press Ctrl+Alt+F7 in DOSBox to start and to stop.
:end
