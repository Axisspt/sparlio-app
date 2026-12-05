/**
 * Calm one-list renderer for Märkte page.
 * Cards: name+distance, availability line, Route ↗.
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

  function distLabel(m) {
    if (m.distLabel) return m.distLabel;
    if (m.dist) return m.dist;
    var d = m.distKm != null ? m.distKm : m.distNum;
    if (d == null) return "";
    return String(d).replace(".", ",") + " km";
  }

  function routeUrlOf(m) {
    if (m.routeUrl) return m.routeUrl;
    if (m.lat != null && m.lon != null) {
      return "https://www.google.com/maps/dir/?api=1&destination=" +
        encodeURIComponent(m.lat + "," + m.lon);
    }
    return "";
  }

  function isOpen(m) {
    if (typeof m.isOpenNow === "boolean") return m.isOpenNow;
    if (typeof window.getSparlioOpenStatus === "function") {
      return !!window.getSparlioOpenStatus(m).isOpen;
    }
    return true;
  }

  function hasStock(m) {
    if (window.SparlioMarketShop && typeof window.SparlioMarketShop.hasStockData === "function") {
      return window.SparlioMarketShop.hasStockData(m._shop || m);
    }
    if (m.hasStockData === false || m.has_stock_data === false) return false;
    return true;
  }

  function isSpecialty(m) {
    var shop = m._shop || m;
    if (window.SparlioMarketShop && typeof window.SparlioMarketShop.isSpecialty === "function") {
      return window.SparlioMarketShop.isSpecialty(shop);
    }
    if (typeof window.isMajorSupermarket === "function") {
      return !window.isMajorSupermarket(shop);
    }
    return false;
  }

  function availDotClass(avail, total) {
    if (!total) return "ml-dot-muted";
    var r = avail / total;
    if (r >= 0.7) return "ml-dot-good";
    if (r >= 0.35) return "ml-dot-mid";
    return "ml-dot-bad";
  }

  function updateHonestyNote() {
    var note = document.getElementById("alt-avail-sim-note");
    if (!note) return;
    var t = (window.SparlioMarketShop && window.SparlioMarketShop.formatAvailTime)
      ? window.SparlioMarketShop.formatAvailTime()
      : "";
    note.hidden = false;
    note.className = "ml-avail-note";
    note.textContent = en()
      ? "Availability estimated, as of " + t
      : "Verfügbarkeit geschätzt, Stand " + t;
  }

  function updateFewHitsHint(count) {
    var host = document.getElementById("alt-few-hits-hint");
    if (!host) return;
    var radius = typeof window.getSparlioRadiusKm === "function"
      ? window.getSparlioRadiusKm()
      : 5;
    var next = window.SparlioMarketRanking && window.SparlioMarketRanking.nextRadiusKm
      ? window.SparlioMarketRanking.nextRadiusKm(radius)
      : null;
    if (count >= 3 || !next) {
      host.hidden = true;
      host.innerHTML = "";
      return;
    }
    host.hidden = false;
    host.innerHTML =
      '<span>' + (en() ? "Few results · expand radius" : "Wenige Treffer · Radius erweitern") + "</span>" +
      '<button type="button" class="ml-few-btn" data-ml-expand-radius="' + next + '">' +
      (en() ? next + " km" : next + " km") +
      "</button>";
    var btn = host.querySelector("[data-ml-expand-radius]");
    if (btn && !btn.__mlBound) {
      btn.__mlBound = true;
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        var km = parseFloat(btn.getAttribute("data-ml-expand-radius"));
        if (typeof window.setSparlioRadius === "function") window.setSparlioRadius(km);
      });
    }
  }

  function renderCalmCards(markets, opts) {
    opts = opts || {};
    var host = document.getElementById("alt-markets-cards");
    if (!host) return;
    var selected = opts.selectedStore || (typeof window.getSelectedMarket === "function"
      ? window.getSelectedMarket()
      : null);
    var openFilter = typeof window.getSparlioOpenFilter === "function"
      ? window.getSparlioOpenFilter()
      : "all";
    var list = (markets || []).slice();
    if (openFilter === "open") {
      list = list.filter(isOpen);
    }

    updateHonestyNote();
    updateFewHitsHint(list.length);

    if (!list.length) {
      var loc = typeof readActiveLocation === "function" ? readActiveLocation() : null;
      if (openFilter === "open" && (markets || []).length) {
        host.innerHTML =
          '<div class="ml-empty">' +
          (en() ? "All stores in this radius are currently closed." : "Aktuell sind alle Märkte im Umkreis geschlossen.") +
          ' <button type="button" id="alt-open-empty-to-all" class="ml-few-btn">' +
          (en() ? "Show all" : "Alle anzeigen") +
          "</button></div>";
        var b = document.getElementById("alt-open-empty-to-all");
        if (b) b.addEventListener("click", function () {
          if (typeof window.setSparlioOpenFilter === "function") window.setSparlioOpenFilter("all");
        });
        return;
      }
      host.innerHTML = '<div class="ml-empty">' +
        (loc
          ? (en() ? "No shops in this radius." : "Keine Geschäfte in diesem Umkreis.")
          : (en() ? "Choose a location to see nearby markets." : "Standort wählen, um Märkte in der Nähe zu sehen.")) +
        "</div>";
      return;
    }

    host.innerHTML = list.map(function (m) {
      var name = m.shopName || m.name || "";
      var dist = distLabel(m);
      var selectedCls = selected && (
        selected.id === m.id ||
        selected.name === m.name ||
        selected.shopName === m.shopName ||
        selected.name === name
      ) ? " is-selected" : "";
      var best = m.isBestForList || m.is_best_for_list
        ? '<span class="ml-best">' + (en() ? "★ Best for your list" : "★ Beste für deine Liste") + "</span>"
        : "";
      var fach = isSpecialty(m)
        ? '<span class="ml-fach">' + (en() ? "Specialty" : "Fachgeschäft") + "</span>"
        : "";
      var closed = !isOpen(m)
        ? '<span class="ml-closed">' + (en() ? "Closed" : "Geschlossen") + "</span>"
        : "";
      var stock = hasStock(m);
      var availLine = "";
      if (!stock) {
        var presume = (window.SparlioMarketShop && window.SparlioMarketShop.presumeLabel)
          ? window.SparlioMarketShop.presumeLabel(m._shop || m)
          : "";
        availLine =
          '<div class="ml-presume"><span class="ml-dot ml-dot-muted" style="display:inline-block;margin-right:0.35rem;vertical-align:middle"></span>' +
          (en() ? "Likely has: " : "Hat vermutlich: ") + escapeHtml(presume) +
          "</div>";
      } else {
        var total = m.availTotal != null ? m.availTotal : (m.avail_total != null ? m.avail_total : 0);
        var avail = m.availCount != null ? m.availCount : (m.avail_count != null ? m.avail_count : 0);
        var words = en()
          ? (avail + " of " + total + " available")
          : (avail + " von " + total + " verfügbar");
        availLine =
          '<div class="ml-avail"><span class="ml-dot ' + availDotClass(avail, total) +
          '"></span><span>' + escapeHtml(words) + "</span></div>";
      }
      var url = routeUrlOf(m);
      var route = url
        ? '<a class="ml-route" href="' + escapeHtml(url) +
          '" target="_blank" rel="noopener noreferrer" data-ml-route="1">Route ↗</a>'
        : "";

      return (
        '<div class="ml-card' + selectedCls + '" data-market-id="' + escapeHtml(m.id) + '" role="button" tabindex="0">' +
        '<div class="ml-card-main">' +
        '<div class="ml-name-row">' +
        '<span class="ml-name">' + escapeHtml(name) + "</span>" +
        (dist ? '<span class="ml-dist">' + escapeHtml(dist) + "</span>" : "") +
        best + fach +
        "</div>" +
        availLine +
        closed +
        "</div>" +
        route +
        "</div>"
      );
    }).join("");

    host.querySelectorAll(".ml-card").forEach(function (card) {
      if (card.__mlBound) return;
      card.__mlBound = true;
      function open() {
        var id = card.getAttribute("data-market-id");
        var m = (window.__sparlioMarketById && window.__sparlioMarketById[id]) ||
          (typeof getComparisonMarkets === "function" && getComparisonMarkets().find(function (x) { return x.id === id; }));
        if (!m) return;
        if (window.SparlioMarketShop && typeof window.SparlioMarketShop.open === "function") {
          window.SparlioMarketShop.open(m);
        }
      }
      card.addEventListener("click", function (e) {
        if (e.target && e.target.closest && e.target.closest("[data-ml-route]")) {
          e.stopPropagation();
          return;
        }
        open();
      });
      card.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          open();
        }
      });
    });
  }

  window.SparlioMaerkteList = {
    renderCalmCards: renderCalmCards,
    updateFewHitsHint: updateFewHitsHint,
    updateHonestyNote: updateHonestyNote,
  };
})();
