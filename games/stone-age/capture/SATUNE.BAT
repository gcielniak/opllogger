@echo off
rem SATUNE 2    - play tune 2 of Stone Age in place of its opening music
rem SATUNE OFF  - put the original opening music back
rem Run it in the game's folder. Only 1STARDUS.CMF is changed.
if "%1"=="" goto list
if not exist 1STARDUS.CMF goto nogame
if not exist 1STARDUS.ORG copy /b 1STARDUS.CMF 1STARDUS.ORG >nul
if not exist 1STARDUS.ORG goto full
if "%1"=="1" copy /b 1STARDUS.ORG 1STARDUS.CMF >nul
if "%1"=="2" copy /b 2BONESTO.CMF 1STARDUS.CMF >nul
if "%1"=="3" copy /b 3PLASTIC.CMF 1STARDUS.CMF >nul
if "%1"=="4" copy /b 4AUSTORM.CMF 1STARDUS.CMF >nul
if "%1"=="5" copy /b 5DR_TALE.CMF 1STARDUS.CMF >nul
if "%1"=="6" copy /b 6NO_CHOI.CMF 1STARDUS.CMF >nul
if "%1"=="7" copy /b 7WILDLIF.CMF 1STARDUS.CMF >nul
if "%1"=="8" copy /b 8GOLDVAL.CMF 1STARDUS.CMF >nul
if "%1"=="1" goto done
if "%1"=="2" goto done
if "%1"=="3" goto done
if "%1"=="4" goto done
if "%1"=="5" goto done
if "%1"=="6" goto done
if "%1"=="7" goto done
if "%1"=="8" goto done
if "%1"=="OFF" goto off
if "%1"=="off" goto off
if "%1"=="Off" goto off
goto list

:done
set SAOK=1
echo Stone Age will now open with tune %1.
goto end

:off
copy /b 1STARDUS.ORG 1STARDUS.CMF >nul
echo The original music is back.
goto end

:list
echo Stone Age tunes, with the length of one pass. All of them repeat.
echo.
echo   1  Stardust Falling    1:38
echo   2  Bone and Stone      2:24
echo   3  Plastic Age         3:31
echo   4  Autumn Storm        1:58
echo   5  The Dragon's Tale   3:31
echo   6  No Choice Left      2:21
echo   7  Wildlife            3:36
echo   8  The Golden Valley   2:49
echo.
echo SATUNE 2    open the game with tune 2
echo SATUNE OFF  put the original music back
goto end

:nogame
echo 1STARDUS.CMF is not here. Run this in the game's folder.
goto end
:full
echo Can't save the original music. Is the disk full?
:end
