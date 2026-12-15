set -euo pipefail

APP="$1"
DEST="$2"
mkdir -p "$DEST"
plutil -insert PulloForkBuild -bool YES "$APP/Contents/Info.plist"
plutil -replace SUEnableAutomaticChecks -bool NO "$APP/Contents/Info.plist"
plutil -remove SUFeedURL "$APP/Contents/Info.plist"
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
ditto -c -k --sequesterRsrc --keepParent "$APP" "$DEST/Pullo.zip"
VERIFY=$(mktemp -d)
ditto -x -k "$DEST/Pullo.zip" "$VERIFY"
test -x "$VERIFY/Pullo.app/Contents/MacOS/Pullo"
codesign --verify --deep --strict "$VERIFY/Pullo.app"
mkdir -p "$DEST/disk"
ditto "$APP" "$DEST/disk/Pullo.app"
ln -s /Applications "$DEST/disk/Applications"
hdiutil create -volname Pullo -srcfolder "$DEST/disk" -ov -format UDZO "$DEST/Pullo.dmg"
(cd "$DEST" && shasum -a 256 Pullo.zip Pullo.dmg > SHA256SUMS)
