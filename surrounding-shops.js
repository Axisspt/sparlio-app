(function () {
  const RADIUS_OPTIONS = [1, 2.5, 5, 10];
  let selectedRadiusKm = parseFloat(localStorage.getItem("sparlio_radius_km") || "5");
  if (!RADIUS_OPTIONS.includes(selectedRadiusKm)) selectedRadiusKm = 5;

  let includedCustomShops = JSON.parse(localStorage.getItem("sparlio_included_shops") || "[]");

  const SPECIALTY_CATALOG = [
    {
      name: "Go Asia Supermarkt",
      type: "Asiamarkt",
      dist: "2.4 km",
      distNum: 2.4,
      keywords: ["kimchi", "tofu", "miso", "ramen", "udon", "sake", "mirin", "nori", "gochujang", "matcha", "sojasauce", "edamame", "kokosmilch", "basmati", "ingwer"]
    },
    {
      name: "Bereket Market (Halal-Fleischerei)",
      type: "Türkischer Supermarkt & Metzgerei",
      dist: "2.1 km",
      distNum: 2.1,
      keywords: ["ziege", "ziegenfleisch", "goat", "mutton", "lamm", "halal", "sucuk", "pastirma", "yufka", "ayran", "bulgur", "fladenbrot", "granatapfel"]
    },
    {
      name: "Maedah Foods & Indian Store",
      type: "Indisches & Asiatisches Fachgeschäft",
      dist: "2.5 km",
      distNum: 2.5,
      keywords: ["paneer", "okra", "bhindi", "atta", "dal", "ghee", "masala", "basmati", "kurkuma", "papad", "samosa", "karela", "methi", "kichererbsen"]
    },
    {
      name: "Denns BioMarkt",
      type: "Bio-Supermarkt",
      dist: "1.3 km",
      distNum: 1.3,
      keywords: ["bio", "vegan", "tofu", "tempeh", "seitan", "hafer", "dinkel", "quinoa", "matcha", "trüffel"]
    },
    {
      name: "Kaufland Berlin",
      type: "Vollsortimenter / Großmarkt",
      dist: "3.2 km",
      distNum: 3.2,
      keywords: ["trüffel", "rotwein", "parmesan", "fisch", "lachs", "garnelen", "gewürz", "spezial"]
    },
    {
      name: "Afro- & International Shop Berlin",
      type: "Internationaler Spezialitätenmarkt",
      dist: "3.6 km",
      distNum: 3.6,
      keywords: ["ziege", "goat", "plantain", "kochbanane", "maniok", "cassava", "yams", "fufu", "hibiskus"]
    },
    {
      name: "dm-drogerie markt / Rossmann",
      type: "Drogerie & Bio-Food",
      dist: "0.7 km",
      distNum: 0.7,
      keywords: ["protein", "nüsse", "mandel", "tee", "shampoo", "zahnpasta", "duschgel", "baby"]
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

  window.toggleIncludeCustomShop = function (shopName) {
    const idx = includedCustomShops.indexOf(shopName);
    if (idx >= 0) {
      includedCustomShops.splice(idx, 1);
    } else {
      includedCustomShops.push(shopName);
    }
    localStorage.setItem("sparlio_included_shops", JSON.stringify(includedCustomShops));
    if (typeof renderAll === "function") renderAll();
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
    return (shop.keywords || []).some(k => low.includes(k)) ||
      ((low.includes("ziege") || low.includes("goat") || low.includes("lamm") || low.includes("halal")) && (sText.includes("butcher") || sText.includes("halal") || sText.includes("bereket") || sText.includes("türk") || sText.includes("afro"))) ||
      ((low.includes("paneer") || low.includes("okra") || low.includes("masala") || low.includes("dal") || low.includes("ghee") || low.includes("atta")) && (sText.includes("ind") || sText.includes("maedah") || sText.includes("asian") || sText.includes("spices"))) ||
      ((low.includes("kimchi") || low.includes("tofu") || low.includes("miso") || low.includes("ramen") || low.includes("udon") || low.includes("soja")) && (sText.includes("asia") || sText.includes("go asia") || sText.includes("bio"))) ||
      ((low.includes("plantain") || low.includes("kochbanane") || low.includes("maniok") || low.includes("yams")) && sText.includes("afro"));
  }

  async function fetchShopsWithinRadius() {
    const lat = (typeof state !== "undefined" && state.location && state.location.lat) ? state.location.lat : 52.5200;
    const lon = (typeof state !== "undefined" && state.location && state.location.lon) ? state.location.lon : 13.4050;
    const sig = `${lat.toFixed(3)},${lon.toFixed(3)},${selectedRadiusKm}`;
    if (liveShopsCache && lastQuerySignature === sig) return liveShopsCache;

    const merged = [...SPECIALTY_CATALOG];

    try {
      const meters = Math.round(selectedRadiusKm * 1000);
      const query = `[out:json][timeout:6];(node["shop"~"supermarket|convenience|butcher|greengrocer|organic|deli|health_food|chemist|asian|spices"](around:${meters},${lat},${lon}););out body 50;`;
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
          const shopTag = el.tags.shop || "supermarket";
          const cuisine = el.tags.cuisine || "";
          merged.push({
            name,
            type: `${shopTag}${cuisine ? " · " + cuisine : ""}`,
            dist: `${d} km`,
            distNum: d,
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
      <div class="flex flex-wrap items-center gap-2 mt-2">
        <span class="text-xs font-bold text-slate-600">${lang === "en" ? "Search radius:" : "Suchradius (Umkreis):"}</span>
        ${RADIUS_OPTIONS.map(km => {
          const active = km === selectedRadiusKm;
          const cls = active
            ? "bg-[#163020] text-white border-[#163020]"
            : "bg-slate-100 text-slate-700 border-slate-200 hover:bg-slate-200";
          return `<button type="button" onclick="setSparlioRadius(${km})" class="text-xs font-extrabold px-3 py-1 rounded-full border ${cls}">${km} km</button>`;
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

  async function renderSmartSurroundingAndSuggestions() {
    const altCards = document.getElementById("alt-markets-cards");
    if (!altCards || !altCards.parentElement) return;
    altCards.style.display = "";

    let box = document.getElementById("all-surrounding-shops-box");
    if (!box) {
      box = document.createElement("div");
      box.id = "all-surrounding-shops-box";
      box.className = "mt-4 p-4 rounded-2xl border border-slate-200 bg-white space-y-3 shadow-sm";
      altCards.parentElement.appendChild(box);
    }

    const cur = state.lists[state.activeId];
    const checkedItems = cur ? cur.items.filter(i => i.checked) : [];
    const shops = await fetchShopsWithinRadius();

    const suggestions = [];
    checkedItems.forEach(it => {
      const matchingShops = shops.filter(s => matchItemToShop(it.name, s));
      if (matchingShops.length > 0) {
        suggestions.push({ item: it.name, shops: matchingShops.slice(0, 2) });
      }
    });

    const suggestionBannerHtml = suggestions.length > 0 ? `
      <div class="p-3 rounded-xl bg-amber-50 border border-amber-200 space-y-1.5">
        <div class="text-xs font-extrabold text-amber-950">
          💡 ${lang === "en"
            ? "Not in the 5 major supermarkets? Suggested surrounding shops for your items:"
            : "Nicht in den 5 Hauptmärkten? Passende Geschäfte in deiner Umgebung:"}
        </div>
        ${suggestions.map(s => `
          <div class="text-[11px] bg-white px-2.5 py-1.5 rounded-lg border border-amber-200 flex flex-wrap items-center justify-between gap-2">
            <div><strong>${s.item}</strong> → ${lang === "en" ? "available or likely in" : "erhältlich / möglich bei"} <span class="font-extrabold text-emerald-900">${s.shops.map(x => x.name).join(" · ")}</span></div>
            ${!includedCustomShops.includes(s.shops[0].name)
              ? `<button type="button" onclick="toggleIncludeCustomShop('${s.shops[0].name.replace(/'/g, "\\'")}')" class="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-[#b8f34d] text-[#163020]">+ ${s.shops[0].name} ${lang === "en" ? "include" : "aufnehmen"}</button>`
              : `<span class="text-[10px] font-extrabold text-emerald-700">✓ ${lang === "en" ? "Included" : "Aufgenommen"}</span>`
            }
          </div>
        `).join("")}
      </div>
    ` : "";

    const includedNoticeHtml = includedCustomShops.length > 0 ? `
      <div class="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-950">
        <strong>✓ ${lang === "en" ? "Your extra selected shops:" : "Zusätzlich ausgewählte Märkte:"}</strong> ${includedCustomShops.join(", ")}
      </div>
    ` : "";

    const cardsHtml = shops.slice(0, 15).map(shop => {
      const matchedItems = checkedItems.filter(it => matchItemToShop(it.name, shop));
      const isIncluded = includedCustomShops.includes(shop.name);
      const mapsHref = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(shop.name + " Berlin")}`;
      const safeName = shop.name.replace(/'/g, "\\'");

      const statusPill = matchedItems.length > 0
        ? `<span class="text-[11px] font-extrabold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">🟢 ${lang === "en" ? "Available / likely:" : "Passend für:"} ${matchedItems.map(m => m.name).join(", ")}</span>`
        : `<span class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">${shop.type}</span>`;

      const includeBtnClass = isIncluded
        ? "bg-[#163020] text-white border-[#163020]"
        : "bg-white text-[#163020] border-slate-300 hover:bg-slate-100";

      return `
        <div class="p-3 rounded-xl border ${isIncluded ? "border-[#163020] bg-emerald-50/30" : "border-slate-100 bg-slate-50/70"} flex flex-col gap-2">
          <div class="flex items-center justify-between gap-2">
            <div class="font-extrabold text-xs text-slate-900">${shop.name}</div>
            <div class="text-[11px] font-bold text-slate-500 whitespace-nowrap">📍 ${shop.dist}</div>
          </div>
          <div class="flex flex-wrap items-center justify-between gap-2">
            ${statusPill}
            <div class="flex items-center gap-2">
              <button type="button" onclick="toggleIncludeCustomShop('${safeName}')" class="text-[11px] font-extrabold px-2.5 py-1 rounded-full border ${includeBtnClass}">
                ${isIncluded ? (lang === "en" ? "✓ Included" : "✓ Im Vergleich") : (lang === "en" ? "+ Include shop" : "+ Markt aufnehmen")}
              </button>
              <a href="${mapsHref}" target="_blank" rel="noopener noreferrer" class="text-[11px] font-extrabold text-[#163020] underline">
                Maps →
              </a>
            </div>
          </div>
        </div>
      `;
    }).join("");

    box.innerHTML = `
      <div>
        <div class="font-extrabold text-base text-[#163020]">
          🌍 ${lang === "en"
            ? `Surrounding Shops & Specialty Stores (${shops.length} within ${selectedRadiusKm} km)`
            : `Umliegende Geschäfte & Fachmärkte (${shops.length} im Umkreis von ${selectedRadiusKm} km)`}
        </div>
        ${renderRadiusPillsHtml()}
      </div>
      ${suggestionBannerHtml}
      ${includedNoticeHtml}
      <div class="space-y-2 max-h-[420px] overflow-y-auto pr-1">${cardsHtml}</div>
    `;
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
