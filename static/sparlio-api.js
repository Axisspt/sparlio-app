/**
 * Sparlio API base helper — works locally (same origin) and on Render.
 * Set SPARLIO_API_BASE / PUBLIC_API_BASE_URL on the server, or override:
 *   window.SPARLIO_API_BASE = "https://your-service.onrender.com";
 */
(function (global) {
  "use strict";

  var _ready = null;

  function trimSlash(s) {
    return String(s || "").replace(/\/+$/, "");
  }

  function currentBase() {
    if (typeof global.SPARLIO_API_BASE === "string") {
      return trimSlash(global.SPARLIO_API_BASE);
    }
    try {
      var meta = document.querySelector('meta[name="sparlio-api-base"]');
      if (meta && meta.content) return trimSlash(meta.content);
    } catch (_) {}
    return "";
  }

  function url(path) {
    var base = currentBase();
    var p = String(path || "");
    if (!p) return base || "/";
    if (/^https?:\/\//i.test(p)) return p;
    if (p.charAt(0) !== "/") p = "/" + p;
    return base + p;
  }

  async function ensureConfig() {
    if (_ready) return _ready;
    _ready = (async function () {
      if (typeof global.SPARLIO_API_BASE === "string" && global.SPARLIO_API_BASE.length) {
        return { apiBase: trimSlash(global.SPARLIO_API_BASE) };
      }
      try {
        var res = await fetch(url("/api/public-config"), { credentials: "same-origin" });
        if (!res.ok) return { apiBase: currentBase() };
        var data = await res.json();
        if (data && typeof data.apiBase === "string") {
          global.SPARLIO_API_BASE = trimSlash(data.apiBase);
        }
        return data || { apiBase: currentBase() };
      } catch (_) {
        return { apiBase: currentBase() };
      }
    })();
    return _ready;
  }

  async function apiFetch(path, options) {
    await ensureConfig();
    return fetch(url(path), options || {});
  }

  global.SparlioApi = {
    url: url,
    fetch: apiFetch,
    ensureConfig: ensureConfig,
    getBase: currentBase,
  };
})(typeof window !== "undefined" ? window : globalThis);
