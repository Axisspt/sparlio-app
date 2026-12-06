/**
 * Applies Creator Ops runtime policy to Standort / Zahlung / Märkte / Liste.
 * Does not redesign the customer app — only hides/disables gated pieces.
 */
(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var policy = null;

  function session() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function headers() {
    var h = { Accept: "application/json" };
    var u = session();
    if (u && u.token) {
      h.Authorization = "Bearer " + u.token;
      h["X-Sparlio-Token"] = u.token;
    }
    return h;
  }

  function ensureBanner() {
    var el = document.getElementById("sp-creator-gate-banner");
    if (el) return el;
    el = document.createElement("div");
    el.id = "sp-creator-gate-banner";
    el.setAttribute("role", "status");
    el.style.cssText =
      "display:none;margin:0.5rem 1rem;padding:0.65rem 0.85rem;border-radius:12px;" +
      "background:#fef3c7;border:1px solid #f59e0b;color:#78350f;font-size:0.82rem;font-weight:700;";
    var host =
      document.querySelector(".sp-site-header") ||
      document.querySelector("main") ||
      document.body;
    if (host && host.parentNode) host.parentNode.insertBefore(el, host.nextSibling);
    else document.body.prepend(el);
    return el;
  }

  function showMsg(text) {
    var el = ensureBanner();
    if (!text) {
      el.style.display = "none";
      el.textContent = "";
      return;
    }
    el.textContent = text;
    el.style.display = "block";
  }

  function page(name) {
    return (policy && policy.pages && policy.pages[name]) || {};
  }

  function hide(el, on) {
    if (!el) return;
    el.classList.toggle("hidden", !!on);
    if (on) el.setAttribute("aria-hidden", "true");
    else el.removeAttribute("aria-hidden");
  }

  function applyLocation() {
    var p = page("location");
    var btn = document.getElementById("sp-header-location-btn") || document.getElementById("sp-static-location");
    if (p.enabled === false || p.allow_change === false) {
      if (btn) {
        btn.style.pointerEvents = "none";
        btn.style.opacity = "0.55";
      }
    }
    var modal = document.getElementById("sp-location-modal");
    if (modal && p.enabled === false) hide(modal, true);
    if (p.show_gps === false) {
      var gps = document.getElementById("sp-loc-gps-trigger");
      hide(gps, true);
    }
    if (p.show_search === false) {
      hide(document.getElementById("sp-loc-search-input"), true);
      hide(document.getElementById("sp-loc-search-btn"), true);
      hide(document.getElementById("sp-loc-results"), true);
    }
    if (p.show_city_label === false) {
      var lab = document.getElementById("sp-static-location");
      if (lab) lab.textContent = "Standort";
    }
    if (p.message && (p.enabled === false || p.allow_change === false)) showMsg(p.message);
  }

  function applyPayment() {
    var p = page("payment");
    var view = document.getElementById("view-bestellen");
    if (!view) return;
    if (p.enabled === false || p.allow_checkout === false) {
      var orderBtn = document.getElementById("btn-place-order");
      if (orderBtn) {
        orderBtn.disabled = true;
        orderBtn.style.opacity = "0.5";
      }
    }
    if (p.show_save_method === false) {
      var save = document.getElementById("pay-save-method");
      if (save && save.closest) hide(save.closest("label") || save.parentElement, true);
    }
    var allowed = (p.methods_allowed || []).map(function (m) {
      return String(m).toLowerCase();
    });
    if (allowed.length) {
      ["card", "sepa", "klarna", "paypal", "gpay", "apay", "coupon"].forEach(function (m) {
        var el = document.getElementById("pay-" + m);
        if (el && allowed.indexOf(m) < 0) hide(el, true);
      });
    }
    if (p.show_price_breakdown === false) {
      hide(document.getElementById("payment-method-panel"), true);
    }
    if (p.message && (p.enabled === false || p.allow_checkout === false)) showMsg(p.message);
  }

  function applyMarkets() {
    var p = page("markets");
    var view = document.getElementById("view-maerkte");
    if (p.enabled === false && view) {
      view.style.opacity = "0.55";
      view.style.pointerEvents = "none";
    }
    if (p.show_specialty === false) {
      hide(document.getElementById("view-fachmaerkte"), true);
      var nav = document.querySelector("[data-open-fachmaerkte], #fachmaerkte-entry");
      hide(nav, true);
    }
    if (p.show_open_filter === false) {
      document.querySelectorAll("[data-open-filter], #alt-open-filter, .alt-open-filter").forEach(function (el) {
        hide(el, true);
      });
    }
    var bl = (p.blacklist || []).map(function (x) {
      return String(x).toLowerCase();
    });
    if (bl.length) {
      document.querySelectorAll("#alt-markets-cards [data-shop-id], #alt-markets-cards [data-shop-name], #alt-markets-cards article, #alt-markets-cards .market-card").forEach(function (card) {
        var id = String(card.getAttribute("data-shop-id") || card.getAttribute("data-shop-name") || card.textContent || "").toLowerCase();
        for (var i = 0; i < bl.length; i++) {
          if (bl[i] && id.indexOf(bl[i]) >= 0) {
            hide(card, true);
            break;
          }
        }
      });
    }
    if (p.show_distance === false) {
      document.querySelectorAll(".market-distance, [data-distance], .maerkte-distance").forEach(function (el) {
        hide(el, true);
      });
    }
    if (p.show_prices === false) {
      document.querySelectorAll(".market-price, [data-price], .maerkte-price").forEach(function (el) {
        hide(el, true);
      });
    }
    if (p.allow_choose === false) {
      document.querySelectorAll("#alt-markets-cards button, #alt-markets-cards [data-choose-market]").forEach(function (el) {
        el.disabled = true;
        el.style.pointerEvents = "none";
      });
    }
    if (p.message && p.enabled === false) showMsg(p.message);
  }

  function applyListe() {
    var p = page("liste");
    var view = document.getElementById("view-liste");
    if (p.enabled === false && view) {
      view.style.opacity = "0.55";
      view.style.pointerEvents = "none";
    }
    if (p.allow_create === false) {
      document.querySelectorAll("#li-list-chip-actions button, [data-new-list], #li-new-list").forEach(function (el) {
        hide(el, true);
      });
    }
    if (p.allow_edit === false) {
      document.querySelectorAll("#li-status-blocks input, #li-status-blocks button, #li-save-list").forEach(function (el) {
        el.disabled = true;
      });
    }
    if (p.allow_share === false) {
      document.querySelectorAll("#li-share, [data-share-list], #t-list-copy").forEach(function (el) {
        hide(el, true);
      });
    }
    if (p.show_alt_markets === false) {
      hide(document.getElementById("li-alt-suggest-btn"), true);
      hide(document.getElementById("t-list-alt"), true);
    }
    if (p.show_prices === false) {
      document.querySelectorAll("#view-liste .li-price, #view-liste [data-price]").forEach(function (el) {
        hide(el, true);
      });
    }
    if (p.message && p.enabled === false) showMsg(p.message);
  }

  function applyAll() {
    if (!policy) return;
    var u = policy.user || {};
    if (u.status === "warned" && (u.warnings || []).length) {
      var last = u.warnings[u.warnings.length - 1];
      showMsg((last && last.message) || u.note || "Hinweis von sparlio. Creator Ops.");
    } else if (u.status === "banned") {
      showMsg(u.note || "Konto gesperrt.");
    } else {
      showMsg("");
    }
    applyLocation();
    applyPayment();
    applyMarkets();
    applyListe();
    window.__sparlioRuntimePolicy = policy;
  }

  async function refresh() {
    try {
      var res = await fetch("/api/support/runtime-policy", {
        credentials: "same-origin",
        headers: headers(),
      });
      if (!res.ok) {
        res = await fetch("/api/creator-ops/runtime-policy", {
          credentials: "same-origin",
          headers: headers(),
        });
      }
      if (!res.ok) return;
      policy = await res.json();
      applyAll();
    } catch (_) {}
  }

  // Patch market render if available
  var _origChoose = null;
  function patchHooks() {
    if (typeof window.chooseMarket === "function" && !_origChoose) {
      _origChoose = window.chooseMarket;
      window.chooseMarket = function () {
        var p = page("markets");
        if (p.enabled === false || p.allow_choose === false) {
          showMsg(p.message || "Marktauswahl derzeit eingeschränkt.");
          return;
        }
        return _origChoose.apply(this, arguments);
      };
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    refresh();
    patchHooks();
    setInterval(refresh, 60000);
  });
  window.addEventListener("sparlio-auth-changed", refresh);
  window.sparlioRefreshCreatorGates = refresh;
})();
