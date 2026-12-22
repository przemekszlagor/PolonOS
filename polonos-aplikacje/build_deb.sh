#!/bin/bash
# Skrypt budowania pakietu .deb dla PolonOS Aplikacje
set -e

echo "=== Rozpoczynanie budowania pakietu .deb dla PolonOS Aplikacje ==="

# 1. Definiowanie katalogów
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/build_deb_workspace"
APP_VERSION="1.4.8"
PKG_DIR="$BUILD_DIR/polonos-aplikacje_${APP_VERSION}_amd64"

# Czyszczenie poprzednich buildów
rm -rf "$BUILD_DIR"
rm -f "$SCRIPT_DIR/polonos-aplikacje.deb" "$SCRIPT_DIR/polonos-aplikacje_"*_amd64.deb

# 2. Tworzenie struktury katalogów
mkdir -p "$PKG_DIR/DEBIAN"
mkdir -p "$PKG_DIR/usr/bin"
mkdir -p "$PKG_DIR/usr/share/applications"
mkdir -p "$PKG_DIR/usr/share/pixmaps"
mkdir -p "$PKG_DIR/opt/polonos-aplikacje/src/ui"
mkdir -p "$PKG_DIR/opt/polonos-aplikacje/src/backend"
mkdir -p "$PKG_DIR/opt/polonos-aplikacje/src/assets"

mkdir -p "$PKG_DIR/opt/polonos-aplikacje/src/assets/fastfetch"
mkdir -p "$PKG_DIR/etc/skel/.config/fastfetch"

# Fastfetch logo i konfiguracja PolonOS
FASTFETCH_SRC="$(dirname "$SCRIPT_DIR")/fastfetch"
if [ -d "$FASTFETCH_SRC" ]; then
    cp -f "$FASTFETCH_SRC/config.jsonc" "$PKG_DIR/etc/skel/.config/fastfetch/" 2>/dev/null || true
    cp -f "$FASTFETCH_SRC/polonos-logo.png" "$PKG_DIR/etc/skel/.config/fastfetch/" 2>/dev/null || true
    cp -f "$FASTFETCH_SRC/config.jsonc" "$PKG_DIR/opt/polonos-aplikacje/src/assets/fastfetch/" 2>/dev/null || true
    cp -f "$FASTFETCH_SRC/polonos-logo.png" "$PKG_DIR/opt/polonos-aplikacje/src/assets/fastfetch/" 2>/dev/null || true
fi

# Zaktualizowany PolonOS Welcome (poprawki UI przycinania tekstu)
WELCOME_SRC="$(dirname "$SCRIPT_DIR")/polonos-welcome"
if [ -f "$WELCOME_SRC" ]; then
    cp -f "$WELCOME_SRC" "$PKG_DIR/opt/polonos-aplikacje/src/assets/polonos-welcome"
    chmod 755 "$PKG_DIR/opt/polonos-aplikacje/src/assets/polonos-welcome"
fi

# Wrapper zastępujący pozostałości po KDE Plasma Discover w menu Start
cat << 'DISCOVER_WRAP_EOF' > "$PKG_DIR/usr/bin/plasma-discover"
#!/bin/sh
QUERY=""
for arg in "$@"; do
    case "$arg" in
        -*) ;;
        appstream://*)
            QUERY="${arg#appstream://}"
            QUERY="${QUERY%.desktop}"
            QUERY="${QUERY##*.}"
            ;;
        *.desktop)
            QUERY="${arg%.desktop}"
            QUERY="${QUERY##*.}"
            ;;
        *)
            QUERY="$arg"
            ;;
    esac
done
if [ -n "$QUERY" ]; then
    exec /usr/bin/polonos-aplikacje --search "$QUERY"
else
    exec /usr/bin/polonos-aplikacje
fi
DISCOVER_WRAP_EOF
chmod 755 "$PKG_DIR/usr/bin/plasma-discover"

cat << 'DISCOVER_DESK_EOF' > "$PKG_DIR/usr/share/applications/org.kde.discover.desktop"
[Desktop Entry]
Name=PolonOS Aplikacje (Discover Redirect)
Exec=/usr/bin/plasma-discover %U
Icon=polonos-aplikacje
Type=Application
NoDisplay=true
DISCOVER_DESK_EOF
chmod 644 "$PKG_DIR/usr/share/applications/org.kde.discover.desktop"

# 3. Kopiowanie kodu źródłowego
echo "Kopiowanie plików źródłowych..."
cp "$SCRIPT_DIR/src/main.py" "$PKG_DIR/opt/polonos-aplikacje/src/"
touch "$PKG_DIR/opt/polonos-aplikacje/src/__init__.py"

cp "$SCRIPT_DIR/src/ui/styles.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/tab_updates.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/tab_store.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/tab_upgrade.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/main_window.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/about_dialog.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/deb_installer_dialog.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
cp "$SCRIPT_DIR/src/ui/assets_helper.py" "$PKG_DIR/opt/polonos-aplikacje/src/ui/"
touch "$PKG_DIR/opt/polonos-aplikacje/src/ui/__init__.py"

cp "$SCRIPT_DIR/src/backend/apt_manager.py" "$PKG_DIR/opt/polonos-aplikacje/src/backend/"
cp "$SCRIPT_DIR/src/backend/dist_upgrader.py" "$PKG_DIR/opt/polonos-aplikacje/src/backend/"
touch "$PKG_DIR/opt/polonos-aplikacje/src/backend/__init__.py"

# Kopiowanie zasobów graficznych (logo, check_icon.png, itp.)
mkdir -p "$PKG_DIR/opt/polonos-aplikacje/src/assets"
if [ -d "$SCRIPT_DIR/src/assets" ]; then
    cp -r "$SCRIPT_DIR/src/assets/"* "$PKG_DIR/opt/polonos-aplikacje/src/assets/" 2>/dev/null || true
fi
if [ -f "$SCRIPT_DIR/polonos-aplikacje.png" ]; then
    cp "$SCRIPT_DIR/polonos-aplikacje.png" "$PKG_DIR/opt/polonos-aplikacje/src/assets/polonos-aplikacje.png"
fi

# 4. Tworzenie skrótu uruchomieniowego w /usr/bin/polonos-aplikacje
echo "Tworzenie skrótu uruchomieniowego w /usr/bin/polonos-aplikacje..."
cat << 'EOF' > "$PKG_DIR/usr/bin/polonos-aplikacje"
#!/bin/bash
# Executable launcher for PolonOS Aplikacje
export QT_NO_PORTAL=1
export QT_USE_PORTAL=0
if [ -f /opt/polonos-aplikacje/.venv/bin/python3 ] && /opt/polonos-aplikacje/.venv/bin/python3 -c "import PyQt6" 2>/dev/null; then
    exec /opt/polonos-aplikacje/.venv/bin/python3 /opt/polonos-aplikacje/src/main.py "$@"
else
    exec /usr/bin/python3 /opt/polonos-aplikacje/src/main.py "$@"
fi
EOF
chmod 755 "$PKG_DIR/usr/bin/polonos-aplikacje"

# 5. Tworzenie pliku .desktop oraz autostartu KDE Plasma
echo "Tworzenie pliku desktop i autostartu..."
cp "$SCRIPT_DIR/polonos-aplikacje.desktop" "$PKG_DIR/usr/share/applications/polonos-aplikacje.desktop"

mkdir -p "$PKG_DIR/etc/xdg/autostart"
cat << 'EOF' > "$PKG_DIR/etc/xdg/autostart/polonos-aplikacje.desktop"
[Desktop Entry]
Type=Application
Name=PolonOS Aplikacje (Demon aktualizacji)
Comment=Monitoruje dostępność aktualizacji w zasobniku systemowym PolonOS
Exec=/usr/bin/polonos-aplikacje --tray
Icon=polonos-aplikacje
Terminal=false
Categories=System;PackageManager;
X-KDE-autostart-after=panel
X-KDE-StartupNotify=false
Hidden=false
EOF
chmod 644 "$PKG_DIR/etc/xdg/autostart/polonos-aplikacje.desktop" "$PKG_DIR/usr/share/applications/polonos-aplikacje.desktop"

# 6. Kopiowanie ikony aplikacji (branding PNG)
echo "Kopiowanie ikony aplikacji..."
if [ -f "$SCRIPT_DIR/polonos-aplikacje.png" ]; then
    cp "$SCRIPT_DIR/polonos-aplikacje.png" "$PKG_DIR/usr/share/pixmaps/polonos-aplikacje.png"
    mkdir -p "$PKG_DIR/usr/share/icons/hicolor/512x512/apps"
    cp "$SCRIPT_DIR/polonos-aplikacje.png" "$PKG_DIR/usr/share/icons/hicolor/512x512/apps/polonos-aplikacje.png"
elif [ -f "/usr/share/pixmaps/polonos-logo.png" ]; then
    cp "/usr/share/pixmaps/polonos-logo.png" "$PKG_DIR/usr/share/pixmaps/polonos-aplikacje.png"
else
    touch "$PKG_DIR/usr/share/pixmaps/polonos-aplikacje.png"
fi

# 7. Tworzenie pliku kontrolnego DEBIAN/control
echo "Tworzenie pliku kontrolnego DEBIAN/control..."
INSTALLED_SIZE="$(du -sk "$PKG_DIR" | cut -f1)"
cat << EOF > "$PKG_DIR/DEBIAN/control"
Package: polonos-aplikacje
Version: ${APP_VERSION}
Section: admin
Priority: optional
Architecture: all
Installed-Size: ${INSTALLED_SIZE}
Maintainer: Przemysław Szlagor <kontakt@polonos.org>
Depends: python3, python3-pyqt6, python3-apt, pkexec, curl, chafa
Description: Menedżer aktualizacji systemowych, oprogramowania oraz dystrybucji PolonOS
 Oficjalna aplikacja graficzna dla PolonOS pozwalająca na jednoklikowe
 aktualizacje pakietów systemowych z podglądem rozmiaru pobierania,
 nowocześnie zaprojektowany instalator/deinstalator programów (GPL-2.0 Synaptic),
 graficzny instalator pakietów .deb oraz moduł bezpiecznych aktualizacji wydań
 dystrybucji PolonOS z integracją tworzenia kopii zapasowych Timeshift.
EOF

# 8. Tworzenie skryptu postinst
echo "Tworzenie skryptu postinst..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/postinst"
#!/bin/bash
set -e

echo "PolonOS Aplikacje: Konfigurowanie uprawnień i skrótów..."
chmod -R 755 /opt/polonos-aplikacje || true
chmod 755 /usr/bin/polonos-aplikacje || true
chmod 644 /etc/xdg/autostart/polonos-aplikacje.desktop /usr/share/applications/polonos-aplikacje.desktop 2>/dev/null || true

if grep -qi "PolonOS" /etc/lsb-release 2>/dev/null || grep -qi "PolonOS" /etc/os-release 2>/dev/null || [ -f /usr/bin/polonos-welcome ] || [ -d /usr/lib/polonos-welcome ] || [ -f /usr/bin/polonos-set-start-icon ]; then
    cat << 'BRANDING_EOF' > /usr/sbin/polonos-restore-branding
#!/bin/bash
if ! grep -qi "PolonOS" /etc/lsb-release 2>/dev/null && [ ! -f /usr/bin/polonos-welcome ] && [ ! -d /usr/lib/polonos-welcome ] && [ ! -f /usr/bin/polonos-set-start-icon ]; then
    exit 0
fi

POLONOS_VER=""
if [ -f /etc/lsb-release ]; then
    POLONOS_VER="$(grep '^DISTRIB_RELEASE=' /etc/lsb-release 2>/dev/null | cut -d= -f2 | tr -d '"' | tr -d "'")"
fi
if [ -z "$POLONOS_VER" ] && grep -qi '^ID=polonos' /etc/os-release 2>/dev/null; then
    POLONOS_VER="$(grep '^VERSION_ID=' /etc/os-release 2>/dev/null | cut -d= -f2 | tr -d '"' | tr -d "'")"
fi
if [ -z "$POLONOS_VER" ]; then
    POLONOS_VER="1.4"
fi

if ! grep -qi '^ID=polonos' /etc/os-release 2>/dev/null || ! grep -qi '^ID=polonos' /usr/lib/os-release 2>/dev/null; then
    cat << OS_EOF > /usr/lib/os-release
PRETTY_NAME="PolonOS ${POLONOS_VER}-KDE"
NAME="PolonOS"
VERSION_ID="${POLONOS_VER}"
VERSION="${POLONOS_VER} (Debian Trixie)"
VERSION_CODENAME=trixie
ID=polonos
ID_LIKE=debian
HOME_URL="https://polonos.org/"
SUPPORT_URL="https://polonos.org/"
BUG_REPORT_URL="https://polonos.org/"
OS_EOF
    rm -f /etc/os-release
    cp -f /usr/lib/os-release /etc/os-release 2>/dev/null || ln -sf ../usr/lib/os-release /etc/os-release
fi

if ! grep -qi "PolonOS" /etc/lsb-release 2>/dev/null; then
    cat << LSB_EOF > /etc/lsb-release
DISTRIB_ID=PolonOS
DISTRIB_RELEASE=${POLONOS_VER}
DISTRIB_CODENAME=trixie
DISTRIB_DESCRIPTION="PolonOS ${POLONOS_VER}-KDE"
LSB_EOF
fi

if ! grep -qi "PolonOS" /etc/issue 2>/dev/null; then
    echo "PolonOS ${POLONOS_VER}-KDE \n \l" > /etc/issue
fi
BRANDING_EOF
    chmod 755 /usr/sbin/polonos-restore-branding
    mkdir -p /etc/apt/apt.conf.d
    cat << 'APT_HOOK_EOF' > /etc/apt/apt.conf.d/99-polonos-branding
DPkg::Post-Invoke { "if [ -x /usr/sbin/polonos-restore-branding ]; then /usr/sbin/polonos-restore-branding || true; fi"; };
APT_HOOK_EOF
    /usr/sbin/polonos-restore-branding || true

    # Zabezpieczenie /etc/kernel/postinst.d/dkms przed blokowaniem tworzenia initramfs
    if [ -d /etc/kernel/postinst.d ]; then
        cat << 'DKMS_HOOK_EOF' > /etc/kernel/postinst.d/dkms
#!/bin/sh
inst_kern=$1
if [ -x /usr/lib/dkms/dkms_autoinstaller ]; then
    /usr/lib/dkms/dkms_autoinstaller start "$inst_kern" || echo "[PolonOS] Ostrzeżenie: Kompilacja modułu DKMS dla jądra $inst_kern nie powiodła się. Kontynuowanie generowania initramfs..."
fi
exit 0
DKMS_HOOK_EOF
        chmod 755 /etc/kernel/postinst.d/dkms
    fi

    # Przejrzysty i bezpieczny skrypt /etc/grub.d/10_linux (tylko 2 lub 3 opcje, wymóg istnienia initrd)
    if [ -d /etc/grub.d ] && [ -f /etc/grub.d/10_linux ]; then
        cat << 'GRUB_EOF' > /etc/grub.d/10_linux
#! /bin/sh
set -e

prefix="/usr"
exec_prefix="/usr"
datarootdir="/usr/share"

. "$pkgdatadir/grub-mkconfig_lib"

export TEXTDOMAIN=grub
export TEXTDOMAINDIR="${datarootdir}/locale"

list=""
for i in /boot/vmlinuz-* /boot/vmlinux-* ; do
    if grub_file_is_not_garbage "$i" ; then list="$list $i" ; fi
done

if [ -z "$list" ]; then
    exit 0
fi

find_initrd_for_version() {
    _dir="$1"
    _ver="$2"
    for _cand in "initrd.img-${_ver}" "initrd-${_ver}.img" "initramfs-${_ver}.img" ; do
        if test -e "${_dir}/${_cand}" ; then
            echo "${_cand}"
            return 0
        fi
    done
    return 1
}

valid_kernels=""
for k in $(echo $list | tr " " "\n" | sort -V -r); do
    k_base=$(basename "$k")
    k_dir=$(dirname "$k")
    k_ver=$(echo "$k_base" | sed -e "s,^[^0-9]*-,,g")
    if find_initrd_for_version "$k_dir" "$k_ver" >/dev/null 2>&1; then
        valid_kernels="$valid_kernels $k"
    fi
done

if [ -n "$valid_kernels" ]; then
    sorted_kernels="$valid_kernels"
else
    sorted_kernels=$(echo $list | tr " " "\n" | sort -V -r)
fi

latest_kernel=$(echo $sorted_kernels | tr " " "\n" | grep -v '^$' | head -n 1)
prev_kernel=$(echo $sorted_kernels | tr " " "\n" | grep -v '^$' | sed -n '2p')

basename=$(basename "$latest_kernel")
dirname=$(dirname "$latest_kernel")
rel_dirname=$(make_system_path_relative_to_its_root "$dirname")
version=$(echo "$basename" | sed -e "s,^[^0-9]*-,,g")
initrd=$(find_initrd_for_version "$dirname" "$version" || true)

case "x${GRUB_FS}" in
    xbtrfs)
        rootsubvol="$(make_system_path_relative_to_its_root /)"
        rootsubvol="${rootsubvol#/}"
        if [ "x${rootsubvol}" != x ]; then
            GRUB_CMDLINE_LINUX="rootflags=subvol=${rootsubvol} ${GRUB_CMDLINE_LINUX}"
        fi
        ;;
esac

# 1. Główna opcja PolonOS
echo "menuentry 'PolonOS' --class polonos --class gnu-linux --class gnu --class os \$menuentry_id_option 'gnulinux-simple-${GRUB_DEVICE_UUID}' {"
if [ -n "$GRUB_GFXPAYLOAD_LINUX" ]; then
    echo "	set gfxpayload=$GRUB_GFXPAYLOAD_LINUX"
fi
echo "	insmod gzio"
echo "	insmod part_gpt"
echo "	insmod part_msdos"
echo "	insmod ext2"
if [ "x${GRUB_FS}" = "xbtrfs" ]; then
    echo "	insmod btrfs"
elif [ "x${GRUB_FS}" = "xxfs" ]; then
    echo "	insmod xfs"
elif [ "x${GRUB_FS}" = "xf2fs" ]; then
    echo "	insmod f2fs"
fi
echo "	search --no-floppy --fs-uuid --set=root ${GRUB_DEVICE_UUID}"
echo "	echo 'Ładowanie systemu PolonOS...'"
echo "	linux ${rel_dirname}/${basename} root=UUID=${GRUB_DEVICE_UUID} ro ${GRUB_CMDLINE_LINUX_DEFAULT} ${GRUB_CMDLINE_LINUX}"
if [ -n "$initrd" ]; then
    echo "	initrd ${rel_dirname}/${initrd}"
fi
echo "}"

# 2. Opcja PolonOS (tryb awaryjny)
echo "menuentry 'PolonOS (tryb awaryjny)' --class polonos --class gnu-linux --class gnu --class os \$menuentry_id_option 'gnulinux-recovery-${GRUB_DEVICE_UUID}' {"
if [ -n "$GRUB_GFXPAYLOAD_LINUX" ]; then
    echo "	set gfxpayload=$GRUB_GFXPAYLOAD_LINUX"
fi
echo "	insmod gzio"
echo "	insmod part_gpt"
echo "	insmod part_msdos"
echo "	insmod ext2"
if [ "x${GRUB_FS}" = "xbtrfs" ]; then
    echo "	insmod btrfs"
elif [ "x${GRUB_FS}" = "xxfs" ]; then
    echo "	insmod xfs"
elif [ "x${GRUB_FS}" = "xf2fs" ]; then
    echo "	insmod f2fs"
fi
echo "	search --no-floppy --fs-uuid --set=root ${GRUB_DEVICE_UUID}"
echo "	echo 'Ładowanie systemu PolonOS (tryb awaryjny)...'"
echo "	linux ${rel_dirname}/${basename} root=UUID=${GRUB_DEVICE_UUID} ro ${GRUB_CMDLINE_LINUX_RECOVERY} ${GRUB_CMDLINE_LINUX}"
if [ -n "$initrd" ]; then
    echo "	initrd ${rel_dirname}/${initrd}"
fi
echo "}"

# 3. Opcja zapasowa: jedno poprzednie jądro
if [ -n "$prev_kernel" ] && [ "$prev_kernel" != "$latest_kernel" ]; then
    p_base=$(basename "$prev_kernel")
    p_dir=$(dirname "$prev_kernel")
    p_rel_dir=$(make_system_path_relative_to_its_root "$p_dir")
    p_ver=$(echo "$p_base" | sed -e "s,^[^0-9]*-,,g")
    p_initrd=$(find_initrd_for_version "$p_dir" "$p_ver" || true)
    if [ -n "$p_initrd" ]; then
        echo "menuentry 'PolonOS (poprzednia wersja jądra)' --class polonos --class gnu-linux --class gnu --class os \$menuentry_id_option 'gnulinux-prev-${GRUB_DEVICE_UUID}' {"
        if [ -n "$GRUB_GFXPAYLOAD_LINUX" ]; then
            echo "	set gfxpayload=$GRUB_GFXPAYLOAD_LINUX"
        fi
        echo "	insmod gzio"
        echo "	insmod part_gpt"
        echo "	insmod part_msdos"
        echo "	insmod ext2"
        if [ "x${GRUB_FS}" = "xbtrfs" ]; then
            echo "	insmod btrfs"
        elif [ "x${GRUB_FS}" = "xxfs" ]; then
            echo "	insmod xfs"
        elif [ "x${GRUB_FS}" = "xf2fs" ]; then
            echo "	insmod f2fs"
        fi
        echo "	search --no-floppy --fs-uuid --set=root ${GRUB_DEVICE_UUID}"
        echo "	echo 'Ładowanie poprzedniej wersji jądra PolonOS...'"
        echo "	linux ${p_rel_dir}/${p_base} root=UUID=${GRUB_DEVICE_UUID} ro ${GRUB_CMDLINE_LINUX_DEFAULT} ${GRUB_CMDLINE_LINUX}"
        echo "	initrd ${p_rel_dir}/${p_initrd}"
        echo "}"
    fi
fi
GRUB_EOF
        chmod 755 /etc/grub.d/10_linux
    fi

    if [ -f /etc/default/grub ]; then
        if grep -q "GRUB_DISABLE_OS_PROBER" /etc/default/grub; then
            sed -i 's/^#*GRUB_DISABLE_OS_PROBER=.*/GRUB_DISABLE_OS_PROBER=false/g' /etc/default/grub 2>/dev/null || true
        else
            echo "GRUB_DISABLE_OS_PROBER=false" >> /etc/default/grub
        fi
    fi
fi

# Wdrożenie zaktualizowanego PolonOS Welcome (poprawki UI)
if [ -f /opt/polonos-aplikacje/src/assets/polonos-welcome ]; then
    cp -f /opt/polonos-aplikacje/src/assets/polonos-welcome /usr/bin/polonos-welcome 2>/dev/null || true
    chmod 755 /usr/bin/polonos-welcome 2>/dev/null || true
    if [ -d /usr/lib/polonos-welcome ]; then
        cp -f /opt/polonos-aplikacje/src/assets/polonos-welcome /usr/lib/polonos-welcome/polonos-welcome.py 2>/dev/null || true
        chmod 755 /usr/lib/polonos-welcome/polonos-welcome.py 2>/dev/null || true
    fi
fi

# Autostart PolonOS Welcome tylko na kontach administratora (--autostart)
for wf in /etc/xdg/autostart/polonos-welcome.desktop /etc/skel/.config/autostart/polonos-welcome.desktop /home/*/.config/autostart/polonos-welcome.desktop; do
    [ -f "$wf" ] || continue
    if grep -q "^Exec=/usr/bin/polonos-welcome$" "$wf" 2>/dev/null; then
        sed -i 's|^Exec=/usr/bin/polonos-welcome$|Exec=/usr/bin/polonos-welcome --autostart|' "$wf" 2>/dev/null || true
    elif grep -q "^Exec=/usr/lib/polonos-welcome/polonos-welcome.py$" "$wf" 2>/dev/null; then
        sed -i 's|^Exec=/usr/lib/polonos-welcome/polonos-welcome.py$|Exec=/usr/lib/polonos-welcome/polonos-welcome.py --autostart|' "$wf" 2>/dev/null || true
    fi
done

# Wdrożenie konfiguracji fastfetch (logo PolonOS) dla istniejących użytkowników
if [ -d /etc/skel/.config/fastfetch ]; then
    for uh in /home/*; do
        [ -d "$uh" ] || continue
        uname=$(basename "$uh")
        id "$uname" >/dev/null 2>&1 || continue
        mkdir -p "$uh/.config/fastfetch"
        cp -f /etc/skel/.config/fastfetch/* "$uh/.config/fastfetch/" 2>/dev/null || true
        chown -R "$uname:$uname" "$uh/.config/fastfetch" 2>/dev/null || true
    done
fi

# Usunięcie pozostałości po KDE Discover z dolnego panelu Plasmy
for rc in /etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc /home/*/.config/plasma-org.kde.plasma.desktop-appletsrc; do
    [ -f "$rc" ] || continue
    sed -i 's/applications:org\.kde\.discover\.desktop/applications:polonos-aplikacje.desktop/g' "$rc" 2>/dev/null || true
    sed -i 's/org\.kde\.discover\.desktop/polonos-aplikacje.desktop/g' "$rc" 2>/dev/null || true
done

LAYOUT_JS="/usr/share/plasma/layout-templates/org.kde.plasma.desktop.defaultPanel/contents/layout.js"
if [ -f "$LAYOUT_JS" ] && ! grep -q "polonos-aplikacje.desktop" "$LAYOUT_JS" 2>/dev/null; then
    sed -i 's|panel\.addWidget("org\.kde\.plasma\.icontasks")|var iconTasks = panel.addWidget("org.kde.plasma.icontasks")\niconTasks.currentConfigGroup = ["General"]\niconTasks.writeConfig("launchers", ["preferred://browser","applications:polonos-aplikacje.desktop","applications:org.kde.dolphin.desktop","applications:systemsettings.desktop"].join(","))|g' "$LAYOUT_JS" 2>/dev/null || true
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q || true
fi

echo "PolonOS Aplikacje: Konfiguracja zakończona pomyślnie!"
exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/postinst"

# 9. Tworzenie skryptu prerm
echo "Tworzenie skryptu prerm..."
cat << 'EOF' > "$PKG_DIR/DEBIAN/prerm"
#!/bin/bash
set -e

echo "PolonOS Aplikacje: Czyszczenie plików..."
rm -rf /opt/polonos-aplikacje

exit 0
EOF
chmod 755 "$PKG_DIR/DEBIAN/prerm"

# 10. Budowanie pakietu deb za pomocą dpkg-deb
echo "Budowanie pakietu debianowego..."
chmod 755 "$PKG_DIR" "$PKG_DIR/DEBIAN"
chmod 644 "$PKG_DIR/DEBIAN/control"
dpkg-deb --build "$PKG_DIR" "$SCRIPT_DIR/polonos-aplikacje_${APP_VERSION}_amd64.deb"
cp "$SCRIPT_DIR/polonos-aplikacje_${APP_VERSION}_amd64.deb" "$SCRIPT_DIR/polonos-aplikacje.deb"

DEB_SIZE="$(stat -c%s "$SCRIPT_DIR/polonos-aplikacje.deb" 2>/dev/null || echo 512000)"
cat << EOF > "$SCRIPT_DIR/version.json"
{
    "version": "${APP_VERSION}",
    "deb_url": "https://raw.githubusercontent.com/przemekszlagor/PolonOS/main/polonos-aplikacje/polonos-aplikacje.deb",
    "size_bytes": ${DEB_SIZE}
}
EOF

# Czyszczenie śmieci budowania
rm -rf "$BUILD_DIR"

echo "=== Sukces! Pakiet polonos-aplikacje_${APP_VERSION}_amd64.deb (oraz version.json) został utworzony! ==="
