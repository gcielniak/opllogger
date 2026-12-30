@echo off
rem LSQTUNE 2    - play tune 2 of Laser Squad in place of the title music
rem LSQTUNE OFF  - put the original title music back
rem Run it in the game's folder. The TUNES folder must be there too.
if "%1"=="" goto list
if "%1"=="OFF" goto off
if "%1"=="off" goto off
if "%1"=="Off" goto off
if not exist TUNES\1.ETD goto notunes
if not exist TUNES\%1.ETD goto list
if not exist FRONTEND.ETD goto nogame
if not exist FRONTEND.ORG copy /b FRONTEND.ETD FRONTEND.ORG >nul
if not exist FRONTEND.ORG goto full
copy /b TUNES\%1.ETD FRONTEND.ETD >nul
echo The title screen will now play tune %1.
goto end

:off
if not exist FRONTEND.ORG goto end
copy /b FRONTEND.ORG FRONTEND.ETD >nul
echo The original music is back.
goto end

:list
echo Laser Squad tunes:
echo.
echo   1  title screen             1:55, then repeats
echo   2  mission 1 intro, part 1  1:01, then repeats
echo   3  mission 1 intro, part 2  1:32, then repeats
echo   4  mission 1 intro, part 3  0:45, then repeats
echo   5  mission 1 intro, part 4  0:05, then stops
echo   6  mission 1 intro, part 5  0:29, then stops
echo   7  mission 2 intro, part 1  1:10, then repeats
echo   8  mission 2 intro, part 2  0:42, then repeats
echo   9  mission 2 intro, part 3  1:01, then repeats
echo  10  mission 2 intro, part 4  0:08, then repeats
echo  11  mission 3 intro          0:27, then repeats
echo  12  mission 4 intro          0:27, then repeats
echo  13  mission 5 intro          0:23, then repeats
echo  14  squad selection          0:18, then repeats
echo  15  equipment                4:20, then repeats
echo  16  victory                  1:07, then repeats
echo.
echo LSQTUNE 2    play tune 2 on the title screen
echo LSQTUNE OFF  put the original title music back
goto end

:notunes
echo The TUNES folder is not here.
goto end
:nogame
echo FRONTEND.ETD is not here. Run this in the game's folder.
goto end
:full
echo Can't save the original music. Is the disk full?
:end
