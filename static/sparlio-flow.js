/**
 * Sparlio end-to-end flow: shared market/cart/checkout state + navigation glue.
 * Persists to localStorage; mirrors into window.selectedStore / list item prices.
 * Does not change header / theme / payment accordion styling.
 */
(function () {
  const FLOW_KEY = "sparlio_flow_v1";
  const listeners = [];

  const flowState = {
    selectedMarket: null,
    shoppingList: [],
    checkoutPayload: null,
    selectionMode: false, // Market page pick → return to Liste
    updatedAt: 0,
  };

  function L() {
    return typeof lang !== "undefined" && lang === "en" ? "en" : "de";
  }
  function t(de, en) {
    return L() === "en" ? en : de;
  }

  function load() {
    try {
      const raw = localStorage.getItem(FLOW_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object") return;
      if (parsed.selectedMarket) flowState.selectedMarket = parsed.selectedMarket;
      if (Array.isArray(parsed.shoppingList)) flowState.shoppingList = parsed.shoppingList;
      if (parsed.checkoutPayload) flowState.checkoutPayload = parsed.checkoutPayload;
      flowState.selectionMode = !!parsed.selectionMode;
      flowState.updatedAt = parsed.updatedAt || 0;
    } catch (_) {}
  }

  function persist() {
    flowState.updatedAt = Date.now();
    try {
      localStorage.setItem(
        FLOW_KEY,
        JSON.stringify({
          selectedMarket: flowState.selectedMarket,
          shoppingList: flowState.shoppingList,
          checkoutPayload: flowState.checkoutPayload,
          selectionMode: flowState.selectionMode,
          updatedAt: flowState.updatedAt,
        })
      );
    } catch (_) {}
    // Keep classic globals in sync for legacy renderAll / checkout
    if (flowState.selectedMarket && typeof window !== "undefined") {
      window.selectedStore = Object.assign({}, window.selectedStore || {}, flowState.selectedMarket, {
        name: flowState.selectedMarket.name || flowState.selectedMarket.shopName,
        shopName: flowState.selectedMarket.shopName || flowState.selectedMarket.name,
        factor: flowState.selectedMarket.factor || 1,
      });
    }
    syncPricesIntoActiveLists();
    listeners.forEach(function (fn) {
      try {
        fn(getSnapshot());
      } catch (_) {}
    });
    // Soft backend sync via existing list save / cloud hook
    if (typeof window.saveState === "function") {
      try {
        window.saveState();
      } catch (_) {}
    }
    if (typeof window.__sparlioCloudSyncSoon === "function") {
      try {
        window.__sparlioCloudSyncSoon();
      } catch (_) {}
    }
  }

  function getSnapshot() {
    return {
      selectedMarket: flowState.selectedMarket ? Object.assign({}, flowState.selectedMarket) : null,
      shoppingList: flowState.shoppingList.slice(),
      checkoutPayload: flowState.checkoutPayload ? JSON.parse(JSON.stringify(flowState.checkoutPayload)) : null,
      selectionMode: !!flowState.selectionMode,
      updatedAt: flowState.updatedAt,
    };
  }

  function normalizeMarket(m) {
    if (!m) return null;
    const chainObj =
      window.SparlioPricing && typeof window.SparlioPricing.detectChain === "function"
        ? window.SparlioPricing.detectChain(m)
        : { key: "default", label: "Markt", factor: 1 };
    const factor =
      typeof m.factor === "number"
        ? m.factor
        : chainObj.factor || 1;
    const dist =
      m.distKm != null
        ? Number(m.distKm)
        : m.distNum != null
          ? Number(m.distNum)
          : null;
    return {
      id: m.id || ("m-" + String(m.shopName || m.name || "x").toLowerCase().replace(/\s+/g, "-")),
      name: m.name || m.shopName || m.displayName || "Markt",
      shopName: m.shopName || m.name || m.displayName || "Markt",
      chain: (m.chain || chainObj.key || "").toString(),
      chainLabel: chainObj.label || m.chain || "",
      address: m.address || m.routeText || "",
      distKm: dist,
      distLabel: m.distLabel || m.dist || (dist != null ? dist.toFixed(1).replace(".", ",") + " km" : ""),
      isOpenNow: m.isOpenNow != null ? !!m.isOpenNow : true,
      openLabel: m.openLabel || (m.isOpenNow === false ? "Geschlossen" : "Geöffnet"),
      factor: factor,
      score: m.score || "–",
      scoreNum: m.scoreNum,
      lat: m.lat,
      lon: m.lon,
      availableNames: m.availableNames || [],
      missingNames: m.missingNames || [],
    };
  }

  function appState() {
    // index.html uses top-level `let state` (global lexical, not window.state)
    try {
      if (typeof state !== "undefined" && state) return state;
    } catch (_) {}
    return window.state || null;
  }

  function collectSourceItems() {
    const out = [];
    const st = appState();
    if (!st || !st.lists) return out;
    Object.keys(st.lists).forEach(function (listId) {
      const list = st.lists[listId];
      if (!list || list.included === false) return;
      (list.items || []).forEach(function (it, idx) {
        if (!it || !it.checked) return;
        out.push({
          listId: listId,
          idx: idx,
          name: it.name,
          qty: Math.max(1, Number(it.qty) || 1),
          unit: it.unit || "Stk",
          checked: true,
          bought: !!it.bought,
          acceptedAlt: !!it.acceptedAlt,
          substitute: it.substitute || null,
          basePrice: Number(it.price) || 1.49,
        });
      });
    });
    // Fallback: active list only if nothing included
    if (!out.length && st.activeId && st.lists[st.activeId]) {
      (st.lists[st.activeId].items || []).forEach(function (it, idx) {
        if (!it || !it.checked) return;
        out.push({
          listId: st.activeId,
          idx: idx,
          name: it.name,
          qty: Math.max(1, Number(it.qty) || 1),
          unit: it.unit || "Stk",
          checked: true,
          bought: !!it.bought,
          acceptedAlt: !!it.acceptedAlt,
          substitute: it.substitute || null,
          basePrice: Number(it.price) || 1.49,
        });
      });
    }
    return out;
  }

  function recalculate() {
    const market = flowState.selectedMarket || normalizeMarket(window.selectedStore);
    if (market && !flowState.selectedMarket) flowState.selectedMarket = market;
    const source = collectSourceItems();
    if (window.SparlioPricing && typeof window.SparlioPricing.enrichItems === "function") {
      flowState.shoppingList = window.SparlioPricing.enrichItems(source, market || { name: "Markt", factor: 1 });
    } else {
      flowState.shoppingList = source.map(function (it) {
        return Object.assign({}, it, {
          storePrice: it.basePrice,
          lineTotal: it.basePrice * it.qty,
          availability: "available",
          onOffer: false,
        });
      });
    }
    persist();
    return flowState.shoppingList;
  }

  function syncPricesIntoActiveLists() {
    const st = appState();
    if (!st || !st.lists) return;
    flowState.shoppingList.forEach(function (row) {
      const list = st.lists[row.listId];
      if (!list || !list.items || !list.items[row.idx]) return;
      const it = list.items[row.idx];
      it.storePrice = row.storePrice;
      it.price = row.storePrice; // keep checkout/legacy totals aligned with live store price
      it.onOffer = row.onOffer;
      it.offerBadge = row.offerBadge;
      it.availability = row.availability;
      if (row.acceptedAlt && row.substitute) {
        it.acceptedAlt = true;
        it.substitute = row.substitute;
      }
    });
  }

  function clearSelectedMarket() {
    flowState.selectedMarket = null;
    persist();
  }

  function selectMarket(m, opts) {
    const options = opts || {};
    flowState.selectedMarket = normalizeMarket(m);
    recalculate();
    const returnToListe = flowState.selectionMode || options.forceListe || options.fromMaerkte;
    flowState.selectionMode = false;
    persist();
    if (returnToListe && typeof window.switchTab === "function") {
      window.switchTab("liste");
      // Live recalculation for the newly selected store
      recalculate();
      if (typeof window.sparlioListeIsoRefresh === "function") window.sparlioListeIsoRefresh();
      else if (typeof window.renderAll === "function") window.renderAll();
    } else if (typeof window.renderAll === "function") {
      window.renderAll();
    }
    if (window.SparlioCheaper && typeof window.SparlioCheaper.refresh === "function") {
      window.SparlioCheaper.refresh(true);
    }
    return flowState.selectedMarket;
  }

  function openMarketSelection() {
    flowState.selectionMode = true;
    persist();
    // Keep shopping list intact; refresh nearby market cards for selection
    try {
      if (typeof window.prefetchMaerkteResults === "function") window.prefetchMaerkteResults();
    } catch (_) {}
    if (typeof window.switchTab === "function") window.switchTab("maerkte");
    const host = document.getElementById("view-maerkte");
    if (host) host.setAttribute("data-selection-mode", "1");
    const sub = document.getElementById("alt-subtitle");
    if (sub) {
      const n = flowState.shoppingList.length || collectSourceItems().length;
      sub.textContent = t(
        `Markt wählen für ${n} Artikel — Tippe einen Markt, um zurück zur Liste zu gehen`,
        `Choose a market for ${n} items — tap a market to return to the list`
      );
    }
    if (window.SparlioMarketsFlow && typeof window.SparlioMarketsFlow.syncJumpLabel === "function") {
      window.SparlioMarketsFlow.syncJumpLabel();
    }
  }

  function basketTotals() {
    const items = flowState.shoppingList.filter(function (i) {
      return i && i.availability !== "none";
    });
    const sub = items.reduce(function (s, i) {
      return s + Number(i.lineTotal || 0);
    }, 0);
    const listSub = items.reduce(function (s, i) {
      return s + Number(i.listPrice || i.storePrice || 0) * Math.max(1, Number(i.qty) || 1);
    }, 0);
    const savings = Math.max(0, Math.round((listSub - sub) * 100) / 100);
    const delivery = typeof window.deliveryEnabled !== "undefined" && window.deliveryEnabled ? 3.9 : 0;
    const grand = Math.round((sub + delivery) * 100) / 100;
    return {
      availableCount: items.length,
      itemCount: flowState.shoppingList.length,
      subtotal: Math.round(sub * 100) / 100,
      listSubtotal: Math.round(listSub * 100) / 100,
      savings: savings,
      deliveryFee: delivery,
      grandTotal: grand,
      items: items,
    };
  }

  function buildCheckoutPayload() {
    const totals = basketTotals();
    const market = flowState.selectedMarket || normalizeMarket(window.selectedStore);
    const split = (window.SparlioSmartBasket && typeof window.SparlioSmartBasket.getApplied === "function")
      ? window.SparlioSmartBasket.getApplied()
      : null;
    flowState.checkoutPayload = {
      lockedAt: Date.now(),
      market: market,
      markets: split && split.shops ? split.shops.map(function (s) {
        return { name: s.name, distKm: s.distKm, subtotal: s.subtotal, isSpecialty: !!s.isSpecialty };
      }) : null,
      splitLabel: split && split.storeNames ? split.storeNames.join(" + ") : null,
      items: totals.items.map(function (i) {
        const assigned =
          (i.assignedStore || i.sparlioStoreAssign) ||
          (window.SparlioSmartBasket && window.SparlioSmartBasket.getAssignmentForItem
            ? window.SparlioSmartBasket.getAssignmentForItem(i.name)
            : "");
        return {
          name: i.displayName || i.name,
          originalName: i.name,
          qty: i.qty,
          unit: i.unit || "Stk",
          unitPrice: i.storePrice,
          lineTotal: i.lineTotal,
          onOffer: !!i.onOffer,
          offerBadge: i.offerBadge || null,
          availability: i.availability,
          substitute: i.substitute || null,
          assignedStore: assigned || null,
        };
      }),
      savingsTotal: totals.savings,
      subtotal: totals.subtotal,
      deliveryFee: totals.deliveryFee,
      grandTotal: totals.grandTotal,
      fulfillment: typeof window.deliveryEnabled !== "undefined" && window.deliveryEnabled ? "lieferung" : "abholung",
    };
    persist();
    return flowState.checkoutPayload;
  }

  function applyCheckoutToOrderUi() {
    const payload = flowState.checkoutPayload || buildCheckoutPayload();
    if (!payload) return;
    const pill = document.getElementById("order-store-pill");
    if (pill) {
      const liveSplit = (window.SparlioSmartBasket && typeof window.SparlioSmartBasket.getAppliedStoreLabel === "function")
        ? window.SparlioSmartBasket.getAppliedStoreLabel()
        : "";
      if (liveSplit || payload.splitLabel) {
        pill.textContent = liveSplit || payload.splitLabel;
      } else {
        const m = payload.market || {};
        const dist = m.distLabel || (m.distKm != null ? Number(m.distKm).toFixed(1).replace(".", ",") + " km" : "");
        pill.textContent = dist ? (m.name || m.shopName) + " · " + dist : m.name || m.shopName || "Markt";
      }
    }
    const count = document.getElementById("order-items-count");
    if (count) {
      count.textContent = t(
        `${payload.items.length} ausgewählte Artikel`,
        `${payload.items.length} selected items`
      );
    }
    const sub = document.getElementById("order-items-sub");
    if (sub) sub.textContent = Number(payload.subtotal || 0).toFixed(2).replace(".", ",") + " €";
    const feeLabel = document.getElementById("order-fee-label");
    if (feeLabel) feeLabel.textContent = payload.fulfillment === "lieferung" ? t("Lieferung", "Delivery") : t("Abholung", "Pickup");
    const feeVal = document.getElementById("order-fee-val");
    if (feeVal) feeVal.textContent = Number(payload.deliveryFee || 0).toFixed(2).replace(".", ",") + " €";
    const grand = document.getElementById("order-grand-total");
    if (grand) {
      let shown = Number(payload.grandTotal || 0);
      if (
        window.SparlioPaymentHandler &&
        typeof window.SparlioPaymentHandler.getTotalOverride === "function" &&
        window.SparlioPaymentHandler.getTotalOverride() === 0
      ) {
        shown = 0;
      }
      grand.textContent = shown.toFixed(2).replace(".", ",") + " €";
    }
    // Optional savings note
    let note = document.getElementById("order-savings-note");
    if (!note) {
      const box = document.querySelector("#view-bestellen .bg-\\[\\#163020\\]");
      if (box) {
        note = document.createElement("div");
        note.id = "order-savings-note";
        note.className = "text-xs text-lime-300 font-bold";
        box.insertBefore(note, box.firstChild);
      }
    }
    if (note) {
      if (payload.savingsTotal > 0.01) {
        note.textContent = t(
          `Angebots-Ersparnis: ${payload.savingsTotal.toFixed(2).replace(".", ",")} €`,
          `Offer savings: €${payload.savingsTotal.toFixed(2)}`
        );
        note.classList.remove("hidden");
      } else {
        note.textContent = "";
        note.classList.add("hidden");
      }
    }
  }

  function startCheckout() {
    // Recover market from selectedStore if flow state was cleared by a render pass
    if (
      (!flowState.selectedMarket || !flowState.selectedMarket.name || flowState.selectedMarket.name === "Markt wählen") &&
      window.selectedStore &&
      window.selectedStore.name &&
      window.selectedStore.name !== "Markt wählen"
    ) {
      flowState.selectedMarket = normalizeMarket(window.selectedStore);
    }
    recalculate();
    const totals = basketTotals();
    if (!totals.availableCount) {
      alert(
        t(
          "Bitte mindestens einen verfügbaren Artikel auswählen.",
          "Please select at least one available item."
        )
      );
      return false;
    }
    if (!flowState.selectedMarket || !flowState.selectedMarket.name || flowState.selectedMarket.name === "Markt wählen") {
      openMarketSelection();
      return false;
    }
    buildCheckoutPayload();
    applyCheckoutToOrderUi();
    // switchTab paints Bestellen once (soft render); no delayed re-applies — those caused flicker
    if (typeof window.switchTab === "function") window.switchTab("bestellen");
    return true;
  }

  function acceptAlternative(listId, idx) {
    const st = appState();
    if (!st || !st.lists || !st.lists[listId] || !st.lists[listId].items[idx]) return false;
    const row = flowState.shoppingList.find(function (r) {
      return r.listId === listId && r.idx === idx;
    });
    const alt = row && row.alternative;
    if (!alt) return false;
    const it = st.lists[listId].items[idx];
    it.acceptedAlt = true;
    it.substitute = { name: alt.name, unitPrice: alt.unitPrice };
    it.price = alt.unitPrice;
    recalculate();
    if (typeof window.sparlioListeIsoRefresh === "function") window.sparlioListeIsoRefresh();
    else if (typeof window.renderAll === "function") window.renderAll();
    return true;
  }

  function on(fn) {
    if (typeof fn === "function") listeners.push(fn);
  }

  function patchGlobals() {
    window.chooseMarket = function (m) {
      if (!m) return;
      window.selectedStore = m;
      const onMaerkte =
        document.getElementById("view-maerkte") &&
        !document.getElementById("view-maerkte").classList.contains("hidden");
      // Always return to Liste when picking from Markets / selection mode
      const backToList = !!onMaerkte || !!flowState.selectionMode;
      selectMarket(m, {
        fromMaerkte: backToList,
        forceListe: backToList,
      });
      const host = document.getElementById("view-maerkte");
      if (host) host.removeAttribute("data-selection-mode");
    };

    const origEstimate = window.estimatePriceFactor;
    // estimatePriceFactor is local in index.html IIFE — patch via computeSmartScore path by wrapping setLiveMarkets
    const origSetLive = window.setLiveMarkets;
    if (typeof origSetLive === "function") {
      window.setLiveMarkets = function (shops) {
        origSetLive(shops);
        if (window.__sparlioAwaitNewMarkets) {
          flowState.selectedMarket = null;
        } else if (flowState.selectedMarket) {
          const keep = (window.__sparlioLiveMarkets || []).find(function (m) {
            return (
              m.id === flowState.selectedMarket.id ||
              m.shopName === flowState.selectedMarket.shopName ||
              m.name === flowState.selectedMarket.name
            );
          });
          if (keep) flowState.selectedMarket = normalizeMarket(keep);
        }
        if (!window.__sparlioAwaitNewMarkets && !flowState.selectedMarket && window.selectedStore && window.selectedStore.name !== "Markt wählen") {
          flowState.selectedMarket = normalizeMarket(window.selectedStore);
        }
        recalculate();
      };
    }

    const wrapRender = function () {
      const prev = window.renderAll;
      if (typeof prev !== "function" || prev.__flowWrapped) return;
      const wrapped = function () {
        const args = arguments;
        const opts = args && args[0] && typeof args[0] === "object" ? args[0] : {};
        prev.apply(this, args);
        try {
          if (!flowState.selectedMarket && window.selectedStore) {
            flowState.selectedMarket = normalizeMarket(window.selectedStore);
          }
          recalculate();
          // Avoid second paint of order totals when switchTab already applied (skipOrderApply)
          if (
            !opts.skipOrderApply &&
            document.getElementById("view-bestellen") &&
            !document.getElementById("view-bestellen").classList.contains("hidden") &&
            flowState.checkoutPayload
          ) {
            applyCheckoutToOrderUi();
          }
        } catch (err) {
          console.warn("[sparlio-flow] render hook", err);
        }
      };
      wrapped.__flowWrapped = true;
      window.renderAll = wrapped;
    };
    wrapRender();
    setTimeout(wrapRender, 0);
    setTimeout(wrapRender, 400);

    // Expose for checkout-flow gatherCart
    window.__sparlioGetCheckoutPayload = function () {
      return flowState.checkoutPayload || buildCheckoutPayload();
    };
  }

  function boot() {
    load();
    if (!flowState.selectedMarket && typeof window.selectedStore !== "undefined" && window.selectedStore) {
      flowState.selectedMarket = normalizeMarket(window.selectedStore);
    }
    recalculate();
    patchGlobals();
  }

  window.SparlioFlow = {
    getState: getSnapshot,
    persist: persist,
    recalculate: recalculate,
    selectMarket: selectMarket,
    clearSelectedMarket: clearSelectedMarket,
    openMarketSelection: openMarketSelection,
    startCheckout: startCheckout,
    buildCheckoutPayload: buildCheckoutPayload,
    applyCheckoutToOrderUi: applyCheckoutToOrderUi,
    acceptAlternative: acceptAlternative,
    basketTotals: basketTotals,
    on: on,
    FLOW_KEY: FLOW_KEY,
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
