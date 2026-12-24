#!/usr/bin/env bash
set -euo pipefail

# Build and sign lx04-dock.apk using local Android SDK (macOS / Linux)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"

BT="$(ls -d "$SDK"/build-tools/* 2>/dev/null | sort -V | tail -1)"
PLAT="$(ls -d "$SDK"/platforms/android-*/android.jar 2>/dev/null | sort -V | tail -1)"

if [ -z "$BT" ] || [ -z "$PLAT" ]; then
  echo "Android SDK build-tools or platforms not found under: $SDK" >&2
  exit 1
fi

OUT="$ROOT_DIR/work/dock_build"
KEY="$ROOT_DIR/work/dock.keystore"
APK="$ROOT_DIR/work/lx04-dock.apk"

rm -rf "$OUT"
mkdir -p "$OUT/classes" "$OUT/dex" "$ROOT_DIR/work"

javac --release 8 -cp "$PLAT" -d "$OUT/classes" \
  "$SCRIPT_DIR/src/com/huaxinlab/lx04dock/MainActivity.java" \
  "$SCRIPT_DIR/src/com/huaxinlab/lx04dock/OverlayService.java"

"$BT/d8" --min-api 26 --lib "$PLAT" --output "$OUT/dex" \
  "$OUT/classes/com/huaxinlab/lx04dock"/*.class

"$BT/aapt2" link -o "$OUT/unsigned.apk" \
  -I "$PLAT" \
  --manifest "$SCRIPT_DIR/AndroidManifest.xml" \
  --min-sdk-version 26 --target-sdk-version 27

(cd "$OUT/dex" && zip -q "$OUT/unsigned.apk" classes.dex)
"$BT/zipalign" -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

if [ ! -f "$KEY" ]; then
  keytool -genkeypair -v -keystore "$KEY" -storepass android -keypass android \
    -alias dock -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=LX04Dock" >/dev/null 2>&1
fi

"$BT/apksigner" sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android \
  --out "$APK" "$OUT/aligned.apk"

echo "Built: $APK"
ls -lh "$APK"
