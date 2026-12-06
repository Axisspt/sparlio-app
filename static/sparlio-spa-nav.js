/**
 * Instant List / About / Help switching on the main app shell (index.html).
 * Keeps DOM (and Help AI chat state) alive via show/hide — no full reload.
 * Does not touch /api/chat, env, or credentials.
 */
(function (global) {
  "use strict";

  var cache = { about: null, help: null };
  /* bump to invalidate in-memory About HTML after style/content edits */
  var ABOUT_CACHE_VER = "about-pad3";
  var HELP_CACHE_VER = "help-home-cta1";
  var loading = { about: false, help: false };
  var helpBooted = false;

  function qs(sel, root) {
    return (root || document).querySelector(sel);
  }

  function isIndexShell() {
    return !!document.getElementById("view-liste") && typeof global.switchTab === "function";
  }

  function setTopNavActive(tab) {
    var homeTabs = { start: 1, liste: 1, maerkte: 1, bestellen: 1, fachmaerkte: 1, konto: 1 };
    document.querySelectorAll(".sp-site-header .sp-nav-link").forEach(function (a) {
      var href = (a.getAttribute("href") || "").toLowerCase();
      var spa = (a.getAttribute("data-spa-nav") || "").toLowerCase();
      var id = a.id || "";
      var isHome = spa === "start" || id === "sp-nav-home";
      var on =
        (!!homeTabs[tab] && isHome) ||
        (tab === "about" && (href.indexOf("about") >= 0 || id === "sp-nav-about")) ||
        (tab === "help" && (href.indexOf("help") >= 0 || id === "sp-nav-help"));
      a.classList.toggle("is-active", on);
      if (on) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
  }

  function pushTab(tab) {
    try {
      var url = new URL(global.location.href);
      if (tab === "liste") url.searchParams.set("tab", "liste");
      else if (tab === "about") url.searchParams.set("tab", "about");
      else if (tab === "help") url.searchParams.set("tab", "help");
      else if (tab === "start") url.searchParams.delete("tab");
      else url.searchParams.delete("tab");
      if (tab === "help" && String(global.location.hash || "").indexOf("sparlio-ai") < 0) {
        /* keep hash if already set */
      }
      global.history.pushState({ sparlioTab: tab }, "", url.pathname + url.search + url.hash);
    } catch (_) {}
  }

  function extractAbout(html) {
    var doc = new DOMParser().parseFromString(html, "text/html");
    ensureAboutStyles(doc);
    var box = doc.querySelector(".container");
    return box ? box.innerHTML : "";
  }

  function extractHelp(html) {
    var doc = new DOMParser().parseFromString(html, "text/html");
    var box = doc.querySelector(".hc-container");
    return box ? box.innerHTML : "";
  }

  function ensureAboutStyles(doc) {
    var styles = doc.querySelectorAll("style");
    if (!styles.length) return;
    var combined = "";
    styles.forEach(function (s) { combined += s.textContent || ""; });
    if (!combined.trim()) return;
    /* Scope page rules only — never rewrite class names like .acc-body */
    var css =
      combined
        .replace(/\bhtml\s*,\s*body\b/g, "#view-about")
        .replace(/(^|[{},;\s])body(\s*[{,])/g, "$1#view-about$2")
        .replace(/(^|[{},;\s])html(\s*[{,])/g, "$1#view-about$2") +
      "\n#view-about .container{max-width:100%;padding:12px 16px 24px;}\n" +
      "#view-about .acc-body{padding:18px 20px 20px;line-height:1.7;}\n" +
      "#view-about details.acc-item summary{padding:14px 18px;}\n" +
      "#view-about .step-item{padding:16px 18px;}\n" +
      "#view-about .card{padding:26px 24px;}\n";
    var tag = document.getElementById("spa-about-css");
    if (!tag) {
      tag = document.createElement("style");
      tag.id = "spa-about-css";
      document.head.appendChild(tag);
    }
    tag.textContent = css;
  }

  function wireAboutToggles(root) {
    if (!root) return;
    root.querySelectorAll(".toggle-all-btn").forEach(function (btn) {
      if (btn.dataset.spaWired === "1") return;
      btn.dataset.spaWired = "1";
      btn.addEventListener("click", function () {
        var list = document.getElementById(btn.dataset.target);
        if (!list) return;
        var items = Array.prototype.slice.call(list.querySelectorAll("details"));
        var shouldOpen = items.some(function (d) { return !d.open; });
        items.forEach(function (d) { d.open = shouldOpen; });
        btn.textContent = shouldOpen ? "Alle schließen" : "Alle öffnen";
        btn.setAttribute("aria-expanded", String(shouldOpen));
      });
    });
  }

  function ensureHelpAssets() {
    return new Promise(function (resolve) {
      var need = [];
      if (!document.querySelector('link[href*="help-center.css"]')) {
        var l = document.createElement("link");
        l.rel = "stylesheet";
        l.href = "/static/help-center.css?v=hc8";
        document.head.appendChild(l);
      }
      if (!document.querySelector('script[src*="help-i18n.js"]')) {
        need.push("/static/help-i18n.js?v=hi2");
      }
      if (!document.querySelector('script[src*="help-center.js"]')) {
        need.push("/static/help-center.js?v=hc11");
      }
      if (!need.length) {
        resolve();
        return;
      }
      var left = need.length;
      need.forEach(function (src) {
        var s = document.createElement("script");
        s.src = src;
        s.defer = true;
        s.onload = s.onerror = function () {
          left -= 1;
          if (left <= 0) resolve();
        };
        document.body.appendChild(s);
      });
    });
  }

  async function ensurePanel(tab) {
    var hostId = tab === "about" ? "view-about" : tab === "help" ? "view-help" : null;
    if (!hostId) return;
    var host = document.getElementById(hostId);
    if (!host) return;

    var cacheToken = tab === "about" ? ABOUT_CACHE_VER : HELP_CACHE_VER;
    if (cache[tab] === cacheToken) return;

    if (loading[tab]) {
      while (loading[tab]) await new Promise(function (r) { setTimeout(r, 40); });
      return;
    }
    loading[tab] = true;
    try {
      var url = tab === "about" ? "/about.html?v=" + encodeURIComponent(ABOUT_CACHE_VER) : "/help.html";
      var res = await fetch(url, { credentials: "same-origin" });
      var html = await res.text();
      var inner = tab === "about" ? extractAbout(html) : extractHelp(html);
      var wrap = host.querySelector("[data-spa-panel]");
      if (!wrap) {
        wrap = document.createElement("div");
        wrap.setAttribute("data-spa-panel", tab);
        wrap.className = tab === "about" ? "spa-about-panel" : "spa-help-panel hc-container";
        host.appendChild(wrap);
      }
      wrap.innerHTML = inner || "<p>Inhalt nicht geladen.</p>";
      cache[tab] = cacheToken;
      if (tab === "about") wireAboutToggles(wrap);
      if (tab === "help") {
        await ensureHelpAssets();
        await new Promise(function (r) { setTimeout(r, 30); });
        if (!helpBooted && global.SparlioHelpCenter && typeof global.SparlioHelpCenter.boot === "function") {
          global.SparlioHelpCenter.boot();
          helpBooted = true;
        } else if (!helpBooted && typeof global.SparlioHelpCenterBoot === "function") {
          global.SparlioHelpCenterBoot();
          helpBooted = true;
        }
        if (typeof global.sparlioWireHelpNav === "function") {
          try { global.sparlioWireHelpNav(); } catch (_) {}
        }
      }
    } catch (err) {
      console.warn("[sparlio-spa]", err);
    } finally {
      loading[tab] = false;
    }
  }

  async function go(tab, opts) {
    opts = opts || {};
    if (!isIndexShell()) {
      if (tab === "start") global.location.href = "/";
      else if (tab === "liste") global.location.href = "/?tab=liste";
      else if (tab === "about") global.location.href = "/about.html";
      else if (tab === "help") global.location.href = "/help.html" + (opts.hash || "");
      return;
    }
    if (tab === "about" || tab === "help") await ensurePanel(tab);
    if (typeof global.switchTab === "function") global.switchTab(tab);
    setTopNavActive(tab);
    if (!opts.replace) pushTab(tab);
    if (typeof global.sparlioTextSizeRefresh === "function") {
      try { global.sparlioTextSizeRefresh(); } catch (_) {}
    }
    if (tab === "help" && opts.hash) {
      try { global.location.hash = opts.hash; } catch (_) {}
    }
  }

  function onNavClick(e) {
    var a = e.target && e.target.closest ? e.target.closest("a.sp-nav-link, a[data-spa-nav]") : null;
    if (!a || !isIndexShell()) return;
    var href = (a.getAttribute("href") || "").toLowerCase();
    var tab = a.getAttribute("data-spa-nav");
    if (!tab) {
      if (href.indexOf("about") >= 0) tab = "about";
      else if (href.indexOf("help") >= 0) tab = "help";
      else if (a.id === "sp-nav-home" || href === "/" || href.indexOf("tab=start") >= 0) tab = "start";
      else if (href.indexOf("tab=liste") >= 0) tab = "liste";
    }
    if (!tab) return;
    e.preventDefault();
    var hash = "";
    if (tab === "help" && href.indexOf("#") >= 0) {
      hash = href.split("#")[1] || "";
    }
    go(tab, { hash: hash ? "#" + hash : "" });
  }

  function boot() {
    document.addEventListener("click", onNavClick, true);
    global.addEventListener("popstate", function () {
      try {
        var params = new URLSearchParams(global.location.search || "");
        var tab = (params.get("tab") || "").toLowerCase();
        if (tab === "list") tab = "liste";
        if (tab === "about" || tab === "help" || tab === "liste") go(tab, { replace: true });
      } catch (_) {}
    });
    global.SparlioSpaNav = { go: go, ensurePanel: ensurePanel, setTopNavActive: setTopNavActive };
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})(typeof window !== "undefined" ? window : globalThis);
