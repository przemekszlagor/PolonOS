#!/bin/bash
# Skrypt przygotowujący kumulatywną paczkę aktualizacyjną PolonOS (Wariant Hybrydowy 1+3)
# Użycie: ./przygotuj-aktualizacje.sh <NOWA_WERSJA> ["Opis zmian"]
# Przykład: ./przygotuj-aktualizacje.sh 1.4 "Nowe aplikacje PolonOS, poprawki KDE i wsparcie GPU"

set -e

NEW_VER="${1:-1.4}"
CHANGELOG="${2:-Aktualizacja systemu PolonOS do wersji ${NEW_VER}-KDE wraz z najnowszymi aplikacjami i poprawkami systemowymi.}"
RELEASE_DATE="$(date +%Y-%m-%d)"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK_DIR="$SCRIPT_DIR/build_upgrade_pkg"
PKG_NAME="polonos-upgrade-${NEW_VER}"
TARGET_ARCHIVE="$SCRIPT_DIR/${PKG_NAME}.tar.gz"

echo "=== Przygotowywanie kumulatywnej paczki aktualizacyjnej PolonOS ${NEW_VER} ==="

rm -rf "$WORK_DIR"
mkdir -p "$WORK_DIR/$PKG_NAME/debs"
mkdir -p "$WORK_DIR/$PKG_NAME/assets"

# 1. Zbieranie wszystkich aktualnych pakietów .deb z repozytorium (bez duplikatów tych samych pakietów)
echo "[1/4] Kopiowanie pakietów .deb..."
while IFS= read -r deb_file; do
    pkg_id="$(dpkg-deb -f "$deb_file" Package 2>/dev/null || basename "$deb_file" .deb)"
    cp -f "$deb_file" "$WORK_DIR/$PKG_NAME/debs/${pkg_id}.deb"
done < <(find "$SCRIPT_DIR" -maxdepth 3 -name "*.deb" | sort)

if [ -f "$SCRIPT_DIR/polonos-welcome" ]; then
    cp -f "$SCRIPT_DIR/polonos-welcome" "$WORK_DIR/$PKG_NAME/assets/polonos-welcome"
fi
if [ -f "$SCRIPT_DIR/look/polonos-theme/grub-splash.png" ]; then
    cp -f "$SCRIPT_DIR/look/polonos-theme/grub-splash.png" "$WORK_DIR/$PKG_NAME/assets/grub-splash.png"
fi
if [ -f "$SCRIPT_DIR/look/polonos-theme/sddm/polonos-sddm/Main.qml" ]; then
    cp -f "$SCRIPT_DIR/look/polonos-theme/sddm/polonos-sddm/Main.qml" "$WORK_DIR/$PKG_NAME/assets/sddm-Main.qml"
fi

# 2. Tworzenie kumulatywnego skryptu migracyjnego (obsługuje skok z 1.0, 1.1, 1.2, 1.3 -> NEW_VER)
echo "[2/4] Generowanie skryptu migracyjnego upgrade.sh..."
cat << EOF > "$WORK_DIR/$PKG_NAME/upgrade.sh"
#!/bin/bash
# Kumulatywny skrypt aktualizacyjny PolonOS -> Wersja ${NEW_VER}
# Obsługuje bezpieczne przejście z wersji 1.0, 1.1, 1.2, 1.3 oraz nowszych.
set -e

export DEBIAN_FRONTEND=noninteractive
UPGRADE_DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"

echo "[PolonOS] Rozpoczynanie aktualizacji systemu do wersji PolonOS ${NEW_VER}-KDE..."

# Krok 1: Odświeżenie repozytoriów i aktualizacja pakietów bazowych
echo "[PolonOS] Krok 1/4: Aktualizacja pakietów bazowych systemu..."
apt-get update -q
apt-get dist-upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold"

# Krok 2: Instalacja / aktualizacja wszystkich autorskich aplikacji PolonOS (.deb)
echo "[PolonOS] Krok 2/4: Instalacja aplikacji i komponentów PolonOS ${NEW_VER}..."
if ls "\$UPGRADE_DIR/debs/"*.deb >/dev/null 2>&1; then
    dpkg -i --force-overwrite "\$UPGRADE_DIR/debs/"*.deb || true
    apt-get install -f -y
fi
if [ -f "\$UPGRADE_DIR/assets/polonos-welcome" ]; then
    cp -f "\$UPGRADE_DIR/assets/polonos-welcome" /usr/bin/polonos-welcome
    chmod 755 /usr/bin/polonos-welcome
    mkdir -p /usr/lib/polonos-welcome
    cp -f "\$UPGRADE_DIR/assets/polonos-welcome" /usr/lib/polonos-welcome/polonos-welcome.py
    chmod 755 /usr/lib/polonos-welcome/polonos-welcome.py
fi
if [ -f "\$UPGRADE_DIR/assets/grub-splash.png" ] && [ -d /boot/grub ]; then
    cp -f "\$UPGRADE_DIR/assets/grub-splash.png" /boot/grub/splash.png
fi
if [ -f "\$UPGRADE_DIR/assets/sddm-Main.qml" ] && [ -d /usr/share/sddm/themes/polonos-sddm ]; then
    cp -f "\$UPGRADE_DIR/assets/sddm-Main.qml" /usr/share/sddm/themes/polonos-sddm/Main.qml
    chmod 644 /usr/share/sddm/themes/polonos-sddm/Main.qml
fi

# Krok 3: Kumulatywne poprawki systemowe (dla użytkowników migrujących z 1.0, 1.1, 1.2, 1.3)
echo "[PolonOS] Krok 3/4: Stosowanie konfiguracji systemowych PolonOS ${NEW_VER}..."
# Usunięcie nieistniejącego wpisu testing-backports z APT
rm -f /etc/apt/sources.list.d/debian-backports.sources 2>/dev/null || true
if [ -f /etc/apt/sources.list ]; then
    sed -i '/testing-backports/d' /etc/apt/sources.list 2>/dev/null || true
fi

# Usunięcie problematycznego Plasma Discover (zastąpionego przez PolonOS Aplikacje)
apt-get purge -y plasma-discover plasma-discover-common plasma-discover-backend-flatpak plasma-discover-backend-fwupd plasma-discover-backend-snap 2>/dev/null || true
rm -f /etc/xdg/autostart/org.kde.discover.notifier.desktop /usr/share/applications/org.kde.discover*.desktop 2>/dev/null || true

# Usunięcie pozostałości Live ISO na zainstalowanym systemie (znacznie zmniejsza initrd.img)
if [ ! -d /run/live/medium ]; then
    apt-get purge -y live-boot-initramfs-tools calamares 2>/dev/null || true
    if [ -f /etc/systemd/system/grub2-common.service ] && grep -q "Disabled for Live" /etc/systemd/system/grub2-common.service 2>/dev/null; then
        rm -f /etc/systemd/system/grub2-common.service 2>/dev/null || true
    fi
fi

# Instalacja wsparcia dla AppImage (libfuse2t64), Secure Boot (shim-signed, mokutil), archiwów (rar, unrar, 7z), zrzutów ekranu (kde-spectacle), akceleracji VA-API/Vulkan, zRAM, kompresji zstd, repozytoriów (flatpak + Flathub, extrepo) oraz dodatkowych modułów QML/Kirigami dla widżetów KDE Plasma 6
# Rozdzielone na pewne pakiety bazowe + obsługę konfliktujących par non-free + pętlę opcjonalną, aby brak/konflikt jednego pakietu NIGDY nie blokował instalacji kde-spectacle ani pozostałych narzędzi
CORE_PKGS="libfuse2t64 fuse3 flatpak extrepo shim-signed mokutil 7zip zip unzip ark kde-spectacle zstd systemd-zram-generator mesa-va-drivers mesa-vulkan-drivers vainfo plasma-widgets-addons kdeplasma-addons-data libpam-kwallet5"
if ! apt-get install -y -o DPkg::Lock::Timeout=60 \$CORE_PKGS; then
    for pkg in \$CORE_PKGS; do
        apt-get install -y -o DPkg::Lock::Timeout=60 "\$pkg" || true
    done
fi
# Intel VA-API: najpierw wersja non-free (pełne kodeki), a w razie braku repo non-free — wersja otwarta (unika konfliktu obu pakietów)
if ! dpkg -s intel-media-va-driver-non-free >/dev/null 2>&1; then
    apt-get install -y -o DPkg::Lock::Timeout=60 intel-media-va-driver-non-free 2>/dev/null \
        || apt-get install -y -o DPkg::Lock::Timeout=60 intel-media-va-driver 2>/dev/null || true
fi
# Archiwa RAR: najpierw oficjalny unrar (RARv5), a w razie braku — unrar-free
apt-get install -y -o DPkg::Lock::Timeout=60 unrar 2>/dev/null \
    || apt-get install -y -o DPkg::Lock::Timeout=60 unrar-free 2>/dev/null || true
# Pakiety opcjonalne i moduły QML dla widżetów Plasma 6 (każdy osobno, aby brak jednego nie zatrzymał pozostałych)
for opt_pkg in rar i965-va-driver qml6-module-qtquick-particles qml6-module-qtquick-localstorage qml6-module-qtqml-xmllistmodel qml6-module-qt5compat-graphicaleffects qml6-module-org-kde-kirigami qml6-module-org-kde-quickcharts qml6-module-qtcharts qml6-module-qtquick3d; do
    apt-get install -y -o DPkg::Lock::Timeout=60 "\$opt_pkg" 2>/dev/null || true
done
if command -v flatpak >/dev/null 2>&1; then
    flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo 2>/dev/null || true
fi

# Konfiguracja zRAM oraz limitu rozmiaru dziennika journald (200M)
mkdir -p /etc/systemd /etc/systemd/journald.conf.d
cat << 'ZRAMEOF' > /etc/systemd/zram-generator.conf
[zram0]
zram-size = min(ram / 2, 4096)
compression-algorithm = zstd
ZRAMEOF
cat << 'JOURNALEOF' > /etc/systemd/journald.conf.d/polonos.conf
[Journal]
SystemMaxUse=200M
MaxRetentionSec=2week
JOURNALEOF

# Włączenie wyświetlania gwiazdek (*) podczas wpisywania hasła sudo w terminalu (pwfeedback)
mkdir -p /etc/sudoers.d
cat << 'PWFEEDBACK' > /etc/sudoers.d/00-polonos-pwfeedback
Defaults pwfeedback
PWFEEDBACK
chmod 440 /etc/sudoers.d/00-polonos-pwfeedback

# Usunięcie przestarzałych usług z Live ISO opóźniających start i logowanie
systemctl disable --now polonos-ram-striker.service polonos-branding.service NetworkManager-wait-online.service networking.service cups-browsed.service 2>/dev/null || true
systemctl mask NetworkManager-wait-online.service 2>/dev/null || true
rm -f /etc/systemd/system/polonos-ram-striker.service /etc/systemd/system/polonos-branding.service /usr/local/bin/polonos-ram-striker.sh /usr/local/bin/polonos-final-fix.sh 2>/dev/null || true
rm -f /etc/skel/.config/autostart-scripts/clean_desktop.sh /home/*/.config/autostart-scripts/clean_desktop.sh /home/*/.config/old-autostart-scripts/clean_desktop.sh /home/*/.config/autostart/clean_desktop.sh.desktop 2>/dev/null || true

# Warunkowe wyłączenie usług XFS jeśli system nie używa partycji XFS
if [ -f /etc/fstab ] && ! grep -qE '^\s*[^#]\S+\s+\S+\s+xfs\b' /etc/fstab 2>/dev/null; then
    systemctl disable --now xfs_healer_start.service xfs_scrub_all.timer 2>/dev/null || true
    systemctl mask xfs_healer@.service xfs_healer@-.service xfs_healer_start.service xfs_scrub_all.service xfs_scrub_all.timer 2>/dev/null || true
fi

# Wyłączenie ładowania przestarzałych modułów portu LPT i wyciszenie logów multicast UFW
if [ -f /etc/modules-load.d/cups-filters.conf ]; then
    sed -i 's/^\(lp\|ppdev\|parport_pc\)$/#\1/' /etc/modules-load.d/cups-filters.conf 2>/dev/null || true
fi
ufw logging off 2>/dev/null || true

# Naprawa trust-desktop.desktop (usunięcie kwriteconfig5) i bezpiecznych uprawnień 644 dla autostartu
for tfile in /etc/skel/.config/autostart/trust-desktop.desktop /home/*/.config/autostart/trust-desktop.desktop; do
    if [ -f "\$tfile" ]; then
        sed -i 's|Exec=.*|Exec=kwriteconfig6 --file kdeglobals --group General --key AuthorizeApps true|' "\$tfile" 2>/dev/null || true
        chmod 644 "\$tfile" 2>/dev/null || true
    fi
done
chmod 644 /etc/xdg/autostart/*.desktop /etc/skel/.config/autostart/*.desktop /home/*/.config/autostart/*.desktop 2>/dev/null || true
chown root:root /etc/xdg/autostart/polonos-aplikacje.desktop 2>/dev/null || true

# Usunięcie przestarzałego skryptu set_theme.sh (naprawia resetowanie własnych motywów KDE Plasma i ikon po ponownym logowaniu)
rm -f /etc/xdg/plasma-workspace/env/set_theme.sh 2>/dev/null || true

# Uporządkowanie /etc/pam.d/sddm (usunięcie user_readenv=1 oraz duplikatu pam_gnome_keyring.so)
if [ -f /etc/pam.d/sddm ]; then
    sed -i 's/ user_readenv=1//g' /etc/pam.d/sddm 2>/dev/null || true
    sed -i '/pam_gnome_keyring\.so/d' /etc/pam.d/sddm 2>/dev/null || true
fi

# Wyłączenie automatycznego startu gnome-keyring-daemon w sesji KDE (eliminuje konflikt z KWallet / ksecretd)
systemctl --global disable gnome-keyring-daemon.service gnome-keyring-daemon.socket 2>/dev/null || true
rm -f /etc/systemd/user/graphical-session-pre.target.wants/gnome-keyring-daemon.service \
      /etc/systemd/user/sockets.target.wants/gnome-keyring-daemon.socket 2>/dev/null || true
if [ -f /etc/xdg/autostart/gnome-keyring-secrets.desktop ] && ! grep -qE '^(OnlyShowIn|NotShowIn)=' /etc/xdg/autostart/gnome-keyring-secrets.desktop 2>/dev/null; then
    echo "NotShowIn=KDE;" >> /etc/xdg/autostart/gnome-keyring-secrets.desktop
fi

# Porządki NVIDIA na desktopach (usunięcie zbędnego nvidia-uvm z modules-load i duplikatu nouveau-blacklist)
if [ -f /etc/modules-load.d/nvidia.conf ]; then
    sed -i '/^nvidia-uvm$/d' /etc/modules-load.d/nvidia.conf 2>/dev/null || true
fi
if [ -f /etc/modprobe.d/nouveau-blacklist.conf ] && [ -f /etc/modprobe.d/blacklist-nouveau.conf ]; then
    rm -f /etc/modprobe.d/nouveau-blacklist.conf 2>/dev/null || true
fi
if [ ! -d /sys/class/power_supply/BAT0 ] && [ ! -d /sys/class/power_supply/BAT1 ]; then
    systemctl disable nvidia-powerd.service 2>/dev/null || true
fi

# Odblokowanie pełnej wydajności procesora (profil 'balanced' zamiast 'power-saver' skręcającego CPU do 800 MHz)
if command -v powerprofilesctl >/dev/null 2>&1; then
    if [ "\$(powerprofilesctl get 2>/dev/null)" = "power-saver" ]; then
        powerprofilesctl set balanced 2>/dev/null || true
    fi
fi
for pdrc in /etc/xdg/powerdevilrc /etc/skel/.config/powerdevilrc /home/*/.config/powerdevilrc; do
    if [ -f "\$pdrc" ]; then
        sed -i '/\[AC\]\[Performance\]/,/^\[/ s/PowerProfile=power-saver/PowerProfile=balanced/g' "\$pdrc" 2>/dev/null || true
        sed -i '/\[Battery\]\[Performance\]/,/^\[/ s/PowerProfile=power-saver/PowerProfile=balanced/g' "\$pdrc" 2>/dev/null || true
    fi
done

# Reguła udev dla /dev/i2c-* (eliminuje 5,6-sekundową blokadę PowerDevil / libddcutil podczas logowania do KDE)
mkdir -p /etc/udev/rules.d
cat << 'I2CEOF' > /etc/udev/rules.d/60-polonos-i2c.rules
SUBSYSTEM=="i2c-dev", KERNEL=="i2c-[0-9]*", GROUP="video", MODE="0660", TAG+="uaccess"
I2CEOF
udevadm control --reload-rules 2>/dev/null || true

# Jeśli komputer NIE posiada karty graficznej NVIDIA (czyli działa na grafice Intel lub AMD),
# usuwamy awaryjny wymuszacz 'fbdev' z X11, aby działała pełna akceleracja sprzętowa modesetting/Glamor
if command -v lspci >/dev/null 2>&1; then
    if ! lspci | grep -E -i "vga|3d|display" | grep -qi "nvidia"; then
        rm -f /etc/X11/xorg.conf.d/20-modesetting.conf /etc/X11/xorg.conf.d/20-fbdev.conf 2>/dev/null || true
    fi
fi

# Naprawa wykluczeń katalogu /home w Timeshift (aby migawki systemowe nie kopiowały gigabajtów cache przeglądarek co godzinę)
if [ -f /etc/timeshift/timeshift.json ]; then
    sed -i '/"+ \/home\//d' /etc/timeshift/timeshift.json 2>/dev/null || true
    sed -i '/"+ \/root\//d' /etc/timeshift/timeshift.json 2>/dev/null || true
fi

# Usunięcie zduplikowanego /etc/sddm.conf (jeśli istnieje /etc/sddm.conf.d/10-polonos.conf) lub sztywnego autologowania ze starszych wydań (1.0-1.2)
if [ -f /etc/sddm.conf.d/10-polonos.conf ] && [ -f /etc/sddm.conf ]; then
    rm -f /etc/sddm.conf 2>/dev/null || true
elif [ -f /etc/sddm.conf ]; then
    sed -i '/\[Autologin\]/,/^\[/ s/^User=user/#User=user/' /etc/sddm.conf 2>/dev/null || true
fi

# Naprawa domyślnego usypiania po zamknięciu pokrywy laptopa (systemd-logind & KDE PowerDevil)
if [ -f /etc/systemd/logind.conf ]; then
    sed -i 's/^HandleLidSwitch=ignore/#HandleLidSwitch=suspend/' /etc/systemd/logind.conf 2>/dev/null || true
    sed -i 's/^HandleLidSwitchExternalPower=ignore/#HandleLidSwitchExternalPower=suspend/' /etc/systemd/logind.conf 2>/dev/null || true
    sed -i 's/^HandleLidSwitchDocked=ignore/#HandleLidSwitchDocked=ignore/' /etc/systemd/logind.conf 2>/dev/null || true
fi
rm -f /etc/xdg/powermanagementrc /etc/skel/.config/powermanagementrc 2>/dev/null || true
for pfile in /etc/xdg/powermanagementprofilesrc /etc/skel/.config/powermanagementprofilesrc /home/*/.config/powermanagementprofilesrc; do
    if [ -f "\$pfile" ]; then
        sed -i 's/^lidAction=0/lidAction=1/g' "\$pfile" 2>/dev/null || true
        sed -i 's/^powerButtonAction=0/powerButtonAction=16/g' "\$pfile" 2>/dev/null || true
        sed -i 's/^sleepButtonAction=0/sleepButtonAction=1/g' "\$pfile" 2>/dev/null || true
    fi
done
for prc in /home/*/.config/powermanagementrc; do
    if [ -f "\$prc" ] && grep -q "suspendType=0" "\$prc" 2>/dev/null; then
        sed -i '/suspendType=0/d' "\$prc" 2>/dev/null || true
    fi
done

# Przełączenie kompresji initramfs na szybkie zstd (poziom 3), usunięcie QEMU 'bochs' oraz zbędnego cryptsetup gdy brak LUKS
if [ -f /etc/initramfs-tools/modules ]; then
    sed -i '/^bochs$/d' /etc/initramfs-tools/modules 2>/dev/null || true
fi
if [ -f /etc/initramfs-tools/conf.d/cryptsetup ]; then
    if [ ! -f /etc/crypttab ] || ! grep -qvE '^\s*(#|$)' /etc/crypttab 2>/dev/null; then
        rm -f /etc/initramfs-tools/conf.d/cryptsetup 2>/dev/null || true
    fi
fi
if [ -f /etc/initramfs-tools/initramfs.conf ]; then
    sed -i 's/^COMPRESS=.*/COMPRESS=zstd/' /etc/initramfs-tools/initramfs.conf 2>/dev/null || true
    sed -i '/^COMPRESSLEVEL=/d' /etc/initramfs-tools/initramfs.conf 2>/dev/null || true
    echo "COMPRESSLEVEL=3" >> /etc/initramfs-tools/initramfs.conf
fi
if [ -f /etc/default/grub ]; then
    sed -i 's/^GRUB_TIMEOUT=5$/GRUB_TIMEOUT=3/' /etc/default/grub 2>/dev/null || true
    sed -i 's/^GRUB_RECORDFAIL_TIMEOUT=5$/GRUB_RECORDFAIL_TIMEOUT=3/' /etc/default/grub 2>/dev/null || true
    if grep -q "GRUB_DISABLE_OS_PROBER" /etc/default/grub; then
        sed -i 's/^#*GRUB_DISABLE_OS_PROBER=.*/GRUB_DISABLE_OS_PROBER=false/g' /etc/default/grub 2>/dev/null || true
    else
        echo "GRUB_DISABLE_OS_PROBER=false" >> /etc/default/grub
    fi
fi
for kpath in /boot/vmlinuz-*; do
    [ -e "\$kpath" ] || continue
    kver="\${kpath#/boot/vmlinuz-}"
    if [ ! -f "/boot/initrd.img-\$kver" ]; then
        update-initramfs -c -k "\$kver" || update-initramfs -u -k "\$kver" || true
    fi
done
update-initramfs -u -k "\$(uname -r)" 2>/dev/null || true
if command -v update-grub >/dev/null 2>&1; then
    update-grub 2>/dev/null || true
fi

# Krok 4: Aktualizacja plików identyfikacyjnych systemu do wersji ${NEW_VER}
echo "[PolonOS] Krok 4/4: Aktualizacja oznaczeń wersji systemu do PolonOS ${NEW_VER}-KDE..."
cat << 'LSBRELEASE' > /etc/lsb-release
DISTRIB_ID=PolonOS
DISTRIB_RELEASE=${NEW_VER}
DISTRIB_CODENAME=trixie
DISTRIB_DESCRIPTION="PolonOS ${NEW_VER}-KDE"
LSBRELEASE

cat << 'OSRELEASE' > /usr/lib/os-release
PRETTY_NAME="PolonOS ${NEW_VER}-KDE"
NAME="PolonOS"
VERSION_ID="${NEW_VER}"
VERSION="${NEW_VER} (Debian Trixie)"
VERSION_CODENAME=trixie
ID=polonos
ID_LIKE=debian
HOME_URL="https://polonos.org/"
SUPPORT_URL="https://polonos.org/"
BUG_REPORT_URL="https://polonos.org/"
OSRELEASE

rm -f /etc/os-release
cp -f /usr/lib/os-release /etc/os-release 2>/dev/null || ln -sf ../usr/lib/os-release /etc/os-release

echo "PolonOS ${NEW_VER}-KDE \\n \\l" > /etc/issue
echo "PolonOS ${NEW_VER}-KDE" > /etc/issue.net

mkdir -p /etc/xdg
cat << KCMABOUT > /etc/xdg/kcm-about-distrorc
[General]
LogoPath=/usr/share/pixmaps/polonos-logo.png
Version=${NEW_VER}
WebsiteUrl=https://polonos.org
KCMABOUT

# Odświeżenie bazy skrótów pulpitowych
update-desktop-database -q 2>/dev/null || true
apt-get autoremove -y -q || true

echo "[PolonOS] ✓ Aktualizacja do wersji PolonOS ${NEW_VER}-KDE zakończona pomyślnie!"
EOF
chmod 755 "$WORK_DIR/$PKG_NAME/upgrade.sh"

# 3. Pakowanie archiwum .tar.gz
echo "[3/4] Tworzenie archiwum ${TARGET_ARCHIVE}..."
tar -czf "$TARGET_ARCHIVE" -C "$WORK_DIR" "$PKG_NAME"
rm -rf "$WORK_DIR"

# 4. Aktualizacja pliku polonos-release.json
echo "[4/4] Aktualizacja manifestu polonos-release.json..."
APP_VER="1.4.2"
if [ -f "$SCRIPT_DIR/polonos-aplikacje/polonos-aplikacje.deb" ]; then
    APP_VER="$(dpkg-deb -f "$SCRIPT_DIR/polonos-aplikacje/polonos-aplikacje.deb" Version 2>/dev/null || echo "1.4.2")"
fi
cat << EOF > "$SCRIPT_DIR/polonos-release.json"
{
    "latest_version": "${NEW_VER}",
    "release_name": "PolonOS ${NEW_VER}-KDE",
    "release_date": "${RELEASE_DATE}",
    "min_supported_version": "1.0",
    "package_url": "https://github.com/przemekszlagor/PolonOS/releases/download/v${NEW_VER}/${PKG_NAME}.tar.gz",
    "polonos_aplikacje_version": "${APP_VER}",
    "polonos_aplikacje_url": "https://raw.githubusercontent.com/przemekszlagor/PolonOS/main/polonos-aplikacje/polonos-aplikacje.deb",
    "changelog_pl": "${CHANGELOG}",
    "warning_pl": "Przed rozpoczęciem aktualizacji zaleca się utworzenie migawki systemu w programie Timeshift."
}
EOF

echo ""
echo "=== GOTOWE! ==="
echo "1. Utworzono paczkę aktualizacyjną: $TARGET_ARCHIVE"
echo "2. Zaktualizowano manifest:         $SCRIPT_DIR/polonos-release.json"
echo ""
echo "Aby udostępnić aktualizację użytkownikom:"
echo " - Wgraj plik '${PKG_NAME}.tar.gz' do zakładki Releases (tag v${NEW_VER}) na GitHubie (przemekszlagor/PolonOS)."
echo " - Wykonaj git commit & git push dla pliku 'polonos-release.json'."
