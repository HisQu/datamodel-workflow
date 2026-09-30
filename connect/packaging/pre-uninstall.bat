@echo off
rem Briefcase places this script in the installed _installer directory.
"%~dp0..\dmw-connect.exe" startup disable
exit /b %errorlevel%
