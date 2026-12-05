/**
 * Dedicated Fachmärkte & Spezialitäten view + helpers for the Start teaser.
 * Does not touch header / bottom nav markup.
 */
(function () {
  "use strict";

  function en() {
    return (typeof lang !== "undefined" && lang === "en") ||
      document.documentElement.lang === "en";
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function getPayload() {
    return window.__sparlioFachmarktPayload || null;
  }

  function uniqueItems(groups) {
    var seen = Object.create(null);
    var out = [];
    (groups || []).forEach(function (g) {
      (g.items || []).forEach(function (n) {
        var k = String(n).toLowerCase();
        if (seen[k]) return;
        seen[k] = true;
        out.push(n);
      });
    });
    return out;
  }

  /** One-line teaser copy for the Start market card. */
  function buildTeaserCopy(groups, locLabel, radiusKm) {
    var n = (groups || []).length;
    var items = uniqueItems(groups);
    var itemPreview = items.slice(0, 3).join(", ");
    if (items.length > 3) itemPreview += "…";
    if (en()) {
      return {
        text: "🪵 Specialty tip: " + n + " nearby store" + (n === 1 ? "" : "s") +
          (itemPreview ? " (for " + itemPreview + ")" : ""),
        btn: "Show all →"
      };
    }
    return {
      text: "🪵 Fachmarkt-Tipp: " + n + (n === 1 ? " Markt" : " Märkte") + " in der Nähe" +
        (itemPreview ? " (für " + itemPreview + ")" : ""),
      btn: "Alle zeigen →"
    };
  }

  function openHoursLabel(shop) {
    if (typeof window.getSparlioOpenStatus === "function") {
      var st = window.getSparlioOpenStatus(shop);
      if (st && st.label) return st.label;
    }
    if (shop.openLabel) return shop.openLabel;
    if (shop.openingHours || shop.opening_hours) {
      return String(shop.openingHours || shop.opening_hours);
    }
    return "";
  }

  function matchingItemsForShop(shop, groups, checkedItems) {
    var fromGroup = null;
    (groups || []).forEach(function (g) {
      if (g.shop && g.shop.name === shop.name) fromGroup = g.items || [];
    });
    if (fromGroup && fromGroup.length) return fromGroup;
    var avail = shop.availableNames || [];
    return (checkedItems || [])
      .map(function (it) { return it && it.name; })
      .filter(Boolean)
      .filter(function (n) {
        if (avail.indexOf(n) >= 0) return true;
        if (typeof window.matchItemToShop === "function") {
          try { return !!window.matchItemToShop(n, shop); } catch (_) {}
        }
        return false;
      });
  }

  function renderPage() {
    var host = document.getElementById("fachmaerkte-list");
    var sub = document.getElementById("fachmaerkte-sub");
    if (!host) return;
    var payload = getPayload();
    var groups = (payload && payload.groups) || [];
    var specialty = (payload && payload.specialty) || [];
    var checked = (payload && payload.checkedItems) || [];
    var locLabel = (payload && payload.locLabel) || "";
    var radiusKm = (payload && payload.radiusKm) != null ? payload.radiusKm : "";

    if (sub) {
      sub.textContent = en()
        ? ((specialty.length || groups.length) + " specialty stores" +
          (radiusKm !== "" ? " within " + radiusKm + " km" : "") +
          (locLabel ? " · " + locLabel : ""))
        : ((specialty.length || groups.length) + " Fachmärkte" +
          (radiusKm !== "" ? " im Umkreis von " + radiusKm + " km" : "") +
          (locLabel ? " · " + locLabel : ""));
    }

    // Prefer full specialty list; fall back to matched groups only.
    var shops = specialty.length
      ? specialty.slice()
      : groups.map(function (g) { return g.shop; }).filter(Boolean);

    if (!shops.length) {
      host.innerHTML = '<p class="fmt-empty">' +
        (en() ? "No specialty stores nearby for this list." : "Keine Fachmärkte in der Nähe für diese Liste.") +
        "</p>";
      return;
    }

    host.innerHTML = shops.map(function (shop) {
      if (!shop || !shop.name) return "";
      var dist = shop.dist || (shop.distNum != null ? shop.distNum + " km" : "");
      var hours = openHoursLabel(shop);
      var items = matchingItemsForShop(shop, groups, checked);
      var included = Array.isArray(window.__sparlioIncludedShopsSnapshot)
        ? window.__sparlioIncludedShopsSnapshot.indexOf(shop.name) >= 0
        : false;
      try {
        var raw = JSON.parse(localStorage.getItem("sparlio_included_shops") || "[]");
        included = raw.indexOf(shop.name) >= 0;
      } catch (_) {}

      return (
        '<article class="fmt-shop" data-fmt-shop="' + escapeHtml(shop.name) + '">' +
        '<div class="fmt-shop-top">' +
        '<div class="min-w-0">' +
        '<button type="button" class="fmt-shop-name" data-fmt-open="' + escapeHtml(shop.name) + '">' +
        escapeHtml(shop.name) +
        "</button>" +
        '<div class="fmt-shop-meta">' +
        (dist ? "<span>" + escapeHtml(dist) + "</span>" : "") +
        (hours ? "<span>" + escapeHtml(hours) + "</span>" : "") +
        (shop.type ? "<span>" + escapeHtml(shop.type) + "</span>" : "") +
        "</div></div>" +
        '<button type="button" class="fmt-compare" data-fmt-compare="' + escapeHtml(shop.name) + '">' +
        (included
          ? (en() ? "✓ Selected" : "✓ Gewählt")
          : ("+ " + (en() ? "Compare" : "Vergleichen"))) +
        "</button>" +
        "</div>" +
        (items.length
          ? '<div class="fmt-items">' +
            items.map(function (n) {
              return '<span class="fmt-item-pill">' + escapeHtml(n) + "</span>";
            }).join("") +
            "</div>"
          : "") +
        "</article>"
      );
    }).join("");

    host.querySelectorAll("[data-fmt-open]").forEach(function (btn) {
      if (btn.__fmtBound) return;
      btn.__fmtBound = true;
      btn.addEventListener("click", function () {
        var name = btn.getAttribute("data-fmt-open");
        var shop = shops.find(function (s) { return s && s.name === name; });
        if (shop && window.SparlioMarketShop && typeof window.SparlioMarketShop.open === "function") {
          if (typeof window.SparlioMarketShop.setPool === "function") {
            window.SparlioMarketShop.setPool(shops);
          }
          window.SparlioMarketShop.open(shop);
          return;
        }
        if (typeof window.openAndIncludeCustomShop === "function") {
          window.openAndIncludeCustomShop(name);
        }
      });
    });

    host.querySelectorAll("[data-fmt-compare]").forEach(function (btn) {
      if (btn.__fmtCmpBound) return;
      btn.__fmtCmpBound = true;
      btn.addEventListener("click", function () {
        var name = btn.getAttribute("data-fmt-compare");
        if (typeof window.openAndIncludeCustomShop === "function") {
          window.openAndIncludeCustomShop(name);
        }
        if (typeof switchTab === "function") switchTab("maerkte");
      });
    });
  }

  function wireBack() {
    var btn = document.getElementById("fachmaerkte-back");
    if (!btn || btn.__fmtBound) return;
    btn.__fmtBound = true;
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      if (typeof switchTab === "function") switchTab("start");
    });
  }

  function openFachmaerkteView() {
    if (typeof switchTab === "function") switchTab("fachmaerkte");
    else renderPage();
  }

  function boot() {
    wireBack();
    if (document.getElementById("view-fachmaerkte") &&
        !document.getElementById("view-fachmaerkte").classList.contains("hidden")) {
      renderPage();
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  window.SparlioFachmaerkte = {
    buildTeaserCopy: buildTeaserCopy,
    renderPage: renderPage,
    open: openFachmaerkteView,
    uniqueItems: uniqueItems,
  };
})();
