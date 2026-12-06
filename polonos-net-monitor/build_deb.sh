#!/bin/bash
# Skrypt budowania pakietu .deb dla PolonOS NetMonitor (polonosnetmonitor)
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Rozpoczynanie budowania pakietu polonosnetmonitor.deb ==="

BUILD_DIR="build_deb_workspace"
PKG_DIR="$BUILD_DIR/polonosnetmonitor_1.4.0_all"

rm -rf "$BUILD_DIR" polonosnetmonitor.deb
mkdir -p "$PKG_DIR/DEBIAN"
mkdir -p "$PKG_DIR/usr/bin"
mkdir -p "$PKG_DIR/usr/share/applications"
mkdir -p "$PKG_DIR/usr/share/pixmaps"
mkdir -p "$PKG_DIR/usr/share/polonosnetmonitor/ui"

cp -f PolonOSNetMonitor.py "$PKG_DIR/usr/share/polonosnetmonitor/"
chmod 755 "$PKG_DIR/usr/share/polonosnetmonitor/PolonOSNetMonitor.py"
cp -f ui/* "$PKG_DIR/usr/share/polonosnetmonitor/ui/"
ln -sf /usr/share/polonosnetmonitor/PolonOSNetMonitor.py "$PKG_DIR/usr/bin/polonosnetmonitor"

cp -f ui/polonos-netmonitor.png "$PKG_DIR/usr/share/pixmaps/polonos-netmonitor.png"
cp -f ui/polonos-netmonitor.png "$PKG_DIR/usr/share/pixmaps/polonosnetmonitor.png"

cat << 'EOF' > "$PKG_DIR/usr/share/applications/polonos-net-monitor.desktop"
[Desktop Entry]
Type=Application
Name=PolonOS Net Monitor
Comment=Monitorowanie prędkości pobierania i wysyłania danych
Exec=polonosnetmonitor
Icon=polonos-netmonitor
Terminal=false
Categories=System;Monitor;
X-KDE-StartupNotify=true
EOF
chmod 644 "$PKG_DIR/usr/share/applications/polonos-net-monitor.desktop"

cat << 'EOF' > "$PKG_DIR/DEBIAN/control"
Package: polonosnetmonitor
Version: 1.4.0
Section: utils
Priority: optional
Architecture: all
Maintainer: PolonOS Development Team <support@polonos.org>
Depends: python3, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1
Description: PolonOS Net Monitor — monitor ruchu sieciowego w czasie rzeczywistym
 Lekka, autorska aplikacja systemu PolonOS do monitorowania prędkości pobierania
 i wysyłania danych, aktywnych adresów IP oraz wykresu obciążenia łącza.
EOF

chmod 755 "$PKG_DIR/DEBIAN"
dpkg-deb --build "$PKG_DIR" polonosnetmonitor.deb
rm -rf "$BUILD_DIR"

echo "=== Sukces! Pakiet polonosnetmonitor.deb został utworzony. ==="
