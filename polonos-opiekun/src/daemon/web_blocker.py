"""
Website & Keyword Content Blocker for PolonOS Opiekun 1.0.

Provides multi-layered website and keyword/phrase blocking:
1. Local HTTP Block & Redirect Server on 127.0.0.1:8765 (and 127.0.0.1:80 when available):
   - Serves `/rules` JSON for the built-in browser guard extension (Firefox / Chrome / Chromium / Brave / Edge / Opera / Vivaldi).
   - Serves `/blocked` displaying either:
     a) HTTP 302 redirect to the parent's custom redirect URL (`blocked_redirect_url`), OR
     b) The Polish parental block page with the exact message:
        "Ta strona internetowa jest zablokowana przez Twojego rodzica"
2. Dynamic browser policy synchronization (`URLBlocklist`) active ONLY when a child session is active.
3. Automatic cleanup of legacy `/etc/hosts` blocks and stale YouTube offline Service Worker caches so
   removing blocks immediately restores full access on both child and parent accounts.
4. Live URL, domain & title matcher for `OpiekunCoreManager`.
"""
import os
import glob
import json
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BLOCK_SERVER_PORT = 8765
STATIC_BLOCK_HTML_PATH = "/var/lib/polonos-opiekun/blocked_page.html"
HOSTS_FILE = "/etc/hosts"
HOSTS_BEGIN_MARKERS = (
    "# >>> POLONOS-OPIEKUN-START >>>",
    "# === BEGIN POLONOS OPIEKUN BLOCKED SITES ===",
)
HOSTS_END_MARKERS = (
    "# <<< POLONOS-OPIEKUN-END <<<",
    "# === END POLONOS OPIEKUN BLOCKED SITES ===",
)

CHROMIUM_MANAGED_POLICY_DIRS = [
    "/etc/opt/chrome/policies/managed",
    "/etc/brave/policies/managed",
    "/etc/opt/edge/policies/managed",
    "/etc/vivaldi/policies/managed",
    "/etc/opera/policies/managed",
]
CHROMIUM_BASE_POLICY_DIR = "/etc/chromium/policies/managed"
FIREFOX_POLICY_DIR = "/etc/firefox/policies"


def normalize_site_entry(raw: str) -> str:
    """
    Normalizes a user-entered website address or domain (e.g. 'https://www.tiktok.com/...' -> 'tiktok.com').
    """
    s = (raw or "").strip().lower()
    if not s:
        return ""
    if "://" in s:
        try:
            parsed = urlparse(s)
            s = parsed.hostname or s
        except Exception:
            pass
    else:
        s = s.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if ":" in s:
        s = s.split(":", 1)[0]
    s = s.strip(".")
    if s.startswith("www.") and s.count(".") >= 2:
        s = s[4:]
    return s


def normalize_redirect_url(raw: str) -> str:
    """
    Normalizes the optional parent-configured redirect URL.
    Returns empty string if not set (meaning default block message page should be shown).
    """
    u = (raw or "").strip()
    if not u:
        return ""
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    return u


def build_block_page_html(matched_item: str = "") -> str:
    """
    Returns the HTML page with the exact message requested by the user:
    'Ta strona internetowa jest zablokowana przez Twojego rodzica'
    """
    detail_html = ""
    if matched_item:
        safe_item = (
            matched_item.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )
        detail_html = f'<div class="detail">Zablokowany element: <span>{safe_item}</span></div>'

    return f"""<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Strona zablokowana – PolonOS Opiekun</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px;
    background-color: #121212;
    color: #ffffff;
    font-family: 'Roboto', 'Segoe UI', Ubuntu, sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 100vh;
    text-align: center;
  }}
  .card {{
    background-color: #1e1e1e;
    border: 2px solid #c22e45;
    border-radius: 14px;
    padding: 44px 48px;
    max-width: 680px;
    width: 100%;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.65);
  }}
  .icon {{
    font-size: 56px;
    margin-bottom: 18px;
  }}
  h1 {{
    font-size: 26px;
    font-weight: 700;
    color: #ffffff;
    margin: 0 0 14px 0;
    line-height: 1.35;
  }}
  p {{
    font-size: 15px;
    color: #a1a1aa;
    margin: 0;
  }}
  .detail {{
    margin-top: 18px;
    padding-top: 14px;
    border-top: 1px solid #2d2d2d;
    font-size: 13px;
    color: #a1a1aa;
  }}
  .detail span {{
    color: #f43f5e;
    font-weight: 600;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="icon">🛡️</div>
    <h1>Ta strona internetowa jest zablokowana przez Twojego rodzica</h1>
    <p>PolonOS Opiekun 1.0 – Kontrola Rodzicielska</p>
    {detail_html}
  </div>
</body>
</html>"""


class _BlockRequestHandler(BaseHTTPRequestHandler):
    blocker_ref = None

    def log_message(self, format, *args):
        pass

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")

    def do_OPTIONS(self):
        try:
            self.send_response(200)
            self._send_cors_headers()
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        blocker = self.blocker_ref
        try:
            if self.path.startswith("/rules"):
                payload = blocker.get_active_rules_payload() if blocker else {
                    "enabled": False,
                    "sites": [],
                    "blocked_sites": [],
                    "keywords": [],
                    "blocked_keywords": [],
                    "redirect_url": "",
                    "block_page_url": f"http://127.0.0.1:{BLOCK_SERVER_PORT}/blocked",
                }
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(raw)
                return

            redirect_url = ""
            matched_item = ""
            if "?" in self.path:
                qs = parse_qs(self.path.split("?", 1)[1])
                if "item" in qs and qs["item"]:
                    matched_item = qs["item"][0]

            if blocker:
                rules = blocker.get_active_rules_payload()
                redirect_url = rules.get("redirect_url", "")

            if redirect_url:
                self.send_response(302)
                self.send_header("Location", redirect_url)
                self._send_cors_headers()
                self.end_headers()
                return

            html_bytes = build_block_page_html(matched_item).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bytes)))
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(html_bytes)
        except (BrokenPipeError, ConnectionResetError):
            pass


class WebBlockerManager:
    """
    Manages the local block/redirect HTTP server, browser policy files,
    and active browser tab/URL inspection.
    """

    def __init__(self, core_manager):
        self.core = core_manager
        self._lock = threading.RLock()
        self._active_rules = {
            "enabled": False,
            "username": "",
            "sites": [],
            "blocked_sites": [],
            "keywords": [],
            "blocked_keywords": [],
            "redirect_url": "",
            "block_page_url": f"http://127.0.0.1:{BLOCK_SERVER_PORT}/blocked",
        }
        self._last_policy_tuple = None
        self._server_started = False
        self._ensure_static_html()
        self._cleanup_etc_hosts()
        self._cleanup_legacy_dns_policies()
        self._heal_youtube_service_workers()
        self._start_http_servers()

    def _ensure_static_html(self):
        try:
            os.makedirs(os.path.dirname(STATIC_BLOCK_HTML_PATH), mode=0o755, exist_ok=True)
            os.chmod(os.path.dirname(STATIC_BLOCK_HTML_PATH), 0o755)
            with open(STATIC_BLOCK_HTML_PATH, "w", encoding="utf-8") as f:
                f.write(build_block_page_html(""))
            os.chmod(STATIC_BLOCK_HTML_PATH, 0o644)
        except Exception:
            pass

    def _start_http_servers(self):
        if self._server_started:
            return
        self._server_started = True
        _BlockRequestHandler.blocker_ref = self

        for port in (BLOCK_SERVER_PORT, 80):
            if port == 80 and os.geteuid() != 0:
                continue
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", port), _BlockRequestHandler)
                t = threading.Thread(target=srv.serve_forever, daemon=True)
                t.start()
            except Exception:
                pass

    def get_active_rules_payload(self) -> dict:
        with self._lock:
            return dict(self._active_rules)

    def _is_admin_foreground_session(self) -> bool:
        """
        Checks if an administrator (parent) graphical session is currently the active
        foreground session (`State=active`), so parent browsing is never restricted
        even if a child session is open in the background.
        """
        try:
            ok, sessions = self.core._list_logind_sessions()
            if not ok:
                return False
            for s in sessions:
                if s.get("Closing") == "yes":
                    continue
                if s.get("State") == "active" and s.get("Type") in ("x11", "wayland", "mir"):
                    uname = s.get("Name", "")
                    if uname and self.core.is_admin_user(uname):
                        return True
        except Exception:
            pass
        return False

    def update_from_step(self, online_users: set):
        """
        Updates the currently active web blocking rules strictly for currently online
        non-admin child accounts. Never applies child blocks when only the parent is logged in
        or when the parent session is in the foreground.
        """
        self._cleanup_etc_hosts()

        chosen_user = ""
        chosen_cfg = None

        if not self._is_admin_foreground_session():
            for uname in sorted(online_users):
                if self.core.is_admin_user(uname):
                    continue
                cfg = self.core.get_user_config(uname)
                if cfg.get("web_block_enabled", True):
                    sites = [normalize_site_entry(x) for x in cfg.get("blocked_sites", []) if normalize_site_entry(x)]
                    kws = [str(x).strip().lower() for x in cfg.get("blocked_keywords", []) if str(x).strip()]
                    if sites or kws:
                        chosen_user = uname
                        chosen_cfg = cfg
                        break

        if chosen_cfg:
            sites = sorted(list({normalize_site_entry(x) for x in chosen_cfg.get("blocked_sites", []) if normalize_site_entry(x)}))
            kws = sorted(list({str(x).strip().lower() for x in chosen_cfg.get("blocked_keywords", []) if str(x).strip()}))
            redir = normalize_redirect_url(chosen_cfg.get("blocked_redirect_url", ""))
            new_rules = {
                "enabled": True,
                "username": chosen_user,
                "sites": sites,
                "blocked_sites": sites,
                "keywords": kws,
                "blocked_keywords": kws,
                "redirect_url": redir,
                "block_page_url": f"http://127.0.0.1:{BLOCK_SERVER_PORT}/blocked",
            }
        else:
            new_rules = {
                "enabled": False,
                "username": "",
                "sites": [],
                "blocked_sites": [],
                "keywords": [],
                "blocked_keywords": [],
                "redirect_url": "",
                "block_page_url": f"http://127.0.0.1:{BLOCK_SERVER_PORT}/blocked",
            }

        with self._lock:
            self._active_rules = new_rules

        policy_domains = set()
        if new_rules["enabled"]:
            for s in new_rules["sites"]:
                if s and "." in s:
                    policy_domains.add(s)
                    if s == "youtube.com":
                        policy_domains.update({"m.youtube.com", "music.youtube.com", "youtu.be"})
            for kw in new_rules["keywords"]:
                k_clean = kw.strip().lower()
                if k_clean and " " not in k_clean and "/" not in k_clean:
                    if "." in k_clean:
                        policy_domains.add(k_clean)
                    elif k_clean.isalnum():
                        for tld in ("pl", "com", "eu", "org", "net"):
                            policy_domains.add(f"{k_clean}.{tld}")

        policy_tuple = tuple(sorted(policy_domains))
        if policy_tuple != self._last_policy_tuple:
            prev_tuple = self._last_policy_tuple
            self._last_policy_tuple = policy_tuple
            sites_list = list(policy_tuple)
            self._sync_browser_policies(sites_list)
            if prev_tuple and not any("youtube" in d for d in policy_tuple):
                self._heal_youtube_service_workers()

    def _cleanup_legacy_dns_policies(self):
        """
        Removes legacy DNS-over-HTTPS lock files that could interfere with normal browser DNS resolution.
        """
        if os.geteuid() != 0:
            return
        try:
            ff_pfile = os.path.join(FIREFOX_POLICY_DIR, "policies.json")
            if os.path.exists(ff_pfile):
                with open(ff_pfile, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                if "DNSOverHTTPS" in content and "WebsiteFilter" not in content:
                    os.remove(ff_pfile)
        except Exception:
            pass
        try:
            chromium_pfile = os.path.join(CHROMIUM_BASE_POLICY_DIR, "polonos_opiekun.json")
            if os.path.exists(chromium_pfile):
                os.remove(chromium_pfile)
        except Exception:
            pass

    def _heal_youtube_service_workers(self):
        """
        Cleans stale offline YouTube Service Worker cache directories created when `/etc/hosts`
        previously pointed `youtube.com` to `127.0.0.1`, restoring normal YouTube playback
        without touching user cookies or accounts.
        """
        if os.geteuid() != 0:
            return
        try:
            # 1. Firefox / LibreWolf Service Worker cache for youtube.com
            patterns = [
                "/home/*/.mozilla/firefox/*/storage/default/https+++*youtube*/cache",
                "/home/*/.mozilla/firefox/*/storage/default/https+++*youtu.be*/cache",
                "/root/.mozilla/firefox/*/storage/default/https+++*youtube*/cache",
                "/home/*/.librewolf/*/storage/default/https+++*youtube*/cache",
            ]
            for pat in patterns:
                for p in glob.glob(pat):
                    if os.path.isdir(p):
                        shutil.rmtree(p, ignore_errors=True)

            for sw_file in glob.glob("/home/*/.mozilla/firefox/*/serviceworker.txt") + glob.glob("/root/.mozilla/firefox/*/serviceworker.txt"):
                try:
                    with open(sw_file, "r", encoding="utf-8", errors="ignore") as f:
                        txt = f.read()
                    if "youtube.com" in txt:
                        os.remove(sw_file)
                except Exception:
                    pass
        except Exception:
            pass

    def _sync_browser_policies(self, sites: list[str]):
        """
        Synchronizes system-wide browser policies across Chromium-based browsers
        (Google Chrome, Brave, Microsoft Edge, Vivaldi, Opera).
        When `sites` is empty (no blocks or parent is logged in), removes the policy restriction files.
        """
        if os.geteuid() != 0:
            return
        try:
            url_blocklist = []
            for s in sites:
                if s and s not in ("localhost", "127.0.0.1"):
                    url_blocklist.append(s)
                    url_blocklist.append(f"*.{s}")

            for pdir in CHROMIUM_MANAGED_POLICY_DIRS:
                pfile = os.path.join(pdir, "polonos_opiekun.json")
                if not url_blocklist:
                    if os.path.exists(pfile):
                        try:
                            os.remove(pfile)
                        except Exception:
                            pass
                else:
                    os.makedirs(pdir, mode=0o755, exist_ok=True)
                    managed_payload = {"URLBlocklist": url_blocklist}
                    managed_json = json.dumps(managed_payload, indent=2, ensure_ascii=False) + "\n"
                    tmp_pfile = pfile + ".tmp"
                    with open(tmp_pfile, "w", encoding="utf-8") as f:
                        f.write(managed_json)
                    os.chmod(tmp_pfile, 0o644)
                    os.replace(tmp_pfile, pfile)
        except Exception as e:
            print(f"[PolonOS Opiekun] Błąd aktualizacji polityk przeglądarek: {e}")

    def _cleanup_etc_hosts(self):
        """
        Ensures `/etc/hosts` does not contain any PolonOS Opiekun domain overrides (`127.0.0.1 youtube.com`, etc.),
        preventing global DNS poisoning and YouTube PWA Service Worker offline state across accounts.
        """
        if os.geteuid() != 0 or not os.path.exists(HOSTS_FILE):
            return
        try:
            with open(HOSTS_FILE, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            if not any(m in content for m in HOSTS_BEGIN_MARKERS + HOSTS_END_MARKERS):
                return

            lines = content.splitlines()
            cleaned = []
            inside_block = False
            for line in lines:
                stripped = line.strip()
                if stripped in HOSTS_BEGIN_MARKERS:
                    inside_block = True
                    continue
                if stripped in HOSTS_END_MARKERS:
                    inside_block = False
                    continue
                if not inside_block:
                    cleaned.append(line)

            tmp_hosts = HOSTS_FILE + ".opiekun.tmp"
            with open(tmp_hosts, "w", encoding="utf-8") as f:
                f.write("\n".join(cleaned) + "\n")
            os.chmod(tmp_hosts, 0o644)
            os.replace(tmp_hosts, HOSTS_FILE)

            # Flush system DNS caches after cleaning /etc/hosts
            for cmd in (["resolvectl", "flush-caches"], ["systemd-resolve", "--flush-caches"], ["nscd", "-i", "hosts"]):
                if shutil.which(cmd[0]):
                    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
        except Exception as e:
            print(f"[PolonOS Opiekun] Błąd czyszczenia /etc/hosts: {e}")

    def match_url_or_title(self, username: str, url: str, title: str) -> tuple[bool, str, str]:
        """
        Checks if `url` or `title` matches `username`'s blocked_sites or blocked_keywords.
        Returns `(matched_bool, reason_type, matched_pattern)`.
        """
        cfg = self.core.get_user_config(username)
        if not cfg.get("web_block_enabled", True):
            return False, "", ""
        url_low = (url or "").lower()
        if "127.0.0.1" in url_low or "localhost" in url_low or "/blocked?" in url_low:
            return False, "", ""
        dom_norm = normalize_site_entry(url)
        title_low = (title or "").lower()

        for site in cfg.get("blocked_sites", []):
            s_norm = normalize_site_entry(site)
            if not s_norm:
                continue
            if dom_norm == s_norm or dom_norm.endswith("." + s_norm) or s_norm in url_low:
                return True, "site", s_norm

        for kw in cfg.get("blocked_keywords", []):
            k_low = str(kw).strip().lower()
            if not k_low:
                continue
            if k_low in url_low or k_low in title_low or k_low in dom_norm:
                return True, "keyword", str(kw).strip()

        return False, "", ""

    @staticmethod
    def matches_blocked_site_or_keyword(url: str, domain: str, title: str, blocked_sites: list[str], blocked_keywords: list[str]) -> str | None:
        dom_norm = normalize_site_entry(domain or url)
        url_low = (url or "").lower()
        title_low = (title or "").lower()

        for site in blocked_sites:
            s_norm = normalize_site_entry(site)
            if not s_norm:
                continue
            if dom_norm == s_norm or dom_norm.endswith("." + s_norm) or s_norm in url_low:
                return f"zablokowana strona: {s_norm}"

        for kw in blocked_keywords:
            k_low = kw.strip().lower()
            if not k_low:
                continue
            if k_low in url_low or k_low in title_low or k_low in dom_norm:
                return f"zablokowane wyrażenie: „{kw}”"

        return None
