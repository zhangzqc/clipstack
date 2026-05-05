@echo off
echo Building ClipStack for Windows...
pip install pyinstaller
pyinstaller clipstack.spec --clean
echo Done! Output in dist/clipstack.exe
