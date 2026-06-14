@echo off
REM Build procmon.dll using MinGW (example). Ensure x86_64-w64-mingw32-gcc is in PATH.
cd /d %~dp0\c_src
echo Building procmon.dll...
mingw32-make || make
echo Creating zip...
powershell -Command "Compress-Archive -Path ..\* -DestinationPath ..\cpu_guardian_windows_project.zip -Force"
echo Done. Zip at cpu_guardian_windows_project.zip
