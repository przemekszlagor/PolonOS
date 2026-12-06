// PolonOS Opiekun 1.0 - Content Guard Script (URL & Keyword Content Blocker + YouTube SW Self-Healer)
(function() {
  const api = typeof browser !== "undefined" ? browser : chrome;

  function unregisterServiceWorkersAndCaches(callback) {
    try {
      const swPromise = (navigator.serviceWorker && navigator.serviceWorker.getRegistrations)
        ? navigator.serviceWorker.getRegistrations().then(function(regs) {
            return Promise.all((regs || []).map(function(r) { return r.unregister(); }));
          }).catch(function() {})
        : Promise.resolve();

      const cachePromise = (window.caches && window.caches.keys)
        ? window.caches.keys().then(function(keys) {
            return Promise.all((keys || []).map(function(k) { return window.caches.delete(k); }));
          }).catch(function() {})
        : Promise.resolve();

      Promise.all([swPromise, cachePromise]).then(function() {
        if (typeof callback === "function") callback();
      }).catch(function() {
        if (typeof callback === "function") callback();
      });
    } catch (e) {
      if (typeof callback === "function") callback();
    }
  }

  function showInlineBlockOverlay(redirectUrl) {
    unregisterServiceWorkersAndCaches();
    if (redirectUrl && redirectUrl.trim().length > 0) {
      let r = redirectUrl.trim();
      if (!r.startsWith("http://") && !r.startsWith("https://")) {
        r = "https://" + r;
      }
      window.location.replace(r);
      return;
    }
    try { window.stop(); } catch (e) {}
    document.documentElement.innerHTML = `<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<title>Strona zablokowana - PolonOS Opiekun</title>
<style>
  body {
    margin: 0; padding: 0;
    background-color: #161821;
    color: #F3F4F6;
    font-family: 'Segoe UI', Roboto, Ubuntu, sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100vh;
    text-align: center;
  }
  .card {
    background-color: #202330;
    border: 2px solid #E11D48;
    border-radius: 14px;
    padding: 42px 54px;
    max-width: 640px;
    box-shadow: 0 12px 35px rgba(0, 0, 0, 0.5);
  }
  .icon { font-size: 58px; margin-bottom: 18px; }
  h1 {
    font-size: 26px;
    color: #F3F4F6;
    margin: 0 0 14px 0;
    line-height: 1.4;
  }
  p {
    font-size: 15px;
    color: #9CA3AF;
    margin: 0;
  }
</style>
</head>
<body>
  <div class="card">
    <div class="icon">🛡️</div>
    <h1>Ta strona internetowa jest zablokowana przez Twojego rodzica</h1>
    <p>PolonOS Opiekun 1.0 – Kontrola Rodzicielska</p>
  </div>
</body>
</html>`;
  }

  function healYouTubeOfflineServiceWorkerIfNeeded() {
    if (sessionStorage.getItem("polonos_yt_sw_checked")) return;
    const host = (window.location.hostname || "").toLowerCase();
    if (!host.includes("youtube.com") && !host.includes("youtu.be")) return;
    sessionStorage.setItem("polonos_yt_sw_checked", "1");

    const titleAndHead = ((document.title || "") + " " + (document.body ? (document.body.textContent || "").slice(0, 1200) : "")).toLowerCase();
    const isStuckOffline = (
      titleAndHead.includes("brak połączenia z internetem") ||
      titleAndHead.includes("połącz się z internetem") ||
      titleAndHead.includes("nie masz połączenia") ||
      titleAndHead.includes("connect to the internet") ||
      titleAndHead.includes("you're offline")
    );

    if (isStuckOffline && !sessionStorage.getItem("polonos_yt_sw_reloaded")) {
      sessionStorage.setItem("polonos_yt_sw_reloaded", "1");
      unregisterServiceWorkersAndCaches(function() {
        window.location.reload();
      });
    }
  }

  function inspectPage(rules) {
    if (!rules || !rules.enabled) {
      return;
    }
    const url = window.location.href || "";
    if (
      url.startsWith("http://127.0.0.1") ||
      url.startsWith("http://localhost") ||
      url.includes("/blocked?reason=")
    ) {
      return;
    }

    if (rules.redirect_url && rules.redirect_url.trim().length > 0) {
      try {
        let r = rules.redirect_url.trim();
        if (!r.startsWith("http://") && !r.startsWith("https://")) {
          r = "https://" + r;
        }
        const rHost = new URL(r).hostname.replace(/^www\./, "").toLowerCase();
        const cHost = window.location.hostname.replace(/^www\./, "").toLowerCase();
        if (rHost && (cHost === rHost || cHost.endsWith("." + rHost))) return;
      } catch (e) {}
    }

    const host = (window.location.hostname || "").toLowerCase().replace(/^www\./, "");
    let uLower = url.toLowerCase();
    try { uLower = decodeURIComponent(uLower); } catch (e) {}

    const sites = Array.isArray(rules.sites) && rules.sites.length ? rules.sites : (rules.blocked_sites || []);
    for (const s of sites) {
      const pat = (s || "").toLowerCase().trim().replace(/^https?:\/\//, "").replace(/^www\./, "").replace(/\/+$/, "");
      if (pat && (host === pat || host.endsWith("." + pat) || uLower.includes(pat))) {
        showInlineBlockOverlay(rules.redirect_url);
        return;
      }
    }

    const keywords = Array.isArray(rules.keywords) && rules.keywords.length ? rules.keywords : (rules.blocked_keywords || []);
    if (keywords.length) {
      const titleText = (document.title || "").toLowerCase();
      const metaDesc = (document.querySelector('meta[name="description"]')?.content || "").toLowerCase();
      const metaKw = (document.querySelector('meta[name="keywords"]')?.content || "").toLowerCase();
      const bodyText = (document.body ? (document.body.innerText || "").slice(0, 30000) : "").toLowerCase();

      const combined = uLower + " " + host + " " + titleText + " " + metaDesc + " " + metaKw + " " + bodyText;
      for (const kw of keywords) {
        const k = (kw || "").toLowerCase().trim();
        if (k && combined.includes(k)) {
          showInlineBlockOverlay(rules.redirect_url);
          return;
        }
      }
    }

    // Not blocked -> heal YouTube if it was stuck in offline Service Worker mode
    healYouTubeOfflineServiceWorkerIfNeeded();
  }

  function runCheck() {
    try {
      api.runtime.sendMessage({ type: "GET_RULES" }, function(rules) {
        inspectPage(rules);
      });
    } catch (e) {
      healYouTubeOfflineServiceWorkerIfNeeded();
    }
  }

  runCheck();
  document.addEventListener("DOMContentLoaded", runCheck);
  window.addEventListener("load", function() {
    runCheck();
    setTimeout(runCheck, 1200);
  });
})();
