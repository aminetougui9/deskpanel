#!/usr/bin/env bash
# Builds DeskPanel.apk on Ubuntu or Debian. Needs:
#   sudo apt install aapt apksigner zipalign dalvik-exchange libandroid-23-java default-jdk-headless
# Set KEY_PASS to the password of your signing key (key.p12). A new key is made if none exists.
set -e
cd "$(dirname "$0")"
: "${KEY_PASS:?Set KEY_PASS first, for example: KEY_PASS=your-password ./build.sh}"
export KEY_PASS
AJ=$(dpkg -L libandroid-23-java | grep 'android.*jar$' | xargs ls -S | head -1)
rm -rf out; mkdir -p out/c
javac -nowarn -source 8 -target 8 -bootclasspath $AJ -d out/c $(find src -name '*.java') 2>&1 | grep -v -i 'warning\|picked\|note' || true
dalvik-exchange --dex --min-sdk-version=21 --output=out/classes.dex out/c
aapt package -f -M AndroidManifest.xml -S res -A assets -I $AJ -0 arsc -F out/u.apk
(cd out && aapt add u.apk classes.dex >/dev/null)
zipalign -f -p 4 out/u.apk out/a.apk
[ -f key.p12 ] || keytool -genkeypair -keystore key.p12 -storetype PKCS12 -storepass:env KEY_PASS -alias k -keyalg RSA -keysize 3072 -validity 10000 -dname CN=DeskPanel 2>/dev/null
apksigner sign --ks key.p12 --ks-pass env:KEY_PASS --out DeskPanel.apk out/a.apk
apksigner verify -v DeskPanel.apk | grep -v WARN | head -6
zipalign -c -v 4 DeskPanel.apk | grep -E 'arsc|dex|succ'
aapt dump badging DeskPanel.apk | grep -E 'package|sdk|target|launch|permission'
