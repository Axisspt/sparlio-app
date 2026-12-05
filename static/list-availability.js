/**
 * Sparlio list availability — delegates to SparlioPricing when present.
 * Falls back to simulated stable hash. Replace with live stock API later.
 */
(function () {
  const WINDOW_MS = 30 * 60 * 1000;

  function windowBucket() {
    return Math.floor(Date.now() / WINDOW_MS);
  }

  function hashStr(s) {
    let h = 0;
    const str = String(s || "");
    for (let i = 0; i < str.length; i++) {
      h = (h * 31 + str.charCodeAt(i)) % 100000;
    }
    return h;
  }

  function asOfDate() {
    return new Date(windowBucket() * WINDOW_MS);
  }

  function formatAsOf(date, lang) {
    const d = new Date();
    try {
      return d.toLocaleTimeString(lang === "en" ? "en-GB" : "de-DE", {
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch (_) {
      return d.toISOString().slice(11, 16);
    }
  }

  function getAvailability(itemName, marketName, idx) {
    if (window.SparlioPricing && typeof window.SparlioPricing.getQuote === "function") {
      const market =
        (window.SparlioFlow && window.SparlioFlow.getState && window.SparlioFlow.getState().selectedMarket) ||
        window.selectedStore ||
        { name: marketName };
      const q = window.SparlioPricing.getQuote(itemName, market, idx);
      return {
        status: q.status,
        estimated: true,
        asOf: asOfDate(),
        labelDe: q.labelDe,
        labelEn: q.labelEn,
        unitPrice: q.unitPrice,
        listPrice: q.listPrice,
        onOffer: q.onOffer,
        badge: q.badge,
        discountPct: q.discountPct,
        alternative: q.alternative,
      };
    }
    const seed = [
      String(itemName || "").toLowerCase().trim(),
      String(marketName || "").toLowerCase().trim(),
      Number(idx) || 0,
      windowBucket(),
    ].join("|");
    const bucket = hashStr(seed) % 10;
    let status = "available";
    if (bucket >= 8) status = "none";
    else if (bucket >= 6) status = "low";
    const labels = {
      available: { de: "Verfügbar", en: "Available" },
      low: { de: "Wenig", en: "Low" },
      none: { de: "Nicht vorhanden", en: "Not available" },
    };
    return {
      status: status,
      estimated: true,
      asOf: asOfDate(),
      labelDe: labels[status].de,
      labelEn: labels[status].en,
    };
  }

  function findSuggestedMarket(missingItems, currentMarketName) {
    const missing = (missingItems || []).map(function (n) {
      return String(n || "").trim();
    }).filter(Boolean);
    if (!missing.length) return null;

    const current = String(currentMarketName || "").toLowerCase();
    const live = Array.isArray(window.__sparlioLiveMarkets)
      ? window.__sparlioLiveMarkets.slice()
      : [];

    function scoreMarket(m) {
      let covered = 0;
      missing.forEach(function (name, i) {
        const st = getAvailability(name, m.shopName || m.name, i).status;
        if (st !== "none") covered++;
      });
      return covered;
    }

    let best = null;
    live.forEach(function (m) {
      const label = (m.shopName || m.name || "").toLowerCase();
      if (label && current && label === current) return;
      const covered = scoreMarket(m);
      if (!covered) return;
      const dist = m.distKm != null ? Number(m.distKm) : 99;
      if (
        !best ||
        covered > best.covered ||
        (covered === best.covered && dist < best.distKm)
      ) {
        best = {
          name: m.shopName || m.name,
          distKm: dist,
          covered: covered,
          total: missing.length,
          market: m,
        };
      }
    });

    if (best) return best;

    // Calm demo fallback
    const demos = [
      { name: "Lidl", distKm: 0.8 },
      { name: "REWE", distKm: 1.2 },
      { name: "EDEKA", distKm: 0.4 },
      { name: "Aldi", distKm: 1.0 },
    ].filter(function (d) {
      return d.name.toLowerCase() !== current;
    });
    const pick = demos[hashStr(missing.join(",")) % demos.length] || demos[0];
    return {
      name: pick.name,
      distKm: pick.distKm,
      covered: missing.length,
      total: missing.length,
      market: null,
    };
  }

  window.SparlioListAvailability = {
    getAvailability: getAvailability,
    findSuggestedMarket: findSuggestedMarket,
    formatAsOf: formatAsOf,
  };
})();
