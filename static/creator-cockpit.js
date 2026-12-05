/**
 * Creator cockpit — only when session.is_creator === true (from /api/auth after CREATOR_EMAILS match).
 * Public UI unchanged for everyone else.
 */
(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var root = null;

  function sessionUser() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function isCreatorUser(u) {
    return !!(u && u.is_creator === true && u.token);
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

  function ensureMount() {
    var host = document.getElementById("auth-logged-in");
    if (!host) return null;
    var el = document.getElementById("sp-creator-cockpit");
    if (el) return el;
    el = document.createElement("div");
    el.id = "sp-creator-cockpit";
    el.className = "sp-creator-cockpit";
    el.hidden = true;
    el.innerHTML =
      '<div class="sp-cc-head">' +
      '<div><h2 class="sp-cc-title">Creator Desk</h2>' +
      '<p class="sp-cc-sub">Dedicated AI · monitor inquiries · reply by email · Ops + Product report to you. Hidden from other accounts.</p></div>' +
      '<span class="sp-cc-badge">Boss</span></div>' +
      '<div class="sp-cc-actions">' +
      '<button type="button" data-cc="refresh">Refresh briefing</button>' +
      '<button type="button" data-cc="inquiries">Inquiries</button>' +
      '<button type="button" data-cc="inbox">Logs</button>' +
      '<button type="button" data-cc="who">Who are you?</button>' +
      "</div>" +
      '<p class="sp-cc-joint" id="sp-cc-joint">Loading dual report…</p>' +
      '<div class="sp-cc-grid">' +
      '<div class="sp-cc-card" id="sp-cc-ops"><h3><span class="sp-cc-dot green"></span> Sparlio Ops</h3><ul class="sp-cc-lines"></ul><p class="sp-cc-rec"></p></div>' +
      '<div class="sp-cc-card" id="sp-cc-product"><h3><span class="sp-cc-dot green"></span> Sparlio Product</h3><ul class="sp-cc-lines"></ul><p class="sp-cc-rec"></p></div>' +
      "</div>" +
      '<div class="sp-cc-cmd" style="margin-top:0.75rem">' +
      '<div class="sp-cc-cmd-row">' +
      '<select id="sp-cc-lane" aria-label="Assistant lane">' +
      '<option value="both">Both</option>' +
      '<option value="ops">@ops</option>' +
      '<option value="product">@product</option>' +
      "</select>" +
      '<input id="sp-cc-input" type="text" maxlength="2000" placeholder="Ask who wrote what, or command Ops/Product…" />' +
      '<button type="button" class="primary" data-cc="send">Ask / Command</button>' +
      "</div>" +
      '<div class="sp-cc-reply" id="sp-cc-reply"></div>' +
      '<div class="sp-cc-err" id="sp-cc-err" hidden></div>' +
      "</div>" +
      '<div id="sp-cc-inquiry-panel" class="sp-cc-inbox" hidden></div>' +
      '<div class="sp-cc-inbox" id="sp-cc-inbox" hidden></div>';
    host.appendChild(el);
    el.addEventListener("click", onClick);
    var input = el.querySelector("#sp-cc-input");
    if (input) {
      input.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") sendCommand();
      });
    }
    return el;
  }

  function setErr(msg) {
    var err = document.getElementById("sp-cc-err");
    if (!err) return;
    if (!msg) {
      err.hidden = true;
      err.textContent = "";
      return;
    }
    err.hidden = false;
    err.textContent = msg;
  }

  function fillCard(id, block) {
    var card = document.getElementById(id);
    if (!card || !block) return;
    var dot = card.querySelector(".sp-cc-dot");
    if (dot) dot.className = "sp-cc-dot " + (block.status || "green");
    var ul = card.querySelector(".sp-cc-lines");
    if (ul) {
      ul.innerHTML = "";
      (block.lines || []).slice(0, 8).forEach(function (line) {
        var li = document.createElement("li");
        li.textContent = String(line);
        ul.appendChild(li);
      });
    }
    var rec = card.querySelector(".sp-cc-rec");
    if (rec) rec.textContent = block.recommend || "";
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

  async function refreshBriefing() {
    setErr("");
    var joint = document.getElementById("sp-cc-joint");
    if (joint) joint.textContent = "Refreshing Ops + Product…";
    try {
      var data = await api("/api/creator/briefing");
      if (joint) joint.textContent = data.joint || "Briefing ready.";
      fillCard("sp-cc-ops", data.ops);
      fillCard("sp-cc-product", data.product);
    } catch (e) {
      if (joint) joint.textContent = "Briefing unavailable — use API login (session token).";
      setErr(e.message || String(e));
    }
  }

  async function loadInquiries() {
    setErr("");
    var box = document.getElementById("sp-cc-inquiry-panel");
    if (!box) return;
    box.hidden = false;
    box.innerHTML = '<div class="sp-cc-inbox-item">Loading contact / ratings / suggestions…</div>';
    try {
      var data = await api("/api/creator/inquiries?limit=50");
      var items = data.items || [];
      if (!items.length) {
        box.innerHTML = '<div class="sp-cc-inbox-item">No inquiries yet.</div>';
        return;
      }
      box.innerHTML = items
        .map(function (row) {
          var who = row.email || row.name || row.user_id || "anonymous";
          var replyBtn = row.can_reply
            ? '<button type="button" class="sp-cc-reply-btn" data-cc="reply" data-id="' +
              escapeHtml(row.id) +
              '" data-email="' +
              escapeHtml(row.email || "") +
              '">Reply by email</button>'
            : '<span class="sp-cc-inbox-meta">No contact email — can’t email-reply</span>';
          return (
            '<div class="sp-cc-inbox-item" data-inq="' +
            escapeHtml(row.id) +
            '">' +
            '<div class="sp-cc-inbox-meta">' +
            escapeHtml(row.kind || "") +
            " · " +
            escapeHtml(String(row.category || "")) +
            " · " +
            escapeHtml(who) +
            " · " +
            escapeHtml(row.status || "open") +
            "</div>" +
            escapeHtml(row.message || "") +
            (row.staff_reply
              ? '<div class="sp-cc-inbox-meta" style="margin-top:0.35rem">Sent reply: ' +
                escapeHtml(String(row.staff_reply).slice(0, 180)) +
                "</div>"
              : "") +
            '<div style="margin-top:0.4rem">' +
            replyBtn +
            "</div></div>"
          );
        })
        .join("");
    } catch (e) {
      box.innerHTML = "";
      setErr(e.message || String(e));
    }
  }

  async function replyInquiry(id, emailHint) {
    var draft = window.prompt(
      "Reply to " + (emailHint || id) + " — they receive this on their contact email:",
      ""
    );
    if (draft == null) return;
    draft = String(draft).trim();
    if (draft.length < 2) {
      setErr("Reply too short.");
      return;
    }
    setErr("");
    try {
      var res = await api("/api/creator/inquiries/" + encodeURIComponent(id) + "/reply", {
        method: "POST",
        body: JSON.stringify({ message: draft }),
      });
      var replyEl = document.getElementById("sp-cc-reply");
      if (replyEl) {
        replyEl.textContent =
          "Sent to " + (res.to || emailHint || "user") + " via " + (res.delivery || "email") + ".";
      }
      loadInquiries();
    } catch (e) {
      setErr(e.message || String(e));
    }
  }

  async function loadInbox() {
    setErr("");
    var box = document.getElementById("sp-cc-inbox");
    if (!box) return;
    box.hidden = false;
    box.innerHTML = '<div class="sp-cc-inbox-item">Loading logs…</div>';
    try {
      var data = await api("/api/creator/inbox?limit=30");
      var html = [];
      (data.logs || []).slice(0, 20).forEach(function (row) {
        html.push(
          '<div class="sp-cc-inbox-item"><div class="sp-cc-inbox-meta">Log [' +
            escapeHtml(row.level || "info") +
            "] " +
            escapeHtml(row.kind || "") +
            "</div>" +
            escapeHtml(row.message || "") +
            "</div>"
        );
      });
      box.innerHTML = html.length
        ? html.join("")
        : '<div class="sp-cc-inbox-item">No logs.</div>';
    } catch (e) {
      box.innerHTML = "";
      setErr(e.message || String(e));
    }
  }

  async function sendCommand() {
    setErr("");
    var input = document.getElementById("sp-cc-input");
    var laneEl = document.getElementById("sp-cc-lane");
    var replyEl = document.getElementById("sp-cc-reply");
    var msg = input ? String(input.value || "").trim() : "";
    if (!msg) {
      setErr("Type a question or command.");
      return;
    }
    if (replyEl) replyEl.textContent = "Listening…";
    try {
      var data = await api("/api/creator/command", {
        method: "POST",
        body: JSON.stringify({
          message: msg,
          assistant: laneEl ? laneEl.value : "both",
          lang: (localStorage.getItem("sparlio_app_lang") || "de").slice(0, 2),
        }),
      });
      if (replyEl) {
        var tag = data.assistant && data.assistant !== "both" ? "[" + data.assistant + "] " : "";
        replyEl.textContent = tag + (data.reply || "");
      }
      if (input) input.value = "";
    } catch (e) {
      if (replyEl) replyEl.textContent = "";
      setErr(e.message || String(e));
    }
  }

  function onClick(ev) {
    var t = ev.target;
    if (!t || !t.getAttribute) return;
    var act = t.getAttribute("data-cc");
    if (!act) return;
    if (act === "refresh") refreshBriefing();
    else if (act === "inbox") loadInbox();
    else if (act === "inquiries") loadInquiries();
    else if (act === "send") sendCommand();
    else if (act === "reply") replyInquiry(t.getAttribute("data-id"), t.getAttribute("data-email"));
    else if (act === "who") {
      var input = document.getElementById("sp-cc-input");
      if (input) input.value = "Who are you? Summarize open inquiries.";
      sendCommand();
    }
  }

  function sync() {
    root = ensureMount();
    if (!root) return;
    var u = sessionUser();
    var show = isCreatorUser(u);
    root.hidden = !show;
    if (show) {
      refreshBriefing();
      loadInquiries();
    }
  }

  window.sparlioCreatorCockpitSync = sync;

  document.addEventListener("DOMContentLoaded", sync);
  window.addEventListener("sparlio-auth-changed", sync);
  setTimeout(function () {
    if (window.renderAccountView && !window.renderAccountView.__spCreatorWrapped) {
      var r = window.renderAccountView;
      window.renderAccountView = function () {
        r.apply(this, arguments);
        sync();
      };
      window.renderAccountView.__spCreatorWrapped = true;
      sync();
    } else {
      sync();
    }
  }, 0);
})();
