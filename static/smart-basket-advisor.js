/**
 * Sparlio KI-Berater — multi-store basket split on the Märkte page.
 * Mirror of services/smartBasket/advisor.py. Isolated UI module.
 */
(function (global) {
  "use strict";

  var STORAGE_COLLAPSE = "sparlio_sba_collapsed";
  var STORAGE_APPLIED = "sparlio_sba_applied_v1";

  function en() {
    return (typeof lang !== "undefined" && lang === "en") ||
      document.documentElement.lang === "en";
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function norm(s) {
    return String(s == null ? "" : s).trim().toLowerCase();
  }

  function availSet(shop) {
    var avail = shop.availableNames || shop.available_names || [];
    var set = Object.create(null);
    for (var i = 0; i < avail.length; i++) {
      var k = norm(avail[i]);
      if (k) set[k] = true;
    }
    return set;
  }

  function distOf(shop) {
    var d = shop.distKm != null ? shop.distKm : shop.dist_km != null ? shop.dist_km : shop.distNum;
    var n = Number(d);
    return isFinite(n) ? n : 1;
  }

  function factorOf(shop) {
    var f = Number(shop.factor);
    return isFinite(f) && f > 0 ? f : 1;
  }

  function isSpecialtyShop(shop) {
    if (shop.isSpecialty || shop.is_specialty) return true;
    if (global.SparlioMarketShop && typeof global.SparlioMarketShop.isSpecialty === "function") {
      return !!global.SparlioMarketShop.isSpecialty(shop._shop || shop);
    }
    if (typeof global.isMajorSupermarket === "function") {
      return !global.isMajorSupermarket(shop._shop || shop);
    }
    return false;
  }

  function isSpecialtyItemName(name) {
    var low = norm(name);
    var keys = [
      "ziege", "goat", "mutton", "halal", "lamm",
      "paneer", "okra", "bhindi", "atta", "ghee", "masala", "papad", "karela", "methi",
      "kimchi", "miso", "ramen", "udon", "sake", "mirin", "nori", "gochujang", "matcha", "edamame",
      "plantain", "kochbanane", "maniok", "yams", "trüffel", "tempeh", "seitan", "basmati"
    ];
    return keys.some(function (k) { return low.indexOf(k) >= 0; });
  }

  function evaluate(items, shops) {
    var shopMeta = shops.map(function (s) {
      return { shop: s, avail: availSet(s), specialty: isSpecialtyShop(s) };
    });
    var byStore = Object.create(null);
    shops.forEach(function (s) { byStore[s.name] = []; });
    var assignments = [];
    var uncovered = [];
    var cost = 0;

    items.forEach(function (it) {
      var key = norm(it.name);
      var preferFach = isSpecialtyItemName(it.name);
      var candidates = [];
      shopMeta.forEach(function (m) {
        if (!m.avail[key]) return;
        var line = Math.round(Number(it.price || 1.49) * factorOf(m.shop) * Math.max(1, Number(it.qty) || 1) * 100) / 100;
        candidates.push({ line: line, dist: distOf(m.shop), shop: m.shop, specialty: m.specialty });
      });
      if (!candidates.length) {
        uncovered.push(it.name);
        return;
      }
      // Specialty list items → prefer Fachmarkt when one covering candidate exists
      if (preferFach) {
        var fachOnly = candidates.filter(function (c) { return c.specialty; });
        if (fachOnly.length) candidates = fachOnly;
      }
      candidates.sort(function (a, b) {
        if (a.line !== b.line) return a.line - b.line;
        if (a.dist !== b.dist) return a.dist - b.dist;
        return String(a.shop.name).localeCompare(String(b.shop.name));
      });
      var best = candidates[0];
      cost += best.line;
      var row = {
        name: it.name,
        qty: Math.max(1, Number(it.qty) || 1),
        price: Number(it.price) || 1.49,
        lineTotal: best.line,
        store: best.shop.name,
        storeId: best.shop.id || best.shop.name
      };
      assignments.push(row);
      if (!byStore[best.shop.name]) byStore[best.shop.name] = [];
      byStore[best.shop.name].push(row);
    });

    var storesUsed = shops.filter(function (s) { return (byStore[s.name] || []).length; });
    var coverage = items.length ? (items.length - uncovered.length) / items.length : 1;
    var specialtyFit = 0;
    assignments.forEach(function (row) {
      if (!isSpecialtyItemName(row.name)) return;
      var shop = storesUsed.find(function (s) { return s.name === row.store; });
      if (shop && isSpecialtyShop(shop)) specialtyFit++;
    });
    return {
      shops: storesUsed.map(function (s) {
        var rows = byStore[s.name] || [];
        return {
          id: s.id || s.name,
          name: s.name,
          distKm: distOf(s),
          factor: factorOf(s),
          isSpecialty: isSpecialtyShop(s),
          items: rows,
          subtotal: Math.round(rows.reduce(function (a, r) { return a + r.lineTotal; }, 0) * 100) / 100,
          _shop: s
        };
      }),
      assignments: assignments,
      uncovered: uncovered,
      coverage: Math.round(coverage * 10000) / 10000,
      coveredCount: items.length - uncovered.length,
      totalCount: items.length,
      estimatedTotal: Math.round(cost * 100) / 100,
      distTotal: Math.round(storesUsed.reduce(function (a, s) { return a + distOf(s); }, 0) * 1000) / 1000,
      storeCount: storesUsed.length,
      specialtyFit: specialtyFit
    };
  }

  function combinations(arr, k) {
    var out = [];
    function rec(start, path) {
      if (path.length === k) {
        out.push(path.slice());
        return;
      }
      for (var i = start; i < arr.length; i++) {
        path.push(arr[i]);
        rec(i + 1, path);
        path.pop();
      }
    }
    rec(0, []);
    return out;
  }

  function rankKey(plan) {
    return [
      -(plan.coverage || 0),
      -(plan.specialtyFit || 0),
      plan.estimatedTotal || 0,
      plan.distTotal || 0,
      plan.storeCount || 99
    ];
  }

  function cmpKey(a, b) {
    var ka = rankKey(a);
    var kb = rankKey(b);
    for (var i = 0; i < ka.length; i++) {
      if (ka[i] !== kb[i]) return ka[i] < kb[i] ? -1 : 1;
    }
    return 0;
  }

  function suggestSplit(items, shops, opts) {
    opts = opts || {};
    var maxStores = opts.maxStores || 2;
    var limit = opts.candidateLimit || 10;
    var itemList = (items || []).filter(function (it) { return it && norm(it.name); });
    var shopList = (shops || []).filter(function (s) { return s && s.name; });
    if (!itemList.length || !shopList.length) return null;

    var scored = shopList.map(function (s) {
      var set = availSet(s);
      var hit = 0;
      itemList.forEach(function (it) { if (set[norm(it.name)]) hit++; });
      return { hit: hit, dist: distOf(s), shop: s, specialty: isSpecialtyShop(s) };
    });
    scored.sort(function (a, b) {
      if (b.hit !== a.hit) return b.hit - a.hit;
      if (a.dist !== b.dist) return a.dist - b.dist;
      return String(a.shop.name).localeCompare(String(b.shop.name));
    });
    // Keep majors + at least a few Fachmärkte in the candidate pool
    var majors = scored.filter(function (x) { return !x.specialty && x.hit > 0; });
    var specs = scored.filter(function (x) { return x.specialty && x.hit > 0; });
    var top = [];
    var seen = Object.create(null);
    function pushShop(s) {
      if (!s || !s.name || seen[s.name]) return;
      seen[s.name] = true;
      top.push(s);
    }
    majors.slice(0, Math.max(3, Math.floor(limit * 0.6))).forEach(function (x) { pushShop(x.shop); });
    specs.slice(0, Math.max(3, Math.ceil(limit * 0.5))).forEach(function (x) { pushShop(x.shop); });
    // Fill remaining slots from overall ranking
    scored.forEach(function (x) {
      if (top.length >= limit + 2) return;
      if (x.hit > 0) pushShop(x.shop);
    });
    if (top.length < 2) {
      scored.slice(0, Math.max(2, limit)).forEach(function (x) { pushShop(x.shop); });
    }

    var candidates = [];
    top.forEach(function (s) { candidates.push(evaluate(itemList, [s])); });
    for (var k = 2; k <= maxStores; k++) {
      combinations(top, k).forEach(function (combo) {
        candidates.push(evaluate(itemList, combo));
      });
    }
    candidates.sort(cmpKey);
    var best = candidates[0];
    var singles = candidates.filter(function (c) { return c.storeCount === 1; }).sort(cmpKey);
    var singleBest = singles[0] || null;
    var savings = 0;
    if (singleBest && best.coverage <= singleBest.coverage) {
      savings = Math.max(0, Math.round((singleBest.estimatedTotal - best.estimatedTotal) * 100) / 100);
    }
    best.singleBest = singleBest;
    best.savingsVsSingle = savings;
    best.coverageGain = Math.round(((best.coverage || 0) - (singleBest ? singleBest.coverage : 0)) * 10000) / 10000;
    return best;
  }

  /* ---------- state / apply ---------- */

  var uiState = {
    plan: null,
    selectedStores: Object.create(null),
    selectedItems: Object.create(null), // key: store|item
    collapsed: false
  };

  try {
    uiState.collapsed = localStorage.getItem(STORAGE_COLLAPSE) === "1";
  } catch (_) {}

  function itemKey(store, name) {
    return norm(store) + "|" + norm(name);
  }

  function seedSelection(plan) {
    uiState.selectedStores = Object.create(null);
    uiState.selectedItems = Object.create(null);
    if (!plan) return;
    (plan.shops || []).forEach(function (s) {
      uiState.selectedStores[s.name] = true;
      (s.items || []).forEach(function (it) {
        uiState.selectedItems[itemKey(s.name, it.name)] = true;
      });
    });
  }

  function collectTickedItems() {
    var items = [];
    try {
      if (typeof state !== "undefined" && state.lists && state.lists[state.activeId]) {
        (state.lists[state.activeId].items || []).forEach(function (it) {
          if (it && it.checked && it.name) {
            items.push({
              name: it.name,
              price: Number(it.price) || 1.49,
              qty: Math.max(1, Number(it.qty) || 1)
            });
          }
        });
      }
    } catch (_) {}
    return items;
  }

  function collectShops() {
    var pool = [];
    if (global.SparlioMarketShop && typeof global.SparlioMarketShop.getPool === "function") {
      pool = global.SparlioMarketShop.getPool() || [];
    }
    if (!pool.length && global.__sparlioLiveMarkets) {
      pool = (global.__sparlioLiveMarkets || []).map(function (m) { return m._shop || m; });
    }
    return pool;
  }

  function readApplied() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_APPLIED) || "null");
    } catch (_) {
      return null;
    }
  }

  function writeApplied(payload) {
    try {
      if (!payload) localStorage.removeItem(STORAGE_APPLIED);
      else localStorage.setItem(STORAGE_APPLIED, JSON.stringify(payload));
    } catch (_) {}
    global.__sparlioSmartBasketApplied = payload;
  }

  function applyToListItems(assignments) {
    if (typeof state === "undefined" || !state.lists) return;
    var map = Object.create(null);
    (assignments || []).forEach(function (a) {
      map[norm(a.name)] = a.store;
    });
    Object.keys(state.lists).forEach(function (lid) {
      var list = state.lists[lid];
      if (!list || !Array.isArray(list.items)) return;
      list.items.forEach(function (it) {
        if (!it || !it.name) return;
        var store = map[norm(it.name)];
        if (store) {
          it.assignedStore = store;
          it.sparlioStoreAssign = store;
        } else {
          delete it.assignedStore;
          delete it.sparlioStoreAssign;
        }
      });
    });
    if (typeof saveState === "function") saveState();
  }

  function clearListAssignments() {
    if (typeof state === "undefined" || !state.lists) return;
    Object.keys(state.lists).forEach(function (lid) {
      var list = state.lists[lid];
      if (!list || !Array.isArray(list.items)) return;
      list.items.forEach(function (it) {
        if (!it) return;
        delete it.assignedStore;
        delete it.sparlioStoreAssign;
      });
    });
    if (typeof saveState === "function") saveState();
  }

  function buildAppliedPayloadFromUi() {
    var plan = uiState.plan;
    if (!plan) return null;
    var shopsOut = [];
    var assignments = [];
    (plan.shops || []).forEach(function (s) {
      if (!uiState.selectedStores[s.name]) return;
      var items = (s.items || []).filter(function (it) {
        return uiState.selectedItems[itemKey(s.name, it.name)];
      });
      if (!items.length) return;
      var sub = Math.round(items.reduce(function (a, r) { return a + Number(r.lineTotal || 0); }, 0) * 100) / 100;
      shopsOut.push({
        id: s.id,
        name: s.name,
        distKm: s.distKm,
        isSpecialty: s.isSpecialty,
        items: items,
        subtotal: sub
      });
      items.forEach(function (it) {
        assignments.push({ name: it.name, store: s.name, storeId: s.id, lineTotal: it.lineTotal, qty: it.qty });
      });
    });
    if (!shopsOut.length) return null;
    return {
      appliedAt: Date.now(),
      shops: shopsOut,
      assignments: assignments,
      estimatedTotal: Math.round(shopsOut.reduce(function (a, s) { return a + s.subtotal; }, 0) * 100) / 100,
      storeNames: shopsOut.map(function (s) { return s.name; })
    };
  }

  function applySplit() {
    var payload = buildAppliedPayloadFromUi();
    if (!payload) return;
    writeApplied(payload);
    applyToListItems(payload.assignments);
    // Soft-set primary lens without navigating away from Märkte
    var primary = payload.shops[0];
    if (primary) {
      var markets = typeof global.getMarkets === "function" ? global.getMarkets() : [];
      var m = markets.find(function (x) {
        return x && (x.name === primary.name || x.shopName === primary.name);
      }) || {
        name: primary.name,
        shopName: primary.name,
        id: primary.id,
        distKm: primary.distKm
      };
      try { global.selectedStore = m; } catch (_) {}
    }
    if (typeof global.renderAll === "function") global.renderAll();
    else render();
    if (typeof global.sparlioListeIsoRefresh === "function") global.sparlioListeIsoRefresh();
    try { patchCheckoutPill(); } catch (_) {}
  }

  function resetSplit() {
    writeApplied(null);
    clearListAssignments();
    if (typeof global.renderAll === "function") global.renderAll();
    else render();
    if (typeof global.sparlioListeIsoRefresh === "function") global.sparlioListeIsoRefresh();
  }

  /* ---------- UI ---------- */

  function ensureHost() {
    var existing = document.getElementById("sparlio-ki-berater");
    if (existing) return existing;
    var cards = document.getElementById("alt-markets-cards");
    if (!cards || !cards.parentElement) return null;
    var el = document.createElement("div");
    el.id = "sparlio-ki-berater";
    el.className = "sba-card" + (uiState.collapsed ? " is-collapsed" : "");
    cards.parentElement.insertBefore(el, cards);
    return el;
  }

  function euro(n) {
    return Number(n || 0).toFixed(2).replace(".", ",") + " €";
  }

  function render() {
    var host = ensureHost();
    if (!host) return;

    var items = collectTickedItems();
    var shops = collectShops();
    var plan = suggestSplit(items, shops, { maxStores: 2, candidateLimit: 8 });
    var planKey = plan
      ? (plan.shops || []).map(function (s) { return s.name; }).join("|") + "#" + plan.coveredCount + "/" + plan.totalCount
      : "";
    if (planKey !== uiState._planKey) {
      uiState._planKey = planKey;
      uiState.plan = plan;
      if (plan) seedSelection(plan);
    } else {
      uiState.plan = plan;
    }

    var applied = readApplied();
    global.__sparlioSmartBasketApplied = applied;

    var collapsed = uiState.collapsed;
    host.className = "sba-card" + (collapsed ? " is-collapsed" : "");

    var disclaimer = en()
      ? "AI suggestion for orientation — prices & availability without guarantee; please check in store."
      : "KI-Vorschlag zur Orientierung – Preise & Verfügbarkeit ohne Gewähr, bitte vor Ort prüfen";

    var head =
      '<button type="button" class="sba-head" id="sba-toggle" aria-expanded="' + (!collapsed) + '">' +
      '<div class="sba-head-title">' +
      '<h3 class="sba-title">' + (en() ? "Sparlio AI Advisor" : "Sparlio KI-Berater") + "</h3>" +
      (applied ? '<span class="sba-applied">' + (en() ? "Split applied" : "Aufteilung aktiv") + "</span>" : "") +
      "</div>" +
      '<span class="sba-chevron" aria-hidden="true">' + (collapsed ? "▾" : "▴") + "</span>" +
      "</button>";

    var body = '<div class="sba-body"><p class="sba-disclaimer">' + escapeHtml(disclaimer) + "</p>";

    if (!items.length) {
      body += '<p class="sba-empty">' +
        (en() ? "Tick items on your list to get a multi-store suggestion." : "Hake Artikel auf deiner Liste an, um einen Multi-Markt-Vorschlag zu erhalten.") +
        "</p></div>";
      host.innerHTML = head + body;
      bindToggle(host);
      return;
    }

    if (!plan || !plan.shops || !plan.shops.length) {
      body += '<p class="sba-empty">' +
        (en() ? "No combination found for this list yet." : "Noch keine Kombination für diese Liste gefunden.") +
        "</p></div>";
      host.innerHTML = head + body;
      bindToggle(host);
      return;
    }

    var summary = en()
      ? ("Suggested: " + plan.shops.map(function (s) { return s.name; }).join(" + ") +
        " · " + plan.coveredCount + "/" + plan.totalCount + " items")
      : ("Vorschlag: " + plan.shops.map(function (s) { return s.name; }).join(" + ") +
        " · " + plan.coveredCount + "/" + plan.totalCount + " Artikel");

    body += '<div class="sba-summary">' + escapeHtml(summary) + "</div>";
    body += '<div class="sba-meta">';
    body += "<span>" + (en() ? "Est. total " : "Geschätzt ") + euro(plan.estimatedTotal) + "</span>";
    if (plan.savingsVsSingle > 0) {
      body += "<span>" + (en() ? "vs best single ~" : "vs bester Einzelmarkt ~") + euro(plan.savingsVsSingle) + " " + (en() ? "less" : "günstiger") + "</span>";
    } else if (plan.coverageGain > 0) {
      body += "<span>" + (en() ? "Better coverage than one store" : "Bessere Abdeckung als ein Markt") + "</span>";
    }
    body += "<span>" + (en() ? "Trip " : "Weg ") + String(plan.distTotal).replace(".", ",") + " km</span>";
    body += "</div>";

    plan.shops.forEach(function (s, idx) {
      var letter = String.fromCharCode(65 + idx);
      var storeOn = !!uiState.selectedStores[s.name];
      body += '<div class="sba-store" data-sba-store="' + escapeHtml(s.name) + '">';
      body += '<div class="sba-store-head">';
      body += '<label class="sba-store-label"><input type="checkbox" data-sba-store-toggle="' +
        escapeHtml(s.name) + '" ' + (storeOn ? "checked" : "") + " />" +
        (en() ? "Store " : "Markt ") + letter + ": " + escapeHtml(s.name) +
        (s.isSpecialty ? " · " + (en() ? "Specialty" : "Fachmarkt") : "") +
        "</label>";
      body += '<span class="sba-store-sub">' +
        escapeHtml(String(s.distKm).replace(".", ",") + " km") + " · " + euro(s.subtotal) +
        "</span></div>";
      body += '<div class="sba-items">';
      (s.items || []).forEach(function (it) {
        var on = !!uiState.selectedItems[itemKey(s.name, it.name)];
        body += '<label class="sba-item' + (on && storeOn ? "" : " is-off") + '">' +
          '<input type="checkbox" data-sba-item="' + escapeHtml(s.name) + '" data-sba-item-name="' +
          escapeHtml(it.name) + '" ' + (on ? "checked" : "") + " " + (storeOn ? "" : "disabled") + " />" +
          escapeHtml(it.name) +
          (it.qty > 1 ? " ×" + it.qty : "") +
          " · " + euro(it.lineTotal) +
          "</label>";
      });
      body += "</div></div>";
    });

    if (plan.uncovered && plan.uncovered.length) {
      body += '<p class="sba-uncovered">' +
        (en() ? "Still missing: " : "Weiterhin fehlend: ") +
        escapeHtml(plan.uncovered.join(", ")) +
        "</p>";
    }

    body += '<div class="sba-actions">' +
      '<button type="button" class="sba-btn-apply" id="sba-apply">' +
      (en() ? "Apply split" : "Aufteilung übernehmen") + "</button>" +
      '<button type="button" class="sba-btn-reset" id="sba-reset">' +
      (en() ? "Reset" : "Zurücksetzen") + "</button>" +
      "</div></div>";

    host.innerHTML = head + body;
    bindToggle(host);
    bindControls(host);
  }

  function bindToggle(host) {
    var btn = host.querySelector("#sba-toggle");
    if (!btn || btn.__sbaBound) return;
    btn.__sbaBound = true;
    btn.addEventListener("click", function () {
      uiState.collapsed = !uiState.collapsed;
      try { localStorage.setItem(STORAGE_COLLAPSE, uiState.collapsed ? "1" : "0"); } catch (_) {}
      host.classList.toggle("is-collapsed", uiState.collapsed);
      btn.setAttribute("aria-expanded", uiState.collapsed ? "false" : "true");
      var chev = host.querySelector(".sba-chevron");
      if (chev) chev.textContent = uiState.collapsed ? "▾" : "▴";
    });
  }

  function bindControls(host) {
    host.querySelectorAll("[data-sba-store-toggle]").forEach(function (inp) {
      inp.addEventListener("change", function () {
        var name = inp.getAttribute("data-sba-store-toggle");
        uiState.selectedStores[name] = !!inp.checked;
        render();
      });
    });
    host.querySelectorAll("[data-sba-item]").forEach(function (inp) {
      inp.addEventListener("change", function () {
        var store = inp.getAttribute("data-sba-item");
        var name = inp.getAttribute("data-sba-item-name");
        uiState.selectedItems[itemKey(store, name)] = !!inp.checked;
        // Soft re-style without full recompute — full render keeps state consistent
        render();
      });
    });
    var applyBtn = host.querySelector("#sba-apply");
    if (applyBtn) applyBtn.addEventListener("click", function (e) {
      e.preventDefault();
      applySplit();
    });
    var resetBtn = host.querySelector("#sba-reset");
    if (resetBtn) resetBtn.addEventListener("click", function (e) {
      e.preventDefault();
      resetSplit();
    });
  }

  function getAppliedStoreLabel() {
    var a = readApplied();
    if (!a || !a.storeNames || !a.storeNames.length) return "";
    return a.storeNames.join(" + ");
  }

  function getAssignmentForItem(itemName) {
    var a = readApplied();
    if (!a || !a.assignments) return "";
    var hit = a.assignments.find(function (x) { return norm(x.name) === norm(itemName); });
    return hit ? hit.store : "";
  }

  // Soft-patch liste row titles via CSS class when refresh runs
  function enhanceListeIsoOnce() {
    if (enhanceListeIsoOnce.done) return;
    enhanceListeIsoOnce.done = true;
    // Hook into sparlioListeIsoRefresh after paint by wrapping
    var prev = global.sparlioListeIsoRefresh;
    if (typeof prev === "function") {
      global.sparlioListeIsoRefresh = function () {
        prev.apply(this, arguments);
        tagListeRows();
      };
    }
  }

  function tagListeRows() {
    document.querySelectorAll("#view-liste .li-row").forEach(function (row) {
      var listId = row.getAttribute("data-list-id");
      var idx = parseInt(row.getAttribute("data-idx"), 10);
      var title = row.querySelector(".li-title");
      if (!title) return;
      var existing = title.querySelector(".li-store-tag");
      if (existing) existing.remove();
      try {
        var it = state.lists[listId] && state.lists[listId].items[idx];
        var store = (it && (it.assignedStore || it.sparlioStoreAssign)) || getAssignmentForItem(it && it.name);
        if (store) {
          var tag = document.createElement("span");
          tag.className = "li-store-tag";
          tag.textContent = store;
          title.appendChild(tag);
        }
      } catch (_) {}
    });
  }

  function patchCheckoutPill() {
    var label = getAppliedStoreLabel();
    if (!label) return;
    var pill = document.getElementById("order-store-pill");
    if (pill) pill.textContent = label;
  }

  function boot() {
    enhanceListeIsoOnce();
    var applied = readApplied();
    global.__sparlioSmartBasketApplied = applied;
    if (applied && applied.assignments) {
      // Re-hydrate list tags without wiping user edits
      applyToListItems(applied.assignments);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  // Refresh advisor when Märkte renders
  global.SparlioSmartBasket = {
    suggestSplit: suggestSplit,
    render: render,
    applySplit: applySplit,
    resetSplit: resetSplit,
    getApplied: readApplied,
    getAppliedStoreLabel: getAppliedStoreLabel,
    getAssignmentForItem: getAssignmentForItem,
    patchCheckoutPill: patchCheckoutPill,
    tagListeRows: tagListeRows
  };
})(typeof window !== "undefined" ? window : globalThis);
