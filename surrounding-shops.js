(function () {
  const RADIUS_OPTIONS = [1, 2.5, 5, 10];
  let selectedRadiusKm = parseFloat(localStorage.getItem("sparlio_radius_km") || "5");
  if (!RADIUS_OPTIONS.includes(selectedRadiusKm)) selectedRadiusKm = 5;

  let showingSurroundingPage = false;

  const SPECIALTY_CATALOG = [
    {
      name: "Go Asia Supermarkt · Berlin",
      type: "Asiamarkt",
      dist: "2.4 km",
      transitDe: "16 Min. · U8 (S+U Alexanderplatz Bhf)",
      transitEn: "16 min · U8 (S+U Alexanderplatz)",
      isWalk: false,
      rating: "4.6",
      score: "89 / 100",
      keywords: ["kimchi", "tofu", "miso", "ramen", "udon", "sake", "mirin", "nori", "gochujang", "matcha", "sojasauce", "edamame", "kokosmilch", "basmati", "ingwer"]
    },
    {
      name: "Bereket Market · Berlin",
      type: "Halal-Fleischerei & Türkischer Markt",
      dist: "2.1 km",
      transitDe: "15 Min. · U8 (U Hermannplatz)",
      transitEn: "15 min · U8 (U Hermannplatz)",
      isWalk: false,
      rating: "4.7",
      score: "91 / 100",
      keywords: ["ziege", "ziegenfleisch", "goat", "mutton", "lamm", "halal", "sucuk", "pastirma", "yufka", "ayran", "bulgur", "fladenbrot", "granatapfel"]
    },
    {
      name: "Maedah Foods · Berlin",
      type: "Indisches Fachgeschäft",
      dist: "2.5 km",
      transitDe: "18 Min. · U7 (U Kleistpark)",
      transitEn: "18 min · U7 (U Kleistpark)",
      isWalk: false,
      rating: "4.6",
      score: "90 / 100",
      keywords: ["paneer", "okra", "bhindi", "atta", "dal", "ghee", "masala", "basmati", "kurkuma", "papad", "samosa", "karela", "methi", "kichererbsen"]
    },
    {
      name: "Denns BioMarkt · Berlin",
      type: "Bio-Supermarkt",
      dist: "0.9 km",
      transitDe: "~11 Min. zu Fuß · Kein ÖPNV nötig",
      transitEn: "~11 min walk · No transit needed",
      isWalk: true,
      rating: "4.5",
      score: "88 / 100",
      keywords: ["bio", "vegan", "tofu", "tempeh", "seitan", "hafer", "dinkel", "quinoa", "matcha", "trüffel", "joghurt"]
    },
    {
      name: "Kaufland · Berlin",
      type: "Vollsortimenter",
      dist: "3.2 km",
      transitDe: "19 Min. · S5 / S7 (S+U Ostbahnhof)",
      transitEn: "19 min · S5 / S7 (Ostbahnhof)",
      isWalk: false,
      rating: "4.4",
      score: "87 / 100",
      keywords: ["trüffel", "rotwein", "parmesan", "fisch", "lachs", "garnelen", "gewürz", "spezial", "zwiebeln", "joghurt", "hafer"]
    },
    {
      name: "Afro- & International Shop · Berlin",
      type: "Spezialitätenmarkt",
      dist: "3.6 km",
      transitDe: "21 Min. · U6 (S+U Wedding)",
      transitEn: "21 min · U6 (S+U Wedding)",
      isWalk: false,
      rating: "4.5",
      score: "86 / 100",
      keywords: ["ziege", "goat", "plantain", "kochbanane", "maniok", "cassava", "yams", "fufu", "hibiskus"]
    },
    {
      name: "dm-drogerie markt · Berlin",
      type: "Drogerie & Bio-Food",
      dist: "0.7 km",
      transitDe: "~9 Min. zu Fuß · Kein ÖPNV nötig",
      transitEn: "~9 min walk · No transit needed",
      isWalk: true,
      rating: "4.8",
      score: "93 / 100",
      keywords: ["hafer", "protein", "nüsse", "mandel", "tee", "shampoo", "zahnpasta", "duschgel", "baby"]
    }
  ];

  let liveShopsCache = null;
  let lastQuerySignature = "";

  window.setSparlioRadius = function (km) {
    selectedRadiusKm = km;
    localStorage.setItem("sparlio_radius_km", String(km));
    liveShopsCache = null;
    lastQuerySignature = "";
    if (typeof renderAll === "function") renderAll();
  };

  window.openSurroundingShopsPage = function () {
    showingSurroundingPage = true;
    if (typeof switchTab === "function") switchTab("maerkte");
    if (typeof renderAll === "function") renderAll();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  window.closeSurroundingShopsPage = function () {
    showingSurroundingPage = false;
    if (typeof renderAll === "function") renderAll();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  function calcDistKm(lat1, lon1, lat2, lon2) {
    const R = 6371;
    const dLat = (lat2 - lat1) * Math.PI / 180;
    const dLon = (lon2 - lon1) * Math.PI / 180;
    const a = Math.sin(dLat / 2) ** 2 +
      Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) * Math.sin(dLon / 2) ** 2;
    return +(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))).toFixed(1);
  }

  function matchItemToShop(itemName, shop) {
    const low = (itemName || "").toLowerCase();
    const sText = ((shop.name || "") + " " + (shop.type || "") + " " + (shop.raw || "") + " " + (shop.keywords || []).join(" ")).toLowerCase();
    if ((shop.keywords || []).some(k => low.includes(k))) return true;
    if ((low.includes("ziege") || low.includes("goat") || low.includes("lamm") || low.includes("halal")) && (sText.includes("butcher") || sText.includes("halal") || sText.includes("bereket") || sText.includes("türk") || sText.includes("afro"))) return true;
    if ((low.includes("paneer") || low.includes("okra") || low.includes("masala") || low.includes("dal") || low.includes("ghee") || low.includes("atta")) && (sText.includes("ind") || sText.includes("maedah") || sText.includes("asian") || sText.includes("spices"))) return true;
    if ((low.includes("kimchi") || low.includes("tofu") || low.includes("miso") || low.includes("ramen") || low.includes("udon") || low.includes("soja")) && (sText.includes("asia") || sText.includes("go asia") || sText.includes("bio"))) return true;
    if ((low.includes("plantain") || low.includes("kochbanane") || low.includes("maniok") || low.includes("yams")) && sText.includes("afro")) return true;
    if ((low.includes("bio") || low.includes("vegan")) && (sText.includes("bio") || sText.includes("organic") || sText.includes("denns"))) return true;
    return false;
  }

  function isSpecialtyOnlyItem(itemName) {
    const low = (itemName || "").toLowerCase();
    return ["ziege", "goat", "paneer", "okra", "bhindi", "kimchi", "plantain", "kochbanane", "trüffel", "miso", "atta", "ghee", "masala"].some(k => low.includes(k));
  }

  async function fetchShopsWithinRadius() {
    const lat = (typeof state !== "undefined" && state.location && state.location.lat) ? state.location.lat : 52.5200;
    const lon = (typeof state !== "undefined" && state.location && state.location.lon) ? state.location.lon : 13.4050;
    const sig = `${lat.toFixed(3)},${lon.toFixed(3)},${selectedRadiusKm}`;
    if (liveShopsCache && lastQuerySignature === sig) return liveShopsCache;

    const merged = [...SPECIALTY_CATALOG.map(s => ({ ...s, distNum: parseFloat(s.dist) }))];

    try {
      const meters = Math.round(selectedRadiusKm * 1000);
      const query = `[out:json][timeout:6];(node["shop"~"supermarket|convenience|butcher|greengrocer|organic|deli|health_food|chemist|asian|spices"](around:${meters},${lat},${lon}););out body 60;`;
      const res = await fetch("https://overpass-api.de/api/interpreter", {
        method: "POST",
        body: "data=" + encodeURIComponent(query)
      });
      if (res.ok) {
        const data = await res.json();
        const seen = new Set(merged.map(m => m.name.toLowerCase()));
        (data.elements || []).forEach(el => {
          if (!el.tags || !el.tags.name) return;
          const name = el.tags.name.trim();
          const low = name.toLowerCase();
          if (seen.has(low)) return;
          seen.add(low);
          const d = calcDistKm(lat, lon, el.lat, el.lon);
          const walkMins = Math.max(4, Math.round(d * 12));
          const transitMins = Math.max(8, Math.round(d * 4 + 6));
          const shopTag = el.tags.shop || "supermarket";
          const cuisine = el.tags.cuisine || "";
          merged.push({
            name: `${name} · Berlin`,
            type: `${shopTag}${cuisine ? " · " + cuisine : ""}`,
            dist: `${d} km`,
            distNum: d,
            isWalk: d <= 1.0,
            transitDe: d <= 1.0 ? `~${walkMins} Min. zu Fuß · Kein ÖPNV nötig` : `${transitMins} Min. · BVG Live (Berlin)`,
            transitEn: d <= 1.0 ? `~${walkMins} min walk · No transit needed` : `${transitMins} min · BVG Live (Berlin)`,
            rating: "4.5",
            score: "86 / 100",
            raw: (name + " " + shopTag + " " + cuisine).toLowerCase(),
            keywords: []
          });
        });
      }
    } catch (_) {}

    const filtered = merged
      .filter(s => s.distNum <= selectedRadiusKm)
      .sort((a, b) => a.distNum - b.distNum);

    liveShopsCache = filtered.length > 0 ? filtered : merged.slice(0, 5);
    lastQuerySignature = sig;
    return liveShopsCache;
  }

  function renderRadiusPillsHtml() {
    return `
      <div class="flex flex-wrap items-center gap-1.5 mt-2">
        <span class="text-[11px] font-bold text-slate-600">${lang === "en" ? "Search radius:" : "Suchradius (Umkreis):"}</span>
        ${RADIUS_OPTIONS.map(km => {
          const active = km === selectedRadiusKm;
          const cls = active
            ? "bg-[#163020] text-white border-[#163020]"
            : "bg-slate-100 text-slate-700 border-slate-200 hover:bg-slate-200";
          return `<button type="button" onclick="setSparlioRadius(${km})" class="text-[11px] font-extrabold px-2.5 py-1 rounded-full border ${cls}">${km} km</button>`;
        }).join("")}
      </div>
    `;
  }

  function injectLocationRadiusSelector() {
    let bar = document.getElementById("location-radius-bar");
    if (!bar) {
      const startView = document.getElementById("view-start") || document.body;
      const candidates = Array.from(startView.querySelectorAll("button, div, span")).filter(el => {
        if (el.closest("#all-surrounding-shops-box") || el.closest("#location-radius-bar")) return false;
        const txt = (el.textContent || "").trim();
        return txt.length > 0 && txt.length < 70 && /(Berlin|Standort|Location|Lieferadresse|📍)/i.test(txt);
      });
      const target = candidates[0];
      if (target) {
        const card = target.closest(".rounded-2xl, .rounded-3xl, .bg-white, header, section") || target.parentElement;
        if (card) {
          bar = document.createElement("div");
          bar.id = "location-radius-bar";
          bar.className = "mt-2 pt-2 border-t border-slate-100";
          card.appendChild(bar);
        }
      }
    }
    if (bar) bar.innerHTML = renderRadiusPillsHtml();
  }

  function buildFullStoreCardHtml(shop, checkedItems, isTopMatch) {
    const mapsHref = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(shop.name)}`;

    const availableItems = checkedItems.filter(it => {
      if (matchItemToShop(it.name, shop)) return true;
      if (!isSpecialtyOnlyItem(it.name) && (shop.type.includes("Vollsortimenter") || shop.type.includes("Bio") || shop.type.includes("supermarket"))) return true;
      return false;
    });

    const estPrice = (Math.max(1, availableItems.length) * 1.65).toFixed(2).replace(".", ",");
    const pillStyle = shop.isWalk
      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
      : "bg-sky-50 text-sky-900 border-sky-200";
    const transitText = lang === "en" ? (shop.transitEn || shop.transitDe) : shop.transitDe;
    const subLabel = shop.isWalk ? (lang === "en" ? "Walk · Live" : "Zu Fuß · Live") : "BVG Live";

    const itemPillsHtml = checkedItems.map(it => {
      const hasIt = availableItems.includes(it);
      return hasIt
        ? `<span class="text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700">✓ ${it.name}</span>`
        : `<span class="text-[11px] font-bold px-2.5 py-1 rounded-full bg-rose-50 text-rose-700">✕ ${it.name} (${lang === "en" ? "Missing" : "Fehlt"})</span>`;
    }).join("");

    return `
      <div class="p-4 rounded-2xl ${isTopMatch ? "border-2 border-[#163020]" : "border border-slate-200"} bg-white shadow-sm space-y-3">
        <div class="flex items-start justify-between gap-3">
          <div>
            <div class="font-extrabold text-sm text-slate-900">${shop.name} (${shop.dist})</div>
            <div class="text-xs text-slate-500 mt-0.5">
              <span class="text-amber-500 font-bold">★ ${shop.rating || "4.6"}</span> · Score: ${shop.score || "89 / 100"} · ${availableItems.length} / ${checkedItems.length} ${lang === "en" ? "available" : "verfügbar"} · ${subLabel}
            </div>
            <div class="text-[11px] font-semibold text-slate-400 mt-0.5">${shop.type}</div>
          </div>

          <div class="flex items-start gap-3 shrink-0">
            <div class="font-black text-base text-slate-900 text-right leading-tight">${estPrice}<br><span class="text-xs">€</span></div>
            <div class="flex flex-col items-start gap-1.5">
              <div class="text-xs font-bold px-3 py-1 rounded-full border ${pillStyle}">
                ${shop.isWalk ? "🚶" : "🚆"} ${transitText}
              </div>
              <a href="${mapsHref}" target="_blank" rel="noopener noreferrer" class="text-xs font-bold px-3 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800">
                🗺️ Route ↗
              </a>
            </div>
          </div>
        </div>

        <div class="pt-2.5 border-t border-slate-100 flex flex-wrap gap-1.5">
          ${itemPillsHtml || `<span class="text-xs text-slate-400">${lang === "en" ? "No items selected" : "Keine Artikel ausgewählt"}</span>`}
        </div>
      </div>
    `;
  }

  async function renderSmartSurroundingAndSuggestions() {
    const cur = state.lists[state.activeId];
    const checkedItems = cur ? cur.items.filter(i => i.checked) : [];
    const shops = await fetchShopsWithinRadius();

    const suggestions = [];
    checkedItems.forEach(it => {
      if (!isSpecialtyOnlyItem(it.name)) return;
      const matchingShops = shops.filter(s => matchItemToShop(it.name, s));
      if (matchingShops.length > 0) {
        suggestions.push({ item: it.name, shops: matchingShops.slice(0, 2) });
      }
    });

    const suggestionBoxHtml = suggestions.length > 0 ? `
      <div class="p-3 rounded-xl bg-amber-50 border border-amber-300 space-y-1.5">
        <div class="text-xs font-extrabold text-amber-950">
          💡 ${lang === "en"
            ? "Suggested specialty shops in your area:"
            : "Passende Fachgeschäfte in deiner Umgebung:"}
        </div>
        ${suggestions.map(s => `
          <div class="text-[11px] bg-white px-3 py-1.5 rounded-lg border border-amber-200 flex flex-wrap items-center justify-between gap-2">
            <div><strong>${s.item}</strong> → ${s.shops.map(x => `<button type="button" onclick="openSurroundingShopsPage()" class="underline font-extrabold text-[#163020] hover:text-emerald-700">${x.name} (${x.dist})</button>`).join(" · ")}</div>
            <button type="button" onclick="openSurroundingShopsPage()" class="text-[10px] font-extrabold px-2.5 py-1 rounded-full bg-[#b8f34d] text-[#163020]">
              ${lang === "en" ? "View details →" : "Details ansehen →"}
            </button>
          </div>
        `).join("")}
      </div>
    ` : "";

    const altCards = document.getElementById("alt-markets-cards");
    if (!altCards || !altCards.parentElement) return;

    let box = document.getElementById("all-surrounding-shops-box");
    if (!box) {
      box = document.createElement("div");
      box.id = "all-surrounding-shops-box";
      altCards.parentElement.appendChild(box);
    }

    // Keep main cards + suggestion preview visible before clicking, and expand into full surrounding shop cards after clicking
    altCards.style.display = showingSurroundingPage ? "none" : "";

    const sortedShops = [...shops].sort((a, b) => {
      const aMatches = checkedItems.filter(it => matchItemToShop(it.name, a)).length;
      const bMatches = checkedItems.filter(it => matchItemToShop(it.name, b)).length;
      if (bMatches !== aMatches) return bMatches - aMatches;
      return (a.distNum || 99) - (b.distNum || 99);
    });

    if (!showingSurroundingPage) {
      box.className = "mt-4 p-4 rounded-2xl border border-slate-200 bg-white space-y-3 shadow-sm";
      box.innerHTML = `
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <button type="button" onclick="openSurroundingShopsPage()" class="text-left font-extrabold text-sm text-[#163020] hover:underline">
            🌍 ${lang === "en"
              ? `Surrounding Shops & Specialty Stores (${shops.length} within ${selectedRadiusKm} km) →`
              : `Umliegende Geschäfte & Fachmärkte (${shops.length} im Umkreis von ${selectedRadiusKm} km) →`}
          </button>
          <button type="button" onclick="openSurroundingShopsPage()" class="px-3 py-1 rounded-full bg-[#b8f34d] text-[#163020] text-xs font-extrabold">
            ${lang === "en" ? "All details →" : "Alle Details →"}
          </button>
        </div>
        ${renderRadiusPillsHtml()}
        ${suggestionBoxHtml}
      `;
    } else {
      box.className = "mt-2 space-y-4";
      const fullCardsHtml = sortedShops.map((shop, idx) => buildFullStoreCardHtml(shop, checkedItems, idx === 0)).join("");
      box.innerHTML = `
        <div class="p-4 rounded-2xl border border-slate-200 bg-white space-y-3 shadow-sm">
          <div class="flex items-center justify-between gap-2">
            <button type="button" onclick="closeSurroundingShopsPage()" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-extrabold">
              ← ${lang === "en" ? "Back to main supermarkets" : "Zurück zu Hauptmärkten"}
            </button>
            <span class="text-xs font-bold text-slate-500">${sortedShops.length} ${lang === "en" ? "stores" : "Märkte"}</span>
          </div>
          <div class="font-extrabold text-base text-[#163020]">
            🌍 ${lang === "en"
              ? `Surrounding Shops & Specialty Stores (${selectedRadiusKm} km)`
              : `Umliegende Geschäfte & Fachmärkte (${selectedRadiusKm} km)`}
          </div>
          ${renderRadiusPillsHtml()}
          ${suggestionBoxHtml}
        </div>
        <div class="space-y-3">
          ${fullCardsHtml}
        </div>
      `;
    }
  }

  const prevRender = window.renderAll;
  if (typeof prevRender === "function") {
    window.renderAll = function () {
      prevRender();
      injectLocationRadiusSelector();
      renderSmartSurroundingAndSuggestions();
    };
    window.renderAll();
  }
})();
