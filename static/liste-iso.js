/**
 * Sparlio Liste — multi-list chips, calc set, undo delete (ISO 9241).
 * Uses existing `state` / saveState; does not touch header / bottom nav / other pages.
 */
(function () {
  let undoTimer = null;
  let undoPayload = null;
  let statusFilter = "all"; // all | available | low | none

  function L() {
    return (typeof lang !== "undefined" && lang === "en") ? "en" : "de";
  }
  function t(de, en) {
    return L() === "en" ? en : de;
  }
  function $(id) {
    return document.getElementById(id);
  }
  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function itemKey(name) {
    return String(name || "").trim().toLowerCase().replace(/\s+/g, " ");
  }

  function ensureActiveList() {
    if (typeof state === "undefined") return null;
    if (!state.lists) state.lists = {};
    normalizeAllLists();
    if (!state.activeId || !state.lists[state.activeId]) {
      const keys = Object.keys(state.lists);
      if (!keys.length) {
        // Bootstrap only when storage is empty — never auto-create on add.
        const id = "l" + Date.now();
        state.lists[id] = {
          name: t("Meine Liste", "My list"),
          items: [],
          included: true,
          updatedAt: Date.now(),
        };
        state.activeId = id;
        if (!state.defaultListId) state.defaultListId = id;
        persist();
      } else {
        state.activeId = keys[0];
      }
    }
    const list = state.lists[state.activeId];
    if (!Array.isArray(list.items)) list.items = [];
    list.items.forEach((it) => {
      if (it && (it.qty == null || it.qty < 1)) it.qty = 1;
    });
    return list;
  }

  function normalizeAllLists() {
    Object.keys(state.lists || {}).forEach((id) => {
      const list = state.lists[id];
      if (!list) return;
      if (list.included == null) list.included = true;
      if (!Array.isArray(list.items)) list.items = [];
      if (list.updatedAt == null) list.updatedAt = Date.now();
    });
  }

  function persist() {
    if (typeof saveState === "function") saveState();
    if (typeof window.__sparlioInvalidateShops === "function") window.__sparlioInvalidateShops();
    if (window.SparlioCheaper && typeof window.SparlioCheaper.refresh === "function") {
      window.SparlioCheaper.refresh(false);
    }
  }
  function refresh() {
    if (typeof renderAll === "function") renderAll();
    else paintIso();
  }

  function showToast(msg, payload) {
    const toast = $("li-toast");
    const msgEl = $("li-toast-msg");
    const undoBtn = $("li-toast-undo");
    if (!toast || !msgEl) return;
    msgEl.textContent = msg || t("Gelöscht · Rückgängig", "Deleted · Undo");
    undoPayload = payload || null;
    if (undoBtn) {
      undoBtn.hidden = !undoPayload;
      undoBtn.textContent = t("Rückgängig", "Undo");
    }
    toast.hidden = false;
    if (undoTimer) clearTimeout(undoTimer);
    undoTimer = setTimeout(() => {
      toast.hidden = true;
      undoPayload = null;
      if (undoBtn) undoBtn.hidden = false;
    }, 8000);
  }

  function applyUndo() {
    if (!undoPayload) return;
    const p = undoPayload;
    undoPayload = null;
    if (undoTimer) clearTimeout(undoTimer);
    const toast = $("li-toast");
    if (toast) toast.hidden = true;
    if (p.type === "items" && state.lists[p.listId]) {
      state.lists[p.listId].items = p.items.map((x) => Object.assign({}, x));
      state.lists[p.listId].updatedAt = Date.now();
      persist();
      refresh();
    } else if (p.type === "list" && p.listId && p.list) {
      state.lists[p.listId] = JSON.parse(JSON.stringify(p.list));
      if (p.wasActive) state.activeId = p.listId;
      else if (!state.activeId || !state.lists[state.activeId]) state.activeId = p.listId;
      persist();
      refresh();
    }
  }

  function listHasItems(list) {
    return !!(
      list &&
      (list.items || []).some(function (it) {
        return it && String(it.name || "").trim();
      })
    );
  }

  /** Ticked + non-empty → shown as chips and counted in calc. */
  function isCalcList(list) {
    return !!(list && list.included !== false && listHasItems(list));
  }

  /** Rows used for availability / Nicht hier / suggestion / footer. */
  function getCalcRows() {
    normalizeAllLists();
    const rows = [];
    Object.entries(state.lists || {}).forEach(([listId, list]) => {
      if (!isCalcList(list)) return;
      (list.items || []).forEach((it, idx) => {
        if (!it || !it.checked) return;
        rows.push({ listId: listId, idx: idx, it: it });
      });
    });
    return rows;
  }

  function calcStats() {
    const includedLists = Object.values(state.lists || {}).filter(isCalcList);
    const rows = getCalcRows();
    return { listCount: includedLists.length, itemCount: rows.length, rows: rows };
  }

  function paintCalcLine() {
    const el = $("li-calc-line");
    if (!el) return;
    const s = calcStats();
    el.textContent = t(
      `Berechnet aus: ${s.listCount} Listen · ${s.itemCount} Artikel`,
      `Calculated from: ${s.listCount} lists · ${s.itemCount} items`
    );
  }

  function paintChips() {
    const host = $("li-list-chips");
    const actions = $("li-list-chip-actions");
    if (!host) return;
    normalizeAllLists();
    const allEntries = Object.entries(state.lists || {});
    const total = allEntries.length;
    const visible = allEntries
      .filter(function (pair) {
        return isCalcList(pair[1]);
      })
      .sort(function (a, b) {
        return (b[1].updatedAt || 0) - (a[1].updatedAt || 0);
      });

    host.innerHTML = visible
      .map(([id, list]) => {
        const n = (list.items || []).filter(function (it) {
          return it && String(it.name || "").trim();
        }).length;
        const open = state.activeId === id;
        return `
        <div class="li-list-chip ${open ? "is-open" : ""} is-included" data-list-chip="${id}">
          <label class="li-list-chip-check">
            <input type="checkbox" data-li-include="${id}" checked aria-label="${t("Liste einbeziehen", "Include list")}" />
          </label>
          <button type="button" class="li-list-chip-name" data-li-rename="${id}" title="${t("Umbenennen", "Rename")}">
            <span class="li-list-chip-label">${escapeHtml(list.name || id)}</span>
            <span class="li-list-chip-count">${n}</span>
          </button>
          <button type="button" class="li-del-x" data-li-delete-list="${id}" aria-label="${t("Entfernen", "Remove")}">❌</button>
        </div>`;
      })
      .join("");

    if (actions) {
      actions.innerHTML =
        `<button type="button" class="li-list-chip-new" id="li-chip-new" data-li-new="1">+ ${t("Neu", "New")}</button>` +
        `<button type="button" class="li-list-chip-more-lists" data-li-all-lists="1">${t(
          "Alle Listen (" + total + ")",
          "All lists (" + total + ")"
        )}</button>`;
    }
  }

  function activeMarket() {
    if (window.SparlioFlow && window.SparlioFlow.getState) {
      const m = window.SparlioFlow.getState().selectedMarket;
      if (m) return m;
    }
    return typeof selectedStore !== "undefined" ? selectedStore : null;
  }

  function marketLabel() {
    const store = activeMarket();
    if (!store) return t("Markt wählen", "Choose market");
    const name = store.shopName || store.name || t("Markt wählen", "Choose market");
    let dist = "";
    if (store.distKm != null && !isNaN(Number(store.distKm))) {
      dist = Number(store.distKm).toFixed(1).replace(".", ",") + " km";
    } else if (store.distNum != null && !isNaN(Number(store.distNum))) {
      dist = Number(store.distNum).toFixed(1).replace(".", ",") + " km";
    } else if (store.distLabel) {
      dist = String(store.distLabel);
    } else if (store.dist) {
      dist = String(store.dist);
    }
    return dist ? name + " · " + dist : name;
  }

  function quoteFor(item, salt) {
    const market = activeMarket() || { name: "" };
    if (window.SparlioPricing && typeof window.SparlioPricing.getQuote === "function") {
      return window.SparlioPricing.getQuote(item && item.name, market, salt);
    }
    if (window.SparlioListAvailability && typeof window.SparlioListAvailability.getAvailability === "function") {
      const a = window.SparlioListAvailability.getAvailability(
        item && item.name,
        market.shopName || market.name || "",
        salt
      );
      return Object.assign({ unitPrice: Number(item && item.price) || 1.49, onOffer: false, alternative: null }, a);
    }
    return {
      status: "available",
      estimated: true,
      asOf: new Date(),
      labelDe: "Verfügbar",
      labelEn: "Available",
      unitPrice: Number(item && item.price) || 1.49,
      listPrice: Number(item && item.price) || 1.49,
      onOffer: false,
      alternative: null,
    };
  }

  function availabilityFor(item, salt) {
    const q = quoteFor(item, salt);
    if (item && item.acceptedAlt && item.substitute) {
      return {
        status: "available",
        estimated: true,
        asOf: q.asOf || new Date(),
        labelDe: "Verfügbar (Ersatz)",
        labelEn: "Available (sub)",
        unitPrice: Number(item.substitute.unitPrice) || q.unitPrice,
        onOffer: false,
        alternative: null,
        badge: null,
      };
    }
    return q;
  }

  function cheaperHtml(it, statusMeta, unitPrice) {
    if (it && it.acceptedAlt && it.substitute) return "";
    if (!window.SparlioCheaper || typeof window.SparlioCheaper.tagHtml !== "function") return "";
    return window.SparlioCheaper.tagHtml(it && it.name, statusMeta) || "";
  }

  function rowHtml(it, listId, idx, statusMeta) {
    const qty = Math.max(1, Number(it.qty) || 1);
    const useAlt = !!(it.acceptedAlt && it.substitute && it.substitute.name);
    const unitPrice = useAlt
      ? Number(it.substitute.unitPrice) || Number(statusMeta.unitPrice) || Number(it.price) || 0
      : Number(statusMeta.unitPrice != null ? statusMeta.unitPrice : it.price) || 0;
    const selected = !!it.checked;
    const bought = !!it.bought;
    const priceTxt = (unitPrice * qty).toFixed(2).replace(".", ",") + " €";
    const statusKey = useAlt ? "available" : statusMeta.status;
    const word = useAlt
      ? t("Verfügbar (Ersatz)", "Available (sub)")
      : L() === "en"
        ? statusMeta.labelEn
        : statusMeta.labelDe;
    const listName = (state.lists[listId] && state.lists[listId].name) || "";
    const includedCount = Object.values(state.lists || {}).filter(isCalcList).length;
    const showList = includedCount >= 2;
    const displayName = useAlt ? it.substitute.name : it.name;
    const storeAssign = (it && (it.assignedStore || it.sparlioStoreAssign)) ||
      (window.SparlioSmartBasket && typeof window.SparlioSmartBasket.getAssignmentForItem === "function"
        ? window.SparlioSmartBasket.getAssignmentForItem(it && it.name)
        : "");
    const storeTag = storeAssign
      ? `<span class="li-store-tag">${escapeHtml(storeAssign)}</span>`
      : "";
    const offerBadge = statusMeta.onOffer && statusMeta.badge
      ? `<span class="li-offer-badge">${escapeHtml(statusMeta.badge)}${statusMeta.discountPct ? " −" + statusMeta.discountPct + "%" : ""}</span>`
      : "";
    const listPriceNote =
      statusMeta.onOffer && statusMeta.listPrice && statusMeta.listPrice > unitPrice
        ? `<span class="li-list-price">${Number(statusMeta.listPrice).toFixed(2).replace(".", ",")} €</span>`
        : "";
    let altHtml = "";
    if (!useAlt && statusMeta.status === "none" && statusMeta.alternative) {
      const alt = statusMeta.alternative;
      const origUnit = Number(statusMeta.listPrice || unitPrice || it.price || 0);
      const altUnit = Number(alt.unitPrice);
      // Only suggest when substitute is not more expensive per same unit
      if (altUnit > 0 && origUnit > 0 && altUnit <= origUnit + 0.001) {
        const cmp = t(
          `Statt ${origUnit.toFixed(2).replace(".", ",")} € → ${altUnit.toFixed(2).replace(".", ",")} €`,
          `Was ${origUnit.toFixed(2)} → €${altUnit.toFixed(2)}`
        );
        altHtml = `
        <div class="li-alt-row">
          <div class="li-alt-copy">
            ${escapeHtml(alt.name)}
            <span class="li-alt-cmp">${cmp}</span>
          </div>
          <button type="button" class="li-alt-accept" data-li-accept-alt="1" data-list-id="${escapeHtml(listId)}" data-idx="${idx}">${t("Alternative übernehmen", "Accept alternative")}</button>
        </div>`;
      }
    }
    const cheaper = cheaperHtml(it, statusMeta, unitPrice);
    return `
      <li class="li-row" data-list-id="${escapeHtml(listId)}" data-idx="${idx}">
        <label class="li-check">
          <input type="checkbox" ${selected ? "checked" : ""} data-li-toggle="1" data-list-id="${escapeHtml(listId)}" data-idx="${idx}" aria-label="${t("Zum Kauf auswählen", "Select to buy")}" />
        </label>
        <div class="li-row-main">
          <div class="li-title ${bought ? "is-bought" : ""}">${escapeHtml(displayName || "")}${useAlt ? ` <span class="li-sub-tag">${t("Ersatz", "Sub")}</span>` : ""}${storeTag} ${offerBadge}</div>
          <div class="li-sub">
            <span class="li-status-word li-status-word-${statusKey}"><span class="status-dot status-dot-${statusKey}" aria-hidden="true"></span>${escapeHtml(word)}</span>
            · ${listPriceNote}${priceTxt}${showList ? ` · ${escapeHtml(listName)}` : ""}
          </div>
          ${cheaper}
          ${altHtml}
        </div>
        <div class="li-row-actions">
          <button type="button" class="li-bought-btn ${bought ? "is-on" : ""}" data-li-bought="1" data-list-id="${escapeHtml(listId)}" data-idx="${idx}" aria-pressed="${bought ? "true" : "false"}">${bought ? t("Gekauft", "Bought") : t("Als gekauft", "Mark bought")}</button>
          <div class="li-stepper" aria-label="${t("Menge", "Quantity")}">
            <button type="button" data-li-qty="1" data-list-id="${escapeHtml(listId)}" data-idx="${idx}" data-delta="-1" aria-label="-">−</button>
            <span>${qty}</span>
            <button type="button" data-li-qty="1" data-list-id="${escapeHtml(listId)}" data-idx="${idx}" data-delta="1" aria-label="+">+</button>
          </div>
          <button type="button" class="li-del-x" data-li-del="1" data-list-id="${escapeHtml(listId)}" data-idx="${idx}" aria-label="${t("Entfernen", "Remove")}">❌</button>
        </div>
      </li>`;
  }

  function paintMarketCard(calcRows, buckets) {
    const label = $("li-market-label");
    const progressText = $("li-market-progress-text");
    const bar = $("li-market-progress-bar");
    const note = $("li-market-note");
    if (label) label.textContent = marketLabel();

    const total = calcRows.length;
    const here = buckets.available.length + buckets.low.length;
    const pct = total ? Math.round((here / total) * 100) : 0;
    if (progressText) {
      progressText.textContent = t(
        `${here} von ${total} Artikeln hier verfügbar`,
        `${here} of ${total} items available here`
      );
    }
    if (bar) bar.style.width = pct + "%";

    let asOf = "";
    if (window.SparlioListAvailability && typeof window.SparlioListAvailability.formatAsOf === "function") {
      asOf = window.SparlioListAvailability.formatAsOf(new Date(), L());
    }
    if (note) {
      note.textContent = t(
        `Verfügbarkeit geschätzt, Stand ${asOf || "—"}. Simulierte Daten für jetzt.`,
        `Availability estimated, as of ${asOf || "—"}. Simulated data for now.`
      );
    }
  }

  function paintSuggestion(buckets) {
    const box = $("li-alt-suggest");
    const text = $("li-alt-suggest-text");
    if (!box || !text) return;
    const missing = buckets.none.map((x) => x.it.name);
    if (!missing.length) {
      box.classList.add("hidden");
      text.textContent = "";
      return;
    }
    const storeName =
      (typeof selectedStore !== "undefined" && selectedStore && (selectedStore.shopName || selectedStore.name)) || "";
    let tip = null;
    if (window.SparlioListAvailability && typeof window.SparlioListAvailability.findSuggestedMarket === "function") {
      tip = window.SparlioListAvailability.findSuggestedMarket(missing, storeName);
    }
    if (!tip) {
      box.classList.add("hidden");
      return;
    }
    const dist = Number(tip.distKm).toFixed(1).replace(".", ",");
    text.textContent = t(
      `Fehlende Artikel findest du bei ${tip.name} · ${dist} km (${tip.covered} von ${tip.total})`,
      `Missing items are at ${tip.name} · ${dist} km (${tip.covered} of ${tip.total})`
    );
    box.classList.remove("hidden");
  }

  function paintItems() {
    const list = ensureActiveList();
    const empty = $("li-empty");
    const footer = $("list-footer");
    const legacyUl = $("items-ul");
    if (!list) return;

    paintChips();
    paintCalcLine();

    if (window.SparlioFlow && typeof window.SparlioFlow.recalculate === "function") {
      try {
        window.SparlioFlow.recalculate();
      } catch (_) {}
    }

    const calcRows = getCalcRows();
    const buckets = { available: [], low: [], none: [] };
    calcRows.forEach(function (row, salt) {
      const meta = availabilityFor(row.it, salt);
      // Accepted substitute counts as available
      const effective = row.it && row.it.acceptedAlt ? "available" : meta.status;
      const key = effective === "low" ? "low" : effective === "none" ? "none" : "available";
      buckets[key].push({ it: row.it, listId: row.listId, idx: row.idx, meta: meta });
    });

    paintMarketCard(calcRows, buckets);

    // Open-list items that are not part of the calc set (unticked list or unticked item)
    const openExtras = [];
    (list.items || []).forEach(function (it, idx) {
      if (!it) return;
      const inCalc = list.included !== false && !!it.checked;
      if (!inCalc) openExtras.push({ it: it, listId: state.activeId, idx: idx });
    });

    if (!calcRows.length) {
      ["available", "low", "none"].forEach(function (k) {
        const block = $("li-block-" + k);
        if (block) {
          block.classList.add("hidden");
          block.hidden = true;
        }
        const listEl = document.querySelector('[data-li-status-list="' + k + '"]');
        if (listEl) listEl.innerHTML = "";
      });
      if (legacyUl) legacyUl.innerHTML = "";
      const suggest = $("li-alt-suggest");
      if (suggest) suggest.classList.add("hidden");
    } else {
      ["available", "low", "none"].forEach(function (k) {
        const block = $("li-block-" + k);
        const listEl = document.querySelector('[data-li-status-list="' + k + '"]');
        const countEl = $("li-count-" + k);
        const rows = buckets[k];
        const show = rows.length > 0 && (statusFilter === "all" || statusFilter === k);
        if (countEl) countEl.textContent = String(rows.length);
        if (listEl) {
          listEl.innerHTML = rows
            .map(function (row) {
              return rowHtml(row.it, row.listId, row.idx, row.meta);
            })
            .join("");
        }
        if (block) {
          block.classList.toggle("hidden", !show);
          block.hidden = !show;
        }
      });
      paintSuggestion(buckets);
    }

    const extraBlock = $("li-block-open-extra");
    const extraList = document.querySelector('[data-li-status-list="open-extra"]');
    const extraCount = $("li-count-open-extra");
    const extraTitle = $("li-open-extra-title");
    if (extraTitle) {
      extraTitle.textContent = t(
        `Weitere Artikel in „${list.name || ""}“`,
        `More items in “${list.name || ""}”`
      );
    }
    if (extraCount) extraCount.textContent = String(openExtras.length);
    if (extraList) {
      extraList.innerHTML = openExtras
        .map(function (row) {
          const meta = availabilityFor(row.it, row.idx);
          return rowHtml(row.it, row.listId, row.idx, meta);
        })
        .join("");
    }
    if (extraBlock) {
      const showExtra = openExtras.length > 0;
      extraBlock.classList.toggle("hidden", !showExtra);
      extraBlock.hidden = !showExtra;
    }

    if (legacyUl) {
      legacyUl.innerHTML = (list.items || [])
        .map(function (it, idx) {
          return `<li data-idx="${idx}" data-list-id="${escapeHtml(state.activeId)}"><span>${escapeHtml((it && it.name) || "")}</span></li>`;
        })
        .join("");
    }

    const openEmpty = !(list.items && list.items.length) && !calcRows.length;
    if (empty) empty.classList.toggle("hidden", !openEmpty);

    const info = $("list-selected-info");
    if (info) info.textContent = t(`${calcRows.length} ausgewählt`, `${calcRows.length} selected`);
    const openItems = list.items || [];
    const openChecked = openItems.filter((i) => i && i.checked);
    const chkAll = $("chk-all");
    if (chkAll) chkAll.checked = openItems.length > 0 && openChecked.length === openItems.length;

    let footerCount = calcRows.length;
    let total = 0;
    if (window.SparlioFlow && typeof window.SparlioFlow.basketTotals === "function") {
      const bt = window.SparlioFlow.basketTotals();
      footerCount = bt.availableCount;
      total = bt.grandTotal;
    } else {
      const delivFee = typeof deliveryEnabled !== "undefined" && deliveryEnabled ? 3.9 : 0;
      const rawSum = calcRows.reduce(function (s, row) {
        const meta = availabilityFor(row.it, row.idx);
        const unit = Number(meta.unitPrice != null ? meta.unitPrice : row.it.price) || 0;
        return s + unit * Math.max(1, Number(row.it.qty) || 1);
      }, 0);
      total = rawSum + delivFee;
    }
    const countEl = $("li-footer-count");
    if (countEl) {
      countEl.textContent =
        footerCount === 1
          ? t("1 Artikel", "1 item")
          : t(`${footerCount} Artikel`, `${footerCount} items`);
    }
    const totalEl = $("list-total-val");
    if (totalEl) totalEl.textContent = Number(total).toFixed(2).replace(".", ",") + " €";
    const delivToggle = $("list-delivery");
    if (delivToggle && typeof deliveryEnabled !== "undefined") delivToggle.checked = !!deliveryEnabled;
    if (footer) footer.classList.toggle("hidden", calcRows.length === 0 && openExtras.length === 0);
    const orderBtn = $("t-list-order");
    if (orderBtn) orderBtn.textContent = t("Jetzt bestellen", "Order now");
  }

  function paintIso() {
    if (!$("view-liste")) return;
    ensureActiveList();
    // Keep legacy saved pane hidden — chips own list management
    const saved = $("li-pane-saved");
    if (saved) {
      saved.hidden = true;
      saved.setAttribute("aria-hidden", "true");
    }
    const cur = $("li-pane-current");
    if (cur) {
      cur.hidden = false;
      cur.classList.add("is-on");
    }
    paintItems();
    bindShareButton();
  }

  function addItemByName(name, qty) {
    const list = ensureActiveList();
    if (!list) return;
    const n = String(name || "").trim();
    if (!n) return;
    const key = itemKey(n);
    const existing = list.items.find((i) => itemKey(i.name) === key);
    const q = Math.max(1, Number(qty) || 1);
    if (existing) {
      existing.qty = Math.max(1, Number(existing.qty) || 1) + q;
      existing.checked = true;
    } else {
      list.items.push({ name: n, price: 1.49, checked: true, qty: q });
    }
    // Ensure open list participates in calc when user adds
    if (list.included == null) list.included = true;
    list.updatedAt = Date.now();
    persist();
    refresh();
  }

  function openList(id) {
    if (!id || !state.lists[id]) return;
    state.activeId = id;
    persist();
    refresh();
  }

  function buildShareText(list) {
    const items = list && Array.isArray(list.items) ? list.items.filter((it) => it && (it.name || it.label)) : [];
    const listName = (list && list.name) || t("Einkaufsliste", "Shopping list");
    let shareText = `🛒 Sparlio Einkaufsliste: "${listName}"\n\n`;
    items.forEach((item) => {
      const label = item.name || item.label || "";
      const qty = Math.max(1, Number(item.qty != null ? item.qty : item.amount) || 1);
      let line = `- ${label}`;
      if (qty > 1) line += ` (×${qty})`;
      else if (item.amount && item.qty == null) line += ` (${item.amount})`;
      if (item.notes) line += ` [${item.notes}]`;
      shareText += `${line}\n`;
    });
    return { listName, items, shareText };
  }

  async function copyShareTextToClipboard(shareText) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(shareText);
        console.log("Share success");
        alert("In Zwischenablage kopiert!");
        return true;
      }
    } catch (clipErr) {
      console.error("Share error:", clipErr);
    }
    try {
      const ta = document.createElement("textarea");
      ta.value = shareText;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      console.log("Share success");
      alert("In Zwischenablage kopiert!");
      return true;
    } catch (err) {
      console.error("Share error:", err);
      alert(t("Teilen nicht möglich.", "Sharing not available."));
      return false;
    }
  }

  async function shareActiveList() {
    // Sparlio state: lists is an object keyed by id; active key is state.activeId
    const activeList = ensureActiveList();
    console.log("Share button clicked", activeList);

    const { listName, items, shareText } = buildShareText(activeList);
    if (!items.length) {
      console.error("Share error:", "empty list");
      alert(t("Deine Liste ist leer! Füge erst Artikel hinzu.", "Your list is empty! Add items first."));
      return;
    }

    // Prefer native share; on cancel/fail/unavailable → clipboard + alert (desktop/Cursor browser)
    if (typeof navigator.share === "function") {
      try {
        await navigator.share({
          title: `Einkaufsliste: ${listName}`,
          text: shareText,
        });
        console.log("Share success");
        return;
      } catch (err) {
        console.error("Share error:", err);
        // AbortError (cancel) and any other share failure → clipboard fallback
        await copyShareTextToClipboard(shareText);
        return;
      }
    }

    await copyShareTextToClipboard(shareText);
  }

  function bindShareButton() {
    // Delegate from #view-liste so #li-share-list works even if footer/button timing varies
    const root = $("view-liste");
    if (root && !root.__liShareDelegated) {
      root.__liShareDelegated = true;
      root.addEventListener("click", (e) => {
        const btn = e.target && e.target.closest ? e.target.closest("#li-share-list") : null;
        if (!btn) return;
        e.preventDefault();
        shareActiveList();
      });
      console.log("Share button listener bound on #view-liste → #li-share-list");
    }
    if (!$("li-share-list")) {
      console.warn("Share button #li-share-list not in DOM yet; delegation will catch it when shown");
    }
  }

  function renameList(id) {
    const list = state.lists[id];
    if (!list) return;
    const next = prompt(t("Listenname:", "List name:"), list.name || "");
    if (next == null) return;
    const name = String(next).trim();
    if (!name) return;
    list.name = name;
    list.updatedAt = Date.now();
    state.activeId = id;
    persist();
    refresh();
  }

  function setListIncluded(id, included) {
    const list = state.lists[id];
    if (!list) return;
    list.included = !!included;
    (list.items || []).forEach((it) => {
      if (it) it.checked = !!included;
    });
    list.updatedAt = Date.now();
    persist();
    refresh();
  }

  function createListViaNeu() {
    if (window.SparlioListSearch && typeof window.SparlioListSearch.openFromListe === "function") {
      window.SparlioListSearch.openFromListe();
      return;
    }
    if (typeof window.SparlioListSearchOpen === "function") {
      window.SparlioListSearchOpen();
      return;
    }
    // Fallback if shared sheet not loaded yet
    const n = Object.keys(state.lists || {}).length + 1;
    const id = "l" + Date.now();
    state.lists[id] = {
      name: t(`Liste ${n}`, `List ${n}`),
      items: [],
      included: true,
      updatedAt: Date.now(),
    };
    state.activeId = id;
    if (!state.defaultListId) state.defaultListId = id;
    persist();
    refresh();
  }

  function deleteListById(id) {
    if (!id || !state.lists[id]) return;
    const snapshot = {
      type: "list",
      listId: id,
      list: JSON.parse(JSON.stringify(state.lists[id])),
      wasActive: state.activeId === id,
    };
    delete state.lists[id];
    if (state.defaultListId === id) state.defaultListId = null;
    if (state.activeId === id) {
      const keys = Object.keys(state.lists);
      state.activeId = keys[0] || null;
      if (!state.activeId) ensureActiveList();
    }
    if (!state.defaultListId && state.activeId) state.defaultListId = state.activeId;
    persist();
    refresh();
    showToast(t("Gelöscht · Rückgängig", "Deleted · Undo"), snapshot);
  }

  function deleteItemAt(listId, idx) {
    const list = state.lists[listId];
    if (!list || !list.items[idx]) return;
    const snapshot = {
      type: "items",
      listId: listId,
      items: list.items.map((x) => Object.assign({}, x)),
    };
    list.items.splice(idx, 1);
    list.updatedAt = Date.now();
    persist();
    refresh();
    showToast(t("Gelöscht · Rückgängig", "Deleted · Undo"), snapshot);
  }

  function openAllListsUi() {
    if (window.SparlioListSearch && typeof window.SparlioListSearch.openAllLists === "function") {
      window.SparlioListSearch.openAllLists();
    } else if (typeof window.SparlioListSearchOpenAll === "function") {
      window.SparlioListSearchOpenAll();
    }
  }

  function wireDom() {
    const chips = $("li-list-chips");
    if (chips && !chips.__liBound) {
      chips.__liBound = true;
      chips.addEventListener("change", (e) => {
        const inc = e.target && e.target.closest && e.target.closest("[data-li-include]");
        if (!inc) return;
        const id = inc.getAttribute("data-li-include");
        setListIncluded(id, !!inc.checked);
      });
      chips.addEventListener("click", (e) => {
        const renameBtn = e.target.closest("[data-li-rename]");
        if (renameBtn) {
          e.preventDefault();
          renameList(renameBtn.getAttribute("data-li-rename"));
          return;
        }
        const del = e.target.closest("[data-li-delete-list]");
        if (del) {
          e.preventDefault();
          e.stopPropagation();
          deleteListById(del.getAttribute("data-li-delete-list"));
        }
      });
    }

    const actions = $("li-list-chip-actions");
    if (actions && !actions.__liBound) {
      actions.__liBound = true;
      actions.addEventListener("click", (e) => {
        const neu = e.target.closest("[data-li-new]");
        if (neu) {
          e.preventDefault();
          createListViaNeu();
          return;
        }
        const allBtn = e.target.closest("[data-li-all-lists]");
        if (allBtn) {
          e.preventDefault();
          openAllListsUi();
        }
      });
    }

    const addBtn = $("li-add-btn");
    const input = $("list-add-name");
    if (addBtn && !addBtn.__liBound) {
      addBtn.__liBound = true;
      addBtn.addEventListener("click", () => {
        const v = ((input && input.value) || "").trim();
        if (!v) return;
        addItemByName(v, 1);
        if (input) input.value = "";
      });
    }
    if (input && !input.__liBound) {
      input.__liBound = true;
      input.placeholder = t("Artikel hinzufügen...", "Add item...");
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          const v = input.value.trim();
          if (!v) return;
          addItemByName(v, 1);
          input.value = "";
        }
      });
    }

    const blocks = $("li-status-blocks");
    if (blocks && !blocks.__liBound) {
      blocks.__liBound = true;
      blocks.addEventListener("change", (e) => {
        const tgl = e.target && e.target.closest && e.target.closest("[data-li-toggle]");
        if (!tgl) return;
        const listId = tgl.getAttribute("data-list-id");
        const idx = Number(tgl.getAttribute("data-idx"));
        const list = state.lists[listId];
        if (!list || !list.items[idx]) return;
        list.items[idx].checked = !!tgl.checked;
        if (tgl.checked) list.included = true;
        list.updatedAt = Date.now();
        persist();
        refresh();
      });
      blocks.addEventListener("click", (e) => {
        const accept = e.target.closest("[data-li-accept-alt]");
        if (accept) {
          e.preventDefault();
          const listId = accept.getAttribute("data-list-id");
          const idx = Number(accept.getAttribute("data-idx"));
          if (window.SparlioFlow && typeof window.SparlioFlow.acceptAlternative === "function") {
            window.SparlioFlow.acceptAlternative(listId, idx);
          }
          return;
        }
        const boughtBtn = e.target.closest("[data-li-bought]");
        if (boughtBtn) {
          e.preventDefault();
          const listId = boughtBtn.getAttribute("data-list-id");
          const idx = Number(boughtBtn.getAttribute("data-idx"));
          const list = state.lists[listId];
          if (!list || !list.items[idx]) return;
          list.items[idx].bought = !list.items[idx].bought;
          list.updatedAt = Date.now();
          persist();
          refresh();
          return;
        }
        const qtyBtn = e.target.closest("[data-li-qty]");
        if (qtyBtn) {
          e.preventDefault();
          const listId = qtyBtn.getAttribute("data-list-id");
          const idx = Number(qtyBtn.getAttribute("data-idx"));
          const delta = Number(qtyBtn.getAttribute("data-delta") || 0);
          const list = state.lists[listId];
          if (!list || !list.items[idx]) return;
          list.items[idx].qty = Math.max(1, (Number(list.items[idx].qty) || 1) + delta);
          list.updatedAt = Date.now();
          persist();
          refresh();
          return;
        }
        const del = e.target.closest("[data-li-del]");
        if (del) {
          e.preventDefault();
          deleteItemAt(del.getAttribute("data-list-id"), Number(del.getAttribute("data-idx")));
        }
      });
    }

    const clearBtn = $("li-clear-checked");
    if (clearBtn && !clearBtn.__liBound) {
      clearBtn.__liBound = true;
      clearBtn.addEventListener("click", () => {
        const list = ensureActiveList();
        if (!list) return;
        const snapshot = {
          type: "items",
          listId: state.activeId,
          items: list.items.map((x) => Object.assign({}, x)),
        };
        const before = list.items.length;
        list.items = list.items.filter((i) => i && !i.bought);
        if (list.items.length === before) return;
        list.updatedAt = Date.now();
        persist();
        refresh();
        showToast(t("Gelöscht · Rückgängig", "Deleted · Undo"), snapshot);
      });
    }

    const filter = $("li-status-filter");
    if (filter && !filter.__liBound) {
      filter.__liBound = true;
      filter.value = statusFilter;
      filter.addEventListener("change", () => {
        statusFilter = filter.value || "all";
        paintItems();
      });
    }

    const changeMarket = $("li-market-change");
    if (changeMarket && !changeMarket.__liBound) {
      changeMarket.__liBound = true;
      changeMarket.addEventListener("click", () => {
        if (window.SparlioFlow && typeof window.SparlioFlow.openMarketSelection === "function") {
          window.SparlioFlow.openMarketSelection();
        } else if (typeof switchTab === "function") switchTab("maerkte");
      });
    }

    const altBtn = $("li-alt-suggest-btn");
    if (altBtn && !altBtn.__liBound) {
      altBtn.__liBound = true;
      altBtn.addEventListener("click", () => {
        if (window.SparlioFlow && typeof window.SparlioFlow.openMarketSelection === "function") {
          window.SparlioFlow.openMarketSelection();
        } else if (typeof switchTab === "function") switchTab("maerkte");
      });
    }

    const orderBtn = $("t-list-order");
    if (orderBtn && !orderBtn.__liBound) {
      orderBtn.__liBound = true;
      orderBtn.addEventListener("click", (e) => {
        e.preventDefault();
        if (window.SparlioFlow && typeof window.SparlioFlow.startCheckout === "function") {
          window.SparlioFlow.startCheckout();
        } else if (typeof switchTab === "function") {
          switchTab("bestellen");
        }
      });
    }

    const undoBtn = $("li-toast-undo");
    if (undoBtn && !undoBtn.__liBound) {
      undoBtn.__liBound = true;
      undoBtn.addEventListener("click", applyUndo);
    }

    document.querySelectorAll("[data-starter]").forEach((chip) => {
      if (chip.__liBound) return;
      chip.__liBound = true;
      chip.addEventListener("click", () => {
        const kind = chip.getAttribute("data-starter");
        if (kind === "milch") {
          ["Milch", "Eier", "Butter"].forEach((n) => addItemByName(n, 1));
        } else if (kind === "obst") {
          ["Äpfel", "Bananen", "Tomaten"].forEach((n) => addItemByName(n, 1));
        } else if (kind === "rezept") {
          if (typeof switchTab === "function") switchTab("start");
          const recipeCard =
            document.getElementById("start-secondary-card") || document.getElementById("recipe-query");
          if (recipeCard && recipeCard.scrollIntoView)
            recipeCard.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    });

    bindShareButton();

    // Neutralize Alle löschen if any script re-shows it
    const delAll = $("saved-lists-delete-all");
    if (delAll) {
      delAll.classList.add("hidden");
      delAll.setAttribute("aria-hidden", "true");
      delAll.onclick = function (e) {
        if (e) {
          e.preventDefault();
          e.stopPropagation();
        }
        return false;
      };
    }
  }

  function patchGlobals() {
    window.addManualItem = function () {
      const nEl = $("list-add-name");
      const v = nEl && nEl.value.trim();
      if (!v) return;
      addItemByName(v, 1);
      if (nEl) nEl.value = "";
    };

    window.deleteItem = function (i) {
      deleteItemAt(state.activeId, i);
    };

    window.createNewList = function () {
      createListViaNeu();
    };

    // List-page deletes: no confirm dialogs
    window.shareActiveList = shareActiveList;

    window.deleteSavedList = function (id, ev) {
      if (ev) {
        ev.preventDefault();
        ev.stopPropagation();
      }
      deleteListById(id);
    };

    window.renderSavedListsPanel = function () {
      paintChips();
      paintCalcLine();
    };

    const wrapRender = () => {
      const prev = window.renderAll;
      if (typeof prev !== "function" || prev.__liIsoWrapped) return;
      const wrapped = function () {
        const opts = arguments && arguments[0] && typeof arguments[0] === "object" ? arguments[0] : {};
        prev.apply(this, arguments);
        try {
          // Soft Bestellen/Konto switches skip Liste ISO paint (hidden view) to reduce flash/work
          const listeEl = document.getElementById("view-liste");
          const listeVisible = listeEl && !listeEl.classList.contains("hidden");
          if (!opts.soft || listeVisible) paintIso();
          const stock = $("list-stock-summary");
          if (stock) stock.style.display = "none";
        } catch (_) {}
      };
      wrapped.__liIsoWrapped = true;
      window.renderAll = wrapped;
    };
    wrapRender();
    setTimeout(wrapRender, 0);
    setTimeout(wrapRender, 500);

    const origToggleAll = window.toggleAll;
    window.toggleAll = function (v) {
      const list = ensureActiveList();
      if (!list) return;
      list.items.forEach((it) => {
        if (it) it.checked = !!v;
      });
      if (v) list.included = true;
      list.updatedAt = Date.now();
      persist();
      refresh();
      if (typeof origToggleAll === "function" && !origToggleAll.__liPatched) {
        /* replaced */
      }
    };
  }

  function boot() {
    if (!$("view-liste")) return;
    wireDom();
    patchGlobals();
    ensureActiveList();
    paintIso();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  window.sparlioListeIsoRefresh = paintIso;
  window.sparlioListeSetTab = function () {
    paintIso();
  };
})();
