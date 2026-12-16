@echo off
rem Convenience wrapper from the repository root; see mods\launch.cmd.
call "%~dp0mods\launch.cmd" %*
exit /b %ERRORLEVEL%
