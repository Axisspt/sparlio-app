/**
 * Sparlio smart back-navigation for Help & Contact.
 * Remembers the page that opened help.html; Zurück / browser stack returns there.
 */
(function () {
  const KEY = "sparlio_help_return";

  function isHelpUrl(href) {
    if (!href) return false;
    try {
      return /\/help\.html$/i.test(new URL(href, location.href).pathname);
    } catch (_) {
      return /help\.html/i.test(String(href));
    }
  }

  function rememberHere() {
    try {
      if (isHelpUrl(location.href) || /help\.html/i.test(location.pathname || "")) return;
      sessionStorage.setItem(KEY, location.href);
    } catch (_) {}
  }

  function usableReturn(url) {
    if (!url) return null;
    try {
      const u = new URL(url, location.href);
      if (u.origin !== location.origin) return null;
      if (/\/help\.html$/i.test(u.pathname)) return null;
      return u.pathname + u.search + u.hash || "/";
    } catch (_) {
      return null;
    }
  }

  function seedReturnFromReferrerIfNeeded() {
    if (!isHelpUrl(location.href)) return;
    try {
      const existing = sessionStorage.getItem(KEY) || "";
      if (existing && isHelpUrl(existing)) sessionStorage.removeItem(KEY);
      if (!sessionStorage.getItem(KEY)) {
        const ref = usableReturn(document.referrer);
        if (ref) sessionStorage.setItem(KEY, new URL(ref, location.origin).href);
      }
    } catch (_) {}
  }

  function smartBack(e) {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    let saved = "";
    try {
      saved = sessionStorage.getItem(KEY) || "";
    } catch (_) {}

    const fromStorage = usableReturn(saved);
    const fromReferrer = usableReturn(document.referrer);

    // Prefer exact recorded origin (Home, About, legal, etc.)
    if (fromStorage) {
      try {
        sessionStorage.removeItem(KEY);
      } catch (_) {}
      location.href = fromStorage;
      return;
    }
    // Same-origin referrer: keep history stack clean when possible
    if (fromReferrer && window.history.length > 1) {
      history.back();
      return;
    }
    if (fromReferrer) {
      location.href = fromReferrer;
      return;
    }
    if (window.history.length > 1) {
      history.back();
      return;
    }
    location.href = "/";
  }

  // Capture Help navigations from any page that loads this script
  document.addEventListener(
    "click",
    function (e) {
      const t = e.target && e.target.closest && e.target.closest("a, button, [role='link']");
      if (!t) return;
      if (t.id === "hc-back" || t.hasAttribute("data-sparlio-back")) return;
      if (t.id === "sparlio-help-btn" || isHelpUrl(t.getAttribute("href"))) {
        rememberHere();
      }
    },
    true
  );

  function wireBack() {
    const nodes = document.querySelectorAll("#hc-back, [data-sparlio-back]");
    nodes.forEach((el) => {
      if (el.__sparlioBackBound) return;
      el.__sparlioBackBound = true;
      el.addEventListener("click", smartBack);
    });
  }

  function boot() {
    seedReturnFromReferrerIfNeeded();
    wireBack();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  window.sparlioRememberHelpReturn = rememberHere;
  window.sparlioSmartBack = smartBack;
})();
