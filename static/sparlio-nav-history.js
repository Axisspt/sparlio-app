/**
 * Sparlio smart back-navigation for Help & Contact.
 * Remembers the page that opened help.html; Zurück / browser stack returns there.
 */
(function () {
  const KEY = "sparlio_help_return";

  function isHelpUrl(href) {
    if (!href) return false;
    try {
      const u = new URL(href, location.href);
      if (/\/help\.html$/i.test(u.pathname)) return true;
      if ((u.searchParams.get("tab") || "").toLowerCase() === "help") return true;
      return false;
    } catch (_) {
      return /help\.html|[?&]tab=help\b/i.test(String(href));
    }
  }

  function isHelpNavEl(el) {
    if (!el) return false;
    if (el.id === "sparlio-help-btn" || el.id === "sp-nav-help") return true;
    if ((el.getAttribute("data-spa-nav") || "").toLowerCase() === "help") return true;
    return isHelpUrl(el.getAttribute("href") || "");
  }

  function currentAppTab() {
    try {
      const active = document.querySelector(".app-view:not(.hidden)");
      if (active && active.id && active.id.indexOf("view-") === 0) {
        return String(active.id.slice(5) || "").toLowerCase();
      }
    } catch (_) {}
    try {
      return (new URLSearchParams(location.search || "").get("tab") || "").toLowerCase();
    } catch (_) {
      return "";
    }
  }

  function rememberHere() {
    try {
      const tab = currentAppTab();
      if (
        isHelpUrl(location.href) ||
        /help\.html/i.test(location.pathname || "") ||
        tab === "help" ||
        tab === "about"
      ) {
        return;
      }
      // Persist the real app page (bottom-nav tabs often leave URL as "/").
      if (tab && document.getElementById("view-" + tab)) {
        const url = new URL(location.href);
        if (tab === "start") url.searchParams.delete("tab");
        else url.searchParams.set("tab", tab);
        sessionStorage.setItem(KEY, url.origin + url.pathname + url.search + url.hash);
        return;
      }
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

  function spaTabFromReturn(url) {
    try {
      const u = new URL(url, location.origin);
      if (u.origin !== location.origin) return null;
      if (/\/help\.html$/i.test(u.pathname) || /\/about\.html$/i.test(u.pathname)) return null;
      const tab = (u.searchParams.get("tab") || "start").toLowerCase();
      if (tab === "list") return "liste";
      if (tab === "help" || tab === "about") return null;
      if (!tab || tab === "start" || tab === "home") return "start";
      return tab;
    } catch (_) {
      return null;
    }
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

    // Prefer exact recorded origin (Start/Liste/Märkte/Bestellen/Konto, About, …)
    if (fromStorage) {
      try {
        sessionStorage.removeItem(KEY);
      } catch (_) {}
      const spaTab = spaTabFromReturn(fromStorage);
      if (
        spaTab &&
        window.SparlioSpaNav &&
        typeof window.SparlioSpaNav.go === "function" &&
        document.getElementById("view-liste")
      ) {
        window.SparlioSpaNav.go(spaTab);
        return;
      }
      if (spaTab && typeof window.switchTab === "function" && document.getElementById("view-start")) {
        window.switchTab(spaTab);
        return;
      }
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
      if (t.id === "hc-to-start" || t.hasAttribute("data-sparlio-home")) return;
      if (isHelpNavEl(t)) {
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

  function goStart(e) {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    try {
      sessionStorage.removeItem(KEY);
    } catch (_) {}
    if (window.SparlioSpaNav && typeof window.SparlioSpaNav.go === "function" && document.getElementById("view-liste")) {
      window.SparlioSpaNav.go("start");
      return;
    }
    if (typeof window.switchTab === "function" && document.getElementById("view-start")) {
      window.switchTab("start");
      return;
    }
    location.href = "/";
  }

  function wireHome() {
    const nodes = document.querySelectorAll("#hc-to-start, [data-sparlio-home]");
    nodes.forEach((el) => {
      if (el.__sparlioHomeBound) return;
      el.__sparlioHomeBound = true;
      el.addEventListener("click", goStart);
    });
  }

  function wireHelpNav() {
    wireBack();
    wireHome();
  }

  function boot() {
    seedReturnFromReferrerIfNeeded();
    wireHelpNav();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  window.sparlioRememberHelpReturn = rememberHere;
  window.sparlioSmartBack = smartBack;
  window.sparlioGoStart = goStart;
  window.sparlioWireHelpNav = wireHelpNav;
})();
