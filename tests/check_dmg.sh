#!/bin/bash
# Installs DeskPanel from its .dmg the way a person would, then tests it.
set -e
hdiutil attach "$1" -mountpoint /tmp/deskpanel
rm -rf /Applications/DeskPanel.app
cp -R /tmp/deskpanel/DeskPanel.app /Applications/
hdiutil detach /tmp/deskpanel
app=/Applications/DeskPanel.app
echo "machine: $(uname -m) $(sw_vers -productVersion)"
ls -l $app/Contents/MacOS; file $app/Contents/MacOS/DeskPanel; plutil -p $app/Contents/Info.plist
for a in x86_64 arm64; do
  echo "--- signature $a"; codesign --verify --deep --strict --verbose=2 --arch $a $app 2>&1 | tail -3
  codesign -dvv --arch $a $app 2>&1 | grep -E 'Format|CodeDirectory|Signature'
done
echo "--- opened by double-click (LaunchServices)"
if open $app; then
  for i in $(seq 1 30); do curl -s -m 2 http://127.0.0.1:8770/ | grep -q '<title>DeskPanel' && break; sleep 1; done
  if curl -s -m 3 http://127.0.0.1:8770/ | grep -q '<title>DeskPanel'; then echo "ok   opens by double-click"; else echo "FAIL opened but not running"; bad=1; fi
else
  echo "FAIL could not be opened"; bad=1
fi
if [ -n "$bad" ]; then
  log show --last 2m --style compact --predicate 'eventMessage CONTAINS[c] "deskpanel"' 2>/dev/null | grep -iE 'error|fail|deny|denied|invalid|spawn|AMFI|code sign' | cut -c1-300 | tail -40
  ls -t ~/Library/Logs/DiagnosticReports 2>/dev/null | head -3
  f=$(ls -t ~/Library/Logs/DiagnosticReports/DeskPanel* 2>/dev/null | head -1); [ -n "$f" ] && head -c 6000 "$f"
  exit 1
fi
pkill -x DeskPanel; sleep 2
python3 tests/check_app.py $app/Contents/MacOS/DeskPanel
