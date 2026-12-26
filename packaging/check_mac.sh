#!/bin/sh
# Устанавливает игру из образа диска и проверяет её: packaging/check_mac.sh образ.dmg имя-снимка
set -e
app=/Applications/Zmeika.app
uname -m
hdiutil attach -nobrowse -mountpoint /tmp/disk "$1"
cp -R /tmp/disk/Zmeika.app /Applications/
hdiutil detach /tmp/disk
codesign --verify --deep --strict "$app"
lipo -archs "$app/Contents/MacOS/zmeika"
code=0
"$app/Contents/MacOS/zmeika" --check "$PWD/check.txt" "$PWD/$2.png" || code=$?
cat check.txt
test "$code" = 0
open "$app"
sleep 8
pgrep -x zmeika
screencapture -x "$2-screen.png" || true
pkill -x zmeika
