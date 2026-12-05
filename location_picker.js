(function () {
  const ADDR_KEY = "sparlio_structured_address_v1";
  const GLOBAL_KEY = "sparlio_global_loc";
  const LOC_KEY = "sparlio_location";

  function readJSON(key) {
    try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { return null; }
  }

  function getSavedLocation() {
    const saved = readJSON(ADDR_KEY);
    if (saved && typeof saved === "object") return saved;
    return {
      label: "",
      street: "",
      zip: "",
      city: "",
      countryCode: "",
      lat: null,
      lon: null,
      floor: "",
      phone: ""
    };
  }

  function placeFromAddress(a, item) {
    const street = [a.road, a.house_number].filter(Boolean).join(" ");
    const city = a.city || a.town || a.village || a.municipality || a.county || a.state || "";
    const country = a.country || "";
    const countryCode = (a.country_code || "").toLowerCase();
    const district = a.suburb || a.neighbourhood || a.city_district || "";
    const head = street || district || city || (item && item.display_name ? item.display_name.split(",")[0] : "");
    const labelParts = [];
    if (head) labelParts.push(head);
    if (city && head !== city) labelParts.push(city);
    if (country && !labelParts.some(p => p.toLowerCase() === country.toLowerCase())) labelParts.push(country);
    const subTitle = [a.postcode, district && district !== head ? district : "", city && city !== head ? city : "", country]
      .filter(Boolean).join(" ");
    return {
      label: labelParts.join(", ") || head || city || country,
      street: street || head,
      zip: a.postcode || "",
      city: city || head,
      country,
      countryCode,
      shortTitle: head,
      subTitle
    };
  }

  function persistLocal(data) {
    const prev = getSavedLocation();
    const merged = { ...prev, ...data };
    if (!merged.label) merged.label = [merged.street, merged.city, merged.country].filter(Boolean).join(", ");
    localStorage.setItem(ADDR_KEY, JSON.stringify(merged));
    const globalLoc = {
      label: merged.label || "",
      city: merged.city || "",
      countryCode: (merged.countryCode || "").toLowerCase(),
      lat: merged.lat,
      lon: merged.lon
    };
    localStorage.setItem(GLOBAL_KEY, JSON.stringify(globalLoc));
    localStorage.setItem(LOC_KEY, JSON.stringify({
      ...globalLoc,
      name: merged.label || merged.city || ""
    }));
    return merged;
  }

  function authHeaders(extra) {
    const headers = Object.assign({ "Content-Type": "application/json" }, extra || {});
    try {
      const u = JSON.parse(localStorage.getItem("sparlio_active_user_v1") || "null");
      if (u && u.token) {
        headers["Authorization"] = "Bearer " + u.token;
        headers["X-Sparlio-Token"] = u.token;
      }
    } catch (e) {}
    return headers;
  }

  async function postLocation(loc) {
    if (typeof loc.lat !== "number" || typeof loc.lon !== "number") return;
    try {
      await fetch("/api/location", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          label: loc.label || "",
          city: loc.city || "",
          countryCode: loc.countryCode || "",
          lat: loc.lat,
          lon: loc.lon
        })
      });
    } catch (e) {}
  }

  function updateHeaderPill(loc) {
    const pill = document.getElementById("sp-header-location-btn");
    if (!pill) return;
    const text = loc && (loc.label || loc.city)
      ? `📍 ${loc.label || loc.city}`
      : "📍 Standort wählen";
    pill.textContent = text;
  }

  function applyLocation(data, opts) {
    const merged = persistLocal(data);
    updateHeaderPill(merged);
    const streetEl = document.getElementById("addr-street");
    const zipEl = document.getElementById("addr-zip");
    const cityEl = document.getElementById("addr-city");
    if (streetEl && merged.street) streetEl.value = merged.street;
    if (zipEl && merged.zip) zipEl.value = merged.zip;
    if (cityEl && merged.city) cityEl.value = merged.city;
    const modal = document.getElementById("sp-location-modal");
    if (modal && (!opts || !opts.keepOpen)) modal.classList.add("hidden");
    if (!opts || !opts.skipPost) postLocation(merged);
    if (typeof window.__sparlioInvalidateShops === "function") window.__sparlioInvalidateShops();
    if (typeof window.sparlioOnLocationSaved === "function") window.sparlioOnLocationSaved(merged);
    else if (typeof window.renderAll === "function") window.renderAll();
    return merged;
  }

  window.sparlioPersistLocation = function (data) {
    return applyLocation(data);
  };

  function buildLocationModal() {
    if (document.getElementById("sp-location-modal")) return;
    const modal = document.createElement("div");
    modal.id = "sp-location-modal";
    modal.className = "hidden fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-end sm:items-center justify-center p-4";
    modal.innerHTML = `
      <div class="bg-white w-full max-w-md rounded-3xl p-6 shadow-2xl border border-slate-100 space-y-4">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="text-lg font-extrabold text-slate-900">Standort festlegen</h3>
            <p class="text-xs text-slate-500">Für echte Märkte, Entfernung und ÖPNV — weltweit</p>
          </div>
          <button type="button" id="sp-loc-close" class="w-8 h-8 rounded-full bg-slate-100 text-slate-600 font-bold text-xs">✕</button>
        </div>
        <button type="button" id="sp-loc-gps-trigger" class="w-full py-3.5 px-4 rounded-2xl bg-[#163020] hover:bg-emerald-900 text-white font-extrabold text-xs flex items-center justify-center gap-2 shadow-sm transition">
          <span>📍</span>
          <span id="sp-loc-gps-text">Aktuellen Standort verwenden (GPS)</span>
        </button>
        <div id="sp-loc-status" class="hidden text-xs p-3 rounded-xl font-semibold"></div>
        <div class="space-y-2 pt-1">
          <label class="text-xs font-bold text-slate-600">Ort, Stadtteil oder Adresse suchen</label>
          <div class="flex gap-2">
            <input id="sp-loc-search-input" type="text" placeholder="z. B. Adlershof, Kathmandu, Chitwan, Delhi..." class="flex-1 border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:border-emerald-600">
            <button type="button" id="sp-loc-search-btn" class="px-4 py-2.5 rounded-xl bg-lime-300 text-emerald-950 font-extrabold text-xs">Suchen</button>
          </div>
          <div id="sp-loc-results" class="space-y-1.5 max-h-52 overflow-y-auto"></div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById("sp-loc-close").onclick = () => modal.classList.add("hidden");
    modal.onclick = (e) => { if (e.target === modal) modal.classList.add("hidden"); };

    const showStatus = (msg, isErr = false) => {
      const el = document.getElementById("sp-loc-status");
      el.textContent = msg;
      el.className = isErr
        ? "text-xs p-3 rounded-xl font-semibold bg-red-50 text-red-700"
        : "text-xs p-3 rounded-xl font-semibold bg-emerald-50 text-emerald-800";
      el.classList.remove("hidden");
    };

    document.getElementById("sp-loc-gps-trigger").onclick = async () => {
      const btnText = document.getElementById("sp-loc-gps-text");
      if (!navigator.geolocation) return showStatus("Dein Browser unterstützt kein GPS.", true);
      if (navigator.permissions && navigator.permissions.query) {
        try {
          const perm = await navigator.permissions.query({ name: "geolocation" });
          if (perm.state === "denied") {
            return showStatus("Standort-Berechtigung ist im Browser blockiert. Bitte erlaube den Standort neben der Adresszeile.", true);
          }
        } catch (e) {}
      }
      btnText.textContent = "Frage Standort-Berechtigung an...";
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const { latitude, longitude } = pos.coords;
          btnText.textContent = "Ermittle Adresse...";
          try {
            const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${latitude}&lon=${longitude}&addressdetails=1`, {
              headers: { "Accept-Language": "de,en" }
            });
            const data = await res.json();
            const parsed = placeFromAddress(data.address || {}, data);
            applyLocation({ ...parsed, lat: latitude, lon: longitude }, { keepOpen: true });
            btnText.textContent = "✓ Standort aktiv";
            showStatus(`Standort gesetzt: ${parsed.label}`);
            setTimeout(() => modal.classList.add("hidden"), 600);
          } catch (err) {
            const fallbackLabel = `GPS (${latitude.toFixed(3)}, ${longitude.toFixed(3)})`;
            applyLocation({ label: fallbackLabel, city: "", countryCode: "", lat: latitude, lon: longitude }, { keepOpen: true });
            btnText.textContent = "✓ GPS aktiv";
            setTimeout(() => modal.classList.add("hidden"), 600);
          }
        },
        (err) => {
          btnText.textContent = "Aktuellen Standort verwenden (GPS)";
          if (err.code === 1) showStatus("Berechtigung verweigert. Bitte erlaube den Standortzugriff oder suche unten den Ort.", true);
          else showStatus("GPS-Signal konnte nicht ermittelt werden. Bitte den Ort unten suchen.", true);
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
      );
    };

    const runAddressSearch = async () => {
      const q = document.getElementById("sp-loc-search-input").value.trim();
      const resultsBox = document.getElementById("sp-loc-results");
      if (!q) return;
      resultsBox.innerHTML = `<div class="text-xs text-slate-400 py-1">Suche weltweit…</div>`;
      try {
        const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&addressdetails=1&limit=6&q=${encodeURIComponent(q)}`, {
          headers: { "Accept-Language": "de,en" }
        });
        const list = await res.json();
        if (!list.length) {
          resultsBox.innerHTML = `<div class="text-xs text-slate-500 py-1">Keine Treffer gefunden.</div>`;
          return;
        }
        resultsBox.innerHTML = "";
        list.forEach(item => {
          const parsed = placeFromAddress(item.address || {}, item);
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "w-full text-left p-2.5 rounded-xl border border-slate-200 hover:bg-emerald-50 text-xs flex items-center justify-between gap-2";
          const title = document.createElement("span");
          title.innerHTML = `<strong></strong> · <span class="text-slate-500"></span>`;
          title.querySelector("strong").textContent = parsed.shortTitle || parsed.label;
          title.querySelector("span").textContent = parsed.subTitle || parsed.city || "";
          const action = document.createElement("span");
          action.className = "text-emerald-700 font-bold shrink-0";
          action.textContent = "Wählen";
          btn.appendChild(title);
          btn.appendChild(action);
          btn.onclick = () => {
            applyLocation({
              label: parsed.label,
              street: parsed.street,
              zip: parsed.zip,
              city: parsed.city,
              country: parsed.country,
              countryCode: parsed.countryCode,
              lat: parseFloat(item.lat),
              lon: parseFloat(item.lon)
            });
            modal.classList.add("hidden");
            resultsBox.innerHTML = "";
          };
          resultsBox.appendChild(btn);
        });
      } catch (e) {
        resultsBox.innerHTML = `<div class="text-xs text-red-600 py-1">Fehler bei der Ortssuche.</div>`;
      }
    };

    document.getElementById("sp-loc-search-btn").onclick = runAddressSearch;
    document.getElementById("sp-loc-search-input").onkeydown = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        runAddressSearch();
      }
    };
  }

  function upgradeHeaderLocation() {
    const header = document.querySelector("header.sp-site-header, header");
    if (!header || document.getElementById("sp-header-location-btn")) return;
    let targetSpan = document.getElementById("sp-static-location");
    if (!targetSpan) {
      header.querySelectorAll("span").forEach((s) => {
        if (s.textContent.includes("Berlin") || s.textContent.includes("Standort")) targetSpan = s;
      });
    }
    const btn = document.createElement("button");
    btn.id = "sp-header-location-btn";
    btn.type = "button";
    btn.className = "sp-ctrl-location sp-hdr-pill truncate";
    btn.onclick = () => {
      buildLocationModal();
      document.getElementById("sp-location-modal").classList.remove("hidden");
      const input = document.getElementById("sp-loc-search-input");
      if (input) input.focus();
    };
    if (targetSpan) {
      targetSpan.replaceWith(btn);
    } else {
      // Dedicated location row only — never top-right or nav row
      const locSlot = header.querySelector(".sp-header-loc");
      if (locSlot) locSlot.appendChild(btn);
      else header.appendChild(btn);
    }
    updateHeaderPill(getSavedLocation());
  }

  async function hydrateFromServer() {
    const local = getSavedLocation();
    if (typeof local.lat === "number" && (local.label || local.city)) {
      updateHeaderPill(local);
      if (typeof window.sparlioOnLocationSaved === "function") window.sparlioOnLocationSaved(local);
      return;
    }
    const globalLoc = readJSON(GLOBAL_KEY);
    if (globalLoc && typeof globalLoc.lat === "number") {
      applyLocation(globalLoc, { skipPost: true });
      return;
    }
    try {
      const res = await fetch("/api/location", { headers: authHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      if (data && typeof data.lat === "number" && typeof data.lon === "number") {
        applyLocation(data, { skipPost: true });
      }
    } catch (e) {}
  }

  window.addEventListener("DOMContentLoaded", () => {
    upgradeHeaderLocation();
    hydrateFromServer();
  });
  setTimeout(upgradeHeaderLocation, 300);
})();
