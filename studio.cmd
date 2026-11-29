@echo off
rem Convenience wrapper so cmd.exe users can run the studio scripts too.
rem   studio.cmd help
rem   studio.cmd qc 04-output\drafts\ep01.mp4
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp003-workspace\scripts\studio.ps1" %*
