/**
 * Non-blocking degrade banner when AI providers are offline / misconfigured.
 */
(function (global) {
  "use strict";

  function isEn() {
    try {
      var lang =
        (global.SparlioI18n && SparlioI18n.getLang && SparlioI18n.getLang()) ||
        document.documentElement.lang ||
        "de";
      lang = String(lang || "de").toLowerCase();
      return lang === "en" || lang.indexOf("en") === 0;
    } catch (_) {
      return false;
    }
  }

  function ensureStyle() {
    if (document.getElementById("sp-degrade-style")) return;
    var s = document.createElement("style");
    s.id = "sp-degrade-style";
    s.textContent =
      ".sp-degrade{position:fixed;left:50%;transform:translateX(-50%);top:0;z-index:90;" +
      "max-width:min(34rem,calc(100vw - 1.2rem));margin-top:calc(0.55rem + env(safe-area-inset-top,0px));" +
      "padding:0.55rem 0.85rem;border-radius:12px;border:1px solid #fde68a;background:#fffbeb;" +
      "color:#78350f;font:700 0.72rem/1.35 system-ui,sans-serif;box-shadow:0 8px 22px rgba(120,53,15,.12);" +
      "display:flex;gap:0.65rem;align-items:flex-start}" +
      ".sp-degrade button{border:0;background:transparent;color:#92400e;font:800 0.72rem system-ui;" +
      "cursor:pointer;margin-left:auto;padding:0.1rem 0.25rem}";
    document.head.appendChild(s);
  }

  function show(text) {
    if (document.getElementById("sp-degrade")) return;
    ensureStyle();
    var el = document.createElement("div");
    el.id = "sp-degrade";
    el.className = "sp-degrade";
    el.setAttribute("role", "status");
    var msg = document.createElement("div");
    msg.textContent = text;
    var x = document.createElement("button");
    x.type = "button";
    x.setAttribute("aria-label", "Dismiss");
    x.textContent = "×";
    x.addEventListener("click", function () {
      try {
        el.remove();
      } catch (_) {}
      try {
        sessionStorage.setItem("sp-degrade-dismissed", "1");
      } catch (_) {}
    });
    el.appendChild(msg);
    el.appendChild(x);
    document.body.appendChild(el);
  }

  async function check() {
    try {
      if (sessionStorage.getItem("sp-degrade-dismissed") === "1") return;
    } catch (_) {}
    try {
      var cfg = null;
      if (global.SparlioApi && SparlioApi.ensureConfig) {
        cfg = await SparlioApi.ensureConfig();
      }
      var providersOk = cfg && (cfg.providersConfigured === true || cfg.geminiConfigured === true);
      if (providersOk) return;

      var healthPath =
        global.SparlioApi && SparlioApi.url ? SparlioApi.url("/health") : "/health";
      var res = await fetch(healthPath, { credentials: "same-origin" });
      var data = await res.json().catch(function () {
        return {};
      });
      var slots = data.providers || {};
      var any = Object.keys(slots).some(function (k) {
        return !!slots[k];
      });
      if (any || data.gemini_configured) return;

      show(
        isEn()
          ? "AI providers are offline on this deploy — replies may be limited until keys are set."
          : "KI-Provider sind auf diesem Deploy offline — Antworten können eingeschränkt sein."
      );
    } catch (_) {}
  }

  function boot() {
    setTimeout(check, 900);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})(typeof window !== "undefined" ? window : globalThis);
