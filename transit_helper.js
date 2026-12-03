(function () {
  const liveCache = {};

  function getLang() {
    return localStorage.getItem("sparlio_full_lang_v2") || "de";
  }

  function getSavedOrigin() {
    try {
      const addr = JSON.parse(localStorage.getItem("sparlio_structured_address_v1") || "null");
      if (addr && (addr.street || addr.zip)) {
        return [addr.street, `${addr.zip} ${addr.city || "Berlin"}`.trim()].filter(Boolean).join(", ");
      }
    } catch (e) {}
    return "Berlin";
  }

  function quickEstimate(nameText, scoreText) {
    const lang = getLang();
    const distMatch = nameText.match(/(\d+(?:[.,]\d+)?)\s*km/i);
    const km = distMatch ? parseFloat(distMatch[1].replace(",", ".")) : 1.5;
    const scoreMatch = (scoreText || "").match(/(\d+)\s*\/\s*100/);
    const baseScore = scoreMatch ? parseInt(scoreMatch[1], 10) : 90;
    const distBonus = km <= 1.1 ? 3 : km <= 2.0 ? 0 : -4;
    const stars = (Math.max(70, Math.min(99, baseScore + distBonus)) / 20).toFixed(1);

    const cleanStore = nameText.split("·")[0].trim() + " Berlin";
    const routeUrl = `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(getSavedOrigin())}&destination=${encodeURIComponent(cleanStore)}&travelmode=transit`;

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
    return {
      stars,
      tag: lang === "en" ? "Checking BVG/DB..." : "Prüfe BVG/DB...",
      badge: lang === "en" ? `🚇 ~${mins} min transit (BVG / DB)` : `🚇 ~${mins} Min. ÖPNV (BVG / DB)`,
      badgeClass: "bg-sky-50 text-sky-800 border-sky-200",
      routeUrl
    };
  }

  async function fetchLiveTransit(storeTitle) {
    const lang = getLang();
    const origin = getSavedOrigin();
    const key = `${storeTitle}|${origin}|${lang}`;
    if (liveCache[key]) return liveCache[key];

    try {
      const url = `/api/transit/advice?store=${encodeURIComponent(storeTitle)}&origin=${encodeURIComponent(origin)}&lang=${lang}`;
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        liveCache[key] = data;
        return data;
      }
    } catch (e) {}
    return null;
  }

  function formatLiveData(data, fallback) {
    const lang = getLang();
    if (!data || data.source === "estimate") return fallback;

    const lineStr = data.lines && data.lines.length ? data.lines.join(" / ") : "BVG / DB";
    const depStr = data.next_departure
      ? (lang === "en" ? ` · dep. ${data.next_departure}` : ` · ab ${data.next_departure}`)
      : "";
    const delayStr = data.delay_min > 0 ? ` (+${data.delay_min}m)` : "";
    const stopStr = data.first_stop ? ` (${data.first_stop})` : "";

    if (data.walk_only || data.minutes <= 10) {
      return {
        ...fallback,
        tag: lang === "en" ? "Walkable · Live" : "Zu Fuß · Live",
        badge: lang === "en"
          ? `🚶 ${data.minutes} min walk · No transit needed`
          : `🚶 ${data.minutes} Min. zu Fuß · Kein ÖPNV nötig`,
        badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200"
      };
    }

    return {
      ...fallback,
      tag: `${data.source}`,
      badge: lang === "en"
        ? `🚇 ${data.minutes} min · ${lineStr}${stopStr}${depStr}${delayStr}`
        : `🚇 ${data.minutes} Min. · ${lineStr}${stopStr}${depStr}${delayStr}`,
      badgeClass: "bg-sky-50 text-sky-800 border-sky-200"
    };
  }

  async function enhanceStoreCards() {
    // 1. Alternative Märkte cards
    const container = document.getElementById("alt-markets-cards");
    if (container) {
      const cards = Array.from(container.querySelectorAll(":scope > div"));
      for (const card of cards) {
        if (card.dataset.transitEnhanced) continue;
        card.dataset.transitEnhanced = "1";

        const leftCol = card.querySelector("div");
        if (!leftCol) continue;
        const titleEl = leftCol.querySelector(".font-extrabold");
        const subEl = leftCol.querySelector(".text-xs");
        if (!titleEl) continue;

        const baseScoreText = subEl ? subEl.textContent : "90 / 100";
        const initial = quickEstimate(titleEl.textContent, baseScoreText);

        if (subEl) {
          subEl.innerHTML = `<span class="font-bold text-amber-600">★ ${initial.stars}</span> · ${baseScoreText} · <span class="sp-tag font-semibold text-slate-700">${initial.tag}</span>`;
        }

        const pillRow = document.createElement("div");
        pillRow.className = "mt-2 flex flex-wrap items-center gap-2";
        pillRow.innerHTML = `
          <span class="sp-badge inline-flex items-center px-2.5 py-1 rounded-full border text-[11px] font-bold ${initial.badgeClass}">${initial.badge}</span>
          <a href="${initial.routeUrl}" target="_blank" rel="noopener" onclick="event.stopPropagation()" class="inline-flex items-center px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800 text-[11px] font-extrabold transition">🗺️ Route ↗</a>
        `;
        leftCol.appendChild(pillRow);

        // Fetch real live BVG / VBB / DB timetable in background
        fetchLiveTransit(titleEl.textContent).then(live => {
          if (!live) return;
          const updated = formatLiveData(live, initial);
          const badgeEl = pillRow.querySelector(".sp-badge");
          const tagEl = subEl ? subEl.querySelector(".sp-tag") : null;
          if (badgeEl) {
            badgeEl.className = `sp-badge inline-flex items-center px-2.5 py-1 rounded-full border text-[11px] font-bold ${updated.badgeClass}`;
            badgeEl.textContent = updated.badge;
          }
          if (tagEl) tagEl.textContent = updated.tag;
        });
      }
    }

    // 2. Home dark store card live transit bar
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
      if (homeBadge.dataset.lastStore !== storeTitle) {
        homeBadge.dataset.lastStore = storeTitle;
        homeBadge.innerHTML = `
          <span class="sp-home-txt">${initial.badge}</span>
          <a href="${initial.routeUrl}" target="_blank" rel="noopener" class="underline font-bold text-lime-300 ml-2">Route ↗</a>
        `;
        fetchLiveTransit(storeTitle).then(live => {
          if (!live) return;
          const updated = formatLiveData(live, initial);
          const txt = homeBadge.querySelector(".sp-home-txt");
          if (txt) txt.textContent = updated.badge;
        });
      }
    }
  }

  window.addEventListener("DOMContentLoaded", () => {
    enhanceStoreCards();
    const target = document.getElementById("alt-markets-cards");
    if (target) {
      new MutationObserver(enhanceStoreCards).observe(target, { childList: true });
    }
    setInterval(enhanceStoreCards, 800);
  });
})();
