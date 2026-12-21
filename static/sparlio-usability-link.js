/**
 * Opens the existing usability sheet when the page is reached from
 * /usability or /?usability=1. Normal visits stay unchanged.
 */
(function (global) {
  "use strict";

  function wantsUsability() {
    try {
      var path = String((global.location && location.pathname) || "").replace(/\/+$/, "") || "/";
      if (path === "/usability") return true;
      var params = new URLSearchParams((global.location && location.search) || "");
      return params.get("usability") === "1";
    } catch (_) {
      return false;
    }
  }

  function openWhenReady(attempt) {
    if (!wantsUsability()) return;
    if (global.SparlioUsability && typeof global.SparlioUsability.open === "function") {
      global.SparlioUsability.open();
      return;
    }
    if (attempt >= 40) return;
    global.setTimeout(function () {
      openWhenReady(attempt + 1);
    }, 50);
  }

  function boot() {
    openWhenReady(0);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})(typeof window !== "undefined" ? window : globalThis);
