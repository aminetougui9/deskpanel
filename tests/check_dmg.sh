#!/bin/bash
# Installs DeskPanel from its .dmg the way a person would, then tests it.
set -e
hdiutil attach "$1" -mountpoint /tmp/deskpanel
cp -R /tmp/deskpanel/DeskPanel.app /Applications/
hdiutil detach /tmp/deskpanel
codesign --verify --deep --strict /Applications/DeskPanel.app
uname -m
python3 tests/check_app.py /Applications/DeskPanel.app/Contents/MacOS/DeskPanel
