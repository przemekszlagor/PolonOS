"""
Tamper-Proof Daily Activity, Communicator Duration & Web History Tracker for PolonOS Opiekun.

Provides clean, parent-friendly monitoring stored in root-only /var/lib/polonos-opiekun/activity.json (0600):
1. Communicator, Browser & Game Usage Duration Tracker:
   - Tracks desktop communicators (Discord, Telegram, Signal, WhatsApp, Messenger, Teams, Skype, Slack, Zoom, Element, etc.)
   - Tracks web-based communicators (WhatsApp Web, Messenger, Discord Web, Telegram Web, Instagram, Snapchat, Gadu-Gadu)
   - Tracks browsers and games with daily duration and first/last seen timestamps.
   - Ignores all system daemons, desktop environment helpers, file managers, and background services.
2. Continuous Multi-Browser History & Session Shadow-Sync:
   - Continuously copies and reads SQLite history databases (including live WAL journals) and Firefox live session
     files (recovery.jsonlz4) from Firefox (both ~/.config/mozilla/firefox and ~/.mozilla/firefox), LibreWolf,
     Waterfox, Floorp, Google Chrome, Chromium, Brave, Opera, Vivaldi, Microsoft Edge, and GNOME Web.
   - Records exact visited page titles, product subpages, and full URLs.
   - Because entries are shadow-copied every few seconds into root-only storage, clearing browser history at the end
     of the day has zero effect on the parent's activity log.
   - Enforces history-enabled preferences in child browser profiles so disabling history in browser settings is prevented.
"""
import os
import pwd
import glob
import json
import time
import uuid
import shutil
import socket
import struct
import sqlite3
import tempfile
import threading
import configparser
from urllib.parse import urlparse, parse_qs, unquote
from datetime import datetime
import psutil

ACTIVITY_FILE = "/var/lib/polonos-opiekun/activity.json"

# Desktop Communicators: binary_lowercase -> Display Name
KNOWN_COMMUNICATORS = {
    "discord": "Discord",
    "discordcanary": "Discord Canary",
    "discordptb": "Discord PTB",
    "vesktop": "Discord (Vesktop)",
    "webcord": "Discord (WebCord)",
    "armcord": "Discord (ArmCord)",
    "legcord": "Discord (LegCord)",
    "telegram-desktop": "Telegram Desktop",
    "telegram": "Telegram",
    "ayugram": "Telegram (AyuGram)",
    "64gram": "Telegram (64Gram)",
    "signal-desktop": "Signal",
    "signal": "Signal",
    "whatsapp": "WhatsApp",
    "whatsapp-for-linux": "WhatsApp",
    "whatsapp-desktop": "WhatsApp",
    "whatsdesk": "WhatsApp (WhatsDesk)",
    "zapzap": "WhatsApp (ZapZap)",
    "caprine": "Messenger (Caprine)",
    "messenger": "Messenger",
    "fb-messenger": "Messenger",
    "skypeforlinux": "Skype",
    "skype": "Skype",
    "teams": "Microsoft Teams",
    "teams-for-linux": "Microsoft Teams",
    "slack": "Slack",
    "zoom": "Zoom",
    "element-desktop": "Element (Matrix)",
    "fractal": "Fractal (Matrix)",
    "nheko": "Nheko (Matrix)",
    "viber": "Viber",
    "ts3client": "TeamSpeak 3",
    "ts3client_linux_amd64": "TeamSpeak 3",
    "teamspeak": "TeamSpeak",
    "mumble": "Mumble",
    "pidgin": "Pidgin IM",
    "gajim": "Gajim (XMPP)",
    "dino": "Dino (XMPP)",
    "hexchat": "HexChat (IRC)",
    "konversation": "Konversation (IRC)",
    "polari": "Polari (IRC)",
}

# Web Communicators detected from visited URLs / TLS SNI domains: domain -> (app_key, Display Name)
WEB_COMMUNICATOR_DOMAINS = {
    "discord.com": ("web_discord", "Discord (w przeglądarce)"),
    "ptb.discord.com": ("web_discord", "Discord (w przeglądarce)"),
    "canary.discord.com": ("web_discord", "Discord (w przeglądarce)"),
    "messenger.com": ("web_messenger", "Messenger (w przeglądarce)"),
    "www.messenger.com": ("web_messenger", "Messenger (w przeglądarce)"),
    "web.whatsapp.com": ("web_whatsapp", "WhatsApp Web"),
    "web.telegram.org": ("web_telegram", "Telegram Web"),
    "k.web.telegram.org": ("web_telegram", "Telegram Web"),
    "a.web.telegram.org": ("web_telegram", "Telegram Web"),
    "teams.microsoft.com": ("web_teams", "Microsoft Teams (Web)"),
    "teams.live.com": ("web_teams", "Microsoft Teams (Web)"),
    "app.slack.com": ("web_slack", "Slack (w przeglądarce)"),
    "web.skype.com": ("web_skype", "Skype (w przeglądarce)"),
    "web.snapchat.com": ("web_snapchat", "Snapchat Web"),
    "www.instagram.com": ("web_instagram", "Instagram / Direct (Web)"),
    "instagram.com": ("web_instagram", "Instagram / Direct (Web)"),
    "gg.pl": ("web_gg", "Gadu-Gadu (Web)"),
    "www.gg.pl": ("web_gg", "Gadu-Gadu (Web)"),
}

# Known Browsers: binary_lowercase -> Display Name
KNOWN_BROWSERS = {
    "firefox": "Mozilla Firefox",
    "firefox-esr": "Mozilla Firefox",
    "firefox-bin": "Mozilla Firefox",
    "librewolf": "LibreWolf",
    "waterfox": "Waterfox",
    "floorp": "Floorp",
    "zen-bin": "Zen Browser",
    "chrome": "Google Chrome",
    "google-chrome": "Google Chrome",
    "google-chrome-stable": "Google Chrome",
    "chromium": "Chromium",
    "chromium-browser": "Chromium",
    "brave": "Brave Browser",
    "brave-browser": "Brave Browser",
    "opera": "Opera",
    "vivaldi": "Vivaldi",
    "vivaldi-bin": "Vivaldi",
    "msedge": "Microsoft Edge",
    "microsoft-edge": "Microsoft Edge",
    "microsoft-edge-stable": "Microsoft Edge",
    "epiphany": "GNOME Web (Epiphany)",
    "epiphany-browser": "GNOME Web (Epiphany)",
    "falkon": "Falkon",
    "konqueror": "Konqueror",
    "tor-browser": "Tor Browser",
}

# Known Games / Gaming Platforms
KNOWN_GAMES = {
    "steam": "Steam",
    "heroic": "Heroic Games Launcher",
    "lutris": "Lutris",
    "minecraft-launcher": "Minecraft Launcher",
    "prismlauncher": "Prism Launcher (Minecraft)",
    "lunarclient": "Lunar Client (Minecraft)",
    "minetest": "Minetest",
    "luanti": "Luanti / Minetest",
    "roblox": "Roblox",
    "sober": "Roblox (Sober)",
    "vinegar": "Roblox (Vinegar)",
    "retroarch": "RetroArch",
    "wine": "Gra / Program Windows (Wine)",
    "wine64": "Gra / Program Windows (Wine)",
    "cs2": "Counter-Strike 2",
    "dota2": "Dota 2",
    "supertuxkart": "SuperTuxKart",
}

ALLOWED_APP_CATEGORIES = {"Komunikator", "Przeglądarka", "Gra / Rozrywka", "Program"}

# System / Background processes to ignore completely
IGNORED_ACTIVITY_PROCESSES = {
    "systemd", "(sd-pam)", "dbus-daemon", "dbus-broker", "dbus-launch",
    "pipewire", "pipewire-pulse", "wireplumber", "pulseaudio",
    "xorg", "xwayland", "sddm", "sddm-helper", "gdm", "gdm-session-worker", "lightdm",
    "kwin_x11", "kwin_wayland", "plasmashell", "ksmserver", "kded5", "kded6",
    "startplasma-x11", "startplasma-wayland", "xdg-desktop-portal", "xdg-document-portal",
    "xdg-permission-store", "xdg-desktop-portal-kde", "xdg-desktop-portal-gtk",
    "xdg-desktop-portal-gnome", "polkit-kde-authentication-agent-1", "lxqt-policykit-agent",
    "gnome-shell", "gnome-session", "gnome-session-binary", "gsd-power", "gsd-media-keys",
    "xfce4-session", "xfwm4", "xfce4-panel", "xfdesktop", "thunar",
    "cinnamon", "cinnamon-session", "cinnamon-launcher", "cinnamon-killer-daemon",
    "cinnamon-screensaver", "nemo", "nemo-desktop", "muffin", "solaar", "geoclue",
    "mate-session", "marco", "mate-panel",
    "dconf-service", "gvfsd", "gvfsd-fuse", "gvfsd-trash", "gvfsd-metadata",
    "at-spi-bus-launcher", "at-spi2-registryd",
    "ssh-agent", "gpg-agent", "kwalletd5", "kwalletd6", "gnome-keyring-daemon",
    "notify-osd", "dunst", "loginctl", "bash", "sh", "dash", "zsh", "fish",
    "python3", "python", "python3.11", "python3.12", "python3.13",
    "perl", "cat", "grep", "sed", "awk", "ps", "ls", "sleep",
    "polonos-opiekun", "steamwebhelper", "crashpad_handler", "nacl_helper",
    "zygote", "rdd process", "socket process", "privileged cont", "webextensions",
    "isolated web co", "web content", "utility process", "gpu process",
    "baloo_file", "baloo_file_extractor", "kactivitymanagerd", "kglobalaccel5", "kglobalacceld",
    "kscreen_backend_launcher", "powerdevil", "org_kde_powerdevil", "xembedsniproxy",
    "gmenudbusmenuproxy", "discovernotifier", "kalendarac", "akonadi_control", "akonadiserver",
    "mariadbd", "mysqld", "tracker-miner-fs-3", "blueman-applet", "nm-applet", "pa-applet",
    "klipper", "krunner", "kaccess", "kiod5", "kiod6", "kioworker", "kioslave5",
}

# Ignored background / CDN / telemetry / ad / tracker domains
IGNORED_DOMAINS_EXACT = {
    "localhost", "127.0.0.1", "::1",
    "detectportal.firefox.com", "firefox.settings.services.mozilla.com",
    "content-signature-2.cdn.mozilla.net", "shavar.services.mozilla.com",
    "aus5.mozilla.org", "push.services.mozilla.com", "location.services.mozilla.com",
    "contile.services.mozilla.com", "spocs.getpocket.com", "merino.services.mozilla.com",
    "safebrowsing.googleapis.com", "clientservices.googleapis.com",
    "update.googleapis.com", "optimizationguide-pa.googleapis.com",
    "clients1.google.com", "clients2.google.com", "clients3.google.com",
    "clients4.google.com", "clients5.google.com", "clients6.google.com",
    "fonts.googleapis.com", "fonts.gstatic.com", "www.gstatic.com", "ssl.gstatic.com",
    "encrypted-tbn0.gstatic.com",
    "ocsp.digicert.com", "ocsp.sectigo.com", "ocsp.pki.goog", "crl.pki.goog",
    "r3.o.lencr.org", "e1.o.lencr.org", "x1.c.lencr.org",
    "variations.brave.com", "laptop-updates.brave.com", "go-updater.brave.com",
    "p3a.brave.com", "star-rands.bsg.brave.com", "collector.bsg.brave.com",
    "api.msn.com", "edge.microsoft.com", "config.edge.skype.com",
    "js-data.allegro.pl", "edge.allegro.pl", "bat.bing.com", "pixel.wp.pl",
    "ngastatic.com", "ngacm.com", "allegro.hit.gemius.pl", "ls.hit.gemius.pl",
    "a.allegroimg.com", "assets.allegrostatic.com", "mozilla-ohttp.fastly-edge.com",
}

IGNORED_DOMAIN_SUFFIXES = (
    ".googlevideo.com",
    ".gvt1.com",
    ".gvt2.com",
    ".gstatic.com",
    ".googleapis.com",
    ".googleusercontent.com",
    ".doubleclick.net",
    ".googlesyndication.com",
    ".googleadservices.com",
    ".google-analytics.com",
    ".googletagmanager.com",
    ".mozilla.net",
    ".services.mozilla.com",
    ".mozilla.org",
    ".mozgcp.net",
    ".fastly-edge.com",
    ".fbcdn.net",
    ".facebook.net",
    ".cdninstagram.com",
    ".twimg.com",
    ".ytimg.com",
    ".ggpht.com",
    ".akamaized.net",
    ".akamaihd.net",
    ".akamai.net",
    ".edgekey.net",
    ".edgesuite.net",
    ".fastly.net",
    ".fastlylb.net",
    ".cloudflare.com",
    ".cloudflare-dns.com",
    ".cloudflareclient.com",
    ".cloudfront.net",
    ".azureedge.net",
    ".trafficmanager.net",
    ".msedge.net",
    ".bingapis.com",
    ".live.net",
    ".office.net",
    ".windows.com",
    ".windows.net",
    ".digicert.com",
    ".sectigo.com",
    ".lencr.org",
    ".usertrust.com",
    ".globalsign.com",
    ".identrust.com",
    ".amazonaws.com",
    ".scdn.co",
    ".spotifycdn.com",
    ".discordapp.net",
    ".discord.media",
    ".ttwstatic.com",
    ".byteoversea.com",
    ".ibytedtos.com",
    ".rbxcdn.com",
    ".steamstatic.com",
    ".steamcontent.com",
    ".brave.com",
    ".opera.com",
    ".operacdn.com",
    ".gemius.pl",
    ".allegroimg.com",
    ".allegrostatic.com",
    ".criteo.com",
    ".criteo.net",
    ".adnxs.com",
    ".rubiconproject.com",
    ".pubmatic.com",
    ".smartadserver.com",
    ".onetrust.com",
    ".cookielaw.org",
    ".sentry.io",
    ".clarity.ms",
    ".hotjar.com",
)

STATIC_ASSET_EXTENSIONS = (
    ".js", ".css", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
    ".ico", ".woff", ".woff2", ".ttf", ".eot", ".map", ".json", ".xml",
)


def normalize_domain(host: str) -> str:
    """Normalizes a hostname (e.g. 'www.allegro.pl' -> 'allegro.pl')."""
    h = (host or "").strip().lower().rstrip(".")
    if ":" in h:
        h = h.split(":", 1)[0]
    if h.startswith("www.") and h.count(".") >= 2:
        h = h[4:]
    return h


def is_noise_domain(host: str) -> bool:
    """Returns True if the domain is a background CDN, telemetry, certificate OCSP, or ad/tracker endpoint."""
    h = (host or "").strip().lower().rstrip(".")
    if not h or "." not in h:
        return True
    if h in IGNORED_DOMAINS_EXACT:
        return True
    norm = normalize_domain(h)
    if norm in IGNORED_DOMAINS_EXACT:
        return True
    if h.endswith(IGNORED_DOMAIN_SUFFIXES) or norm.endswith(IGNORED_DOMAIN_SUFFIXES):
        return True
    if h.startswith(("js-data.", "edge.", "assets.", "static.", "cdn.", "pixel.", "metrics.", "telemetry.", "tr.")):
        return True
    parts = h.split(".")
    if all(p.isdigit() for p in parts):
        return True
    return False


def is_noise_url(url: str) -> bool:
    """Filters out internal browser pages, static assets, ad iframes, and background API endpoints."""
    if not url:
        return True
    u_low = url.strip().lower()
    if u_low.startswith(("place:", "about:", "chrome:", "chrome-extension:", "edge:", "brave:", "vivaldi:", "opera:", "moz-extension:", "data:", "blob:", "javascript:", "view-source:")):
        return True
    try:
        parsed = urlparse(url)
        raw_host = (parsed.hostname or "").lower()
        if is_noise_domain(raw_host):
            return True
        path_low = (parsed.path or "").lower()
        if path_low.endswith(STATIC_ASSET_EXTENSIONS):
            return True
        if any(seg in path_low for seg in ("/favicon.ico", "/robots.txt", "/service-worker", "/sw.js", "/manifest.json", "/RotateCookiesPage", "/_/bscframe")):
            return True
    except Exception:
        return True
    return False


def humanize_page_title(url: str, domain: str, raw_title: str) -> str:
    """
    Produces a clear, human-readable page/subpage title for the parent.
    If the browser stored a proper page title, returns it.
    Otherwise extracts a clean Polish description from the URL path/query (e.g. product slug or search query).
    """
    t = (raw_title or "").strip()
    if t and t.lower() not in (domain.lower(), url.lower(), f"https://{domain}/", f"http://{domain}/"):
        if not t.startswith("Połączenie z serwisem"):
            return t

    try:
        parsed = urlparse(url)
        qs = parse_qs(parsed.query or "")
        for q_key in ("string", "q", "query", "search_query", "szukaj", "s", "k"):
            if q_key in qs and qs[q_key]:
                q_val = unquote(qs[q_key][0]).strip()
                if q_val:
                    return f"Wyszukiwanie: „{q_val}” ({domain})"

        path = unquote(parsed.path or "").strip("/")
        if not path:
            return f"Strona główna ({domain})"

        segments = [s for s in path.split("/") if s]
        if segments:
            if segments[0].lower() == "oferta" and len(segments) >= 2:
                slug = segments[1].replace("-", " ").strip()
                return f"Produkt / Oferta: {slug}"
            if segments[0].lower() in ("kategoria", "dział", "dzial", "listing") and len(segments) >= 2:
                slug = segments[-1].replace("-", " ").strip()
                return f"Kategoria: {slug}"
            last_seg = segments[-1].replace("-", " ").replace("_", " ").strip()
            if len(last_seg) > 2 and not last_seg.isdigit():
                return f"{last_seg} ({domain})"
    except Exception:
        pass
    return domain


def decompress_mozlz4(data: bytes) -> bytes:
    """Decompresses Mozilla's mozLz40 (.jsonlz4 / .mozlz4 / .baklz4) format in pure Python."""
    if len(data) < 12 or data[:8] != b"mozLz40\x00":
        raise ValueError("Not a valid mozLz40 file")
    uncompressed_size = struct.unpack("<I", data[8:12])[0]
    src = data[12:]
    out = bytearray()
    pos = 0
    n = len(src)
    while pos < n:
        token = src[pos]
        pos += 1
        lit_len = token >> 4
        if lit_len == 15:
            while pos < n:
                b = src[pos]
                pos += 1
                lit_len += b
                if b != 255:
                    break
        out.extend(src[pos:pos + lit_len])
        pos += lit_len
        if pos >= n:
            break
        if pos + 2 > n:
            break
        offset = src[pos] | (src[pos + 1] << 8)
        pos += 2
        if offset == 0:
            break
        match_len = (token & 0x0F) + 4
        if match_len == 19:
            while pos < n:
                b = src[pos]
                pos += 1
                match_len += b
                if b != 255:
                    break
        start = len(out) - offset
        if start < 0:
            break
        for i in range(match_len):
            out.append(out[start + i])
    return bytes(out[:uncompressed_size])


def extract_tls_sni(payload: bytes) -> str:
    """Extracts the Server Name Indication (SNI) hostname from a TLS ClientHello TCP payload."""
    try:
        if len(payload) < 43:
            return ""
        if payload[0] != 0x16 or payload[1] != 0x03 or payload[5] != 0x01:
            return ""
        pos = 43
        if pos >= len(payload):
            return ""
        sid_len = payload[pos]
        pos += 1 + sid_len
        if pos + 2 > len(payload):
            return ""
        cs_len = struct.unpack("!H", payload[pos:pos + 2])[0]
        pos += 2 + cs_len
        if pos + 1 > len(payload):
            return ""
        comp_len = payload[pos]
        pos += 1 + comp_len
        if pos + 2 > len(payload):
            return ""
        ext_total_len = struct.unpack("!H", payload[pos:pos + 2])[0]
        pos += 2
        end_pos = min(len(payload), pos + ext_total_len)

        while pos + 4 <= end_pos:
            ext_type, ext_len = struct.unpack("!HH", payload[pos:pos + 4])
            pos += 4
            if ext_type == 0x0000:
                if pos + 2 <= end_pos:
                    list_len = struct.unpack("!H", payload[pos:pos + 2])[0]
                    s_pos = pos + 2
                    s_end = min(end_pos, s_pos + list_len)
                    while s_pos + 3 <= s_end:
                        name_type = payload[s_pos]
                        name_len = struct.unpack("!H", payload[s_pos + 1:s_pos + 3])[0]
                        s_pos += 3
                        if name_type == 0 and s_pos + name_len <= s_end:
                            return payload[s_pos:s_pos + name_len].decode("ascii", errors="ignore").lower()
                        s_pos += name_len
                return ""
            pos += ext_len
    except Exception:
        pass
    return ""


class ActivityTracker:
    """
    Manages tamper-proof daily activity, communicator usage duration, and multi-browser web history
    in /var/lib/polonos-opiekun/activity.json.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self.data = self.load_activity()
        self._last_sqlite_sync = 0.0
        self._desktop_comm_and_games = {}  # binary -> (Pretty Name, Category)
        self._last_desktop_scan = 0.0
        self._uid_to_user = {}  # uid -> username
        self._recent_sni_comm_cache = {}  # (username, app_id) -> timestamp
        self._sni_thread = None
        self._stop_sni = False

    # ------------------------------------------------------------------
    # Persistence & Automatic Noise Cleanup
    # ------------------------------------------------------------------
    def _sanitize_loaded_data(self, d: dict) -> bool:
        """
        Automatically purges legacy daemon/system 'Program' entries and noisy raw TLS/SNI
        network entries from activity.json so the parent view remains clean and readable.
        """
        changed = False
        users_dict = d.get("users", {})
        if not isinstance(users_dict, dict):
            return False

        for _uname, u_info in users_dict.items():
            days_dict = u_info.get("days", {})
            if not isinstance(days_dict, dict):
                continue
            for _day_str, bucket in days_dict.items():
                if not isinstance(bucket, dict):
                    continue

                # 1. Remove any non-(Komunikator/Przeglądarka/Gra) system programs (like Cinnamon Killer Daemon, Nemo, Python, Solaar...)
                apps = bucket.get("apps", {})
                if isinstance(apps, dict):
                    to_del = [
                        k for k, v in apps.items()
                        if v.get("category") not in ALLOWED_APP_CATEGORIES
                        or k.startswith("app_")
                    ]
                    for k in to_del:
                        del apps[k]
                        changed = True

                # 2. Remove raw TLS/SNI network socket noise & ad/CDN domains from web history
                web_list = bucket.get("web", [])
                if isinstance(web_list, list) and web_list:
                    cleaned_web = []
                    for w in web_list:
                        wid = str(w.get("id", ""))
                        br = str(w.get("browser", ""))
                        title = str(w.get("title", ""))
                        url = str(w.get("url", ""))
                        dom = str(w.get("domain", ""))
                        if (
                            wid.startswith("sni_")
                            or "TLS" in br
                            or "Sieć" in br
                            or title.startswith("Połączenie z serwisem")
                            or is_noise_domain(dom)
                            or is_noise_url(url)
                        ):
                            changed = True
                            continue
                        cleaned_web.append(w)
                    if len(cleaned_web) != len(web_list):
                        bucket["web"] = cleaned_web
                        changed = True
        return changed

    def load_activity(self) -> dict:
        if os.path.exists(ACTIVITY_FILE):
            try:
                with open(ACTIVITY_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict) and "users" in d:
                    if self._sanitize_loaded_data(d):
                        self.data = d
                        self.save_activity()
                    return d
            except Exception as e:
                print(f"[PolonOS Opiekun] Błąd odczytu {ACTIVITY_FILE}: {e}")
        existing = getattr(self, "data", None)
        if isinstance(existing, dict) and "users" in existing:
            return existing
        return {"users": {}}

    def save_activity(self):
        with self._lock:
            try:
                os.makedirs(os.path.dirname(ACTIVITY_FILE), mode=0o700, exist_ok=True)
                tmp_file = ACTIVITY_FILE + ".tmp"
                with open(tmp_file, "w", encoding="utf-8") as f:
                    json.dump(self.data, f, indent=2, ensure_ascii=False)
                os.chmod(tmp_file, 0o600)
                os.replace(tmp_file, ACTIVITY_FILE)
            except OSError:
                pass
            except Exception as e:
                print(f"[PolonOS Opiekun] Błąd zapisu {ACTIVITY_FILE}: {e}")

    def _get_day_bucket(self, username: str, day_str: str) -> dict:
        u_dict = self.data.setdefault("users", {}).setdefault(username, {})
        days_dict = u_dict.setdefault("days", {})
        if day_str not in days_dict:
            days_dict[day_str] = {
                "apps": {},
                "web": [],
                "deleted_web_sigs": [],
                "web_cleared_until_ts": 0,
            }
        if len(days_dict) > 60:
            sorted_days = sorted(days_dict.keys())
            for old_d in sorted_days[:-60]:
                del days_dict[old_d]
        return days_dict[day_str]

    def _refresh_desktop_names_if_needed(self):
        """
        Scans .desktop files for visible installed user applications:
        Communicators, Browsers, Games, and user-facing Installed Programs (NoDisplay != true).
        Excludes background daemons and system settings helpers.
        """
        now = time.time()
        if now - self._last_desktop_scan < 300.0 and self._desktop_comm_and_games:
            return
        self._last_desktop_scan = now
        for d in ("/usr/share/applications", "/usr/local/share/applications", "/var/lib/flatpak/exports/share/applications"):
            if not os.path.isdir(d):
                continue
            for path in glob.glob(os.path.join(d, "*.desktop")):
                cp = configparser.ConfigParser(interpolation=None)
                try:
                    cp.read(path, encoding="utf-8")
                    if "Desktop Entry" not in cp:
                        continue
                    sec = cp["Desktop Entry"]
                    if sec.get("NoDisplay", "").strip().lower() == "true":
                        continue
                    if sec.get("Hidden", "").strip().lower() == "true":
                        continue
                    cats = sec.get("Categories", "")
                    if any(sc in cats for sc in ("Screensaver", "X-GNOME-Settings-Panel", "X-KDE-settings")):
                        continue

                    cat_label = "Program"
                    if any(c in cats for c in ("InstantMessaging", "Chat", "IRCClient")):
                        cat_label = "Komunikator"
                    elif "WebBrowser" in cats:
                        cat_label = "Przeglądarka"
                    elif "Game" in cats:
                        cat_label = "Gra / Rozrywka"

                    name = sec.get("Name[pl]") or sec.get("Name") or ""
                    exec_cmd = sec.get("Exec") or ""
                    if not name or not exec_cmd:
                        continue
                    for tok in exec_cmd.strip().split():
                        if "=" in tok or tok in ("env", "/usr/bin/env"):
                            continue
                        base = os.path.basename(tok.strip("\"'")).lower()
                        if base and not base.startswith("%") and base not in IGNORED_ACTIVITY_PROCESSES:
                            self._desktop_comm_and_games.setdefault(base, (name.strip(), cat_label))
                        break
                except Exception:
                    continue

    # ------------------------------------------------------------------
    # Background TLS SNI Web-Communicator Detector (Disabled raw AF_PACKET to prevent CPU/network bottleneck)
    # ------------------------------------------------------------------
    def start_network_sni_monitor(self):
        """
        Web communicators (Discord Web, Messenger, WhatsApp Web, Telegram Web, etc.) are tracked
        directly via browser history/session sync in _record_web_visit, avoiding AF_PACKET raw socket overhead.
        """
        return

    def _lookup_socket_uid(self, src_port: int, dst_port: int = 443) -> int:
        port_hex = f":{src_port:04X}"
        for proc_file in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                with open(proc_file, "r", encoding="ascii", errors="ignore") as f:
                    for line in f:
                        if port_hex in line:
                            parts = line.split()
                            if len(parts) >= 8 and parts[1].upper().endswith(port_hex):
                                return int(parts[7])
            except Exception:
                continue
        return -1

    def _sni_loop(self):
        try:
            sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
            sock.settimeout(2.0)
        except Exception:
            return

        while not self._stop_sni:
            try:
                raw_data, _addr = sock.recvfrom(2048)
                if len(raw_data) < 54:
                    continue
                eth_proto = struct.unpack("!H", raw_data[12:14])[0]
                ip_offset = 14
                if eth_proto == 0x0800:
                    ihl = (raw_data[ip_offset] & 0x0F) * 4
                    if raw_data[ip_offset + 9] != 6:
                        continue
                    tcp_offset = ip_offset + ihl
                elif eth_proto == 0x86DD:
                    if raw_data[ip_offset + 6] != 6:
                        continue
                    tcp_offset = ip_offset + 40
                else:
                    continue

                if len(raw_data) < tcp_offset + 20:
                    continue
                src_port, dst_port = struct.unpack("!HH", raw_data[tcp_offset:tcp_offset + 4])
                if dst_port != 443:
                    continue
                data_offset = ((raw_data[tcp_offset + 12] >> 4) & 0x0F) * 4
                payload = raw_data[tcp_offset + data_offset:]
                if len(payload) < 43 or payload[0] != 0x16:
                    continue

                sni_host = extract_tls_sni(payload)
                if not sni_host:
                    continue

                domain = normalize_domain(sni_host)
                comm_info = WEB_COMMUNICATOR_DOMAINS.get(sni_host) or WEB_COMMUNICATOR_DOMAINS.get(domain)
                if not comm_info:
                    continue

                uid = self._lookup_socket_uid(src_port, 443)
                if uid < 1000:
                    continue
                username = self._uid_to_user.get(uid)
                if not username:
                    continue

                app_id, disp_name = comm_info
                now = time.time()
                with self._lock:
                    last_ts = self._recent_sni_comm_cache.get((username, app_id), 0.0)
                    if now - last_ts < 30.0:
                        continue
                    self._recent_sni_comm_cache[(username, app_id)] = now
                    dt = datetime.fromtimestamp(now)
                    day_str = dt.strftime("%Y-%m-%d")
                    time_str = dt.strftime("%H:%M:%S")
                    bucket = self._get_day_bucket(username, day_str)
                    self._increment_app_usage_locked(
                        bucket,
                        app_id=app_id,
                        name=disp_name,
                        category="Komunikator",
                        binary=domain,
                        elapsed=30.0,
                        time_str=time_str,
                    )
                    self.save_activity()
            except socket.timeout:
                continue
            except Exception:
                time.sleep(0.5)

    # ------------------------------------------------------------------
    # Periodic Step (Communicator/Browser/Game Duration + Browser History Sync)
    # ------------------------------------------------------------------
    def _increment_app_usage_locked(
        self,
        bucket: dict,
        app_id: str,
        name: str,
        category: str,
        binary: str,
        elapsed: float,
        time_str: str,
    ):
        if category not in ALLOWED_APP_CATEGORIES:
            return
        apps = bucket.setdefault("apps", {})
        if app_id not in apps:
            apps[app_id] = {
                "id": app_id,
                "name": name,
                "category": category,
                "binary": binary,
                "duration_seconds": float(elapsed),
                "first_seen": time_str,
                "last_seen": time_str,
            }
        else:
            rec = apps[app_id]
            rec["duration_seconds"] = float(rec.get("duration_seconds", 0.0)) + float(elapsed)
            rec["last_seen"] = time_str
            if category == "Komunikator":
                rec["category"] = "Komunikator"

    def update_from_daemon_step(self, child_users: list, online_users: set, elapsed: float):
        """
        Called every 2 seconds by OpiekunCoreManager.step().
        1. Tracks active communicators, browsers, and games for logged-in child accounts.
        2. Periodically shadow-syncs browser SQLite histories & live sessions (every 6 seconds).
        """
        self._refresh_desktop_names_if_needed()
        self.start_network_sni_monitor()

        uid_map = {}
        for u in child_users:
            uid_map[int(u["uid"])] = u["username"]
        self._uid_to_user = uid_map

        now = time.time()
        dt = datetime.fromtimestamp(now)
        day_str = dt.strftime("%Y-%m-%d")
        time_str = dt.strftime("%H:%M:%S")

        dirty = False

        # 1. Track running communicators, browsers, and games for logged-in child users
        active_child_names = {u["username"] for u in child_users if u["username"] in online_users}
        if active_child_names:
            seen_per_user = {uname: {} for uname in active_child_names}

            for proc in psutil.process_iter(["pid", "name", "exe", "cmdline", "username"]):
                try:
                    pinfo = proc.info
                    uname = pinfo.get("username")
                    if uname not in seen_per_user:
                        continue

                    pname = (pinfo.get("name") or "").strip()
                    pname_low = pname.lower()
                    if pname_low in IGNORED_ACTIVITY_PROCESSES:
                        continue
                    if pname_low.startswith(("kworker", "systemd", "dbus", "gvfs", "xdg-", "at-spi", "pipewire", "ibus", "cinnamon", "nemo", "evolution-")):
                        continue

                    exe_base = os.path.basename(pinfo.get("exe") or "").strip().lower()
                    cmdline = pinfo.get("cmdline") or []

                    candidate_keys = []
                    if pname_low:
                        candidate_keys.append(pname_low)
                    if exe_base and exe_base not in candidate_keys:
                        candidate_keys.append(exe_base)
                    for arg in cmdline[:4]:
                        b = os.path.basename(arg).strip().lower()
                        if (
                            b in KNOWN_COMMUNICATORS
                            or b in KNOWN_BROWSERS
                            or b in KNOWN_GAMES
                            or b in self._desktop_comm_and_games
                        ):
                            candidate_keys.insert(0, b)

                    app_key = None
                    disp_name = None
                    category = None

                    for ck in candidate_keys:
                        if ck in KNOWN_COMMUNICATORS:
                            disp_name = KNOWN_COMMUNICATORS[ck]
                            app_key = f"comm_{disp_name.lower().replace(' ', '_')}"
                            category = "Komunikator"
                            break
                        if ck in KNOWN_BROWSERS:
                            disp_name = KNOWN_BROWSERS[ck]
                            app_key = f"browser_{disp_name.lower().replace(' ', '_')}"
                            category = "Przeglądarka"
                            break
                        if ck in KNOWN_GAMES:
                            disp_name = KNOWN_GAMES[ck]
                            app_key = f"game_{disp_name.lower().replace(' ', '_')}"
                            category = "Gra / Rozrywka"
                            break
                        if ck in self._desktop_comm_and_games:
                            disp_name, category = self._desktop_comm_and_games[ck]
                            prefix_map = {
                                "Komunikator": "comm",
                                "Przeglądarka": "browser",
                                "Gra / Rozrywka": "game",
                                "Program": "desk",
                            }
                            prefix = prefix_map.get(category, "desk")
                            app_key = f"{prefix}_{disp_name.lower().replace(' ', '_')}"
                            break

                    if app_key and disp_name and category in ALLOWED_APP_CATEGORIES:
                        seen_per_user[uname][app_key] = (disp_name, category, exe_base or pname_low)
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue

            with self._lock:
                for uname, apps_map in seen_per_user.items():
                    if not apps_map:
                        continue
                    bucket = self._get_day_bucket(uname, day_str)
                    for app_id, (disp_name, category, binary) in apps_map.items():
                        self._increment_app_usage_locked(
                            bucket,
                            app_id=app_id,
                            name=disp_name,
                            category=category,
                            binary=binary,
                            elapsed=elapsed,
                            time_str=time_str,
                        )
                    dirty = True

        # 2. Every 15 seconds, shadow-sync browser SQLite histories & live sessions ONLY for logged-in child accounts
        if active_child_names and (now - self._last_sqlite_sync >= 15.0):
            self._last_sqlite_sync = now
            for u in child_users:
                if u["username"] in active_child_names:
                    if self.sync_user_browser_history(u["username"], u.get("home", f"/home/{u['username']}")):
                        dirty = True

        if dirty:
            self.save_activity()

    # ------------------------------------------------------------------
    # Browser SQLite & Sessionstore Shadow-Sync + Anti-Tamper Policy
    # ------------------------------------------------------------------
    def _enforce_firefox_history_enabled(self, profile_dir: str):
        """
        Ensures Firefox/LibreWolf/Floorp profile has `user.js` forcing history saving ON
        and clear-on-shutdown OFF so a child cannot disable history saving in settings.
        """
        if os.geteuid() != 0 or not os.path.isdir(profile_dir):
            return
        user_js_path = os.path.join(profile_dir, "user.js")
        required_marker = "// PolonOS Opiekun Parental Control Policy"
        content = (
            f"{required_marker}\n"
            'user_pref("places.history.enabled", true);\n'
            'user_pref("browser.privatebrowsing.autostart", false);\n'
            'user_pref("privacy.sanitize.sanitizeOnShutdown", false);\n'
            'user_pref("privacy.clearOnShutdown.history", false);\n'
            'user_pref("privacy.clearOnShutdown_v2.historyFormDataAndDownloads", false);\n'
        )
        try:
            st = os.stat(profile_dir)
            need_write = True
            if os.path.exists(user_js_path):
                with open(user_js_path, "r", encoding="utf-8", errors="ignore") as f:
                    existing = f.read()
                if required_marker in existing:
                    need_write = False
            if need_write:
                with open(user_js_path, "w", encoding="utf-8") as f:
                    f.write(content)
                os.chmod(user_js_path, 0o644)
                os.chown(user_js_path, st.st_uid, st.st_gid)
        except Exception:
            pass

    def _copy_sqlite_with_wal(self, db_path: str, tmp_dir: str) -> str:
        """
        Copies a SQLite database file along with its -wal and -journal files (excluding -shm lock file)
        into `tmp_dir` so SQLite cleanly replays uncommitted WAL frames while the browser is open.
        """
        base = os.path.basename(db_path)
        dst_db = os.path.join(tmp_dir, base)
        shutil.copy2(db_path, dst_db)
        for suffix in ("-wal", "-journal"):
            src_wal = db_path + suffix
            if os.path.exists(src_wal):
                try:
                    shutil.copy2(src_wal, dst_db + suffix)
                except Exception:
                    pass
        return dst_db

    def _discover_firefox_profile_dirs(self, home_dir: str) -> list:
        """
        Discovers all Firefox-family profile directories for a user, supporting:
        - Modern Firefox 140+/158+ XDG location: ~/.config/mozilla/firefox/*
        - Classic location: ~/.mozilla/firefox/*
        - profiles.ini in both locations
        - Flatpak, Snap, LibreWolf, Waterfox, Floorp, Zen Browser
        Returns list of (browser_label, profile_dir).
        """
        found = []
        seen_dirs = set()

        roots = [
            ("Firefox", os.path.join(home_dir, ".config", "mozilla", "firefox")),
            ("Firefox", os.path.join(home_dir, ".mozilla", "firefox")),
            ("Firefox (Flatpak)", os.path.join(home_dir, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox")),
            ("Firefox (Flatpak)", os.path.join(home_dir, ".var", "app", "org.mozilla.firefox", "config", "mozilla", "firefox")),
            ("Firefox (Snap)", os.path.join(home_dir, "snap", "firefox", "common", ".mozilla", "firefox")),
            ("LibreWolf", os.path.join(home_dir, ".librewolf")),
            ("LibreWolf", os.path.join(home_dir, ".config", "librewolf")),
            ("LibreWolf (Flatpak)", os.path.join(home_dir, ".var", "app", "io.gitlab.librewolf-community", ".librewolf")),
            ("Waterfox", os.path.join(home_dir, ".waterfox")),
            ("Waterfox", os.path.join(home_dir, ".config", "waterfox")),
            ("Floorp", os.path.join(home_dir, ".floorp")),
            ("Floorp", os.path.join(home_dir, ".config", "floorp")),
        ]

        for label, root_dir in roots:
            if not os.path.isdir(root_dir):
                continue

            # 1. Check profiles.ini if present
            ini_path = os.path.join(root_dir, "profiles.ini")
            if os.path.isfile(ini_path):
                cp = configparser.ConfigParser(interpolation=None)
                try:
                    cp.read(ini_path, encoding="utf-8")
                    for sec in cp.sections():
                        if sec.startswith("Profile"):
                            p_val = cp[sec].get("Path", "").strip()
                            is_rel = cp[sec].get("IsRelative", "1").strip() == "1"
                            if p_val:
                                full_p = os.path.join(root_dir, p_val) if is_rel else p_val
                                full_p = os.path.abspath(full_p)
                                if os.path.isdir(full_p) and full_p not in seen_dirs:
                                    seen_dirs.add(full_p)
                                    found.append((label, full_p))
                except Exception:
                    pass

            # 2. Glob all subdirectories containing places.sqlite or sessionstore-backups
            for entry in glob.glob(os.path.join(root_dir, "*")):
                if os.path.isdir(entry):
                    full_p = os.path.abspath(entry)
                    if full_p not in seen_dirs and (
                        os.path.exists(os.path.join(full_p, "places.sqlite"))
                        or os.path.isdir(os.path.join(full_p, "sessionstore-backups"))
                    ):
                        seen_dirs.add(full_p)
                        found.append((label, full_p))

        return found

    def sync_user_browser_history(self, username: str, home_dir: str = "") -> bool:
        """
        Scans all Firefox-family (including ~/.config/mozilla/firefox and ~/.mozilla/firefox),
        Chromium-family, and GNOME Web browser profiles inside `home_dir` and merges visited
        pages and subpages/products into our tamper-proof root store.
        """
        if not home_dir:
            try:
                home_dir = pwd.getpwnam(username).pw_dir
            except KeyError:
                return False
        if not os.path.isdir(home_dir):
            return False

        changed = False
        cutoff_unix = time.time() - (14 * 86400)

        # 1. Firefox-family profiles (places.sqlite + live sessionstore recovery.jsonlz4)
        for browser_label, profile_dir in self._discover_firefox_profile_dirs(home_dir):
            self._enforce_firefox_history_enabled(profile_dir)
            db_path = os.path.join(profile_dir, "places.sqlite")
            if os.path.isfile(db_path):
                if self._harvest_firefox_db(username, browser_label, db_path, cutoff_unix):
                    changed = True
            if self._harvest_firefox_sessionstore(username, browser_label, profile_dir, cutoff_unix):
                changed = True

        # 2. Chromium-family profiles (Chrome, Chromium, Brave, Opera, Vivaldi, Edge + Flatpak/Snap)
        ch_patterns = [
            ("Google Chrome", os.path.join(home_dir, ".config", "google-chrome", "*", "History")),
            ("Google Chrome (Flatpak)", os.path.join(home_dir, ".var", "app", "com.google.Chrome", "config", "google-chrome", "*", "History")),
            ("Chromium", os.path.join(home_dir, ".config", "chromium", "*", "History")),
            ("Chromium (Snap)", os.path.join(home_dir, "snap", "chromium", "common", "chromium", "*", "History")),
            ("Chromium (Flatpak)", os.path.join(home_dir, ".var", "app", "org.chromium.Chromium", "config", "chromium", "*", "History")),
            ("Brave", os.path.join(home_dir, ".config", "BraveSoftware", "Brave-Browser", "*", "History")),
            ("Brave (Flatpak)", os.path.join(home_dir, ".var", "app", "com.brave.Browser", "config", "BraveSoftware", "Brave-Browser", "*", "History")),
            ("Opera", os.path.join(home_dir, ".config", "opera", "History")),
            ("Opera", os.path.join(home_dir, ".config", "opera", "*", "History")),
            ("Vivaldi", os.path.join(home_dir, ".config", "vivaldi", "*", "History")),
            ("Microsoft Edge", os.path.join(home_dir, ".config", "microsoft-edge", "*", "History")),
        ]
        for browser_label, pat in ch_patterns:
            for db_path in glob.glob(pat):
                if self._harvest_chromium_db(username, browser_label, db_path, cutoff_unix):
                    changed = True

        # 3. GNOME Web (Epiphany)
        ep_patterns = [
            ("GNOME Web", os.path.join(home_dir, ".local", "share", "epiphany", "epiphany-history.db")),
            ("GNOME Web (Flatpak)", os.path.join(home_dir, ".var", "app", "org.gnome.Epiphany", "data", "epiphany", "epiphany-history.db")),
        ]
        for browser_label, pat in ep_patterns:
            for db_path in glob.glob(pat):
                if self._harvest_epiphany_db(username, browser_label, db_path, cutoff_unix):
                    changed = True

        return changed

    def _harvest_firefox_db(self, username: str, browser_label: str, db_path: str, cutoff_unix: float) -> bool:
        cutoff_us = int(cutoff_unix * 1_000_000)
        tmp_dir = tempfile.mkdtemp(prefix="opiekun_ff_")
        changed = False
        try:
            tmp_db = self._copy_sqlite_with_wal(db_path, tmp_dir)
            conn = sqlite3.connect(tmp_db, timeout=2.0)
            cur = conn.cursor()

            # 1. Primary query: visit history excluding embedded iframes (4) and framed links (8) and hidden redirects
            cur.execute(
                """
                SELECT p.url, COALESCE(p.title, ''), v.visit_date
                FROM moz_historyvisits v
                JOIN moz_places p ON v.place_id = p.id
                WHERE v.visit_date >= ?
                  AND COALESCE(p.hidden, 0) = 0
                  AND COALESCE(v.visit_type, 1) NOT IN (4, 8)
                ORDER BY v.visit_date DESC
                LIMIT 500
                """,
                (cutoff_us,),
            )
            rows = cur.fetchall()

            # 2. Secondary query: moz_places with last_visit_date (catches places even if historyvisits wasn't joined)
            cur.execute(
                """
                SELECT url, COALESCE(title, ''), last_visit_date
                FROM moz_places
                WHERE last_visit_date >= ?
                  AND COALESCE(hidden, 0) = 0
                ORDER BY last_visit_date DESC
                LIMIT 300
                """,
                (cutoff_us,),
            )
            place_rows = cur.fetchall()
            conn.close()

            for url, title, visit_date_us in rows:
                if visit_date_us:
                    unix_ts = float(visit_date_us) / 1_000_000.0
                    if self._ingest_browser_visit(username, browser_label, url, title, unix_ts):
                        changed = True

            for url, title, last_visit_us in place_rows:
                if last_visit_us:
                    unix_ts = float(last_visit_us) / 1_000_000.0
                    if self._ingest_browser_visit(username, browser_label, url, title, unix_ts):
                        changed = True
        except Exception:
            pass
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return changed

    def _harvest_firefox_sessionstore(self, username: str, browser_label: str, profile_dir: str, cutoff_unix: float) -> bool:
        """
        Reads Firefox's live sessionstore files (sessionstore-backups/recovery.jsonlz4, recovery.baklz4,
        previous.jsonlz4, sessionstore.jsonlz4) to capture open and recently closed tabs and their
        back/forward navigation entries (product pages, subpages, titles) in real time.
        """
        candidates = [
            os.path.join(profile_dir, "sessionstore-backups", "recovery.jsonlz4"),
            os.path.join(profile_dir, "sessionstore-backups", "recovery.baklz4"),
            os.path.join(profile_dir, "sessionstore.jsonlz4"),
            os.path.join(profile_dir, "sessionstore-backups", "previous.jsonlz4"),
        ]
        changed = False
        for path in candidates:
            if not os.path.isfile(path):
                continue
            try:
                mtime = os.path.getmtime(path)
                if mtime < cutoff_unix:
                    continue
                with open(path, "rb") as f:
                    raw = f.read()
                dec = decompress_mozlz4(raw)
                sess = json.loads(dec.decode("utf-8", errors="ignore"))

                windows = list(sess.get("windows", [])) + list(sess.get("_closedWindows", []))
                for win in windows:
                    if not isinstance(win, dict):
                        continue
                    tabs = list(win.get("tabs", []))
                    for ct in win.get("_closedTabs", []):
                        if isinstance(ct, dict):
                            tabs.append(ct.get("state", ct))

                    for tab in tabs:
                        if not isinstance(tab, dict):
                            continue
                        last_acc_ms = tab.get("lastAccessed", 0)
                        tab_ts = (float(last_acc_ms) / 1000.0) if last_acc_ms else mtime
                        if tab_ts < cutoff_unix or tab_ts > time.time() + 60:
                            tab_ts = mtime

                        entries = tab.get("entries", [])
                        if not isinstance(entries, list):
                            continue
                        total_e = len(entries)
                        for idx, ent in enumerate(entries):
                            if not isinstance(ent, dict):
                                continue
                            url = ent.get("url", "")
                            title = ent.get("title", "")
                            # Offset earlier entries in the tab history slightly so chronological order is preserved
                            entry_ts = tab_ts - max(0, (total_e - 1 - idx))
                            if self._ingest_browser_visit(username, browser_label, url, title, entry_ts):
                                changed = True
            except Exception:
                continue
        return changed

    def _harvest_chromium_db(self, username: str, browser_label: str, db_path: str, cutoff_unix: float) -> bool:
        webkit_epoch_offset = 11644473600
        cutoff_webkit = int((cutoff_unix + webkit_epoch_offset) * 1_000_000)
        tmp_dir = tempfile.mkdtemp(prefix="opiekun_ch_")
        changed = False
        try:
            tmp_db = self._copy_sqlite_with_wal(db_path, tmp_dir)
            conn = sqlite3.connect(tmp_db, timeout=2.0)
            cur = conn.cursor()
            cur.execute(
                """
                SELECT u.url, COALESCE(u.title, ''), v.visit_time
                FROM visits v
                JOIN urls u ON v.url = u.id
                WHERE v.visit_time >= ?
                  AND COALESCE(u.hidden, 0) = 0
                ORDER BY v.visit_time DESC
                LIMIT 500
                """,
                (cutoff_webkit,),
            )
            rows = cur.fetchall()
            conn.close()
            for url, title, visit_webkit in rows:
                unix_ts = (float(visit_webkit) / 1_000_000.0) - webkit_epoch_offset
                if self._ingest_browser_visit(username, browser_label, url, title, unix_ts):
                    changed = True
        except Exception:
            pass
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return changed

    def _harvest_epiphany_db(self, username: str, browser_label: str, db_path: str, cutoff_unix: float) -> bool:
        tmp_dir = tempfile.mkdtemp(prefix="opiekun_ep_")
        changed = False
        try:
            tmp_db = self._copy_sqlite_with_wal(db_path, tmp_dir)
            conn = sqlite3.connect(tmp_db, timeout=2.0)
            cur = conn.cursor()
            cur.execute(
                """
                SELECT u.url, COALESCE(u.title, ''), v.timestamp
                FROM visits v
                JOIN urls u ON v.url = u.id
                WHERE v.timestamp >= ?
                ORDER BY v.timestamp DESC
                LIMIT 400
                """,
                (int(cutoff_unix),),
            )
            rows = cur.fetchall()
            conn.close()
            for url, title, ts in rows:
                if self._ingest_browser_visit(username, browser_label, url, title, float(ts)):
                    changed = True
        except Exception:
            pass
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return changed

    def _ingest_browser_visit(
        self,
        username: str,
        browser_label: str,
        url: str,
        title: str,
        unix_ts: float,
    ) -> bool:
        if is_noise_url(url):
            return False
        try:
            parsed = urlparse(url)
            raw_host = (parsed.hostname or "").lower()
            domain = normalize_domain(raw_host)
            if not domain or is_noise_domain(domain):
                return False
        except Exception:
            return False

        dt = datetime.fromtimestamp(unix_ts)
        day_str = dt.strftime("%Y-%m-%d")
        time_str = dt.strftime("%H:%M:%S")
        minute_key = dt.strftime("%H:%M")
        sig = f"{browser_label}|{url}|{minute_key}"

        clean_title = humanize_page_title(url, domain, title)
        raw_title_clean = (title or "").strip()

        with self._lock:
            bucket = self._get_day_bucket(username, day_str)
            if unix_ts <= float(bucket.get("web_cleared_until_ts", 0)):
                return False
            deleted_sigs = bucket.get("deleted_web_sigs", [])
            if sig in deleted_sigs or f"{browser_label}|{url}" in deleted_sigs:
                return False

            # Deduplicate same URL within 10 minutes on the same day, upgrading title if a richer title arrived
            for ex in bucket["web"]:
                if ex.get("url") == url and abs(unix_ts - float(ex.get("timestamp", 0))) < 600:
                    old_t = ex.get("title", "")
                    if raw_title_clean and raw_title_clean != old_t and (
                        not old_t
                        or old_t == domain
                        or old_t.startswith(("Strona główna", "Produkt / Oferta:", "Kategoria:", "Wyszukiwanie:"))
                    ):
                        ex["title"] = clean_title
                        return True
                    return False

            # Also check if this visit is a Web Communicator (e.g. Messenger, WhatsApp Web, Discord Web)
            comm_info = WEB_COMMUNICATOR_DOMAINS.get(raw_host) or WEB_COMMUNICATOR_DOMAINS.get(domain)
            if comm_info:
                app_id, disp_name = comm_info
                apps = bucket.setdefault("apps", {})
                if app_id not in apps:
                    apps[app_id] = {
                        "id": app_id,
                        "name": disp_name,
                        "category": "Komunikator",
                        "binary": domain,
                        "duration_seconds": 60.0,
                        "first_seen": time_str,
                        "last_seen": time_str,
                    }

            entry = {
                "id": f"w_{int(unix_ts)}_{uuid.uuid4().hex[:6]}",
                "sig": sig,
                "time": time_str,
                "timestamp": int(unix_ts),
                "browser": browser_label,
                "domain": domain,
                "url": url,
                "title": clean_title,
                "visit_count": 1,
            }
            bucket["web"].append(entry)
            bucket["web"].sort(key=lambda x: x.get("timestamp", 0), reverse=True)
            if len(bucket["web"]) > 600:
                del bucket["web"][600:]
            return True

    # ------------------------------------------------------------------
    # Query & Deletion API for Parent Panel GUI
    # ------------------------------------------------------------------
    def get_user_activity_days(self, username: str) -> list:
        """Returns sorted list of dates (newest first) available for `username`, always including today."""
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            self.data = self.load_activity()
            days_dict = self.data.get("users", {}).get(username, {}).get("days", {})
            all_days = set(days_dict.keys())
            all_days.add(today)
            return sorted(list(all_days), reverse=True)

    def get_user_day_activity(self, username: str, day_str: str = "") -> dict:
        """
        Syncs latest browser history on demand and returns the day's communicators/browsers/games and web history.
        """
        if not day_str:
            day_str = datetime.now().strftime("%Y-%m-%d")
        try:
            if self.sync_user_browser_history(username):
                self.save_activity()
        except Exception:
            pass

        with self._lock:
            self.data = self.load_activity()
            days_list = self.get_user_activity_days(username)
            bucket = self.data.get("users", {}).get(username, {}).get("days", {}).get(day_str, {})

            apps_map = bucket.get("apps", {})
            apps_list = []
            for app_id, rec in apps_map.items():
                cat = rec.get("category", "")
                if cat not in ALLOWED_APP_CATEGORIES:
                    continue
                apps_list.append({
                    "id": app_id,
                    "name": rec.get("name", app_id),
                    "category": cat,
                    "binary": rec.get("binary", ""),
                    "duration_seconds": int(rec.get("duration_seconds", 0)),
                    "first_seen": rec.get("first_seen", ""),
                    "last_seen": rec.get("last_seen", ""),
                })
            # Sort communicators first, then browsers/games by longest duration
            apps_list.sort(
                key=lambda x: (0 if x["category"] == "Komunikator" else 1, -x["duration_seconds"], x["name"].lower())
            )

            web_list = list(bucket.get("web", []))
            web_list.sort(key=lambda x: (x.get("timestamp", 0), x.get("time", "")), reverse=True)

            return {
                "username": username,
                "date": day_str,
                "available_days": days_list,
                "apps": apps_list,
                "web": web_list,
            }

    def delete_activity_items(
        self,
        username: str,
        day_str: str,
        target: str,
        item_ids: list | None = None,
    ) -> tuple[bool, str]:
        """
        Deletes activity records for `username` on `day_str` (single item or bulk).
        Supported `target` values:
          - "apps_selected": remove specific app IDs in `item_ids` from `day_str`
          - "apps_all": clear all app/communicator records on `day_str`
          - "web_selected": remove specific web visit IDs in `item_ids` from `day_str` (and tombstone their sigs)
          - "web_all": clear all web history records on `day_str` (and set `web_cleared_until_ts`)
          - "day_all": clear both apps and web on `day_str`
          - "all_days": clear all recorded days for `username`
        """
        item_set = set(item_ids or [])
        with self._lock:
            self.data = self.load_activity()
            u_dict = self.data.setdefault("users", {}).setdefault(username, {})
            days_dict = u_dict.setdefault("days", {})

            if target == "all_days":
                now_ts = int(time.time())
                for d_key, b in days_dict.items():
                    b["apps"] = {}
                    b["web"] = []
                    b["web_cleared_until_ts"] = now_ts
                self.save_activity()
                return True, f"Wyczyszczono całą historię aktywności użytkownika '{username}'."

            bucket = self._get_day_bucket(username, day_str)

            if target == "apps_selected":
                apps = bucket.get("apps", {})
                removed = 0
                for aid in list(apps.keys()):
                    if aid in item_set:
                        del apps[aid]
                        removed += 1
                self.save_activity()
                return True, f"Usunięto wybrane pozycje ({removed}) z listy aktywności."

            if target == "apps_all":
                bucket["apps"] = {}
                self.save_activity()
                return True, f"Wyczyszczono listę komunikatorów i aplikacji z dnia {day_str}."

            if target == "web_selected":
                web_list = bucket.get("web", [])
                del_sigs = set(bucket.setdefault("deleted_web_sigs", []))
                new_web = []
                removed = 0
                for w in web_list:
                    if w.get("id") in item_set:
                        if w.get("sig"):
                            del_sigs.add(w["sig"])
                        if w.get("browser") and w.get("url"):
                            del_sigs.add(f"{w['browser']}|{w['url']}")
                        removed += 1
                    else:
                        new_web.append(w)
                bucket["web"] = new_web
                bucket["deleted_web_sigs"] = list(del_sigs)[-1000:]
                self.save_activity()
                return True, f"Usunięto wybrane wpisy historii stron ({removed})."

            if target == "web_all":
                del_sigs = set(bucket.setdefault("deleted_web_sigs", []))
                max_ts = int(bucket.get("web_cleared_until_ts", 0))
                for w in bucket.get("web", []):
                    if w.get("sig"):
                        del_sigs.add(w["sig"])
                    if w.get("browser") and w.get("url"):
                        del_sigs.add(f"{w['browser']}|{w['url']}")
                    max_ts = max(max_ts, int(w.get("timestamp", 0)))
                bucket["web"] = []
                bucket["deleted_web_sigs"] = list(del_sigs)[-1000:]
                bucket["web_cleared_until_ts"] = max(max_ts, int(time.time()))
                self.save_activity()
                return True, f"Wyczyszczono historię przeglądanych stron z dnia {day_str}."

            if target == "day_all":
                del_sigs = set(bucket.setdefault("deleted_web_sigs", []))
                max_ts = int(bucket.get("web_cleared_until_ts", 0))
                for w in bucket.get("web", []):
                    if w.get("sig"):
                        del_sigs.add(w["sig"])
                    if w.get("browser") and w.get("url"):
                        del_sigs.add(f"{w['browser']}|{w['url']}")
                    max_ts = max(max_ts, int(w.get("timestamp", 0)))
                bucket["apps"] = {}
                bucket["web"] = []
                bucket["deleted_web_sigs"] = list(del_sigs)[-1000:]
                bucket["web_cleared_until_ts"] = max(max_ts, int(time.time()))
                self.save_activity()
                return True, f"Usunięto wszystkie zapisy aktywności z dnia {day_str}."

        return False, "Nieznana operacja usuwania aktywności."
