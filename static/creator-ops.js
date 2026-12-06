(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var history = [];
  var inboxKind = "";
  var inboxStatus = "";
  var replyTarget = null;
  var busy = false;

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
    var gate = $("co-gate");
    if (gate) gate.classList.toggle("hidden", !on);
    ["panel-ai", "panel-inbox", "panel-pulse"].forEach(function (id) {
      var el = $(id);
      if (!el) return;
      if (on) el.classList.add("hidden");
    });
    document.querySelectorAll(".co-tab").forEach(function (b) {
      b.disabled = !!on;
    });
    if (!on) switchTab("ai");
  }

  function switchTab(name) {
    if ($("co-gate") && !$("co-gate").classList.contains("hidden")) return;
    ["ai", "inbox", "pulse"].forEach(function (t) {
      var panel = $("panel-" + t);
      var tab = $("tab-" + t);
      if (panel) panel.classList.toggle("hidden", t !== name);
      if (tab) tab.classList.toggle("is-on", t === name);
    });
    if (name === "ai" && !$("co-ai-log").dataset.briefed) loadBriefing();
    if (name === "inbox") loadInbox();
    if (name === "pulse") loadPulse();
  }

  function appendAi(role, text, meta) {
    var log = $("co-ai-log");
    var div = document.createElement("div");
    div.className = "co-bubble " + role;
    var eng = meta && meta.engine ? '<span class="co-engine">' + meta.engine + "</span>" : "";
    div.innerHTML =
      '<div class="role">' +
      (role === "user" ? "Boss" : "Ops Agent") +
      eng +
      '</div><div class="co-body"></div>';
    div.querySelector(".co-body").textContent = text;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  function setDecisions(list) {
    var box = $("co-decisions");
    box.innerHTML = "";
    if (!list || !list.length) {
      box.classList.add("hidden");
      return;
    }
    box.classList.remove("hidden");
    list.forEach(function (d) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = d.label || d.id;
      b.addEventListener("click", function () {
        var label = String(d.label || "").toLowerCase();
        if (label.indexOf("inbox") >= 0) {
          switchTab("inbox");
          return;
        }
        var map = {
          yes: "Ja — mach das als Nächstes.",
          later: "Später — park das.",
          no: "Nein — nicht machen.",
          more: "Gib mir mehr Details und Optionen.",
          yes_fix: "Ja, fixen. Priorität hoch.",
          yes_ship: "Ja, in Roadmap / ship.",
          need_info: "Wir brauchen mehr Infos vom Nutzer — entwirf eine Rückfrage.",
        };
        sendAi(map[d.id] || ("Entscheidung: " + (d.label || d.id)));
      });
      box.appendChild(b);
    });
  }

  function setTyping(on) {
    var log = $("co-ai-log");
    var old = document.getElementById("co-typing");
    if (old) old.remove();
    if (!on) return;
    var div = document.createElement("div");
    div.id = "co-typing";
    div.className = "co-bubble assistant typing";
    div.innerHTML = '<div class="role">Ops Agent</div><div class="co-body">arbeitet…</div>';
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  async function sendAi(text) {
    var msg = String(text || "").trim();
    if (!msg || busy) return;
    busy = true;
    $("co-ai-send").disabled = true;
    appendAi("user", msg);
    history.push({ role: "user", content: msg });
    $("co-ai-input").value = "";
    setDecisions([]);
    setTyping(true);
    try {
      var res = await fetch("/api/creator-ops/ai", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({ message: msg, history: history.slice(-12) }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      setTyping(false);
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var reply = data.reply || "";
      appendAi("assistant", reply, { engine: data.engine });
      history.push({ role: "assistant", content: reply });
      setDecisions(data.decisions || []);
    } catch (e) {
      setTyping(false);
      appendAi("assistant", "Fehler: " + (e.message || e));
    } finally {
      busy = false;
      $("co-ai-send").disabled = false;
    }
  }

  async function loadBriefing() {
    setTyping(true);
    try {
      var res = await fetch("/api/creator-ops/briefing", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      setTyping(false);
      if (!res.ok) throw new Error(data.detail || res.statusText);
      appendAi("assistant", data.report || "Kein Report.", { engine: "briefing" });
      history.push({ role: "assistant", content: data.report || "" });
      if (data.decisions && data.decisions.length) {
        var chips = [];
        data.decisions.forEach(function (d) {
          var opts = d.options || ["more"];
          chips.push({
            id: opts[0] || "more",
            label: d.ask || ("Item #" + (d.id || "")),
          });
        });
        chips.push({ id: "more", label: "Mehr Details" });
        setDecisions(chips.slice(0, 6));
      } else {
        setDecisions([
          { id: "yes", label: "Bugs zuerst" },
          { id: "later", label: "Nur Report reicht" },
          { id: "more", label: "Inbox öffnen" },
        ]);
      }
      $("co-ai-log").dataset.briefed = "1";
    } catch (e) {
      setTyping(false);
      appendAi("assistant", "Briefing fehlgeschlagen: " + (e.message || e));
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

  async function setItemStatus(id, status) {
    var res = await fetch("/api/creator-ops/inbox/" + encodeURIComponent(id) + "/status", {
      method: "POST",
      credentials: "same-origin",
      headers: authHeaders(),
      body: JSON.stringify({ status: status }),
    });
    var data = await res.json().catch(function () {
      return {};
    });
    if (!res.ok) throw new Error(data.detail || res.statusText);
    return data;
  }

  async function loadInbox() {
    var list = $("co-inbox-list");
    list.textContent = "Loading…";
    try {
      var q = [];
      if (inboxKind) q.push("kind=" + encodeURIComponent(inboxKind));
      if (inboxStatus) q.push("status=" + encodeURIComponent(inboxStatus));
      var res = await fetch("/api/creator-ops/inbox" + (q.length ? "?" + q.join("&") : ""), {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var items = data.items || [];
      if (!items.length) {
        list.textContent = "Keine Einträge für diesen Filter.";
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
          '<span class="co-pill status">' +
          (it.status || "new") +
          "</span>" +
          '<span class="co-muted">' +
          fmtTime(it.created_at) +
          "</span>" +
          (it.rating != null ? '<span class="co-muted">★ ' + it.rating + "</span>" : "") +
          (it.user_email ? '<span class="co-muted">' + it.user_email + "</span>" : "") +
          (it.page ? '<span class="co-muted">' + it.page + "</span>" : "");
        var pre = document.createElement("pre");
        pre.textContent = it.message || "";
        el.appendChild(top);
        el.appendChild(pre);
        if (it.direction === "in") {
          var actions = document.createElement("div");
          actions.className = "co-item-actions";
          function addBtn(label, fn) {
            var b = document.createElement("button");
            b.type = "button";
            b.className = "co-btn ghost tiny";
            b.textContent = label;
            b.addEventListener("click", fn);
            actions.appendChild(b);
          }
          addBtn("Open", async function () {
            try {
              await setItemStatus(it.id, "reading");
              replyTarget = it;
              $("co-reply-box").classList.remove("hidden");
              $("co-reply-meta").textContent =
                "#" +
                it.id +
                " · " +
                (it.kind || "") +
                " · " +
                (it.user_email || "keine E-Mail") +
                " · " +
                (it.page || "");
              $("co-reply-body").value = "";
              $("co-reply-status").textContent = "";
              $("co-reply-email").checked = !!(it.user_email && it.user_email.indexOf("@") >= 0);
              loadInbox();
            } catch (e) {
              alert(e.message || e);
            }
          });
          addBtn("Done", async function () {
            try {
              await setItemStatus(it.id, "done");
              loadInbox();
            } catch (e) {
              alert(e.message || e);
            }
          });
          addBtn("Later", async function () {
            try {
              await setItemStatus(it.id, "later");
              loadInbox();
            } catch (e) {
              alert(e.message || e);
            }
          });
          addBtn("Ask Agent", function () {
            switchTab("ai");
            sendAi(
              "Analysiere Inbox-Item #" +
                it.id +
                " (" +
                it.kind +
                "): " +
                (it.message || "").slice(0, 280) +
                " — empfehle Aktion und frag mich Ja/Nein."
            );
          });
          el.appendChild(actions);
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
      var st = data.by_status || {};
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
        '<div class="co-stat"><h3>Inbox</h3><p class="co-muted">Inbound: <strong>' +
        (data.inbox_total || 0) +
        "</strong> · bugs " +
        (data.open_bugs || 0) +
        " · ideas " +
        (data.open_ideas || 0) +
        '</p><div class="co-radar">' +
        Object.keys(by)
          .map(function (k) {
            return '<span class="co-pill ' + kindClass(k) + '">' + k + ": " + by[k] + "</span>";
          })
          .join(" ") +
        '</div></div><div class="co-stat"><h3>Status</h3><div class="co-radar">' +
        Object.keys(st)
          .map(function (k) {
            return '<span class="co-pill status">' + k + ": " + st[k] + "</span>";
          })
          .join(" ") +
        '</div></div><div class="co-stat"><h3>AI radar</h3><div class="co-radar">' +
        (providers || "—") +
        "</div></div>";
    } catch (e) {
      box.textContent = "Fehler: " + (e.message || e);
    }
  }

  function bindFilters(rootId, attr, setter) {
    document.querySelectorAll("#" + rootId + " button").forEach(function (b) {
      b.addEventListener("click", function () {
        document.querySelectorAll("#" + rootId + " button").forEach(function (x) {
          x.classList.remove("is-on");
        });
        b.classList.add("is-on");
        setter(b.getAttribute(attr) || "");
        loadInbox();
      });
    });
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
    $("co-load-briefing").addEventListener("click", function () {
      $("co-ai-log").dataset.briefed = "";
      loadBriefing();
    });
    $("co-train-btn").addEventListener("click", async function () {
      var note = ($("co-train-input").value || "").trim();
      if (!note) return;
      $("co-train-status").textContent = "Saving…";
      try {
        var res = await fetch("/api/creator-ops/train", {
          method: "POST",
          credentials: "same-origin",
          headers: authHeaders(),
          body: JSON.stringify({ note: note }),
        });
        var data = await res.json().catch(function () {
          return {};
        });
        if (!res.ok) throw new Error(data.detail || res.statusText);
        $("co-train-status").textContent = "Gemerkt für künftige Reports.";
        $("co-train-input").value = "";
      } catch (e) {
        $("co-train-status").textContent = e.message || String(e);
      }
    });
    bindFilters("co-filters", "data-kind", function (v) {
      inboxKind = v;
    });
    bindFilters("co-status-filters", "data-status", function (v) {
      inboxStatus = v;
    });
    $("co-inbox-refresh").addEventListener("click", loadInbox);
    $("co-pulse-refresh").addEventListener("click", loadPulse);
    $("co-reply-cancel").addEventListener("click", function () {
      $("co-reply-box").classList.add("hidden");
      replyTarget = null;
    });
    $("co-reply-draft").addEventListener("click", async function () {
      if (!replyTarget) return;
      $("co-reply-status").textContent = "AI entwirft…";
      try {
        var res = await fetch(
          "/api/creator-ops/inbox/" + encodeURIComponent(replyTarget.id) + "/draft-reply",
          { method: "POST", credentials: "same-origin", headers: authHeaders() }
        );
        var data = await res.json().catch(function () {
          return {};
        });
        if (!res.ok) throw new Error(data.detail || res.statusText);
        $("co-reply-body").value = data.draft || "";
        $("co-reply-status").textContent = "Entwurf bereit (" + (data.engine || "") + ")";
      } catch (e) {
        $("co-reply-status").textContent = e.message || String(e);
      }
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
        var res = await fetch(
          "/api/creator-ops/inbox/" + encodeURIComponent(replyTarget.id) + "/reply",
          {
            method: "POST",
            credentials: "same-origin",
            headers: authHeaders(),
            body: JSON.stringify({
              body: body,
              send_email: !!$("co-reply-email").checked,
            }),
          }
        );
        var data = await res.json().catch(function () {
          return {};
        });
        if (!res.ok) throw new Error(data.detail || res.statusText);
        $("co-reply-status").textContent = data.emailed
          ? "E-Mail gesendet an " + (data.to || "")
          : "Gespeichert (ohne E-Mail).";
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
      $("co-who").textContent = (data.name || "Creator") + " · " + (data.email || "");
      showGate(false);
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
