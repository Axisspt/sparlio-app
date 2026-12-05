/**
 * Creator Desk — Gmail-like inbox + dedicated agent chat.
 * Mounts only on /creator. Does not touch public app UI.
 */
(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var selected = null;
  var history = [];

  function sessionUser() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function authHeaders() {
    var h = { "Content-Type": "application/json", Accept: "application/json" };
    var u = sessionUser();
    if (u && u.token) {
      h.Authorization = "Bearer " + u.token;
      h["X-Sparlio-Token"] = u.token;
    }
    return h;
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  async function api(path, opts) {
    var res = await fetch(path, Object.assign({ headers: authHeaders() }, opts || {}));
    var data = await res.json().catch(function () {
      return {};
    });
    if (!res.ok) {
      var detail = data.detail || data.message || ("HTTP " + res.status);
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return data;
  }

  function buildShell() {
    return (
      '<div class="sp-cd-layout" id="sp-cd-desk">' +
      '<section class="sp-cd-panel" aria-label="Inbox">' +
      '<div class="sp-cd-panel-h"><h2>Inbox — who sent what</h2>' +
      '<button type="button" data-cd="refresh-mail">Refresh</button></div>' +
      '<div class="sp-cd-mail-list" id="sp-cd-mail-list"></div>' +
      '<div class="sp-cd-mail-detail" id="sp-cd-mail-detail" hidden></div>' +
      "</section>" +
      '<section class="sp-cd-panel" aria-label="Creator AI">' +
      '<div class="sp-cd-panel-h"><h2>Creator AI — stays on duty</h2>' +
      '<button type="button" data-cd="help">Commands</button></div>' +
      '<div class="sp-cd-chat-log" id="sp-cd-chat-log"></div>' +
      '<div class="sp-cd-chat-compose">' +
      '<p class="sp-cd-hint">Programmed desk: inbox + formal email send work without AI API. Free chat uses AI keys if set.</p>' +
      '<textarea id="sp-cd-input" placeholder="e.g. show inbox   ·   send T-ABC123: Thanks, we fixed it.   ·   report"></textarea>' +
      '<div class="sp-cd-chat-row">' +
      '<button type="button" data-cd="send">Send to AI</button>' +
      '<button type="button" class="ghost" data-cd="inbox-cmd">Show inbox</button>' +
      '<button type="button" class="ghost" data-cd="reply-selected">Email selected</button>' +
      "</div></div></section></div>"
    );
  }

  function pushBubble(role, text, tag) {
    var log = document.getElementById("sp-cd-chat-log");
    if (!log) return;
    var div = document.createElement("div");
    div.className = "sp-cd-bubble " + (role === "boss" ? "boss" : "ai");
    div.innerHTML =
      (tag ? '<span class="tag">' + escapeHtml(tag) + "</span>" : "") + escapeHtml(text || "");
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  function renderMailList(items) {
    var list = document.getElementById("sp-cd-mail-list");
    if (!list) return;
    if (!items || !items.length) {
      list.innerHTML = '<div class="sp-cd-mail-item"><div class="sp-cd-mail-snip">Inbox empty.</div></div>';
      return;
    }
    list.innerHTML = items
      .map(function (row, idx) {
        var who = row.email || row.name || row.user_id || "anonymous";
        return (
          '<button type="button" class="sp-cd-mail-item" data-cd="pick" data-idx="' +
          idx +
          '">' +
          '<div class="sp-cd-mail-from">' +
          escapeHtml(who) +
          "</div>" +
          '<div class="sp-cd-mail-meta">' +
          escapeHtml(row.kind || "") +
          " · " +
          escapeHtml(String(row.id || "")) +
          " · " +
          escapeHtml(row.status || "open") +
          (row.can_reply ? " · ✉" : "") +
          "</div>" +
          '<div class="sp-cd-mail-snip">' +
          escapeHtml(String(row.message || "").slice(0, 140)) +
          "</div></button>"
        );
      })
      .join("");
    list._items = items;
  }

  function showDetail(row) {
    selected = row;
    var box = document.getElementById("sp-cd-mail-detail");
    if (!box) return;
    if (!row) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }
    box.hidden = false;
    var who = row.email || row.name || "anonymous";
    box.innerHTML =
      "<strong>" +
      escapeHtml(String(row.id)) +
      "</strong> · " +
      escapeHtml(who) +
      "<br/><span class='sp-cd-muted'>" +
      escapeHtml(row.kind + " · " + (row.category || "")) +
      "</span>" +
      "<p style='margin:0.5rem 0 0;white-space:pre-wrap'>" +
      escapeHtml(row.message || "") +
      "</p>" +
      (row.staff_reply
        ? "<p class='sp-cd-muted'>Already replied:<br/>" +
          escapeHtml(String(row.staff_reply).slice(0, 300)) +
          "</p>"
        : "") +
      '<div class="sp-cd-mail-actions">' +
      (row.can_reply
        ? '<button type="button" data-cd="reply-selected">Reply by email…</button>'
        : "") +
      '<button type="button" class="ghost" data-cd="ask-about">Ask AI about this</button>' +
      "</div>";
  }

  async function refreshMail() {
    try {
      var data = await api("/api/creator/inquiries?limit=60");
      renderMailList(data.items || []);
    } catch (e) {
      pushBubble("ai", "Inbox load failed: " + (e.message || e), "desk");
    }
  }

  async function runCommand(msg, opts) {
    opts = opts || {};
    msg = String(msg || "").trim();
    if (!msg) return;
    if (!opts.silentBoss) pushBubble("boss", msg, "you");
    history.push({ role: "user", content: msg });
    if (history.length > 24) history = history.slice(-24);
    try {
      var data = await api("/api/creator/command", {
        method: "POST",
        body: JSON.stringify({
          message: msg,
          assistant: "both",
          lang: (localStorage.getItem("sparlio_app_lang") || "de").slice(0, 2),
          history: history.filter(function (h) {
            return h.role === "user" || h.role === "assistant";
          }),
        }),
      });
      var tag = (data.engine || "ai") + (data.action ? " · " + data.action : "");
      pushBubble("ai", data.reply || "", tag);
      history.push({ role: "assistant", content: data.reply || "" });
      if (data.action === "send" || data.action === "inbox") refreshMail();
    } catch (e) {
      pushBubble("ai", e.message || String(e), "error");
    }
  }

  function replySelected() {
    if (!selected) {
      pushBubble("ai", "Select a message in the inbox first.", "desk");
      return;
    }
    if (!selected.can_reply) {
      pushBubble("ai", selected.id + " has no contact email — can't send.", "desk");
      return;
    }
    var draft = window.prompt(
      "Answer for " + (selected.email || selected.id) + "\n(AI/desk wraps as Dear… / Yours sincerely, Creator)",
      ""
    );
    if (draft == null || !String(draft).trim()) return;
    runCommand("send " + selected.id + ": " + String(draft).trim());
  }

  function onClick(ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    var btn = t.closest("[data-cd]");
    if (!btn) return;
    var act = btn.getAttribute("data-cd");
    if (act === "refresh-mail") refreshMail();
    else if (act === "help") runCommand("help");
    else if (act === "send") {
      var input = document.getElementById("sp-cd-input");
      var msg = input ? input.value : "";
      if (input) input.value = "";
      runCommand(msg);
    } else if (act === "inbox-cmd") runCommand("show inbox");
    else if (act === "reply-selected") replySelected();
    else if (act === "ask-about" && selected) {
      runCommand("open " + selected.id);
    } else if (act === "pick") {
      var list = document.getElementById("sp-cd-mail-list");
      var idx = parseInt(btn.getAttribute("data-idx"), 10);
      var items = (list && list._items) || [];
      var row = items[idx];
      Array.prototype.forEach.call(list.querySelectorAll(".sp-cd-mail-item"), function (el) {
        el.classList.remove("is-active");
      });
      btn.classList.add("is-active");
      showDetail(row);
    }
  }

  function mount(rootId) {
    var host = document.getElementById(rootId || "sp-creator-root");
    if (!host) return false;
    var u = sessionUser();
    if (!(u && u.is_creator === true && u.token)) {
      host.innerHTML = "";
      return false;
    }
    host.innerHTML = buildShell();
    host.onclick = onClick;
    var input = document.getElementById("sp-cd-input");
    if (input) {
      input.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) {
          ev.preventDefault();
          var msg = input.value;
          input.value = "";
          runCommand(msg);
        }
      });
    }
    pushBubble(
      "ai",
      "Creator desk online. Left = inbox (who sent what). Right = me.\n" +
        "Try: show inbox\nOr: send <ticket-id>: your answer\n" +
        "I wrap replies as Dear… / Yours sincerely, Creator and email their contact address.\n" +
        "Inbox + send = programmed (no AI API). Free chat = AI when keys exist.",
      "creator_local"
    );
    refreshMail();
    return true;
  }

  window.sparlioCreatorDeskMount = mount;
})();
