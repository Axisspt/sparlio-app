/**
 * Calm one-list renderer for Märkte page.
 * Cards: name · city · km · score · € · transit · Route
 * + 4-status system: Da / Alle / Fehlt / Angebot (per list item).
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
      "<span>" + (en() ? "Few results · expand radius" : "Wenige Treffer · Radius erweitern") + "</span>" +
      '<button type="button" class="ml-few-btn" data-ml-expand-radius="' + next + '">' +
      next + " km" +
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

  function classifyItems(m, refItems) {
    var da = [];
    var angebot = [];
    var fehlt = [];
    var deals = Array.isArray(m.dealDetails) ? m.dealDetails : [];
    var dealMap = {};
    deals.forEach(function (d) {
      if (d && d.name) dealMap[d.name] = d;
    });

    var names = (refItems || []).map(function (it) { return it && it.name; }).filter(Boolean);
    if (!names.length) {
      (m.availableNames || []).forEach(function (n) {
        if ((m.dealNames || []).indexOf(n) >= 0) angebot.push({ name: n, detail: dealMap[n] });
        else da.push(n);
      });
      (m.missingNames || []).forEach(function (n) { fehlt.push(n); });
      return { da: da, angebot: angebot, fehlt: fehlt };
    }

    names.forEach(function (name, idx) {
      var kind = null;
      if (Array.isArray(m.missingNames) && m.missingNames.indexOf(name) >= 0) kind = "fehlt";
      else if (Array.isArray(m.dealNames) && m.dealNames.indexOf(name) >= 0) kind = "angebot";
      else if (Array.isArray(m.availableNames) && m.availableNames.indexOf(name) >= 0) kind = "da";
      else if (typeof window.itemMarketStatusDetail === "function") {
        kind = window.itemMarketStatusDetail(name, m, idx).kind;
      } else if (typeof stockStatusFor === "function") {
        var st = stockStatusFor(name, m.shopName || m.name, idx);
        kind = st === "out" ? "fehlt" : st === "low" ? "angebot" : "da";
      } else {
        kind = "da";
      }
      if (kind === "fehlt") fehlt.push(name);
      else if (kind === "angebot") angebot.push({ name: name, detail: dealMap[name] || null });
      else da.push(name);
    });
    return { da: da, angebot: angebot, fehlt: fehlt };
  }

  function formatDealChip(row) {
    var label = en() ? "Offer" : "Angebot";
    var extra = "";
    var d = row.detail;
    if (d && d.discountPct != null) {
      extra = " −" + Math.round(Number(d.discountPct)) + "%";
    } else if (d && d.unitPrice != null) {
      extra = " · " + Number(d.unitPrice).toFixed(2).replace(".", ",") + " €";
    }
    return (
      '<span class="ml-chip ml-chip-angebot" title="' + escapeHtml(row.name + extra) + '">' +
      '<span class="status-dot status-dot-deal" aria-hidden="true"></span>' +
      escapeHtml(row.name) + " · " + label + escapeHtml(extra) +
      "</span>"
    );
  }

  function statusBlockHtml(m, refItems) {
    var parts = classifyItems(m, refItems);
    var total = (refItems && refItems.length) ||
      ((m.availableNames || []).length + (m.missingNames || []).length) ||
      (m.availTotal != null ? m.availTotal : 0);
    var avail = parts.da.length + parts.angebot.length;
    if (m.availCount != null && !refItems) avail = m.availCount;

    var summary = [];
    if (total > 0 && parts.fehlt.length === 0 && avail >= total) {
      summary.push(
        '<span class="ml-sum ml-sum-alle"><span class="status-dot status-dot-ok" aria-hidden="true"></span>' +
        (en() ? "Alle" : "Alle") + " (" + total + ")</span>"
      );
    } else {
      if (parts.da.length) {
        summary.push(
          '<span class="ml-sum ml-sum-da"><span class="status-dot status-dot-ok" aria-hidden="true"></span>' +
          (en() ? "In stock" : "Da") + " (" + parts.da.length + ")</span>"
        );
      }
      if (parts.angebot.length) {
        summary.push(
          '<span class="ml-sum ml-sum-angebot"><span class="status-dot status-dot-deal" aria-hidden="true"></span>' +
          (en() ? "Offer" : "Angebot") + " (" + parts.angebot.length + ")</span>"
        );
      }
      if (parts.fehlt.length) {
        summary.push(
          '<span class="ml-sum ml-sum-fehlt"><span class="status-dot status-dot-fehlt" aria-hidden="true"></span>' +
          (en() ? "Missing" : "Fehlt") + " (" + parts.fehlt.length + ")</span>"
        );
      }
    }

    var chips = [];
    // Compact item chips: prioritize Angebot details + Fehlt names; a few Da names
    parts.angebot.slice(0, 4).forEach(function (row) {
      chips.push(formatDealChip(row));
    });
    parts.fehlt.slice(0, 4).forEach(function (name) {
      chips.push(
        '<button type="button" class="ml-chip ml-chip-fehlt" data-missing-item="' + escapeHtml(name) + '">' +
        '<span class="status-dot status-dot-fehlt" aria-hidden="true"></span>' +
        escapeHtml(name) + " · " + (en() ? "Missing" : "Fehlt") +
        "</button>"
      );
    });
    if (!parts.angebot.length && !parts.fehlt.length) {
      parts.da.slice(0, 3).forEach(function (name) {
        chips.push(
          '<span class="ml-chip ml-chip-da"><span class="status-dot status-dot-ok" aria-hidden="true"></span>' +
          escapeHtml(name) + " · " + (en() ? "In stock" : "Da") + "</span>"
        );
      });
    } else if (parts.da.length && chips.length < 5) {
      parts.da.slice(0, Math.max(0, 5 - chips.length)).forEach(function (name) {
        chips.push(
          '<span class="ml-chip ml-chip-da"><span class="status-dot status-dot-ok" aria-hidden="true"></span>' +
          escapeHtml(name) + " · " + (en() ? "In stock" : "Da") + "</span>"
        );
      });
    }

    var more = (parts.angebot.length + parts.fehlt.length + parts.da.length) > chips.length;
    return (
      '<div class="ml-status">' +
      (summary.length ? '<div class="ml-status-sum">' + summary.join("") + "</div>" : "") +
      (chips.length ? '<div class="ml-status-chips">' + chips.join("") +
        (more ? '<span class="ml-chip-more">…</span>' : "") +
        "</div>" : "") +
      "</div>"
    );
  }

  function metaRowHtml(m) {
    var city = m.city || "";
    var dist = distLabel(m);
    var score = m.score || (m.scoreNum != null ? m.scoreNum + " / 100" : "");
    var rating = m.rating ? String(m.rating) : "";
    var price = m.estTotalLabel || "";
    var bits = [];
    if (city) bits.push('<span class="ml-meta-city">' + escapeHtml(city) + "</span>");
    if (dist) bits.push('<span class="ml-meta-dist">' + escapeHtml(dist) + "</span>");
    if (rating) bits.push('<span class="ml-meta-rating">★ ' + escapeHtml(rating) + "</span>");
    if (score) bits.push('<span class="ml-meta-score">' + escapeHtml(score) + "</span>");
    if (price) bits.push('<span class="ml-meta-price">' + escapeHtml(price) + "</span>");
    return bits.length ? '<div class="ml-meta">' + bits.join('<span class="ml-meta-sep">·</span>') + "</div>" : "";
  }

  function transitRowHtml(m) {
    var transit = m.transitPill || m.walkPill || m.routeText || "";
    if (!transit && typeof window.buildSparlioTransportStrip === "function") {
      try {
        var pack = window.buildSparlioTransportStrip(m.distKm != null ? m.distKm : m.distNum, m.shopName || m.name, { hideMaps: true });
        if (pack && pack.route) {
          transit = pack.route.isWalk ? pack.route.walkPill : pack.route.transitPill;
          if (!m.routeUrl && pack.route.url) m.routeUrl = pack.route.url;
        }
      } catch (_) {}
    }
    if (!transit) return "";
    return '<div class="ml-transit">' + escapeHtml(transit) + "</div>";
  }

  function renderCalmCards(markets, opts) {
    opts = opts || {};
    var host = document.getElementById("alt-markets-cards");
    if (!host) return;
    var selected = opts.selectedStore || (typeof window.getSelectedMarket === "function"
      ? window.getSelectedMarket()
      : null);
    var refItems = opts.refItems || [];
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
      var statusHtml = "";
      if (!stock) {
        var presume = (window.SparlioMarketShop && window.SparlioMarketShop.presumeLabel)
          ? window.SparlioMarketShop.presumeLabel(m._shop || m)
          : "";
        statusHtml =
          '<div class="ml-presume"><span class="ml-dot ml-dot-muted"></span>' +
          (en() ? "Likely has: " : "Hat vermutlich: ") + escapeHtml(presume) +
          "</div>";
      } else {
        statusHtml = statusBlockHtml(m, refItems);
      }

      var url = routeUrlOf(m);
      var route = url
        ? '<a class="ml-route" href="' + escapeHtml(url) +
          '" target="_blank" rel="noopener noreferrer" data-ml-route="1">Route ↗</a>'
        : "";

      return (
        '<div class="ml-card' + selectedCls + '" data-market-id="' + escapeHtml(m.id) + '" role="button" tabindex="0">' +
        '<div class="ml-card-top">' +
        '<div class="ml-card-main">' +
        '<div class="ml-name-row">' +
        '<span class="ml-name">' + escapeHtml(name) + "</span>" +
        best + fach + closed +
        "</div>" +
        metaRowHtml(m) +
        transitRowHtml(m) +
        statusHtml +
        "</div>" +
        route +
        "</div>" +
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
        var missingBtn = e.target && e.target.closest && e.target.closest("[data-missing-item]");
        if (missingBtn) {
          e.preventDefault();
          e.stopPropagation();
          var itemName = missingBtn.getAttribute("data-missing-item");
          var fromId = card.getAttribute("data-market-id");
          if (typeof findNearestAltMarketWithItem === "function") {
            var nearest = findNearestAltMarketWithItem(itemName, fromId);
            if (nearest) {
              if (window.SparlioMarketShop && typeof window.SparlioMarketShop.open === "function") {
                window.SparlioMarketShop.open(nearest);
              } else if (typeof highlightAltMarketCard === "function") {
                highlightAltMarketCard(nearest.id);
              }
            }
          }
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
