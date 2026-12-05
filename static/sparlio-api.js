/**
 * Sparlio API helper — same-origin on Render (mobile-safe).
 * Never calls localhost from a public host. Relative `/api/...` by default.
 *
 * Optional split-deploy override:
 *   window.SPARLIO_API_BASE = "https://your-service.onrender.com";
 *   or <meta name="sparlio-api-base" content="https://...">
 */
(function (global) {
  "use strict";

  var _ready = null;

  function trimSlash(s) {
    return String(s || "").replace(/\/+$/, "");
  }

  function isLocalHostName(host) {
    var h = String(host || "").toLowerCase();
    return h === "localhost" || h === "127.0.0.1" || h === "0.0.0.0" || h === "::1";
  }

  function isForbiddenBase(base) {
    var b = String(base || "").toLowerCase();
    if (!b) return false;
    return (
      b.indexOf("localhost") >= 0 ||
      b.indexOf("127.0.0.1") >= 0 ||
      b.indexOf("0.0.0.0") >= 0 ||
      b.indexOf("://[::1]") >= 0
    );
  }

  function pageIsPublicHttps() {
    try {
      var loc = global.location;
      if (!loc) return false;
      if (String(loc.protocol || "").toLowerCase() !== "https:") return false;
      return !isLocalHostName(loc.hostname);
    } catch (_) {
      return false;
    }
  }

  function sanitizeBase(base) {
    var b = trimSlash(base);
    if (!b) return "";
    // Never let a public https page talk to localhost (mobile would hang / fail).
    if (pageIsPublicHttps() && isForbiddenBase(b)) return "";
    if (isForbiddenBase(b) && pageIsPublicHttps()) return "";
    return b;
  }

  function currentBase() {
    if (typeof global.SPARLIO_API_BASE === "string") {
      return sanitizeBase(global.SPARLIO_API_BASE);
    }
    try {
      var meta = document.querySelector('meta[name="sparlio-api-base"]');
      if (meta && meta.content) return sanitizeBase(meta.content);
    } catch (_) {}
    return "";
  }

  function url(path) {
    var base = currentBase();
    var p = String(path || "");
    if (!p) return base || "/";
    if (/^https?:\/\//i.test(p)) {
      // Block accidental localhost absolute URLs on production pages
      if (pageIsPublicHttps() && isForbiddenBase(p)) {
        try {
          return new URL(p).pathname + (new URL(p).search || "");
        } catch (_) {
          return "/api/chat";
        }
      }
      return p;
    }
    if (p.charAt(0) !== "/") p = "/" + p;
    return base + p;
  }

  async function ensureConfig() {
    if (_ready) return _ready;
    _ready = (async function () {
      // On the live Render host, always prefer same-origin relative paths.
      try {
        var host = String((global.location && global.location.hostname) || "").toLowerCase();
        if (host.indexOf("onrender.com") >= 0) {
          global.SPARLIO_API_BASE = "";
          return { apiBase: "", geminiConfigured: null, chatPath: "/api/chat" };
        }
      } catch (_) {}

      if (typeof global.SPARLIO_API_BASE === "string" && sanitizeBase(global.SPARLIO_API_BASE)) {
        return { apiBase: sanitizeBase(global.SPARLIO_API_BASE) };
      }
      try {
        var res = await fetch(url("/api/public-config"), { credentials: "same-origin" });
        if (!res.ok) return { apiBase: currentBase() };
        var data = await res.json();
        var next = data && typeof data.apiBase === "string" ? sanitizeBase(data.apiBase) : "";
        global.SPARLIO_API_BASE = next;
        return data || { apiBase: next };
      } catch (_) {
        return { apiBase: currentBase() };
      }
    })();
    return _ready;
  }

  async function apiFetch(path, options) {
    await ensureConfig();
    var opts = options || {};
    // Default JSON-friendly fetch for API routes
    if (!opts.credentials) opts.credentials = "same-origin";
    return fetch(url(path), opts);
  }

  global.SparlioApi = {
    url: url,
    fetch: apiFetch,
    ensureConfig: ensureConfig,
    getBase: currentBase,
  };
})(typeof window !== "undefined" ? window : globalThis);
