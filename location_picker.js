(function () {
  const ADDR_KEY = "sparlio_structured_address_v1";

  function getSavedLocation() {
    return JSON.parse(localStorage.getItem(ADDR_KEY) || "null") || {
      label: "Standort wählen",
      street: "",
      zip: "",
      city: "Berlin",
      lat: null,
      lon: null,
      floor: "",
      phone: ""
    };
  }

  function saveLocation(data) {
    const merged = { ...getSavedLocation(), ...data };
    localStorage.setItem(ADDR_KEY, JSON.stringify(merged));
    updateHeaderPill(merged);

    // Sync delivery address fields if present on screen
    const streetEl = document.getElementById("addr-street");
    const zipEl = document.getElementById("addr-zip");
    const cityEl = document.getElementById("addr-city");
    if (streetEl && merged.street) streetEl.value = merged.street;
    if (zipEl && merged.zip) zipEl.value = merged.zip;
    if (cityEl && merged.city) cityEl.value = merged.city;

    // Trigger live transit & UI refresh
    if (typeof window.renderAll === "function") window.renderAll();
  }

  function updateHeaderPill(loc) {
    const pill = document.getElementById("sp-header-location-btn");
    if (!pill) return;
    const text = loc.label && loc.label !== "Standort wählen"
      ? `📍 ${loc.label}`
      : (loc.street ? `📍 ${loc.street}` : "📍 Standort wählen");
    pill.textContent = text;
  }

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
            <p class="text-xs text-slate-500">Für echte Märkte, Entfernung & BVG/DB-Verbindungen</p>
          </div>
          <button type="button" id="sp-loc-close" class="w-8 h-8 rounded-full bg-slate-100 text-slate-600 font-bold text-xs">✕</button>
        </div>

        <!-- REAL GPS PERMISSION BUTTON -->
        <button type="button" id="sp-loc-gps-trigger" class="w-full py-3.5 px-4 rounded-2xl bg-[#163020] hover:bg-emerald-900 text-white font-extrabold text-xs flex items-center justify-center gap-2 shadow-sm transition">
          <span>📍</span>
          <span id="sp-loc-gps-text">Aktuellen Standort verwenden (GPS)</span>
        </button>

        <div id="sp-loc-status" class="hidden text-xs p-3 rounded-xl font-semibold"></div>

        <!-- SEARCH ANY ADDRESS / DISTRICT -->
        <div class="space-y-2 pt-1">
          <label class="text-xs font-bold text-slate-600">Oder Adresse / Stadtteil suchen</label>
          <div class="flex gap-2">
            <input id="sp-loc-search-input" type="text" placeholder="z. B. Adlershof, Alexanderplatz, 10115..." class="flex-1 border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:border-emerald-600">
            <button type="button" id="sp-loc-search-btn" class="px-4 py-2.5 rounded-xl bg-lime-300 text-emerald-950 font-extrabold text-xs">Suchen</button>
          </div>
          <div id="sp-loc-results" class="space-y-1.5 max-h-44 overflow-y-auto"></div>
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

    // Real GPS Permission + Reverse Geocoding
    document.getElementById("sp-loc-gps-trigger").onclick = async () => {
      const btnText = document.getElementById("sp-loc-gps-text");
      if (!navigator.geolocation) {
        return showStatus("Dein Browser unterstützt kein GPS.", true);
      }

      // Check permission state if supported
      if (navigator.permissions && navigator.permissions.query) {
        try {
          const perm = await navigator.permissions.query({ name: "geolocation" });
          if (perm.state === "denied") {
            return showStatus("Standort-Berechtigung ist im Browser blockiert. Bitte klicke links neben der URL auf das Schloss-Symbol und erlaube 'Standort'.", true);
          }
        } catch (e) {}
      }

      btnText.textContent = "Frage Standort-Berechtigung an...";
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const { latitude, longitude } = pos.coords;
          btnText.textContent = "Ermittle Adresse...";
          try {
            const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${latitude}&lon=${longitude}&addressdetails=1`);
            const data = await res.json();
            const a = data.address || {};
            const street = [a.road, a.house_number].filter(Boolean).join(" ");
            const zip = a.postcode || "";
            const district = a.suburb || a.neighbourhood || a.city_district || a.city || "Berlin";
            const label = street ? `${street} (${district})` : `${zip} ${district}`.trim();

            saveLocation({
              label,
              street,
              zip,
              city: a.city || a.town || "Berlin",
              lat: latitude,
              lon: longitude
            });
            btnText.textContent = "✓ Standort aktiv";
            showStatus(`Standort gesetzt: ${label}`);
            setTimeout(() => modal.classList.add("hidden"), 750);
          } catch (err) {
            const fallbackLabel = `GPS (${latitude.toFixed(3)}, ${longitude.toFixed(3)})`;
            saveLocation({ label: fallbackLabel, lat: latitude, lon: longitude });
            btnText.textContent = "✓ GPS aktiv";
            setTimeout(() => modal.classList.add("hidden"), 700);
          }
        },
        (err) => {
          btnText.textContent = "Aktuellen Standort verwenden (GPS)";
          if (err.code === 1) {
            showStatus("Berechtigung verweigert. Bitte erlaube den Standortzugriff im Browser-Popup oder suche unten deine Adresse.", true);
          } else {
            showStatus("GPS-Signal konnte nicht ermittelt werden. Bitte Adresse unten eingeben.", true);
          }
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
      );
    };

    // Address / District Search
    const runAddressSearch = async () => {
      const q = document.getElementById("sp-loc-search-input").value.trim();
      if (!q) return;
      const resultsBox = document.getElementById("sp-loc-results");
      resultsBox.innerHTML = `<div class="text-xs text-slate-400 py-1">Suche Adresse...</div>`;
      try {
        const query = q.toLowerCase().includes("berlin") ? q : `${q}, Berlin`;
        const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&addressdetails=1&limit=5&q=${encodeURIComponent(query)}`);
        const list = await res.json();
        if (!list.length) {
          resultsBox.innerHTML = `<div class="text-xs text-slate-500 py-1">Keine Treffer gefunden.</div>`;
          return;
        }
        resultsBox.innerHTML = "";
        list.forEach(item => {
          const a = item.address || {};
          const street = [a.road, a.house_number].filter(Boolean).join(" ");
          const zip = a.postcode || "";
          const district = a.suburb || a.neighbourhood || a.city_district || a.city || "Berlin";
          const shortTitle = street || item.display_name.split(",")[0];
          const subTitle = `${zip} ${district}`.trim();

          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "w-full text-left p-2.5 rounded-xl border border-slate-200 hover:bg-emerald-50 text-xs flex items-center justify-between";
          btn.innerHTML = `<span><strong>${shortTitle}</strong> · <span class="text-slate-500">${subTitle}</span></span><span class="text-emerald-700 font-bold">Wählen</span>`;
          btn.onclick = () => {
            saveLocation({
              label: `${shortTitle} (${district})`,
              street: street || shortTitle,
              zip,
              city: a.city || "Berlin",
              lat: parseFloat(item.lat),
              lon: parseFloat(item.lon)
            });
            modal.classList.add("hidden");
          };
          resultsBox.appendChild(btn);
        });
      } catch (e) {
        resultsBox.innerHTML = `<div class="text-xs text-red-600 py-1">Fehler bei der Adresssuche.</div>`;
      }
    };

    document.getElementById("sp-loc-search-btn").onclick = runAddressSearch;
    document.getElementById("sp-loc-search-input").onkeydown = (e) => {
      if (e.key === "Enter") runAddressSearch();
    };
  }

  function upgradeHeaderLocation() {
    const header = document.querySelector("header");
    if (!header || document.getElementById("sp-header-location-btn")) return;

    // Replace static "📍 Berlin" badge with interactive location picker button
    const spans = header.querySelectorAll("span");
    let targetSpan = null;
    spans.forEach(s => {
      if (s.textContent.includes("Berlin")) targetSpan = s;
    });

    const btn = document.createElement("button");
    btn.id = "sp-header-location-btn";
    btn.type = "button";
    btn.className = "inline-flex items-center px-3 py-1.5 bg-white hover:bg-emerald-50 border border-slate-200 rounded-full text-xs font-bold text-slate-800 shadow-sm transition cursor-pointer";
    btn.onclick = () => {
      buildLocationModal();
      document.getElementById("sp-location-modal").classList.remove("hidden");
    };

    if (targetSpan) {
      targetSpan.replaceWith(btn);
    } else {
      const rightGroup = header.querySelector("div:last-child");
      if (rightGroup) rightGroup.prepend(btn);
    }

    updateHeaderPill(getSavedLocation());
  }

  window.addEventListener("DOMContentLoaded", upgradeHeaderLocation);
  setTimeout(upgradeHeaderLocation, 300);
})();
