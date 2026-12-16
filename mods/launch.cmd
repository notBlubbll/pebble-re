@echo off
rem Launch Pebble with the built-in clientside patches (memory mode by default).
rem Run from anywhere; paths resolve to the repo root.
rem
rem   mods\launch.cmd                         list the built-in mods and patches
rem   mods\launch.cmd --dry-run               verify patches against the installed build
rem   mods\launch.cmd --launch --local        local server + mods (memory patched)
rem   mods\launch.cmd --launch --proxy        local proxy + mods (memory patched)
rem   mods\launch.cmd --launch --copy         optional on-disk patched copy
rem Extra arguments are passed straight through to mods.clientside.src.launcher.
setlocal
pushd "%~dp0.." || (echo Cannot enter the repo root.& exit /b 1)

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

if "%~1"=="" (
  %PY% -m mods.clientside.src.launcher --list
) else (
  %PY% -m mods.clientside.src.launcher %*
)
set "RC=%ERRORLEVEL%"

popd
exit /b %RC%
