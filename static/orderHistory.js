/**
 * Sparlio order history dashboard: expandable details + protected delete modal.
 * UI/state only; persistence is delegated via callbacks from the host page.
 */
(function () {
  const expanded = {};
  let modalState = { open: false, orderId: null, step: 1, onDelete: null };

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function badge(status) {
    const s = String(status || "").toLowerCase();
    if (s === "paid") return '<span class="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-emerald-100 text-emerald-800 border border-emerald-200">BEZAHLT</span>';
    if (s === "pending") return '<span class="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-amber-100 text-amber-800 border border-amber-200">OFFEN</span>';
    return '<span class="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-slate-100 text-slate-700 border border-slate-200">' + esc(status || "UNBEKANNT") + "</span>";
  }

  function itemSummary(order) {
    if (Array.isArray(order.items) && order.items.length) {
      return order.items
        .map(function (it) {
          const q = Number(it && it.quantity) || 1;
          return q + "x " + String((it && it.name) || "");
        })
        .slice(0, 2)
        .join(", ");
    }
    return (Number(order.count) || 0) + " Artikel";
  }

  function itemRows(order) {
    if (!Array.isArray(order.items) || !order.items.length) {
      return '<div class="text-xs text-slate-500">Keine Einzelpositionen gespeichert.</div>';
    }
    return order.items
      .map(function (it) {
        const q = Number(it && it.quantity) || 1;
        const p = Number(it && it.price) || 0;
        return (
          '<div class="flex justify-between text-xs">' +
          '<div class="text-slate-700">' + esc(q + "x " + ((it && it.name) || "")) + "</div>" +
          '<div class="font-semibold text-[#163020]">' + esc(p.toFixed(2).replace(".", ",") + " €") + "</div>" +
          "</div>"
        );
      })
      .join("");
  }

  function card(order) {
    const id = String(order.id || "");
    const isOpen = !!expanded[id];
    return (
      '<div class="p-3 rounded-xl border border-slate-200 bg-white text-xs space-y-2" data-oh-card="' + esc(id) + '">' +
      '<div class="flex items-start justify-between gap-2">' +
      '<div class="min-w-0">' +
      '<div class="font-extrabold text-slate-900 truncate">' + esc(id) + "</div>" +
      '<div class="text-slate-500 truncate">' + esc(order.date || "") + " · " + esc(itemSummary(order)) + "</div>" +
      "</div>" +
      '<div class="text-right shrink-0">' +
      '<div class="font-extrabold text-[#163020]">' + esc(order.total || "0,00 €") + "</div>" +
      badge(order.status) +
      "</div>" +
      "</div>" +
      '<div class="flex items-center justify-between gap-2">' +
      '<button type="button" data-oh-toggle="' + esc(id) + '" class="px-3 py-1.5 rounded-full bg-slate-100 hover:bg-slate-200 text-[11px] font-extrabold text-slate-700">' + (isOpen ? "Details ausblenden" : "Details anzeigen") + "</button>" +
      '<button type="button" data-oh-delete="' + esc(id) + '" class="px-3 py-1.5 rounded-full bg-rose-50 border border-rose-200 text-[11px] font-extrabold text-rose-700 hover:bg-rose-100">Bestellung löschen</button>' +
      "</div>" +
      '<div class="' + (isOpen ? "block" : "hidden") + ' rounded-lg border border-slate-100 bg-slate-50 p-2 space-y-1" data-oh-drawer="' + esc(id) + '">' +
      itemRows(order) +
      "</div>" +
      "</div>"
    );
  }

  function ensureModal() {
    if (document.getElementById("oh-delete-modal")) return;
    const root = document.createElement("div");
    root.id = "oh-delete-modal";
    root.className = "hidden fixed inset-0 z-[120000] items-center justify-center";
    root.innerHTML =
      '<div class="absolute inset-0 bg-black/40" data-oh-close="1"></div>' +
      '<div class="relative w-[92%] max-w-md rounded-2xl bg-white border border-slate-200 p-4 space-y-3">' +
      '<div class="text-sm font-extrabold text-slate-900">Bestellung löschen</div>' +
      '<div class="text-xs text-slate-600" id="oh-delete-text">Sind Sie sicher?</div>' +
      '<div class="flex gap-2">' +
      '<button type="button" id="oh-cancel" class="flex-1 py-2 rounded-xl border border-slate-200 text-xs font-extrabold text-slate-700">Abbrechen</button>' +
      '<button type="button" id="oh-next" class="flex-1 py-2 rounded-xl bg-rose-600 text-white text-xs font-extrabold">Sind Sie sicher?</button>' +
      "</div>" +
      '<div class="hidden" id="oh-final-wrap">' +
      '<button type="button" id="oh-final" class="w-full py-2 rounded-xl bg-rose-700 text-white text-xs font-extrabold">Ja, endgültig löschen</button>' +
      "</div>" +
      "</div>";
    document.body.appendChild(root);

    root.querySelector("[data-oh-close]").addEventListener("click", closeModal);
    document.getElementById("oh-cancel").addEventListener("click", closeModal);
    document.getElementById("oh-next").addEventListener("click", function () {
      modalState.step = 2;
      refreshModal();
    });
    document.getElementById("oh-final").addEventListener("click", function () {
      if (modalState.onDelete && modalState.orderId) {
        modalState.onDelete(modalState.orderId);
      }
      closeModal();
    });
  }

  function refreshModal() {
    const root = document.getElementById("oh-delete-modal");
    if (!root) return;
    const txt = document.getElementById("oh-delete-text");
    const finalWrap = document.getElementById("oh-final-wrap");
    const nextBtn = document.getElementById("oh-next");
    if (!txt || !finalWrap || !nextBtn) return;
    txt.textContent = modalState.step === 1
      ? "Sind Sie sicher, dass diese Bestellung gelöscht werden soll?"
      : "Dieser Schritt kann nicht rückgängig gemacht werden.";
    finalWrap.classList.toggle("hidden", modalState.step !== 2);
    nextBtn.classList.toggle("hidden", modalState.step !== 1);
  }

  function openModal(orderId, onDelete) {
    modalState = { open: true, orderId: orderId, step: 1, onDelete: onDelete };
    ensureModal();
    const root = document.getElementById("oh-delete-modal");
    if (!root) return;
    root.classList.remove("hidden");
    root.classList.add("flex");
    refreshModal();
  }

  function closeModal() {
    modalState = { open: false, orderId: null, step: 1, onDelete: null };
    const root = document.getElementById("oh-delete-modal");
    if (!root) return;
    root.classList.add("hidden");
    root.classList.remove("flex");
  }

  function bindOrderActions(target, onDelete) {
    target.querySelectorAll("[data-oh-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const id = btn.getAttribute("data-oh-toggle");
        expanded[id] = !expanded[id];
        const drawer = target.querySelector('[data-oh-drawer="' + CSS.escape(id) + '"]');
        if (drawer) drawer.classList.toggle("hidden", !expanded[id]);
        btn.textContent = expanded[id] ? "Details ausblenden" : "Details anzeigen";
      });
    });
    target.querySelectorAll("[data-oh-delete]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const id = btn.getAttribute("data-oh-delete");
        openModal(id, onDelete);
      });
    });
  }

  function render(opts) {
    const orders = Array.isArray(opts && opts.orders) ? opts.orders : [];
    const targets = Array.isArray(opts && opts.targets) ? opts.targets : ["order-history-box"];
    const title = opts && opts.lang === "en" ? "Order History" : "Bestellverlauf";
    const onDelete = opts && typeof opts.onDelete === "function" ? opts.onDelete : function () {};
    targets.forEach(function (id) {
      const root = document.getElementById(id);
      if (!root) return;
      if (!orders.length) {
        root.innerHTML = "";
        return;
      }
      root.innerHTML =
        '<div class="text-xs font-extrabold text-slate-500 pt-2">' + esc(title) + "</div>" +
        orders.slice(0, 12).map(card).join("");
      bindOrderActions(root, onDelete);
    });
  }

  window.SparlioOrderHistory = {
    render: render,
  };
})();
