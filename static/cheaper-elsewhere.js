/**
 * Cheaper-elsewhere tags — fetches GET /api/cheaper; no simulated prices in UI.
 * On failure: show nothing (list still works).
 */
(function () {
  var cache = { key: "", items: {}, dataSource: null, updatedAt: null, loading: false };
  var timer = null;
  var SEQ = 0;

  function L() {
    return typeof lang !== "undefined" && lang === "en" ? "en" : "de";
  }
  function t(de, en) {
    return L() === "en" ? en : de;
  }

  function userAddress() {
    try {
      var el = document.getElementById("sp-static-location");
      if (el && el.textContent) return el.textContent.replace(/^📍\s*/, "").trim();
    } catch (_) {}
    try {
      var raw = localStorage.getItem("sparlio_structured_address_v1");
      if (raw) {
        var o = JSON.parse(raw);
        if (o && (o.label || o.address)) return String(o.label || o.address);
      }
    } catch (_) {}
    return "Berlin";
  }

  function userCoords() {
    try {
      var raw = localStorage.getItem("sparlio_structured_address_v1");
      if (raw) {
        var o = JSON.parse(raw);
        if (o && o.lat != null && o.lon != null) return { lat: Number(o.lat), lon: Number(o.lon) };
      }
    } catch (_) {}
    try {
      if (window.__sparlioUserLat != null && window.__sparlioUserLon != null) {
        return { lat: Number(window.__sparlioUserLat), lon: Number(window.__sparlioUserLon) };
      }
    } catch (_) {}
    return { lat: null, lon: null };
  }

  function chosenMarket() {
    var m = null;
    try {
      if (window.SparlioFlow && window.SparlioFlow.getState) m = window.SparlioFlow.getState().selectedMarket;
    } catch (_) {}
    if (!m && typeof selectedStore !== "undefined") m = selectedStore;
    return m || {};
  }

  function collectItemNames() {
    var names = [];
    var st = window.state;
    if (!st || !st.lists) return names;
    Object.keys(st.lists).forEach(function (id) {
      var list = st.lists[id];
      if (!list || list.included === false) return;
      (list.items || []).forEach(function (it) {
        if (!it || !it.checked) return;
        if (it.acceptedAlt && it.substitute && it.substitute.name) return;
        var n = String(it.name || "").trim();
        if (n) names.push(n);
      });
    });
    return names;
  }

  function cacheKey(names, market, addr, coords) {
    return [
      names.slice().sort().join("|"),
      (market.shopName || market.name || ""),
      addr,
      coords.lat,
      coords.lon,
    ].join("::");
  }

  function formatEuro(n) {
    return Number(n).toFixed(2).replace(".", ",") + " €";
  }

  function formatAsOf(iso) {
    if (!iso) return "—";
    try {
      var d = new Date(iso);
      if (isNaN(d.getTime())) return "—";
      return d.toLocaleTimeString(L() === "en" ? "en-GB" : "de-DE", {
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch (_) {
      return "—";
    }
  }

  function paintNote() {
    var el = document.getElementById("li-cheaper-note");
    if (!el) return;
    if (cache.dataSource === "simulated" && cache.updatedAt && !cache.loading) {
      el.hidden = false;
      el.classList.remove("hidden");
      el.textContent = t(
        "Preise geschätzt, Stand " + formatAsOf(cache.updatedAt),
        "Prices estimated, as of " + formatAsOf(cache.updatedAt)
      );
    } else {
      el.hidden = true;
      el.classList.add("hidden");
      el.textContent = "";
    }
  }

  function buildTagHtml(entry, missingHere) {
    if (!entry || !entry.cheaper) return "";
    var c = entry.cheaper;
    var priceTxt = formatEuro(c.price);
    var label = c.market || c.chain || "";
    var walk = Number(c.walkMin) || 0;
    var closed = c.isOpen === false;
    var main;
    if (missingHere || entry.chosenStatus === "none" || c.diff == null) {
      main = "💰 " + label + " " + priceTxt + " ↗";
    } else {
      var diffTxt = Number(c.diff).toFixed(2).replace(".", ",");
      main = "💰 " + label + " " + priceTxt + " (−" + diffTxt + " €) ↗";
    }
    // Walking time only if it fits on one line (short labels)
    var walkBit = "";
    if (walk > 0 && label.length <= 10) {
      walkBit =
        '<span class="li-cheaper-walk"> · ' +
        walk +
        " " +
        t("Min", "min") +
        "</span>";
    }
    var closedBit = closed
      ? '<span class="li-cheaper-closed"> · ' + t("Geschlossen", "Closed") + "</span>"
      : "";
    var url = c.mapsUrl || "#";
    return (
      '<button type="button" class="li-cheaper-tag" data-cheaper-maps="' +
      String(url).replace(/"/g, "&quot;") +
      '" aria-label="' +
      t("Günstiger bei ", "Cheaper at ") +
      label +
      '">' +
      '<span class="li-cheaper-main">' +
      main +
      "</span>" +
      walkBit +
      closedBit +
      "</button>"
    );
  }

  function tagForItem(itemName, statusMeta) {
    if (cache.loading) return "";
    var entry = cache.items[itemName];
    if (!entry || !entry.cheaper) return "";
    var missing = statusMeta && statusMeta.status === "none";
    return buildTagHtml(entry, missing);
  }

  function applyFetchResult(key, data, seq) {
    if (seq !== SEQ) return;
    cache.loading = false;
    if (!data || data.error) {
      cache.items = {};
      cache.dataSource = null;
      cache.updatedAt = null;
      paintNote();
      if (typeof window.sparlioListeIsoRefresh === "function") window.sparlioListeIsoRefresh();
      return;
    }
    cache.key = key;
    cache.items = data.items || {};
    cache.dataSource = data.dataSource || null;
    cache.updatedAt = data.updatedAt || null;
    paintNote();
    if (typeof window.sparlioListeIsoRefresh === "function") window.sparlioListeIsoRefresh();
  }

  function fetchCheaper(force) {
    var names = collectItemNames();
    var market = chosenMarket();
    var addr = userAddress();
    var coords = userCoords();
    var key = cacheKey(names, market, addr, coords);
    if (!force && key === cache.key && Object.keys(cache.items).length) {
      paintNote();
      return;
    }
    if (!names.length) {
      cache.key = key;
      cache.items = {};
      cache.dataSource = null;
      cache.updatedAt = null;
      cache.loading = false;
      paintNote();
      return;
    }

    cache.loading = true;
    paintNote();
    var seq = ++SEQ;
    var params = new URLSearchParams();
    params.set("items", names.join(","));
    params.set("address", addr || "Berlin");
    if (market.shopName || market.name) params.set("chosen", market.shopName || market.name);
    if (coords.lat != null) params.set("lat", String(coords.lat));
    if (coords.lon != null) params.set("lon", String(coords.lon));
    if (market.lat != null) params.set("chosenLat", String(market.lat));
    if (market.lon != null) params.set("chosenLon", String(market.lon));

    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var to = setTimeout(function () {
      try {
        if (ctrl) ctrl.abort();
      } catch (_) {}
    }, 4500);

    fetch("/api/cheaper?" + params.toString(), {
      signal: ctrl ? ctrl.signal : undefined,
      headers: { Accept: "application/json" },
    })
      .then(function (r) {
        return r.json().then(function (j) {
          return { ok: r.ok, body: j };
        });
      })
      .then(function (res) {
        clearTimeout(to);
        if (!res.ok || !res.body || res.body.error) {
          applyFetchResult(key, null, seq);
          return;
        }
        applyFetchResult(key, res.body, seq);
      })
      .catch(function () {
        clearTimeout(to);
        applyFetchResult(key, null, seq);
      });
  }

  function scheduleRefresh(force) {
    if (timer) clearTimeout(timer);
    timer = setTimeout(function () {
      fetchCheaper(!!force);
    }, 180);
  }

  function wireClicks() {
    document.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest && e.target.closest("[data-cheaper-maps]");
      if (!btn) return;
      e.preventDefault();
      e.stopPropagation();
      var url = btn.getAttribute("data-cheaper-maps");
      if (!url || url === "#") return;
      window.open(url, "_blank", "noopener,noreferrer");
    });
  }

  function boot() {
    wireClicks();
    scheduleRefresh(true);
    var origSwitch = window.switchTab;
    if (typeof origSwitch === "function" && !origSwitch.__cheaperWrapped) {
      var wrapped = function (tab) {
        origSwitch.apply(this, arguments);
        if (tab === "liste") scheduleRefresh(false);
      };
      wrapped.__cheaperWrapped = true;
      window.switchTab = wrapped;
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  window.SparlioCheaper = {
    refresh: scheduleRefresh,
    tagHtml: tagForItem,
    getCache: function () {
      return cache;
    },
  };
})();
