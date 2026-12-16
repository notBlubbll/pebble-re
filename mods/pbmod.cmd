@echo off
rem Compatibility alias for mods\launch.cmd.
call "%~dp0launch.cmd" %*
exit /b %ERRORLEVEL%
