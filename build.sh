#!/bin/bash
echo "Building ClipStack..."
pip install pyinstaller
pyinstaller clipstack.spec --clean
echo "Done! Output in dist/clipstack"
