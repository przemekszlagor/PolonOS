#!/bin/bash
# Skrypt budowania pakietu .deb dla PolonOS Welcome
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
BUILD_DIR="$SCRIPT_DIR/build_deb_workspace"
APP_VERSION="1.4.0"
PKG_DIR="$BUILD_DIR/polonos-welcome_${APP_VERSION}_all"

echo "=== Budowanie pakietu .deb dla PolonOS Welcome ${APP_VERSION} ==="

rm -rf "$BUILD_DIR"
rm -f "$SCRIPT_DIR/polonos-welcome.deb" "$SCRIPT_DIR/polonos-welcome_"*_all.deb

mkdir -p "$PKG_DIR/DEBIAN"
mkdir -p "$PKG_DIR/usr/bin"
mkdir -p "$PKG_DIR/usr/lib/polonos-welcome"
mkdir -p "$PKG_DIR/usr/share/applications"
mkdir -p "$PKG_DIR/usr/share/pixmaps"
mkdir -p "$PKG_DIR/etc/xdg/autostart"

if [ ! -f "$REPO_DIR/polonos-welcome" ]; then
    echo "Błąd: Brak pliku $REPO_DIR/polonos-welcome"
    exit 1
fi

cp -f "$REPO_DIR/polonos-welcome" "$PKG_DIR/usr/bin/polonos-welcome"
chmod 755 "$PKG_DIR/usr/bin/polonos-welcome"

cp -f "$REPO_DIR/polonos-welcome" "$PKG_DIR/usr/lib/polonos-welcome/polonos-welcome.py"
chmod 755 "$PKG_DIR/usr/lib/polonos-welcome/polonos-welcome.py"

if [ -f "$SCRIPT_DIR/polonos-welcome.png" ]; then
    cp -f "$SCRIPT_DIR/polonos-welcome.png" "$PKG_DIR/usr/share/pixmaps/polonos-welcome.png"
    chmod 644 "$PKG_DIR/usr/share/pixmaps/polonos-welcome.png"
fi

cat << 'EOF' > "$PKG_DIR/usr/share/applications/polonos-welcome.desktop"
[Desktop Entry]
Type=Application
Name=PolonOS Welcome
Comment=Ekran powitalny systemu PolonOS
Exec=/usr/bin/polonos-welcome
Icon=polonos-welcome
Terminal=false
Categories=System;
X-KDE-StartupNotify=true
EOF
chmod 644 "$PKG_DIR/usr/share/applications/polonos-welcome.desktop"

cat << 'EOF' > "$PKG_DIR/etc/xdg/autostart/polonos-welcome.desktop"
[Desktop Entry]
Type=Application
Name=PolonOS Welcome
Comment=Program powitalny dystrybucji PolonOS
Exec=/usr/bin/polonos-welcome --autostart
Icon=polonos-welcome
Terminal=false
Categories=System;
X-KDE-autostart-after=panel
EOF
chmod 644 "$PKG_DIR/etc/xdg/autostart/polonos-welcome.desktop"

cat << EOF > "$PKG_DIR/DEBIAN/control"
Package: polonos-welcome
Version: ${APP_VERSION}
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-pyside6.qtwidgets | python3-pyqt6, pkexec
Maintainer: PolonOS Team <kontakt@polonos.org>
Description: Centrum powitalne i konfiguracji sterownikow dla PolonOS
 Ekran powitalny systemu PolonOS umozliwiajacy sprawdzenie informacji o sprzecie,
 instalacje sterownikow NVIDIA oraz szybki start.
EOF
chmod 644 "$PKG_DIR/DEBIAN/control"

cat << 'EOF' > "$PKG_DIR/DEBIAN/postinst"
#!/bin/sh
set -e
for wf in /home/*/.config/autostart/polonos-welcome.desktop; do
    [ -f "$wf" ] || continue
    if grep -q "^Exec=/usr/bin/polonos-welcome$" "$wf" 2>/dev/null; then
        sed -i 's|^Exec=/usr/bin/polonos-welcome$|Exec=/usr/bin/polonos-welcome --autostart|' "$wf" 2>/dev/null || true
    fi
done
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q || true
fi
exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/postinst"

chmod 755 "$PKG_DIR" "$PKG_DIR/DEBIAN"
dpkg-deb --build "$PKG_DIR" "$SCRIPT_DIR/polonos-welcome_${APP_VERSION}_all.deb"
cp "$SCRIPT_DIR/polonos-welcome_${APP_VERSION}_all.deb" "$SCRIPT_DIR/polonos-welcome.deb"

DEB_SIZE="$(stat -c%s "$SCRIPT_DIR/polonos-welcome.deb" 2>/dev/null || echo 120000)"
cat << EOF > "$SCRIPT_DIR/version.json"
{
    "version": "${APP_VERSION}",
    "deb_url": "https://raw.githubusercontent.com/przemekszlagor/PolonOS/main/polonos-welcome-deb/polonos-welcome.deb",
    "size_bytes": ${DEB_SIZE}
}
EOF

rm -rf "$BUILD_DIR"
echo "=== Sukces! Pakiet polonos-welcome_${APP_VERSION}_all.deb (oraz version.json) zostal utworzony! ==="
