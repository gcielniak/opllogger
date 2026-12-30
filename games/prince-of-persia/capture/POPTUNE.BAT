@echo off
rem POPTUNE 24   - play tune 24 of Prince of Persia in place of the main theme
rem POPTUNE OFF  - put the original music back
rem Run it in the game's folder. The TUNES folder must be there too.
if "%1"=="" goto list
if "%1"=="OFF" goto off
if "%1"=="off" goto off
if "%1"=="Off" goto off
if not exist TUNES\24.DAT goto notunes
if not exist TUNES\%1.DAT goto list
if not exist MIDISND2.DAT goto nogame
if not exist MIDISND2.ORG copy /b MIDISND2.DAT MIDISND2.ORG >nul
if not exist MIDISND2.ORG goto full
copy /b TUNES\%1.DAT MIDISND2.DAT >nul
set POPOK=1
echo The game will now play tune %1 first.
goto end

:off
if not exist MIDISND2.ORG goto end
copy /b MIDISND2.ORG MIDISND2.DAT >nul
echo The original music is back.
goto end

:list
echo Prince of Persia tunes:
echo.
echo   24  death                  0:04     39  low weight              0:19
echo   25  presentation           0:02     40  cutscene 12 short time  0:07
echo   26  embrace                0:13     41  end of level            0:13
echo   27  cutscene 2 4 6 12      0:12     43  victory over Jaffar     0:04
echo   28  death in fight         0:08     50  story 2 princess        0:14
echo   29  meet Jaffar            0:05     52  story 4 Jaffar leaves   0:29
echo   30  big potion             0:03     53  story 3 Jaffar comes    0:17
echo   32  shadow                 0:07     54  main theme              0:25
echo   33  small potion           0:02     55  story 1 absence         0:16
echo   35  cutscene 8 9           0:10     56  ending                  1:57
echo   36  out of time            0:15
echo   37  victory                0:04
echo.
echo POPTUNE 24   play tune 24 first, in place of the main theme
echo POPTUNE OFF  put the original music back
goto end

:notunes
echo The TUNES folder is not here.
goto end
:nogame
echo MIDISND2.DAT is not here. Run this in the game's folder.
goto end
:full
echo Can't save the original music. Is the disk full?
:end
