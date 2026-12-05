/**
 * Additive client error → /api/edge/client-event pipeline.
 * Never throws; rate-limited on the server.
 */
(function (global) {
  "use strict";

  var QUEUE = [];
  var FLUSHING = false;
  var LAST = 0;
  var MAX_QUEUE = 20;

  function apiFetch(path, options) {
    if (global.SparlioApi && typeof global.SparlioApi.fetch === "function") {
      return global.SparlioApi.fetch(path, options);
    }
    return fetch(path, options || {});
  }

  function enqueue(payload) {
    if (!payload || !payload.message) return;
    if (QUEUE.length >= MAX_QUEUE) QUEUE.shift();
    QUEUE.push(payload);
    schedule();
  }

  function schedule() {
    if (FLUSHING) return;
    var now = Date.now();
    var wait = Math.max(0, 1500 - (now - LAST));
    setTimeout(flush, wait);
  }

  async function flush() {
    if (FLUSHING || !QUEUE.length) return;
    FLUSHING = true;
    var batch = QUEUE.splice(0, 5);
    LAST = Date.now();
    try {
      await apiFetch("/api/edge/client-event", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          events: batch,
          page: String((global.location && location.pathname) || ""),
          ua: String((global.navigator && navigator.userAgent) || "").slice(0, 180),
        }),
      });
    } catch (_) {
      // drop on failure — avoid loops
    } finally {
      FLUSHING = false;
      if (QUEUE.length) schedule();
    }
  }

  function capture(kind, message, extra) {
    enqueue({
      kind: kind || "error",
      message: String(message || "unknown").slice(0, 1500),
      meta: extra || {},
      ts: Date.now(),
    });
  }

  function boot() {
    if (global.__spClientErrorsBound) return;
    global.__spClientErrorsBound = true;
    global.addEventListener("error", function (ev) {
      try {
        capture("window.onerror", ev && ev.message ? ev.message : "error", {
          source: ev && ev.filename,
          line: ev && ev.lineno,
          col: ev && ev.colno,
        });
      } catch (_) {}
    });
    global.addEventListener("unhandledrejection", function (ev) {
      try {
        var reason = ev && ev.reason;
        var msg =
          reason && reason.message
            ? reason.message
            : typeof reason === "string"
              ? reason
              : "unhandledrejection";
        capture("unhandledrejection", msg, {});
      } catch (_) {}
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  global.SparlioClientErrors = { capture: capture, flush: flush };
})(typeof window !== "undefined" ? window : globalThis);
