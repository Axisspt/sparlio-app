(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var history = [];
  var inboxKind = "";
  var replyTarget = null;

  function session() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function authHeaders() {
    var h = { "Content-Type": "application/json", Accept: "application/json" };
    var u = session();
    if (u && u.token) {
      h.Authorization = "Bearer " + u.token;
      h["X-Sparlio-Token"] = u.token;
    }
    return h;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function showGate(on) {
    $("co-gate").classList.toggle("hidden", !on);
    ["panel-ai", "panel-inbox", "panel-pulse"].forEach(function (id) {
      if (on) $(id).classList.add("hidden");
    });
    document.querySelectorAll(".co-tab").forEach(function (b) {
      b.disabled = !!on;
    });
  }

  function switchTab(name) {
    ["ai", "inbox", "pulse"].forEach(function (t) {
      var panel = $("panel-" + t);
      var tab = $("tab-" + t);
      if (panel) panel.classList.toggle("hidden", t !== name);
      if (tab) tab.classList.toggle("is-on", t === name);
    });
    if (name === "inbox") loadInbox();
    if (name === "pulse") loadPulse();
  }

  function appendAi(role, text) {
    var log = $("co-ai-log");
    var div = document.createElement("div");
    div.className = "co-bubble " + role;
    div.innerHTML =
      '<div class="role">' +
      (role === "user" ? "You" : "Ops AI") +
      "</div><div></div>";
    div.lastChild.textContent = text;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  async function sendAi(text) {
    var msg = String(text || "").trim();
    if (!msg) return;
    appendAi("user", msg);
    history.push({ role: "user", content: msg });
    $("co-ai-input").value = "";
    try {
      var res = await fetch("/api/creator-ops/ai", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({ message: msg, history: history.slice(-10) }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var reply = data.reply || "";
      appendAi("assistant", reply);
      history.push({ role: "assistant", content: reply });
    } catch (e) {
      appendAi("assistant", "Fehler: " + (e.message || e));
    }
  }

  function kindClass(kind) {
    var k = String(kind || "");
    if (k === "bug") return "bug";
    if (k === "idea") return "idea";
    return "";
  }

  function fmtTime(ts) {
    try {
      return new Date(Number(ts) * 1000).toLocaleString();
    } catch (_) {
      return "";
    }
  }

  async function loadInbox() {
    var list = $("co-inbox-list");
    list.textContent = "Loading…";
    try {
      var q = inboxKind ? "?kind=" + encodeURIComponent(inboxKind) : "";
      var res = await fetch("/api/creator-ops/inbox" + q, {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var items = data.items || [];
      if (!items.length) {
        list.textContent = "Noch keine Einträge.";
        return;
      }
      list.innerHTML = "";
      items.forEach(function (it) {
        var el = document.createElement("article");
        el.className = "co-item" + (it.direction === "out" ? " out" : "");
        var top = document.createElement("div");
        top.className = "co-item-top";
        top.innerHTML =
          '<span class="co-pill ' +
          kindClass(it.kind) +
          '">' +
          (it.kind || "feedback") +
          "</span>" +
          '<span class="co-pill ' +
          (it.direction === "out" ? "out" : "") +
          '">' +
          (it.direction === "out" ? "out" : "in") +
          "</span>" +
          '<span class="co-muted">' +
          fmtTime(it.created_at) +
          "</span>" +
          (it.rating ? '<span class="co-muted">★ ' + it.rating + "</span>" : "") +
          (it.user_email ? '<span class="co-muted">' + it.user_email + "</span>" : "") +
          (it.page ? '<span class="co-muted">' + it.page + "</span>" : "");
        var pre = document.createElement("pre");
        pre.textContent = it.message || "";
        el.appendChild(top);
        el.appendChild(pre);
        if (it.direction === "in" && it.user_email) {
          var btn = document.createElement("button");
          btn.type = "button";
          btn.className = "co-btn ghost";
          btn.textContent = "Reply";
          btn.addEventListener("click", function () {
            replyTarget = it;
            $("co-reply-box").classList.remove("hidden");
            $("co-reply-meta").textContent =
              "To " + it.user_email + " · " + (it.kind || "") + " · #" + it.id;
            $("co-reply-body").value = "";
            $("co-reply-status").textContent = "";
          });
          el.appendChild(btn);
        }
        list.appendChild(el);
      });
    } catch (e) {
      list.textContent = "Fehler: " + (e.message || e);
    }
  }

  async function loadPulse() {
    var box = $("co-pulse");
    box.textContent = "Loading…";
    try {
      var res = await fetch("/api/creator-ops/pulse", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var by = data.by_kind || {};
      var providers = ((data.ai_radar || {}).providers || [])
        .map(function (p) {
          return (
            '<span class="co-pill">' +
            (p.id || "?") +
            ": " +
            (p.configured ? "on" : "off") +
            "</span>"
          );
        })
        .join(" ");
      box.innerHTML =
        '<div class="co-stat"><h3>Inbox</h3><p class="co-muted">Total inbound (window): <strong>' +
        (data.inbox_total || 0) +
        "</strong></p><div class="co-radar">' +
        Object.keys(by)
          .map(function (k) {
            return '<span class="co-pill ' + kindClass(k) + '">' + k + ": " + by[k] + "</span>";
          })
          .join(" ") +
        '</div></div><div class="co-stat"><h3>AI radar</h3><div class="co-radar">' +
        (providers || "—") +
        "</div></div>";
    } catch (e) {
      box.textContent = "Fehler: " + (e.message || e);
    }
  }

  async function boot() {
    var u = session();
    document.querySelectorAll(".co-tab").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.getAttribute("data-tab"));
      });
    });
    $("co-ai-form").addEventListener("submit", function (ev) {
      ev.preventDefault();
      sendAi($("co-ai-input").value);
    });
    document.querySelectorAll(".co-ai-quick button").forEach(function (b) {
      b.addEventListener("click", function () {
        sendAi(b.getAttribute("data-q"));
      });
    });
    document.querySelectorAll("#co-filters button").forEach(function (b) {
      b.addEventListener("click", function () {
        document.querySelectorAll("#co-filters button").forEach(function (x) {
          x.classList.remove("is-on");
        });
        b.classList.add("is-on");
        inboxKind = b.getAttribute("data-kind") || "";
        loadInbox();
      });
    });
    $("co-reply-cancel").addEventListener("click", function () {
      $("co-reply-box").classList.add("hidden");
      replyTarget = null;
    });
    $("co-reply-send").addEventListener("click", async function () {
      if (!replyTarget) return;
      var body = ($("co-reply-body").value || "").trim();
      if (!body) {
        $("co-reply-status").textContent = "Bitte Text eingeben.";
        return;
      }
      $("co-reply-status").textContent = "Sending…";
      try {
        var res = await fetch("/api/creator-ops/inbox/" + encodeURIComponent(replyTarget.id) + "/reply", {
          method: "POST",
          credentials: "same-origin",
          headers: authHeaders(),
          body: JSON.stringify({ body: body }),
        });
        var data = await res.json().catch(function () {
          return {};
        });
        if (!res.ok) throw new Error(data.detail || res.statusText);
        $("co-reply-status").textContent = "Gesendet an " + (data.to || "");
        $("co-reply-box").classList.add("hidden");
        replyTarget = null;
        loadInbox();
      } catch (e) {
        $("co-reply-status").textContent = e.message || String(e);
      }
    });

    $("co-user-view").addEventListener("click", function () {
      try {
        localStorage.setItem("sparlio_creator_view_mode_v1", "user");
      } catch (_) {}
    });

    if (!u || !u.token) {
      showGate(true);
      $("co-who").textContent = "Not signed in";
      return;
    }

    try {
      var res = await fetch("/api/creator-ops/me", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) {
        showGate(true);
        $("co-who").textContent = u.email || "No creator access";
        return;
      }
      showGate(false);
      $("co-who").textContent = (data.name || "Creator") + " · " + (data.email || "");
      switchTab("ai");
      appendAi(
        "assistant",
        "Creator Ops bereit. Frag nach Summaries, Bugs oder Shipping-Entscheidungen — oder öffne Inbox."
      );
    } catch (_) {
      showGate(true);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
