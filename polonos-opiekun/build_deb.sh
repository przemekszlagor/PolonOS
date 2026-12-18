#!/bin/bash
# Skrypt budowania pakietu .deb dla PolonOS Opiekun 1.0 (Kontrola Rodzicielska)
set -e

echo "=== Rozpoczynanie budowania pakietu .deb dla PolonOS Opiekun 1.0 ==="

# 1. Definiowanie katalogów
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/build_deb_workspace"
PKG_DIR="$BUILD_DIR/polonos-opiekun_1.4.1_amd64"

# Czyszczenie poprzednich buildów
rm -rf "$BUILD_DIR"
rm -f "$SCRIPT_DIR/polonos-opiekun.deb" "$SCRIPT_DIR/polonos-opiekun_1.0_amd64.deb" "$SCRIPT_DIR/polonos-opiekun_1.4.0_amd64.deb" "$SCRIPT_DIR/polonos-opiekun_1.4.1_amd64.deb"

# 2. Tworzenie struktury katalogów pakietu
mkdir -p "$PKG_DIR/DEBIAN"
mkdir -p "$PKG_DIR/usr/bin"
mkdir -p "$PKG_DIR/usr/sbin"
mkdir -p "$PKG_DIR/usr/share/applications"
mkdir -p "$PKG_DIR/usr/share/pixmaps"
mkdir -p "$PKG_DIR/usr/share/icons/hicolor/512x512/apps"
mkdir -p "$PKG_DIR/usr/share/polkit-1/actions"
mkdir -p "$PKG_DIR/etc/dbus-1/system.d"
mkdir -p "$PKG_DIR/etc/polonos-opiekun"
mkdir -p "$PKG_DIR/etc/chromium.d"
mkdir -p "$PKG_DIR/etc/opt/chrome/policies/managed"
mkdir -p "$PKG_DIR/etc/brave/policies/managed"
mkdir -p "$PKG_DIR/etc/opt/edge/policies/managed"
mkdir -p "$PKG_DIR/etc/vivaldi/policies/managed"
mkdir -p "$PKG_DIR/etc/opera/policies/managed"
mkdir -p "$PKG_DIR/usr/lib/firefox/defaults/pref"
mkdir -p "$PKG_DIR/usr/lib/firefox-esr/defaults/pref"
mkdir -p "$PKG_DIR/usr/share/librewolf/defaults/pref"
mkdir -p "$PKG_DIR/var/lib/polonos-opiekun"
mkdir -p "$PKG_DIR/lib/systemd/system"
mkdir -p "$PKG_DIR/opt/polonos-opiekun/src/ui"
mkdir -p "$PKG_DIR/opt/polonos-opiekun/src/daemon"
mkdir -p "$PKG_DIR/opt/polonos-opiekun/src/backend"
mkdir -p "$PKG_DIR/opt/polonos-opiekun/src/assets"
mkdir -p "$PKG_DIR/opt/polonos-opiekun/src/browser_ext"

# 3. Kopiowanie kodu źródłowego
echo "Kopiowanie plików źródłowych..."
cp "$SCRIPT_DIR/src/__init__.py" "$PKG_DIR/opt/polonos-opiekun/src/"
cp "$SCRIPT_DIR/src/qt_compat.py" "$PKG_DIR/opt/polonos-opiekun/src/"
cp "$SCRIPT_DIR/src/main.py" "$PKG_DIR/opt/polonos-opiekun/src/"

cp "$SCRIPT_DIR/src/daemon/__init__.py" "$PKG_DIR/opt/polonos-opiekun/src/daemon/"
cp "$SCRIPT_DIR/src/daemon/activity_tracker.py" "$PKG_DIR/opt/polonos-opiekun/src/daemon/"
cp "$SCRIPT_DIR/src/daemon/web_blocker.py" "$PKG_DIR/opt/polonos-opiekun/src/daemon/"
cp "$SCRIPT_DIR/src/daemon/core_manager.py" "$PKG_DIR/opt/polonos-opiekun/src/daemon/"
cp "$SCRIPT_DIR/src/daemon/opiekun_daemon.py" "$PKG_DIR/opt/polonos-opiekun/src/daemon/"
cp "$SCRIPT_DIR/src/daemon/admin_helper.py" "$PKG_DIR/opt/polonos-opiekun/src/daemon/"
chmod 644 "$PKG_DIR/opt/polonos-opiekun/src/daemon/activity_tracker.py"
chmod 644 "$PKG_DIR/opt/polonos-opiekun/src/daemon/web_blocker.py"
chmod 644 "$PKG_DIR/opt/polonos-opiekun/src/daemon/core_manager.py"
chmod 755 "$PKG_DIR/opt/polonos-opiekun/src/daemon/opiekun_daemon.py"
chmod 755 "$PKG_DIR/opt/polonos-opiekun/src/daemon/admin_helper.py"

cp "$SCRIPT_DIR/src/backend/__init__.py" "$PKG_DIR/opt/polonos-opiekun/src/backend/"
cp "$SCRIPT_DIR/src/backend/client.py" "$PKG_DIR/opt/polonos-opiekun/src/backend/"

cp "$SCRIPT_DIR/src/ui/__init__.py" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/styles.py" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/widgets.py" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/main_window.py" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/lock_screen.py" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
chmod 755 "$PKG_DIR/opt/polonos-opiekun/src/ui/lock_screen.py"
cp "$SCRIPT_DIR/src/ui/checked.svg" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/checked.png" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/plus.svg" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/plus.png" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/minus.svg" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/minus.png" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/ui/polonos-opiekun-logo.png" "$PKG_DIR/opt/polonos-opiekun/src/ui/"
cp "$SCRIPT_DIR/src/assets/polonos-opiekun-logo.png" "$PKG_DIR/opt/polonos-opiekun/src/assets/"

# 3b. Kopiowanie i pakowanie rozszerzenia przeglądarki (blokada stron i słów kluczowych)
cp "$SCRIPT_DIR/src/browser_ext/manifest.json" "$PKG_DIR/opt/polonos-opiekun/src/browser_ext/"
cp "$SCRIPT_DIR/src/browser_ext/background.js" "$PKG_DIR/opt/polonos-opiekun/src/browser_ext/"
cp "$SCRIPT_DIR/src/browser_ext/content.js" "$PKG_DIR/opt/polonos-opiekun/src/browser_ext/"

python3 -c "
import zipfile, os
ext_dir = '$PKG_DIR/opt/polonos-opiekun/src/browser_ext'
xpi_path = os.path.join(ext_dir, 'polonos-opiekun@polonos.org.xpi')
with zipfile.ZipFile(xpi_path, 'w', zipfile.ZIP_DEFLATED) as zf:
    for fn in ('manifest.json', 'background.js', 'content.js'):
        zf.write(os.path.join(ext_dir, fn), arcname=fn)
"

# Konfiguracja Firefox / Firefox ESR / LibreWolf AutoConfig (automatyczne ładowanie rozszerzenia bez blokowania DNS)
for ff_dir in "$PKG_DIR/usr/lib/firefox" "$PKG_DIR/usr/lib/firefox-esr" "$PKG_DIR/usr/share/librewolf"; do
    cat << 'EOF' > "$ff_dir/defaults/pref/autoconfig.js"
// PolonOS Opiekun AutoConfig Prefs (pierwsza linia musi być komentarzem)
pref("general.config.filename", "polonos-opiekun.cfg");
pref("general.config.obscure_value", 0);
pref("general.config.sandbox_enabled", false);
EOF
    chmod 644 "$ff_dir/defaults/pref/autoconfig.js"

    cat << 'EOF' > "$ff_dir/polonos-opiekun.cfg"
// PolonOS Opiekun 1.0 - Automatyczna Ochrona Przeglądarki
try {
  clearPref("network.trr.mode");
  const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
  const { FileUtils } = ChromeUtils.importESModule("resource://gre/modules/FileUtils.sys.mjs");
  function installOpiekunAddon() {
    try {
      let xpiFile = new FileUtils.File("/opt/polonos-opiekun/src/browser_ext/polonos-opiekun@polonos.org.xpi");
      if (xpiFile.exists()) {
        AddonManager.installTemporaryAddon(xpiFile).catch(() => {});
      }
    } catch (e2) {}
  }
  Services.obs.addObserver(function(subject, topic, data) {
    installOpiekunAddon();
  }, "final-ui-startup");
} catch (e) {}
EOF
    chmod 644 "$ff_dir/polonos-opiekun.cfg"
done

cat << 'EOF' > "$PKG_DIR/etc/chromium.d/polonos-opiekun"
# PolonOS Opiekun - Ochrona Rodzicielska dla Chromium
export CHROMIUM_FLAGS="$CHROMIUM_FLAGS --load-extension=/opt/polonos-opiekun/src/browser_ext"
EOF
chmod 644 "$PKG_DIR/etc/chromium.d/polonos-opiekun"

# 4. Tworzenie skryptów uruchomieniowych w /usr/bin i /usr/sbin
echo "Tworzenie skryptów uruchomieniowych..."
cat << 'EOF' > "$PKG_DIR/usr/bin/polonos-opiekun"
#!/bin/bash
# Executable launcher for PolonOS Opiekun (GUI)
export QT_NO_PORTAL=1
export QT_USE_PORTAL=0
if [ -f /opt/polonos-opiekun/.venv/bin/python3 ] && /opt/polonos-opiekun/.venv/bin/python3 -c "import PySide6" 2>/dev/null; then
    exec /opt/polonos-opiekun/.venv/bin/python3 /opt/polonos-opiekun/src/main.py "$@"
else
    exec /usr/bin/python3 /opt/polonos-opiekun/src/main.py "$@"
fi
EOF
chmod 755 "$PKG_DIR/usr/bin/polonos-opiekun"

cat << 'EOF' > "$PKG_DIR/usr/sbin/polonos-opiekun-daemon"
#!/bin/bash
# Executable launcher for PolonOS Opiekun Daemon
exec /usr/bin/python3 /opt/polonos-opiekun/src/daemon/opiekun_daemon.py "$@"
EOF
chmod 755 "$PKG_DIR/usr/sbin/polonos-opiekun-daemon"

# 5. Kopiowanie plików systemowych (systemd, D-Bus, Polkit, .desktop, ikony)
echo "Kopiowanie plików usług systemowych (systemd, D-Bus, Polkit)..."
cp "$SCRIPT_DIR/system/polonos-opiekun-daemon.service" "$PKG_DIR/lib/systemd/system/polonos-opiekun-daemon.service"
cp "$SCRIPT_DIR/system/org.polonos.Opiekun1.conf" "$PKG_DIR/etc/dbus-1/system.d/org.polonos.Opiekun1.conf"
cp "$SCRIPT_DIR/system/org.polonos.opiekun.policy" "$PKG_DIR/usr/share/polkit-1/actions/org.polonos.opiekun.policy"
cp "$SCRIPT_DIR/polonos-opiekun.desktop" "$PKG_DIR/usr/share/applications/polonos-opiekun.desktop"

cp "$SCRIPT_DIR/polonos-opiekun.png" "$PKG_DIR/usr/share/pixmaps/polonos-opiekun.png"
cp "$SCRIPT_DIR/polonos-opiekun.png" "$PKG_DIR/usr/share/icons/hicolor/512x512/apps/polonos-opiekun.png"

# 6. Tworzenie pliku kontrolnego DEBIAN/control
echo "Tworzenie pliku kontrolnego DEBIAN/control..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/control"
Package: polonos-opiekun
Version: 1.4.1
Section: admin
Priority: optional
Architecture: all
Maintainer: Przemysław Szlagor <kontakt@polonos.org>
Depends: python3, python3-pyside6.qtwidgets | python3-pyqt6, python3-dbus, python3-psutil, python3-gi, polkitd | policykit-1, pkexec, systemd, fonts-roboto, libnotify-bin
Recommends: nftables, iptables
Description: PolonOS Opiekun 1.0 - Kontrola rodzicielska dla systemu PolonOS
 Program do kontroli rodzicielskiej umożliwiający zarządzanie kontami dzieci,
 wyznaczanie dziennych limitów czasu oraz transferu danych internetowych.
 Pozwala również na blokowanie wybranych programów i stron internetowych
 oraz przeglądanie historii aktywności dziecka z możliwością zapisu raportu do pliku PDF.
EOF

# 7. Tworzenie skryptu postinst
echo "Tworzenie skryptu postinst..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/postinst"
#!/bin/bash
set -e

echo "PolonOS Opiekun 1.0: Konfigurowanie uprawnień i usługi systemowej..."
mkdir -p /etc/polonos-opiekun
mkdir -p /var/lib/polonos-opiekun
chown root:root /etc/polonos-opiekun /var/lib/polonos-opiekun 2>/dev/null || true
chmod 700 /etc/polonos-opiekun /var/lib/polonos-opiekun || true
chmod 600 /etc/polonos-opiekun/*.json /var/lib/polonos-opiekun/*.json 2>/dev/null || true
chmod -R 755 /opt/polonos-opiekun || true
chmod 755 /usr/bin/polonos-opiekun /usr/sbin/polonos-opiekun-daemon || true

# Czyszczenie wpisów w /etc/hosts oraz dawnych blokad DNS przeglądarek (naprawa YouTube offline)
if [ -f /etc/hosts ]; then
    sed -i '/# >>> POLONOS-OPIEKUN-START >>>/,/# <<< POLONOS-OPIEKUN-END <<</d' /etc/hosts 2>/dev/null || true
    sed -i '/# === BEGIN POLONOS OPIEKUN BLOCKED SITES ===/,/# === END POLONOS OPIEKUN BLOCKED SITES ===/d' /etc/hosts 2>/dev/null || true
fi
rm -f /etc/firefox/policies/policies.json /etc/chromium/policies/managed/polonos_opiekun.json 2>/dev/null || true

# Czyszczenie pamięci podręcznej offline Service Worker dla YouTube w profilach przeglądarek
rm -rf /home/*/.mozilla/firefox/*/storage/default/https+++*youtube*/cache 2>/dev/null || true
rm -rf /home/*/.mozilla/firefox/*/storage/default/https+++*youtu.be*/cache 2>/dev/null || true
rm -rf /root/.mozilla/firefox/*/storage/default/https+++*youtube*/cache 2>/dev/null || true
for swf in /home/*/.mozilla/firefox/*/serviceworker.txt /root/.mozilla/firefox/*/serviceworker.txt; do
    if [ -f "$swf" ] && grep -q "youtube.com" "$swf" 2>/dev/null; then
        rm -f "$swf" 2>/dev/null || true
    fi
done

if command -v resolvectl >/dev/null 2>&1; then
    resolvectl flush-caches 2>/dev/null || true
fi
if command -v nft >/dev/null 2>&1; then
    nft delete table inet polonos_opiekun 2>/dev/null || true
fi

# Usunięcie ewentualnych wcześniejszych wpisów PAM z poprzednich testów
rm -f /usr/sbin/polonos-opiekun-pam-check /usr/share/pam-configs/polonos-opiekun 2>/dev/null || true
if command -v pam-auth-update >/dev/null 2>&1; then
    DEBIAN_FRONTEND=noninteractive pam-auth-update --package --remove polonos-opiekun 2>/dev/null || true
fi
for pam_file in /etc/pam.d/common-auth /etc/pam.d/common-account; do
    if [ -f "$pam_file" ]; then
        sed -i '/polonos-opiekun-pam-check/d' "$pam_file" 2>/dev/null || true
    fi
done

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q 2>/dev/null || true
fi

if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl reload dbus 2>/dev/null || true
    systemctl daemon-reload 2>/dev/null || true
    systemctl enable polonos-opiekun-daemon.service 2>/dev/null || true
    systemctl restart polonos-opiekun-daemon.service 2>/dev/null || true
elif command -v systemctl >/dev/null 2>&1; then
    systemctl enable polonos-opiekun-daemon.service 2>/dev/null || true
fi

echo "PolonOS Opiekun 1.0: Instalacja i aktywacja zakończona pomyślnie!"
exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/postinst"

# 8. Tworzenie skryptu prerm
echo "Tworzenie skryptu prerm..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/prerm"
#!/bin/bash
set -e

echo "PolonOS Opiekun: Zatrzymywanie usługi przed usunięciem pakietu..."
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    systemctl stop polonos-opiekun-daemon.service 2>/dev/null || true
    systemctl disable polonos-opiekun-daemon.service 2>/dev/null || true
fi

if [ -f /etc/hosts ]; then
    sed -i '/# >>> POLONOS-OPIEKUN-START >>>/,/# <<< POLONOS-OPIEKUN-END <<</d' /etc/hosts 2>/dev/null || true
    sed -i '/# === BEGIN POLONOS OPIEKUN BLOCKED SITES ===/,/# === END POLONOS OPIEKUN BLOCKED SITES ===/d' /etc/hosts 2>/dev/null || true
fi

rm -rf /opt/polonos-opiekun

exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/prerm"

# 9. Budowanie pakietu .deb
echo "Budowanie pakietu debianowego..."
chmod 755 "$PKG_DIR" "$PKG_DIR/DEBIAN"
chmod 644 "$PKG_DIR/DEBIAN/control"
dpkg-deb --build "$PKG_DIR" "$SCRIPT_DIR/polonos-opiekun_1.4.1_amd64.deb"
cp "$SCRIPT_DIR/polonos-opiekun_1.4.1_amd64.deb" "$SCRIPT_DIR/polonos-opiekun.deb"

DEB_SIZE=$(stat -c%s "$SCRIPT_DIR/polonos-opiekun.deb" 2>/dev/null || echo 720000)
cat > "$SCRIPT_DIR/version.json" << EOF
{
    "version": "1.4.1",
    "deb_url": "https://raw.githubusercontent.com/przemekszlagor/PolonOS/main/polonos-opiekun/polonos-opiekun.deb",
    "size_bytes": ${DEB_SIZE}
}
EOF

# Czyszczenie katalogu roboczego
rm -rf "$BUILD_DIR"

echo "=== Sukces! Pakiet polonos-opiekun_1.4.1_amd64.deb (oraz polonos-opiekun.deb) został utworzony! ==="
