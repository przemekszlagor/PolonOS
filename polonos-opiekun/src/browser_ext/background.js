// PolonOS Opiekun 1.0 - Background Guard Script
let currentRules = {
  enabled: false,
  sites: [],
  blocked_sites: [],
  keywords: [],
  blocked_keywords: [],
  redirect_url: "",
  block_page_url: "http://127.0.0.1:8765/blocked"
};

const api = typeof browser !== "undefined" ? browser : chrome;
const lastTabRedirect = {}; // tabId -> timestamp

function getSitesList(rules) {
  const s1 = Array.isArray(rules.sites) ? rules.sites : [];
  const s2 = Array.isArray(rules.blocked_sites) ? rules.blocked_sites : [];
  return s1.length ? s1 : s2;
}

function getKeywordsList(rules) {
  const k1 = Array.isArray(rules.keywords) ? rules.keywords : [];
  const k2 = Array.isArray(rules.blocked_keywords) ? rules.blocked_keywords : [];
  return k1.length ? k1 : k2;
}

function getRedirectTarget(reason, item, url) {
  if (currentRules.redirect_url && currentRules.redirect_url.trim().length > 0) {
    let r = currentRules.redirect_url.trim();
    if (!r.startsWith("http://") && !r.startsWith("https://")) {
      r = "https://" + r;
    }
    return r;
  }
  const base = currentRules.block_page_url || "http://127.0.0.1:8765/blocked";
  return base + "?reason=" + encodeURIComponent(reason || "") + "&item=" + encodeURIComponent(item || "");
}

function isExemptUrl(url) {
  if (!url) return true;
  const u = url.toLowerCase();
  if (
    u.startsWith("about:") ||
    u.startsWith("chrome:") ||
    u.startsWith("moz-extension:") ||
    u.startsWith("chrome-extension:") ||
    u.startsWith("http://127.0.0.1") ||
    u.startsWith("http://localhost") ||
    u.includes("/blocked?reason=")
  ) {
    return true;
  }
  if (currentRules.redirect_url && currentRules.redirect_url.trim().length > 0) {
    try {
      let r = currentRules.redirect_url.trim();
      if (!r.startsWith("http://") && !r.startsWith("https://")) {
        r = "https://" + r;
      }
      const redirHost = new URL(r).hostname.replace(/^www\./, "").toLowerCase();
      const curHost = new URL(url).hostname.replace(/^www\./, "").toLowerCase();
      if (redirHost && (curHost === redirHost || curHost.endsWith("." + redirHost))) {
        return true;
      }
    } catch (e) {}
  }
  return false;
}

function checkUrlMatch(url) {
  if (!currentRules.enabled || isExemptUrl(url)) return null;
  let uLower = url.toLowerCase();
  try {
    uLower = decodeURIComponent(uLower);
  } catch (e) {}

  let host = "";
  try {
    host = new URL(url).hostname.toLowerCase().replace(/^www\./, "");
  } catch (e) {}

  const sites = getSitesList(currentRules);
  for (const s of sites) {
    const pat = (s || "").toLowerCase().trim().replace(/^https?:\/\//, "").replace(/^www\./, "").replace(/\/+$/, "");
    if (!pat) continue;
    if (host === pat || host.endsWith("." + pat) || uLower.includes(pat)) {
      return { blocked: true, reason: "site", item: s };
    }
  }

  const keywords = getKeywordsList(currentRules);
  for (const kw of keywords) {
    const k = (kw || "").toLowerCase().trim();
    if (!k) continue;
    if (uLower.includes(k) || host.includes(k)) {
      return { blocked: true, reason: "keyword", item: kw };
    }
  }
  return null;
}

function redirectTabSafely(tabId, targetUrl) {
  if (typeof tabId !== "number" || tabId < 0) return;
  const now = Date.now();
  if (now - (lastTabRedirect[tabId] || 0) < 1200) return;
  lastTabRedirect[tabId] = now;
  try {
    api.tabs.update(tabId, { url: targetUrl });
  } catch (e) {}
}

function checkAllOpenTabs() {
  if (!currentRules.enabled || !api.tabs || !api.tabs.query) return;
  try {
    api.tabs.query({}, function(tabs) {
      if (!tabs || !Array.isArray(tabs)) return;
      for (const tab of tabs) {
        if (!tab || !tab.url || isExemptUrl(tab.url)) continue;
        const res = checkUrlMatch(tab.url);
        if (res && res.blocked) {
          redirectTabSafely(tab.id, getRedirectTarget(res.reason, res.item, tab.url));
          continue;
        }
        if (tab.title) {
          const tLower = tab.title.toLowerCase();
          for (const kw of getKeywordsList(currentRules)) {
            const k = (kw || "").toLowerCase().trim();
            if (k && tLower.includes(k)) {
              redirectTabSafely(tab.id, getRedirectTarget("keyword", kw, tab.url));
              break;
            }
          }
        }
      }
    });
  } catch (e) {}
}

async function fetchRules() {
  try {
    const resp = await fetch("http://127.0.0.1:8765/rules", { cache: "no-store" });
    if (resp.ok) {
      const data = await resp.json();
      if (data && typeof data === "object") {
        currentRules = data;
        if (currentRules.enabled) {
          checkAllOpenTabs();
        }
      }
    }
  } catch (e) {}
}

fetchRules();
setInterval(fetchRules, 8000);

if (api.webRequest && api.webRequest.onBeforeRequest) {
  api.webRequest.onBeforeRequest.addListener(
    function(details) {
      if (!currentRules.enabled || details.type !== "main_frame") return {};
      const res = checkUrlMatch(details.url);
      if (res && res.blocked) {
        const target = getRedirectTarget(res.reason, res.item, details.url);
        if (typeof details.tabId === "number" && details.tabId >= 0) {
          redirectTabSafely(details.tabId, target);
          return { cancel: true };
        }
        return { redirectUrl: target };
      }
      return {};
    },
    { urls: ["<all_urls>"], types: ["main_frame"] },
    ["blocking"]
  );
}

if (api.tabs && api.tabs.onUpdated) {
  api.tabs.onUpdated.addListener(function(tabId, changeInfo, tab) {
    const urlToCheck = changeInfo.url || (tab && tab.url);
    if (urlToCheck && !isExemptUrl(urlToCheck)) {
      const res = checkUrlMatch(urlToCheck);
      if (res && res.blocked) {
        redirectTabSafely(tabId, getRedirectTarget(res.reason, res.item, urlToCheck));
        return;
      }
    }
    const titleToCheck = changeInfo.title || (tab && tab.title);
    if (titleToCheck && currentRules.enabled && !isExemptUrl(urlToCheck)) {
      const tLower = titleToCheck.toLowerCase();
      for (const kw of getKeywordsList(currentRules)) {
        const k = (kw || "").toLowerCase().trim();
        if (k && tLower.includes(k)) {
          redirectTabSafely(tabId, getRedirectTarget("keyword", kw, urlToCheck || ""));
          return;
        }
      }
    }
  });
}

api.runtime.onMessage.addListener(function(msg, sender, sendResponse) {
  if (!msg || typeof msg !== "object") return;
  if (msg.type === "GET_RULES") {
    sendResponse(currentRules);
    return true;
  }
  if (msg.type === "BLOCK_TAB" && sender && sender.tab && typeof sender.tab.id === "number") {
    const target = getRedirectTarget(msg.reason || "keyword", msg.item || "", sender.tab.url || "");
    redirectTabSafely(sender.tab.id, target);
  }
});
