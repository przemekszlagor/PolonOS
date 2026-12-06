#!/bin/bash
# Skrypt budowania pakietu .deb dla PolonOS Kalendarz
set -e

echo "=== Rozpoczynanie budowania pakietu .deb ==="

# 1. Definiowanie katalogów
BUILD_DIR="build_deb_workspace"
PKG_DIR="$BUILD_DIR/polonos-kalendarz_1.0.0_amd64"

# Czyszczenie poprzednich buildów
rm -rf "$BUILD_DIR"
rm -f polonos-kalendarz.deb

# 2. Tworzenie struktury katalogów
mkdir -p "$PKG_DIR/DEBIAN"
mkdir -p "$PKG_DIR/usr/bin"
mkdir -p "$PKG_DIR/usr/share/applications"
mkdir -p "$PKG_DIR/usr/share/pixmaps"
mkdir -p "$PKG_DIR/opt/polonos-kalendarz/src/ui"

# 3. Kopiowanie kodu źródłowego
echo "Kopiowanie plików źródłowych..."
cp main.py "$PKG_DIR/opt/polonos-kalendarz/src/"
cp database.py "$PKG_DIR/opt/polonos-kalendarz/src/"
cp google_sync.py "$PKG_DIR/opt/polonos-kalendarz/src/"
cp ui/__init__.py "$PKG_DIR/opt/polonos-kalendarz/src/ui/" 2>/dev/null || touch "$PKG_DIR/opt/polonos-kalendarz/src/ui/__init__.py"
touch "$PKG_DIR/opt/polonos-kalendarz/src/__init__.py"
cp ui/styles.py "$PKG_DIR/opt/polonos-kalendarz/src/ui/"
cp ui/calendar_views.py "$PKG_DIR/opt/polonos-kalendarz/src/ui/"
cp ui/systray_popup.py "$PKG_DIR/opt/polonos-kalendarz/src/ui/"
cp ui/main_window.py "$PKG_DIR/opt/polonos-kalendarz/src/ui/"
cp ui/checked.svg "$PKG_DIR/opt/polonos-kalendarz/src/ui/"
cp ui/polonos-kalendarz-logo.png "$PKG_DIR/opt/polonos-kalendarz/src/ui/"

# 3b. Kopiowanie pliku credentials.json (jeśli istnieje)
if [ -f "credentials.json" ]; then
    echo "Kopiowanie pliku credentials.json do pakietu..."
    cp credentials.json "$PKG_DIR/opt/polonos-kalendarz/"
else
    echo "Ostrzeżenie: Plik credentials.json nie został znaleziony. Pakiet zostanie zbudowany bez prekonfigurowanych kluczy."
fi

# 4. Tworzenie skrótu uruchomieniowego w /usr/bin/polonos-kalendarz
echo "Tworzenie skrótu uruchomieniowego..."
cat << 'EOF' > "$PKG_DIR/usr/bin/polonos-kalendarz"
#!/bin/bash
# Executable runner for PolonOS Kalendarz
export QT_NO_PORTAL=1
export QT_USE_PORTAL=0
if [ -f /opt/polonos-kalendarz/.venv/bin/python3 ] && /opt/polonos-kalendarz/.venv/bin/python3 -c "import PySide6" 2>/dev/null; then
    exec /opt/polonos-kalendarz/.venv/bin/python3 /opt/polonos-kalendarz/src/main.py "$@"
else
    exec /usr/bin/python3 /opt/polonos-kalendarz/src/main.py "$@"
fi
EOF
chmod 755 "$PKG_DIR/usr/bin/polonos-kalendarz"

# 5. Tworzenie pliku .desktop
echo "Tworzenie pliku desktop..."
cat << 'EOF' > "$PKG_DIR/usr/share/applications/polonos-kalendarz.desktop"
[Desktop Entry]
Name=PolonOS Kalendarz
Comment=Menedżer Kalendarza Google (systray)
Exec=/usr/bin/polonos-kalendarz
Icon=polonos-kalendarz
Terminal=false
Type=Application
Categories=Office;Calendar;Utility;
StartupNotify=true
EOF

# 6. Kopiowanie ikony aplikacji (branding PNG)
echo "Kopiowanie ikony aplikacji..."
cp ui/polonos-kalendarz-logo.png "$PKG_DIR/usr/share/pixmaps/polonos-kalendarz.png"


# 7. Tworzenie pliku kontrolnego DEBIAN/control
echo "Tworzenie pliku kontrolnego..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/control"
Package: polonos-kalendarz
Version: 1.4.0
Section: utils
Priority: optional
Architecture: amd64
Maintainer: Przemek <przemek@example.com>
Depends: python3, curl
Description: Prosta i czytelna aplikacja do obsługi Kalendarza Google
 Aplikacja pozwala na synchronizowanie wielu kont Google Calendar,
 umozliwia szybkie zarzadzanie widokami dnia, tygodnia i miesiaca,
 a takze dziala w tle w tacce systemowej, pokazujac nadchodzace
 wydarzenia po kliknieciu lewym przyciskiem myszy.
EOF

# 8. Tworzenie skryptu postinst (uruchamianego po instalacji)
echo "Tworzenie skryptu postinst..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/postinst"
#!/bin/bash
set -e

echo "PolonOS Kalendarz: Konfigurowanie aplikacji..."

# Wykonaj tworzenie środowiska opcjonalnie jeśli nie istnieje i jest dostęp do sieci
if [ ! -d /opt/polonos-kalendarz/.venv ] && ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1; then
    echo "Dostęp do sieci wykryty, próba konfiguracji wirtualnego środowiska..."
    python3 -m venv --without-pip /opt/polonos-kalendarz/.venv 2>/dev/null || true
    curl -sS https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py 2>/dev/null || true
    if [ -f /tmp/get-pip.py ]; then
        /opt/polonos-kalendarz/.venv/bin/python3 /tmp/get-pip.py 2>/dev/null || true
        rm -f /tmp/get-pip.py
        /opt/polonos-kalendarz/.venv/bin/pip install --no-cache-dir PySide6 google-api-python-client google-auth-oauthlib google-auth-httplib2 requests 2>/dev/null || true
    fi
else
    echo "Instalacja offline - aplikacja użyje systemowego środowiska python3-pyside6."
fi

# Ustawianie uprawnień
echo "Ustawianie uprawnień dla katalogu aplikacji..."
chmod -R 755 /opt/polonos-kalendarz || true

echo "PolonOS Kalendarz: Konfiguracja zakończona pomyślnie!"
exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/postinst"

# 9. Tworzenie skryptu prerm (uruchamianego przed odinstalowaniem)
echo "Tworzenie skryptu prerm..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/prerm"
#!/bin/bash
set -e

echo "PolonOS Kalendarz: Czyszczenie plików przed usunięciem pakietu..."
rm -rf /opt/polonos-kalendarz

exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/prerm"

# 10. Budowanie pakietu deb za pomocą dpkg-deb
echo "Budowanie pakietu debianowego..."
chmod 755 "$PKG_DIR/DEBIAN"
dpkg-deb --build "$PKG_DIR" polonos-kalendarz.deb

# Czyszczenie śmieci budowania
rm -rf "$BUILD_DIR"

echo "=== Sukces! Pakiet polonos-kalendarz.deb został utworzony. ==="
