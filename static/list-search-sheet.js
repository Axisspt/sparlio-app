/**
 * Shared Start / List search: input sheet, review, new-vs-merge, all-lists, account pref.
 * Persists via saveState + localStorage pref key.
 */
(function () {
  var PREF_KEY = "sparlio_new_search_pref_v1"; // ask | new | merge
  var pendingItems = [];
  var pendingSource = "start";
  var undoTimer = null;
  var undoPayload = null;
  var mode = "input";

  function L() {
    return typeof lang !== "undefined" && lang === "en" ? "en" : "de";
  }
  function t(de, en) {
    return L() === "en" ? en : de;
  }
  function appState() {
    try {
      if (typeof state !== "undefined" && state) return state;
    } catch (_) {}
    return window.state || null;
  }
  function persistApp() {
    if (typeof window.saveState === "function") window.saveState();
  }
  function getPref() {
    try {
      var v = localStorage.getItem(PREF_KEY);
      if (v === "new" || v === "merge" || v === "ask") return v;
    } catch (_) {}
    return "ask";
  }
  function setPref(v) {
    try {
      localStorage.setItem(PREF_KEY, v);
    } catch (_) {}
    syncAccountPrefUi();
  }
  function clearHomeOverview() {
    try {
      homeOverviewCleared = false;
    } catch (_) {
      try {
        window.homeOverviewCleared = false;
      } catch (__) {}
    }
  }

  function ensureRoot() {
    var root = document.getElementById("lss-root");
    if (root) return root;
    root = document.createElement("div");
    root.id = "lss-root";
    root.className = "lss-root";
    root.hidden = true;
    root.innerHTML =
      '<div class="lss-backdrop" data-lss-close="1"></div>' +
      '<div class="lss-sheet" role="dialog" aria-modal="true" aria-labelledby="lss-title">' +
      '<div class="lss-handle" aria-hidden="true"></div>' +
      '<h2 class="lss-title" id="lss-title"></h2>' +
      '<div id="lss-body"></div>' +
      "</div>";
    document.body.appendChild(root);

    var toast = document.createElement("div");
    toast.id = "lss-toast";
    toast.className = "lss-toast";
    toast.hidden = true;
    toast.innerHTML =
      '<span id="lss-toast-msg"></span>' +
      '<button type="button" id="lss-toast-undo">' +
      t("Rückgängig", "Undo") +
      "</button>";
    document.body.appendChild(toast);

    root.addEventListener("click", function (e) {
      if (e.target && e.target.getAttribute("data-lss-close")) closeSheet();
    });
    document.getElementById("lss-toast-undo").addEventListener("click", applyUndo);
    return root;
  }

  function openSheet() {
    var root = ensureRoot();
    root.hidden = false;
    requestAnimationFrame(function () {
      root.classList.add("is-open");
    });
  }
  function closeSheet() {
    var root = document.getElementById("lss-root");
    if (!root) return;
    root.classList.remove("is-open");
    root.classList.remove("is-all-lists");
    root.hidden = true;
    var sheet = root.querySelector(".lss-sheet");
    if (sheet) {
      sheet.style.top = "";
      sheet.style.left = "";
      sheet.style.right = "";
      sheet.style.width = "";
    }
    mode = "input";
  }

  function showToast(msg, payload) {
    ensureRoot();
    var toast = document.getElementById("lss-toast");
    var msgEl = document.getElementById("lss-toast-msg");
    var undoBtn = document.getElementById("lss-toast-undo");
    if (!toast || !msgEl) return;
    msgEl.textContent = msg;
    undoPayload = payload || null;
    if (undoBtn) undoBtn.hidden = !undoPayload;
    toast.hidden = false;
    if (undoTimer) clearTimeout(undoTimer);
    undoTimer = setTimeout(function () {
      toast.hidden = true;
      undoPayload = null;
    }, 8000);
  }

  function applyUndo() {
    if (!undoPayload) return;
    var st = appState();
    var p = undoPayload;
    undoPayload = null;
    if (undoTimer) clearTimeout(undoTimer);
    var toast = document.getElementById("lss-toast");
    if (toast) toast.hidden = true;
    if (!st || !st.lists) return;

    if (p.type === "restore-list" && p.id && p.list) {
      st.lists[p.id] = p.list;
      if (p.wasActive) st.activeId = p.id;
      persistApp();
      refreshUi(false);
      return;
    }

    if (p.type === "new-list") {
      if (p.createdId && st.lists[p.createdId]) delete st.lists[p.createdId];
      if (p.prevActiveId) st.activeId = p.prevActiveId;
      if (p.prevIncluded && typeof p.prevIncluded === "object") {
        Object.keys(p.prevIncluded).forEach(function (id) {
          if (st.lists[id]) st.lists[id].included = p.prevIncluded[id];
        });
      }
      if (p.mergedInto && p.prevItems) {
        st.lists[p.mergedInto].items = p.prevItems.map(function (x) {
          return Object.assign({}, x);
        });
      }
      persistApp();
      refreshUi(false);
    }
  }

  function autoListName() {
    var d = new Date();
    try {
      return d.toLocaleDateString(L() === "en" ? "en-GB" : "de-DE", {
        day: "numeric",
        month: "numeric",
        year: "numeric",
      });
    } catch (_) {
      return d.toISOString().slice(0, 10);
    }
  }

  function openListHasItems() {
    var st = appState();
    if (!st || !st.activeId || !st.lists[st.activeId]) return false;
    var items = st.lists[st.activeId].items || [];
    return items.some(function (i) {
      return i && String(i.name || "").trim();
    });
  }

  function parseNamesFromText(raw) {
    if (typeof window.parseGroceryInput === "function") return window.parseGroceryInput(raw) || [];
    return String(raw || "")
      .split(/[\n,;]+/)
      .map(function (s) {
        return s.trim();
      })
      .filter(Boolean);
  }

  function escapeAttr(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/"/g, "&quot;")
      .replace(/</g, "&lt;");
  }

  function renderInput() {
    mode = "input";
    var title = document.getElementById("lss-title");
    var body = document.getElementById("lss-body");
    if (title)
      title.textContent =
        pendingSource === "liste"
          ? t("Neue Liste", "New list")
          : t("Liste & Suche", "List & search");
    body.innerHTML =
      '<textarea id="lss-ta" class="lss-ta" placeholder="' +
      t("Artikel tippen oder einfügen…", "Type or paste items…") +
      '"></textarea>' +
      '<div class="lss-actions">' +
      '<button type="button" class="lss-btn" id="lss-paste">📋 ' +
      t("Einfügen", "Paste") +
      "</button>" +
      '<button type="button" class="lss-btn" id="lss-foto">🖼️ ' +
      t("Foto", "Photo") +
      "</button>" +
      '<button type="button" class="lss-btn" id="lss-cam">📷 ' +
      t("Kamera", "Camera") +
      "</button>" +
      "</div>" +
      '<button type="button" class="lss-btn-primary" id="lss-go-review">' +
      t("Weiter · Prüfen", "Next · Review") +
      "</button>";

    document.getElementById("lss-paste").onclick = async function () {
      var ta = document.getElementById("lss-ta");
      try {
        var txt = await navigator.clipboard.readText();
        if (txt && ta) ta.value = (ta.value ? ta.value + "\n" : "") + txt;
      } catch (_) {
        if (ta) ta.focus();
      }
    };
    document.getElementById("lss-foto").onclick = function () {
      if (typeof window.triggerScan === "function") window.triggerScan(false);
    };
    document.getElementById("lss-cam").onclick = function () {
      if (typeof window.triggerScan === "function") window.triggerScan(true);
    };
    document.getElementById("lss-go-review").onclick = function () {
      var ta = document.getElementById("lss-ta");
      var names = parseNamesFromText(ta && ta.value);
      if (!names.length) {
        alert(t("Bitte zuerst Artikel eingeben.", "Please enter items first."));
        return;
      }
      beginReview(
        names.map(function (n) {
          return { name: n, price: 1.49 };
        })
      );
    };
  }

  function beginReview(items) {
    pendingItems = (items || [])
      .map(function (it) {
        var name = String((typeof it === "string" ? it : it && it.name) || "").trim();
        if (!name) return null;
        return {
          name: name,
          price: Number(it && it.price) || 1.49,
        };
      })
      .filter(Boolean);
    if (!pendingItems.length) return;
    ensureRoot();
    renderReview();
    openSheet();
  }

  function renderReview() {
    mode = "review";
    var title = document.getElementById("lss-title");
    var body = document.getElementById("lss-body");
    if (title) title.textContent = t("Artikel prüfen", "Review items");
    var rows = pendingItems
      .map(function (it, idx) {
        return (
          '<li class="lss-review-row" data-idx="' +
          idx +
          '">' +
          '<input type="text" value="' +
          escapeAttr(it.name) +
          '" data-lss-edit="' +
          idx +
          '" />' +
          '<button type="button" class="li-del-x" data-lss-rm="' +
          idx +
          '" aria-label="' +
          t("Entfernen", "Remove") +
          '">❌</button>' +
          "</li>"
        );
      })
      .join("");
    body.innerHTML =
      '<div class="lss-review-count">' +
      pendingItems.length +
      " " +
      t("Artikel erkannt", "items detected") +
      "</div>" +
      '<ul class="lss-review-list">' +
      rows +
      "</ul>" +
      '<button type="button" class="lss-btn-primary" id="lss-create">' +
      t("Liste erstellen", "Create list") +
      "</button>" +
      '<button type="button" class="lss-btn" id="lss-back-input" style="width:100%;margin-top:0.5rem">' +
      t("Zurück", "Back") +
      "</button>";

    body.querySelectorAll("[data-lss-edit]").forEach(function (inp) {
      function sync() {
        var i = Number(inp.getAttribute("data-lss-edit"));
        if (pendingItems[i]) pendingItems[i].name = inp.value.trim();
      }
      inp.addEventListener("change", sync);
      inp.addEventListener("input", sync);
    });
    body.querySelectorAll("[data-lss-rm]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var i = Number(btn.getAttribute("data-lss-rm"));
        pendingItems.splice(i, 1);
        if (!pendingItems.length) {
          renderInput();
          return;
        }
        renderReview();
      });
    });
    document.getElementById("lss-back-input").onclick = renderInput;
    document.getElementById("lss-create").onclick = onCreateClicked;
  }

  function onCreateClicked() {
    pendingItems = pendingItems.filter(function (it) {
      return it && String(it.name || "").trim();
    });
    if (!pendingItems.length) {
      alert(t("Keine Artikel übrig.", "No items left."));
      return;
    }
    if (!openListHasItems()) {
      // No open list or empty open list → use/create automatically, ask nothing
      commitDecision("use-or-create", false);
      return;
    }
    var pref = getPref();
    if (pref === "new") {
      commitDecision("new", false);
      return;
    }
    if (pref === "merge") {
      commitDecision("merge", false);
      return;
    }
    renderDecide();
  }

  function renderDecide() {
    mode = "decide";
    var title = document.getElementById("lss-title");
    var body = document.getElementById("lss-body");
    if (title) title.textContent = t("Liste vorhanden", "List already open");
    body.innerHTML =
      '<div class="lss-dialog">' +
      "<p>" +
      t(
        "Du hast schon eine offene Liste mit Artikeln. Was möchtest du tun?",
        "You already have an open list with items. What would you like to do?"
      ) +
      "</p>" +
      '<div class="lss-dialog-btns">' +
      '<button type="button" class="lss-btn-accent" id="lss-dec-new">' +
      t("Neue Liste", "New list") +
      "</button>" +
      '<button type="button" id="lss-dec-merge">' +
      t("Zu der offenen Liste hinzufügen", "Add to open list") +
      "</button>" +
      '<button type="button" id="lss-dec-cancel">' +
      t("Abbrechen", "Cancel") +
      "</button>" +
      "</div>" +
      '<label class="lss-dontask"><input type="checkbox" id="lss-dontask" /> ' +
      t("Nicht mehr fragen", "Don't ask again") +
      "</label>" +
      "</div>";
    document.getElementById("lss-dec-new").onclick = function () {
      var dont = document.getElementById("lss-dontask").checked;
      commitDecision("new", dont);
    };
    document.getElementById("lss-dec-merge").onclick = function () {
      var dont = document.getElementById("lss-dontask").checked;
      commitDecision("merge", dont);
    };
    document.getElementById("lss-dec-cancel").onclick = function () {
      closeSheet();
    };
  }

  function commitDecision(choice, remember) {
    if (remember) setPref(choice === "merge" ? "merge" : "new");
    var st = appState();
    if (!st) return;
    if (!st.lists) st.lists = {};

    var snapshot = {
      type: "new-list",
      prevActiveId: st.activeId,
      prevIncluded: {},
      createdId: null,
      mergedInto: null,
      prevItems: null,
    };
    Object.keys(st.lists).forEach(function (id) {
      snapshot.prevIncluded[id] = st.lists[id].included !== false;
    });

    var names = pendingItems.map(function (it) {
      return {
        name: it.name.trim(),
        price: Number(it.price) || 1.49,
        checked: true,
        qty: 1,
      };
    });

    var silentFill = false;
    if (choice === "use-or-create") {
      if (st.activeId && st.lists[st.activeId]) {
        choice = "merge";
        silentFill = true;
      } else {
        choice = "new";
      }
    }

    if (choice === "merge" && st.activeId && st.lists[st.activeId]) {
      var cur = st.lists[st.activeId];
      snapshot.mergedInto = st.activeId;
      snapshot.prevItems = (cur.items || []).map(function (x) {
        return Object.assign({}, x);
      });
      names.forEach(function (it) {
        cur.items.push(it);
      });
      cur.included = true;
      cur.updatedAt = Date.now();
      clearHomeOverview();
      persistApp();
      closeSheet();
      refreshUi(true);
      if (!silentFill) {
        showToast(
          t("Artikel hinzugefügt · Offene Liste", "Items added · Open list"),
          snapshot
        );
      }
      return;
    }

    // Neue Liste: park previous lists in history (untick from calc), keep editable
    Object.keys(st.lists).forEach(function (lid) {
      if (!st.lists[lid]) return;
      st.lists[lid].included = false;
      st.lists[lid].updatedAt = st.lists[lid].updatedAt || Date.now();
    });
    var id = "l" + Date.now();
    st.lists[id] = {
      name: autoListName(),
      items: names,
      included: true,
      updatedAt: Date.now(),
    };
    st.activeId = id;
    if (!st.defaultListId) st.defaultListId = id;
    snapshot.createdId = id;
    clearHomeOverview();
    try {
      if (typeof itemStatusFilter !== "undefined") itemStatusFilter = "all";
    } catch (_) {}
    persistApp();
    closeSheet();
    refreshUi(true);
    showToast(
      t(
        "Liste gespeichert · Neue Liste erstellt · Rückgängig",
        "List saved · New list created · Undo"
      ),
      snapshot
    );
  }

  function refreshUi(runCompare) {
    if (typeof window.sparlioListeIsoRefresh === "function") window.sparlioListeIsoRefresh();
    if (typeof window.renderAll === "function") window.renderAll();
    if (runCompare && typeof window.runUnifiedMarketComparison === "function") {
      window.runUnifiedMarketComparison({
        goStart: pendingSource === "start",
        scrollMobile: pendingSource === "start",
      });
    } else if (typeof window.__sparlioInvalidateShops === "function") {
      window.__sparlioInvalidateShops();
    }
  }

  function openFromStart() {
    pendingSource = "start";
    ensureRoot();
    var ta = document.getElementById("quick-items-input");
    var names = parseNamesFromText(ta && ta.value);
    if (names.length) {
      beginReview(
        names.map(function (n) {
          return { name: n, price: 1.49 };
        })
      );
      if (ta) ta.value = "";
      return;
    }
    renderInput();
    openSheet();
  }

  function openFromListe() {
    pendingSource = "liste";
    ensureRoot();
    renderInput();
    openSheet();
  }

  function isDesktopAllLists() {
    try {
      return window.matchMedia && window.matchMedia("(min-width: 768px)").matches;
    } catch (_) {
      return false;
    }
  }

  function positionAllListsPanel(root) {
    if (!root) return;
    root.classList.add("is-all-lists");
    var sheet = root.querySelector(".lss-sheet");
    if (!sheet) return;
    if (!isDesktopAllLists()) {
      sheet.style.top = "";
      sheet.style.left = "";
      sheet.style.right = "";
      sheet.style.width = "";
      return;
    }
    var chips = document.getElementById("li-list-chips");
    var rect = chips ? chips.getBoundingClientRect() : null;
    var top = rect ? Math.min(rect.bottom + 8, window.innerHeight - 80) : 72;
    var left = rect ? Math.max(8, rect.left) : 16;
    var width = Math.min(360, window.innerWidth - 24);
    if (left + width > window.innerWidth - 8) left = Math.max(8, window.innerWidth - width - 8);
    sheet.style.top = top + "px";
    sheet.style.left = left + "px";
    sheet.style.right = "auto";
    sheet.style.width = width + "px";
  }

  function openAllListsSheet(filterQ) {
    pendingSource = "liste";
    var root = ensureRoot();
    mode = "all-lists";
    var st = appState();
    var title = document.getElementById("lss-title");
    var body = document.getElementById("lss-body");
    var entries = Object.entries((st && st.lists) || {}).sort(function (a, b) {
      return (b[1].updatedAt || 0) - (a[1].updatedAt || 0);
    });
    var q = String(filterQ || "").trim().toLowerCase();
    var filtered = !q
      ? entries
      : entries.filter(function (pair) {
          return String((pair[1] && pair[1].name) || pair[0])
            .toLowerCase()
            .indexOf(q) !== -1;
        });
    if (title)
      title.textContent = t(
        "Alle Listen (" + entries.length + ")",
        "All lists (" + entries.length + ")"
      );

    var searchHtml =
      entries.length >= 10
        ? '<input type="search" id="lss-all-search" class="lss-all-search" placeholder="' +
          t("Listen suchen…", "Search lists…") +
          '" value="' +
          escapeAttr(filterQ || "") +
          '" />'
        : "";

    body.innerHTML =
      '<div class="lss-all-toolbar">' +
      '<button type="button" class="lss-btn" id="lss-untick-all">' +
      t("Keine", "None") +
      "</button>" +
      searchHtml +
      "</div>" +
      '<div class="lss-all-sheet">' +
      filtered
        .map(function (pair) {
          var id = pair[0];
          var list = pair[1];
          var n = (list.items || []).length;
          var included = list.included !== false;
          return (
            '<div class="lss-all-row" data-list-id="' +
            id +
            '">' +
            '<label class="li-list-chip-check"><input type="checkbox" data-lss-inc="' +
            id +
            '" ' +
            (included ? "checked" : "") +
            ' aria-label="' +
            t("Liste einbeziehen", "Include list") +
            '" /></label>' +
            '<button type="button" class="lss-all-row-name" data-lss-open="' +
            id +
            '">' +
            escapeAttr(list.name || id) +
            "</button>" +
            '<span class="lss-all-count">' +
            n +
            "</span>" +
            '<button type="button" class="li-del-x" data-lss-del-list="' +
            id +
            '" aria-label="' +
            t("Entfernen", "Remove") +
            '">❌</button>' +
            "</div>"
          );
        })
        .join("") +
      (filtered.length
        ? ""
        : '<div class="lss-all-empty">' + t("Keine Listen", "No lists") + "</div>") +
      "</div>" +
      '<button type="button" class="lss-btn" id="lss-close-all" style="width:100%;margin-top:0.75rem">' +
      t("Schließen", "Close") +
      "</button>";

    body.querySelectorAll("[data-lss-inc]").forEach(function (cb) {
      cb.addEventListener("change", function () {
        var id = cb.getAttribute("data-lss-inc");
        if (!st.lists[id]) return;
        st.lists[id].included = !!cb.checked;
        (st.lists[id].items || []).forEach(function (it) {
          if (it) it.checked = !!cb.checked;
        });
        st.lists[id].updatedAt = Date.now();
        persistApp();
        refreshUi(false);
      });
    });
    body.querySelectorAll("[data-lss-open]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-lss-open");
        if (!st.lists[id]) return;
        st.activeId = id;
        st.lists[id].updatedAt = Date.now();
        persistApp();
        closeSheet();
        refreshUi(false);
        if (typeof window.switchTab === "function") window.switchTab("liste");
      });
    });
    body.querySelectorAll("[data-lss-del-list]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-lss-del-list");
        if (!st.lists[id]) return;
        var saved = JSON.parse(JSON.stringify(st.lists[id]));
        var wasActive = st.activeId === id;
        delete st.lists[id];
        if (wasActive) {
          var keys = Object.keys(st.lists);
          st.activeId = keys[0] || null;
        }
        persistApp();
        openAllListsSheet(filterQ);
        refreshUi(false);
        showToast(t("Gelöscht · Rückgängig", "Deleted · Undo"), {
          type: "restore-list",
          id: id,
          list: saved,
          wasActive: wasActive,
        });
      });
    });
    var keine = document.getElementById("lss-untick-all");
    if (keine) {
      keine.onclick = function () {
        Object.keys(st.lists || {}).forEach(function (id) {
          st.lists[id].included = false;
          (st.lists[id].items || []).forEach(function (it) {
            if (it) it.checked = false;
          });
        });
        persistApp();
        openAllListsSheet(filterQ);
        refreshUi(false);
      };
    }
    var search = document.getElementById("lss-all-search");
    if (search) {
      search.addEventListener("input", function () {
        openAllListsSheet(search.value);
        var again = document.getElementById("lss-all-search");
        if (again) {
          again.focus();
          try {
            var len = again.value.length;
            again.setSelectionRange(len, len);
          } catch (_) {}
        }
      });
    }
    document.getElementById("lss-close-all").onclick = closeSheet;
    positionAllListsPanel(root);
    openSheet();
  }

  function syncAccountPrefUi() {
    var ask = document.getElementById("pref-search-ask");
    var neu = document.getElementById("pref-search-new");
    if (!ask || !neu) return;
    var pref = getPref();
    ask.checked = pref === "ask" || pref === "merge";
    neu.checked = pref === "new";
  }

  function ensureAccountPref() {
    var host = document.querySelector("#view-konto .bg-white.rounded-3xl");
    if (!host || document.getElementById("konto-search-pref")) return;
    var box = document.createElement("div");
    box.id = "konto-search-pref";
    box.className = "konto-search-pref";
    box.innerHTML =
      "<h3>" +
      t("Bei neuer Suche", "On new search") +
      "</h3>" +
      '<label><input type="radio" name="sparlio-search-pref" id="pref-search-ask" value="ask" /> ' +
      t("Immer fragen", "Always ask") +
      "</label>" +
      '<label><input type="radio" name="sparlio-search-pref" id="pref-search-new" value="new" /> ' +
      t("Automatisch neue Liste", "Always create a new list") +
      "</label>";
    host.appendChild(box);
    box.addEventListener("change", function (e) {
      var el = e.target;
      if (!el || el.name !== "sparlio-search-pref") return;
      setPref(el.value === "new" ? "new" : "ask");
    });
    syncAccountPrefUi();
  }

  function detectListeVisible() {
    var v = document.getElementById("view-liste");
    return !!(v && !v.classList.contains("hidden"));
  }

  function patchGlobals() {
    window.addFromQuickInput = function () {
      openFromStart();
    };

    window.applyScannedItemsToListAndSearch = function (items) {
      var mapped = (items || [])
        .map(function (it) {
          return {
            name: String((typeof it === "string" ? it : it && it.name) || "").trim(),
            price: Number(it && it.price) || 1.49,
          };
        })
        .filter(function (x) {
          return x.name;
        });
      if (!mapped.length) return;
      pendingSource = detectListeVisible() ? "liste" : "start";
      beginReview(mapped);
      if (typeof window.closeScanBox === "function") window.closeScanBox();
    };

    window.createNewList = function () {
      openFromListe();
    };

    window.SparlioListSearchOpenAll = openAllListsSheet;
    window.SparlioListSearchOpen = openFromListe;
    window.SparlioListSearchGetPref = getPref;
  }

  function boot() {
    ensureRoot();
    ensureAccountPref();
    patchGlobals();
    var origSwitch = window.switchTab;
    if (typeof origSwitch === "function" && !origSwitch.__lssWrapped) {
      var wrapped = function (tab) {
        origSwitch.apply(this, arguments);
        if (tab === "konto") ensureAccountPref();
        syncAccountPrefUi();
      };
      wrapped.__lssWrapped = true;
      window.switchTab = wrapped;
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  window.SparlioListSearch = {
    openFromStart: openFromStart,
    openFromListe: openFromListe,
    openAllLists: openAllListsSheet,
    beginReview: beginReview,
    getPref: getPref,
    setPref: setPref,
  };
})();
