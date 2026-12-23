#!/bin/sh
# Builds build/Spotibunny.app. Usage: mac/build.sh && open build/Spotibunny.app
set -e
cd "$(dirname "$0")/.."
swift build -c release --package-path mac
app=build/Spotibunny.app
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp mac/.build/release/Spotibunny "$app/Contents/MacOS/"
cp mac/Info.plist "$app/Contents/"
cp -R ui "$app/Contents/Resources/ui"
codesign --force --sign - "$app"
echo "Built $app"
