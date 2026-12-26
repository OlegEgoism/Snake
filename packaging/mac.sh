#!/bin/sh
# Упаковывает dist/Zmeika.app в образ диска: packaging/mac.sh 1.0.1
set -e
disk=dist/disk
rm -rf "$disk"
mkdir "$disk"
cp -R dist/Zmeika.app "$disk/"
ln -s /Applications "$disk/Applications"
for attempt in 1 2 3; do  # hdiutil иногда отвечает «ресурс занят»
    hdiutil create -volname 'Змейка' -srcfolder "$disk" -ov -format UDZO "dist/zmeika-$1-mac.dmg" && exit 0
    sleep 5
done
exit 1
