(function () {
  const ADDR_KEY = "sparlio_structured_address_v1";

  function getSavedAddress() {
    return JSON.parse(localStorage.getItem(ADDR_KEY) || "null") || {
      street: "",
      zip: "",
      city: "",
      floor: "",
      phone: ""
    };
  }

  function saveStructuredAddress(obj) {
    let prev = {};
    try { prev = JSON.parse(localStorage.getItem(ADDR_KEY) || "null") || {}; } catch (e) {}
    const merged = { ...prev };
    Object.keys(obj).forEach(k => {
      if (obj[k]) merged[k] = obj[k];
    });
    localStorage.setItem(ADDR_KEY, JSON.stringify(merged));
    obj = merged;
    const singleLine = [obj.street, `${obj.zip} ${obj.city}`.trim(), obj.floor, obj.phone ? `Tel: ${obj.phone}` : ""].filter(Boolean).join(", ");
    const hiddenInp = document.getElementById("order-address");
    if (hiddenInp) hiddenInp.value = singleLine;
    return singleLine;
  }

  function upgradeAddressBox() {
    const box = document.getElementById("delivery-address-box");
    if (!box || box.dataset.upgraded) return;
    box.dataset.upgraded = "1";

    const saved = getSavedAddress();
    box.innerHTML = `
      <input type="hidden" id="order-address" value="">
      <div class="bg-slate-50 border border-slate-200 rounded-2xl p-3.5 space-y-2.5 mt-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-extrabold text-slate-800">Lieferadresse & Kontakt</span>
          <button type="button" id="sp-gps-btn" class="text-[11px] bg-white border border-slate-300 px-2.5 py-1 rounded-full font-bold text-emerald-800 hover:bg-emerald-50">📍 GPS Standort</button>
        </div>
        <input id="addr-street" type="text" value="${saved.street}" placeholder="Straße & Hausnummer (z. B. Karl-Marx-Allee 42)" class="w-full border border-slate-200 rounded-xl px-3 py-2 text-xs bg-white">
        <div class="grid grid-cols-3 gap-2">
          <input id="addr-zip" type="text" value="${saved.zip}" placeholder="PLZ (10178)" class="border border-slate-200 rounded-xl px-3 py-2 text-xs bg-white">
          <input id="addr-city" type="text" value="${saved.city}" placeholder="Stadt" class="col-span-2 border border-slate-200 rounded-xl px-3 py-2 text-xs bg-white">
        </div>
        <div class="grid grid-cols-2 gap-2">
          <input id="addr-floor" type="text" value="${saved.floor}" placeholder="Etage / Klingel (z. B. 3. OG links)" class="border border-slate-200 rounded-xl px-3 py-2 text-xs bg-white">
          <input id="addr-phone" type="tel" value="${saved.phone}" placeholder="Handynummer für Fahrer" class="border border-slate-200 rounded-xl px-3 py-2 text-xs bg-white">
        </div>
      </div>
    `;

    const syncFields = () => {
      saveStructuredAddress({
        street: document.getElementById("addr-street").value.trim(),
        zip: document.getElementById("addr-zip").value.trim(),
        city: document.getElementById("addr-city").value.trim(),
        floor: document.getElementById("addr-floor").value.trim(),
        phone: document.getElementById("addr-phone").value.trim()
      });
    };

    ["addr-street", "addr-zip", "addr-city", "addr-floor", "addr-phone"].forEach(id => {
      document.getElementById(id).addEventListener("input", syncFields);
    });
    syncFields();

    document.getElementById("sp-gps-btn").onclick = () => {
      const btn = document.getElementById("sp-gps-btn");
      if (!navigator.geolocation) return alert("GPS wird vom Browser nicht unterstützt.");
      btn.textContent = "Suche GPS...";
      navigator.geolocation.getCurrentPosition(async (pos) => {
        try {
          const { latitude, longitude } = pos.coords;
          const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${latitude}&lon=${longitude}`);
          const d = await r.json();
          const a = d.address || {};
          document.getElementById("addr-street").value = [a.road, a.house_number].filter(Boolean).join(" ");
          document.getElementById("addr-zip").value = a.postcode || "";
          document.getElementById("addr-city").value = a.city || a.town || a.village || a.municipality || a.county || "";
          syncFields();
          btn.textContent = "✓ Standort übernommen";
        } catch {
          btn.textContent = "📍 GPS Standort";
        }
      }, () => {
        btn.textContent = "📍 GPS Standort";
        alert("Standortfreigabe wurde abgelehnt.");
      });
    };
  }

  window.addEventListener("DOMContentLoaded", upgradeAddressBox);
  setInterval(upgradeAddressBox, 600);
})();
