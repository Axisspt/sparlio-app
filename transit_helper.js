(function () {
  const liveCache = {};

  function getLang() {
    return localStorage.getItem("sparlio_full_lang_v2") || "de";
  }

  function readLoc() {
    try {
      const addr = JSON.parse(localStorage.getItem("sparlio_structured_address_v1") || "null");
      if (addr && typeof addr.lat === "number" && typeof addr.lon === "number") return addr;
    } catch (e) {}
    try {
      const globalLoc = JSON.parse(localStorage.getItem("sparlio_global_loc") || "null");
      if (globalLoc && typeof globalLoc.lat === "number" && typeof globalLoc.lon === "number") return globalLoc;
    } catch (e) {}
    try {
      const loc = JSON.parse(localStorage.getItem("sparlio_location") || "null");
      if (loc && typeof loc.lat === "number" && typeof loc.lon === "number") return loc;
    } catch (e) {}
    return null;
  }

  function getSavedOrigin() {
    const loc = readLoc();
    if (!loc) return { text: "", lat: null, lon: null, city: "", countryCode: "" };
    const text = loc.label || [loc.street, loc.zip, loc.city].filter(Boolean).join(", ");
    return {
      text,
      lat: typeof loc.lat === "number" ? loc.lat : null,
      lon: typeof loc.lon === "number" ? loc.lon : null,
      city: loc.city || "",
      countryCode: (loc.countryCode || "").toLowerCase()
    };
  }

  function coordsForStore(title) {
    if (typeof window.getComparisonMarkets !== "function") return null;
    const markets = window.getComparisonMarkets() || [];
    const hit = markets.find(m => m && (m.name === title || (m.shopName && title.indexOf(m.shopName) === 0)));
    if (hit && typeof hit.lat === "number" && typeof hit.lon === "number") return hit;
    return null;
  }

  function quickEstimate(nameText, scoreText) {
    const lang = getLang();
    const distMatch = nameText.match(/(\d+(?:[.,]\d+)?)\s*km/i);
    const km = distMatch ? parseFloat(distMatch[1].replace(",", ".")) : 1.5;
    const scoreMatch = (scoreText || "").match(/(\d+)\s*\/\s*100/);
    const baseScore = scoreMatch ? parseInt(scoreMatch[1], 10) : 90;
    const distBonus = km <= 1.1 ? 3 : km <= 2.0 ? 0 : -4;
    const stars = (Math.max(70, Math.min(99, baseScore + distBonus)) / 20).toFixed(1);

    const origin = getSavedOrigin();
    const cleanStore = nameText.split("·")[0].replace(/\([^)]*\)/g, "").trim();
    const destQuery = origin.city && cleanStore.toLowerCase().indexOf(origin.city.toLowerCase()) === -1
      ? `${cleanStore}, ${origin.city}`
      : cleanStore;
    const originParam = origin.lat != null ? `${origin.lat},${origin.lon}` : origin.text;
    const routeUrl = `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(originParam)}&destination=${encodeURIComponent(destQuery)}&travelmode=transit`;

    if (km <= 1.1) {
      const mins = Math.max(4, Math.round(km * 12));
      return {
        stars,
        tag: lang === "en" ? "Top pick" : "Top-Wahl",
        badge: lang === "en" ? `🚶 ~${mins} min walk · No transit needed` : `🚶 ~${mins} Min. zu Fuß · Kein ÖPNV nötig`,
        badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
        routeUrl
      };
    }
    const mins = Math.max(6, Math.round(km * 4));
    const agency = (() => {
      const cc = (origin.countryCode || "").toLowerCase();
      const city = (origin.city || origin.text || "").toLowerCase();
      if (/berlin|adlershof/.test(city) || (cc === "de" && /berlin/.test(city))) return "BVG / DB";
      if (cc === "de") return "ÖPNV / DB";
      if (cc === "np") return "Sajha / Local Bus";
      if (cc === "in") return "Metro / Local Rail";
      if (cc === "us") return "Local Transit";
      return lang === "en" ? "Public transit" : "ÖPNV";
    })();
    return {
      stars,
      tag: lang === "en" ? `Checking ${agency}...` : `Prüfe ${agency}...`,
      badge: lang === "en" ? `🚇 ~${mins} min transit (${agency})` : `🚇 ~${mins} Min. ÖPNV (${agency})`,
      badgeClass: "bg-sky-50 text-sky-800 border-sky-200",
      routeUrl
    };
  }

  async function fetchLiveTransit(storeTitle) {
    const lang = getLang();
    const origin = getSavedOrigin();
    const dest = coordsForStore(storeTitle);
    const key = `${storeTitle}|${origin.text}|${origin.lat}|${origin.lon}|${lang}`;
    if (liveCache[key]) return liveCache[key];

    const ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = setTimeout(() => { if (ctrl) ctrl.abort(); }, 4500);
    try {
      const params = new URLSearchParams({ store: storeTitle, origin: origin.text || "", lang });
      if (origin.lat != null && origin.lon != null) {
        params.set("lat", String(origin.lat));
        params.set("lon", String(origin.lon));
      }
      if (origin.city) params.set("city", origin.city);
      if (dest) {
        params.set("dest_lat", String(dest.lat));
        params.set("dest_lon", String(dest.lon));
      }
      const url = `/api/transit/advice?${params.toString()}`;
      const res = await fetch(url, ctrl ? { signal: ctrl.signal } : undefined);
      if (res.ok) {
        const data = await res.json();
        liveCache[key] = data;
        return data;
      }
    } catch (e) {}
    finally {
      clearTimeout(timer);
    }
    return null;
  }

  window.__sparlioPrefetchTransit = function (storeTitles) {
    const list = Array.isArray(storeTitles) ? storeTitles.filter(Boolean).slice(0, 10) : [];
    if (!list.length) return;
    Promise.allSettled(list.map(title => fetchLiveTransit(title))).catch(() => {});
  };

  function formatLiveData(data, fallback) {
    const lang = getLang();
    if (!data || data.source === "estimate") return fallback;

    const origin = getSavedOrigin();
    const defaultAgency = /berlin/i.test(origin.city || origin.text || "") ? "BVG / DB" : (lang === "en" ? "Transit" : "ÖPNV");
    const lineStr = data.lines && data.lines.length ? data.lines.join(" / ") : defaultAgency;
    const depStr = data.next_departure
      ? (lang === "en" ? ` · dep. ${data.next_departure}` : ` · ab ${data.next_departure}`)
      : "";
    const delayStr = data.delay_min > 0 ? ` (+${data.delay_min}m)` : "";

    if (data.walk_only || data.minutes <= 8) {
      return {
        ...fallback,
        tag: lang === "en" ? "Walkable · Live" : "Zu Fuß · Live",
        badge: lang === "en"
          ? `🚇 Right at the store · no transfer`
          : `🚇 Direkt vor Ort · kein Umstieg`,
        bvgPill: lang === "en"
          ? `🚇 Right at the store · no transfer`
          : `🚇 Direkt vor Ort · kein Umstieg`,
        badgeClass: "bg-sky-50 text-sky-900 border-sky-200"
      };
    }

    const bvgPill = lang === "en"
      ? `🚇 ~${data.minutes} min via ${lineStr}${depStr}${delayStr}`
      : `🚇 ~${data.minutes} Min. mit ${lineStr}${depStr}${delayStr}`;
    return {
      ...fallback,
      tag: `${data.source}`,
      badge: bvgPill,
      bvgPill,
      badgeClass: "bg-sky-50 text-sky-900 border-sky-200"
    };
  }

  function cardStoreTitle(card) {
    const strip = card.querySelector(".sp-transport-strip");
    const titleEl = card.querySelector(".font-extrabold");
    return (titleEl && titleEl.textContent || "").trim();
  }

  async function enhanceOneCard(card) {
    if (!card || card.dataset.transitEnhanced) return;
    const strip = card.querySelector(".sp-transport-strip");
    const title = cardStoreTitle(card);
    if (!title) return;
    card.dataset.transitEnhanced = "1";

    // Prefer updating the shared clean strip (no extra clutter).
    if (strip) {
      const bvgPill = strip.querySelector(".sp-bvg-pill");
      const live = await fetchLiveTransit(title);
      if (!live || !bvgPill) return;
      const updated = formatLiveData(live, { badge: bvgPill.textContent });
      if (updated.bvgPill || updated.badge) {
        bvgPill.textContent = updated.bvgPill || updated.badge;
      }
      return;
    }

    // Legacy fallback for cards without the new strip.
    const leftCol = card.querySelector("div");
    if (!leftCol) return;
    const titleEl = leftCol.querySelector(".font-extrabold");
    const subEl = leftCol.querySelector(".text-xs");
    if (!titleEl) return;
    const initial = quickEstimate(titleEl.textContent, subEl ? subEl.textContent : "90 / 100");
    const pillRow = document.createElement("div");
    pillRow.className = "sp-transport-strip flex flex-wrap items-center gap-1.5";
    pillRow.innerHTML = `
      <span class="sp-bvg-pill inline-flex items-center px-2.5 py-1 rounded-full border text-[11px] font-bold ${initial.badgeClass}">${initial.badge}</span>
      <a href="${initial.routeUrl}" target="_blank" rel="noopener" onclick="event.stopPropagation()" class="inline-flex items-center px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800 text-[11px] font-extrabold transition">🗺️</a>
    `;
    leftCol.appendChild(pillRow);
    const live = await fetchLiveTransit(titleEl.textContent);
    if (!live) return;
    const updated = formatLiveData(live, initial);
    const badgeEl = pillRow.querySelector(".sp-bvg-pill");
    if (badgeEl) badgeEl.textContent = updated.bvgPill || updated.badge;
  }

  async function enhanceStoreCards() {
    const roots = [
      document.getElementById("alt-markets-cards"),
      document.getElementById("specialty-accordion-body"),
      document.getElementById("custom-included-market-cards")
    ].filter(Boolean);

    const cards = [];
    roots.forEach(root => {
      root.querySelectorAll(":scope > div, [data-market-id], [data-shop-action], [data-custom-shop-card]").forEach(card => {
        if (card.querySelector && card.querySelector(".sp-transport-strip")) cards.push(card);
      });
    });
    // Deduplicate
    const unique = Array.from(new Set(cards));
    await Promise.allSettled(unique.map(enhanceOneCard));

    // Home dark store card live transit bar
    const homeLabel = document.getElementById("selected-store-label");
    if (homeLabel) {
      const storeTitle = homeLabel.textContent.trim();
      const initial = quickEstimate(storeTitle, "91 / 100");
      let homeBadge = document.getElementById("sp-home-transit-pill");
      if (!homeBadge) {
        homeBadge = document.createElement("div");
        homeBadge.id = "sp-home-transit-pill";
        homeBadge.className = "flex items-center justify-between text-[11px] text-lime-200/95 bg-white/10 rounded-xl px-3 py-1.5";
        homeLabel.parentElement.insertAdjacentElement("afterend", homeBadge);
      }
      const originStamp = (origin.lat != null && origin.lon != null)
        ? origin.lat.toFixed(3) + "," + origin.lon.toFixed(3)
        : (origin.text || "");
      const homeStamp = storeTitle + "|" + originStamp;
      if (homeBadge.dataset.lastStore !== homeStamp) {
        homeBadge.dataset.lastStore = homeStamp;
        homeBadge.innerHTML = `
          <span class="sp-home-txt">${initial.badge}</span>
          <a href="${initial.routeUrl}" target="_blank" rel="noopener" class="underline font-bold text-lime-300 ml-2">Route ↗</a>
        `;
        fetchLiveTransit(storeTitle).then(live => {
          if (!live) return;
          const updated = formatLiveData(live, initial);
          const txt = homeBadge.querySelector(".sp-home-txt");
          if (txt) txt.textContent = updated.bvgPill || updated.badge;
        });
      }
    }
  }

  window.addEventListener("DOMContentLoaded", () => {
    enhanceStoreCards();
    const targets = [
      document.getElementById("alt-markets-cards"),
      document.getElementById("all-surrounding-shops-box")
    ].filter(Boolean);
    targets.forEach(target => {
      new MutationObserver(enhanceStoreCards).observe(target, { childList: true, subtree: true });
    });
    setInterval(enhanceStoreCards, 1200);
  });
})();
