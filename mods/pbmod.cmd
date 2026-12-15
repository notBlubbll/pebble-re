@echo off
rem Mod launcher for Pebble 2026121207. Run from anywhere; paths resolve to the repo root.
rem   pbmod.cmd                          list the patches in the shipped package
rem   pbmod.cmd --dry-run                verify against the installed build, write nothing
rem   pbmod.cmd --launch --saves D:\s    start pristine Pebble with memory patches
rem   pbmod.cmd --launch --copy --saves D:\s  build/start an on-disk patched copy
rem Extra arguments are passed straight through to mods.clientside.src.launcher.
setlocal
pushd "%~dp0.." || (echo Cannot enter the repo root.& exit /b 1)

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

rem Use the shipped package unless a mod was named explicitly.
set "DEFAULT="
echo %* | findstr /i /c:"--mod" >nul || set "DEFAULT=--mods-dir mods\clientside\packages"
if "%~1"=="" set "DEFAULT=--mods-dir mods\clientside\packages --list"

%PY% -m mods.clientside.src.launcher %DEFAULT% %*
set "RC=%ERRORLEVEL%"

popd
exit /b %RC%
