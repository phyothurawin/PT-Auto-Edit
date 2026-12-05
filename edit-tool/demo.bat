@echo off
rem One-click test: builds the TikTok Live 1 demo project in C:\clip-demo (never touches the real Clips folder), then opens the review screen.
cd /d "%~dp0"
set F=D:\MY WORK\Acuna Jonathan\Livestreams\Oct 30\TikTok Live 1
set O=C:\clip-demo
if not exist "%O%\project.json" python clip.py new "%F%" --out "%O%"
if not exist "%O%\plan.json" copy fixtures\tiktok1_plan.json "%O%\plan.json"
if not exist "%O%\.cache\proxy.mp4" python clip.py prepare "%F%" --out "%O%" --no-proxy && python clip.py proxy "%F%" --out "%O%"
python clip.py resolve "%F%" --out "%O%"
call run.bat
