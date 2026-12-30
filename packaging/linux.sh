#!/bin/sh
# Упаковывает dist/zmeika в .deb и .tar.gz: packaging/linux.sh 1.0.0
set -e
version=$1
here=$(dirname "$0")
root=dist/deb
rm -rf "$root"
mkdir -p "$root/DEBIAN" "$root/opt" "$root/usr/bin" "$root/usr/share/applications" \
    "$root/usr/share/icons/hicolor/256x256/apps"
cp -r dist/zmeika "$root/opt/zmeika"
ln -s /opt/zmeika/zmeika "$root/usr/bin/zmeika"
cp "$here/zmeika.desktop" "$root/usr/share/applications/"
cp "$here/icon.png" "$root/usr/share/icons/hicolor/256x256/apps/zmeika.png"
cat > "$root/DEBIAN/control" <<END
Package: zmeika
Version: $(echo "$version" | sed 's/-/~/')
Section: games
Priority: optional
Architecture: amd64
Depends: libc6 (>= 2.35), libstdc++6 (>= 12), libgcc-s1, ca-certificates
Installed-Size: $(du -sk "$root/opt" | cut -f1)
Maintainer: OlegEgoism <81327146+OlegEgoism@users.noreply.github.com>
Homepage: https://github.com/OlegEgoism/Snake
Description: Snake game for one or two players
 Play alone, together on one computer, at home or over the internet.
END
chmod -R u=rwX,go=rX "$root"
dpkg-deb --root-owner-group --build "$root" "dist/zmeika_${version}_amd64.deb"
tar -czf "dist/zmeika-$version-linux.tar.gz" --owner=0 --group=0 -C dist zmeika
