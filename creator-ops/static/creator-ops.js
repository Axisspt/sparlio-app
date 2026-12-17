(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var historyByAgent = { nova: [], sam: [], mira: [], lex: [] };
  var inboxKind = "";
  var inboxStatus = "";
  var replyTarget = null;
  var busy = false;
  var pagePolicies = {};
  var selectedUserEmail = "";
  var activeAgent = "nova";
  var staffList = [];
  var STAFF_FOCUS = { nova: 1, sam: 1, mira: 1 };
  var ROOMS = { cabin: 1, access: 1, work: 1 };
  var WORK_TABS = { chats: 1, ai: 1, control: 1 };
  var activeRoom = "cabin";
  var activeWorkTab = "chats";
  var controlPage = "location";
  var autoRunOn = false;
  var autoRunBusy = false;
  var autoRunTimer = null;
  var AUTO_LOOP_MS = 5 * 60 * 1000;
  function autoJobsForFloor(floor) {
    var idle = !!(floor && floor.idle);
    if (idle) {
      return [
        {
          id: "nova",
          label: "Nova",
          prompt:
            "Nova: Auto-Run — Workboard leer. Kurzer Floor-Check, dann kreativ/funny Desk-Life (1–2 Sätze). Wenn jemand frei/überlastet wirkt: Handoff/Leave Regeln nennen. Ask.",
        },
        {
          id: "sam",
          label: "Sam",
          prompt:
            "Sam: Auto-Run — keine Account-Tickets. Kurze Pause / funny personal desk moment. Erinnerung: Passwort-Hilfe nur über Control → Nutzer (alte Passwörter nicht lesbar). Ask.",
        },
        {
          id: "mira",
          label: "Mira",
          prompt:
            "Mira: Auto-Run — keine offenen Chats. Sei kreativ/funny am Desk. Wenn ein Chat käme: wie du priorisierst + wann Handoff → Sam. Ask.",
        },
      ];
    }
    return [
      {
        id: "nova",
        label: "Nova",
        prompt:
          "Nova: Auto-Run Schicht — nimm Cabin-Tasks + Chats aus LIVE CONTEXT. Sortiere nach Alter/Priorität, verteile Handoffs an Sam/Mira. Ask.",
      },
      {
        id: "sam",
        label: "Sam",
        prompt:
          "Sam: Auto-Run Schicht — claim/work deine Cabin-Tasks und Account-Fälle. Access-Daten nur wenn Boss Staff-Assist erlaubt. Sonst Boss zu Access schicken. Kurz + Ask.",
      },
      {
        id: "mira",
        label: "Mira",
        prompt:
          "Mira: Auto-Run Schicht — Cabin-Tasks + offene Chats nach age/priority. Entwurf (nicht senden). Account → Handoff Sam. Kurz + Ask.",
      },
    ];
  }

  function history() {
    if (!historyByAgent[activeAgent]) historyByAgent[activeAgent] = [];
    return historyByAgent[activeAgent];
  }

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
    ["panel-cabin", "panel-access", "panel-work"].forEach(function (id) {
      var el = $(id);
      if (!el) return;
      if (on) el.classList.add("hidden");
    });
    document.querySelectorAll(".co-room, .co-tab").forEach(function (b) {
      b.disabled = !!on;
    });
    if (!on) switchRoom("cabin");
  }

  function switchRoom(name) {
    if ($("co-gate") && !$("co-gate").classList.contains("hidden")) return;
    if (!ROOMS[name]) name = "cabin";
    activeRoom = name;
    ["cabin", "access", "work"].forEach(function (r) {
      var panel = $("panel-" + r);
      var btn = $("room-" + r);
      if (panel) panel.classList.toggle("hidden", r !== name);
      if (btn) btn.classList.toggle("is-on", r === name);
    });
    if (name === "cabin") loadCabinTasks();
    if (name === "access") {
      loadAccessSettings();
      loadUsers();
    }
    if (name === "work") switchTab(activeWorkTab || "chats");
  }

  function switchTab(name) {
    if ($("co-gate") && !$("co-gate").classList.contains("hidden")) return;
    if (!WORK_TABS[name]) name = "chats";
    activeWorkTab = name;
    if (activeRoom !== "work") switchRoom("work");
    ["ai", "chats", "control"].forEach(function (t) {
      var panel = $("panel-" + t);
      var tab = $("tab-" + t);
      if (panel) panel.classList.toggle("hidden", t !== name);
      if (tab) tab.classList.toggle("is-on", t === name);
    });
    if (name === "ai") {
      refreshFloorChip();
      if ($("co-ai-log") && !$("co-ai-log").dataset.briefed) loadBriefing();
    }
    if (name === "chats") loadChats();
    if (name === "control") loadControl();
  }

  function appendCabin(role, text) {
    var log = $("co-cabin-log");
    if (!log) return;
    var div = document.createElement("div");
    div.className = "co-bubble " + role;
    div.innerHTML =
      '<div class="role">' +
      (role === "user" ? "Boss" : "Cabin") +
      '</div><div class="co-body"></div>';
    div.querySelector(".co-body").textContent = text;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  async function loadCabinTasks() {
    var box = $("co-cabin-tasks");
    if (!box) return;
    box.textContent = "Loading…";
    try {
      var res = await fetch("/api/creator-ops/cabin/tasks?status=all", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var items = data.items || [];
      if (!items.length) {
        box.innerHTML = '<div class="co-muted">Noch keine Tasks — schreib einen Befehl links.</div>';
        return;
      }
      box.innerHTML = "";
      items.forEach(function (t) {
        var el = document.createElement("article");
        el.className = "co-task";
        el.innerHTML =
          "<strong>" +
          (t.title || "") +
          '</strong><div class="meta"><span class="who">@' +
          (t.assignee || "nova") +
          "</span><span>P" +
          (t.priority || 3) +
          "</span><span>" +
          (t.status || "open") +
          "</span><span>age " +
          (t.age_label || "") +
          '</span></div><div class="co-row" style="margin-top:0.4rem">' +
          (t.status === "open"
            ? '<button type="button" class="co-btn tiny ghost" data-claim="' +
              t.id +
              '">Claim</button>'
            : "") +
          (t.status !== "done"
            ? '<button type="button" class="co-btn tiny ghost" data-done="' +
              t.id +
              '">Done</button>'
            : "") +
          "</div>";
        box.appendChild(el);
      });
      box.querySelectorAll("[data-claim]").forEach(function (b) {
        b.addEventListener("click", async function () {
          var id = b.getAttribute("data-claim");
          await fetch("/api/creator-ops/cabin/tasks/" + encodeURIComponent(id) + "/claim?agent=nova", {
            method: "POST",
            credentials: "same-origin",
            headers: authHeaders(),
          });
          loadCabinTasks();
        });
      });
      box.querySelectorAll("[data-done]").forEach(function (b) {
        b.addEventListener("click", async function () {
          var id = b.getAttribute("data-done");
          await fetch("/api/creator-ops/cabin/tasks/" + encodeURIComponent(id), {
            method: "POST",
            credentials: "same-origin",
            headers: authHeaders(),
            body: JSON.stringify({ status: "done" }),
          });
          loadCabinTasks();
        });
      });
    } catch (e) {
      box.textContent = e.message || String(e);
    }
  }

  async function sendCabinCommand(text) {
    var msg = String(text || "").trim();
    if (!msg) return;
    appendCabin("user", msg);
    if ($("co-cabin-input")) $("co-cabin-input").value = "";
    try {
      var res = await fetch("/api/creator-ops/cabin/command", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({ message: msg, priority: 3 }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      appendCabin("assistant", data.reply || "Tasks angelegt.");
      (data.created || []).forEach(function (t) {
        appendCabin(
          "assistant",
          "→ @" + (t.assignee || "nova") + " · P" + (t.priority || 3) + " · " + (t.title || "")
        );
      });
      loadCabinTasks();
    } catch (e) {
      appendCabin("assistant", "Fehler: " + (e.message || e));
    }
  }

  async function loadAccessSettings() {
    try {
      var res = await fetch("/api/creator-ops/access/settings", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if ($("co-access-assist")) $("co-access-assist").checked = !!data.staff_assist_access;
    } catch (_) {}
  }

  function updateChatStats(items, unread) {
    var el = $("co-chat-stats");
    if (!el) return;
    var list = items || [];
    var open = list.length;
    var pinned = list.filter(function (x) {
      return !!x.pinned;
    }).length;
    var p1 = list.filter(function (x) {
      return intOr(x.priority, 3) <= 1;
    }).length;
    el.textContent =
      "Open " + open + " · Unread " + (unread || 0) + " · Pinned " + pinned + (p1 ? " · P1 " + p1 : "");
  }

  function lastAssistantText() {
    var h = history();
    for (var i = h.length - 1; i >= 0; i--) {
      if (h[i].role === "assistant" && h[i].content) return h[i].content;
    }
    return "";
  }

  function openDeskWithBody(text) {
    switchTab("desk");
    if ($("desk-body") && text) $("desk-body").value = text;
  }

  async function exportDocs(kind, formats) {
    var st = $("desk-export-status") || $("co-train-status");
    if (st) st.textContent = "Export…";
    try {
      var res = await fetch("/api/creator-ops/desk/export", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({
          kind: kind,
          formats: (formats || "pdf,xlsx").split(",").map(function (s) {
            return s.trim();
          }),
        }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var names = (data.files || [])
        .map(function (f) {
          return f.filename;
        })
        .join(", ");
      if (st) st.textContent = "Fertig: " + names;
      if ($("panel-desk") && !$("panel-desk").classList.contains("hidden")) loadDeskFiles();
      (data.files || []).forEach(function (f, i) {
        if (!f || !f.filename) return;
        setTimeout(function () {
          downloadDeskFile(f.filename);
        }, i * 450);
      });
      return data;
    } catch (e) {
      if (st) st.textContent = e.message || String(e);
      throw e;
    }
  }

  async function downloadDeskFile(filename) {
    var res = await fetch("/api/creator-ops/desk/files/" + encodeURIComponent(filename), {
      credentials: "same-origin",
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error("Download fehlgeschlagen");
    var blob = await res.blob();
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () {
      URL.revokeObjectURL(a.href);
    }, 2000);
  }

  async function loadDeskFiles() {
    var box = $("desk-files");
    if (!box) return;
    box.textContent = "Loading…";
    try {
      var res = await fetch("/api/creator-ops/desk/files", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var files = data.files || [];
      if (!files.length) {
        box.textContent = "Noch keine Dateien — Export oben klicken.";
        return;
      }
      box.innerHTML = "";
      files.forEach(function (f) {
        var row = document.createElement("div");
        row.className = "co-file-row";
        row.innerHTML =
          "<span>" +
          f.filename +
          '</span><span class="co-muted">' +
          Math.round((f.bytes || 0) / 1024) +
          " KB</span>";
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "co-btn ghost tiny";
        btn.textContent = "Download";
        btn.addEventListener("click", function () {
          downloadDeskFile(f.filename);
        });
        row.appendChild(btn);
        box.appendChild(row);
      });
    } catch (e) {
      box.textContent = e.message || String(e);
    }
  }

  async function sendDeskEmail() {
    var st = $("desk-send-status");
    st.textContent = "Sending…";
    try {
      var res = await fetch("/api/creator-ops/desk/email", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({
          to_email: ($("desk-to").value || "").trim(),
          subject: ($("desk-subject").value || "").trim(),
          body: ($("desk-body").value || "").trim(),
          agent: activeAgent,
          in_reply_to: ($("desk-reply-id").value || "").trim(),
        }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      st.textContent = "Gesendet an " + (data.to || "");
    } catch (e) {
      st.textContent = e.message || String(e);
    }
  }

  function boolField(id, label, checked) {
    return (
      '<label class="co-check"><input type="checkbox" id="' +
      id +
      '"' +
      (checked ? " checked" : "") +
      " /> " +
      label +
      "</label>"
    );
  }

  function renderPageEditor(page) {
    var ed = $("co-page-editor");
    if (!ed) return;
    if (page === "users") {
      // Full user/customer data lives in Access (creator-only desk).
      switchRoom("access");
      return;
    }
    ed.classList.remove("hidden");
    var p = pagePolicies[page] || {};
    var html = '<h3 class="co-h3">Seite: ' + page + " · Page lock</h3>";
    html += boolField("pol-enabled", "Seite aktiv / nutzbar", p.enabled !== false);
    html +=
      '<label class="co-field">Hinweis an Nutzer (wenn gesperrt)<textarea id="pol-message" rows="2">' +
      (p.message || "") +
      "</textarea></label>";
    html +=
      '<div class="co-row"><button type="button" class="co-btn" id="co-page-save">Speichern</button></div>';
    ed.innerHTML = html;
    $("co-page-save").addEventListener("click", function () {
      savePagePolicy(page);
    });
  }

  function collectPagePolicy(page) {
    function on(id) {
      var el = $(id);
      return !!(el && el.checked);
    }
    // Merge so fine-grained gates already stored stay intact.
    var prev = pagePolicies[page] || {};
    return Object.assign({}, prev, {
      enabled: on("pol-enabled"),
      message: ($("pol-message") && $("pol-message").value) || "",
    });
  }

  async function savePagePolicy(page) {
    $("co-control-status").textContent = "Saving…";
    try {
      var res = await fetch("/api/creator-ops/control/pages/" + encodeURIComponent(page), {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({ policy: collectPagePolicy(page) }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      pagePolicies[page] = data.policy || {};
      $("co-control-status").textContent = "Gespeichert für " + page + ".";
      renderPageEditor(page);
    } catch (e) {
      $("co-control-status").textContent = e.message || String(e);
    }
  }

  async function loadControl() {
    if ($("co-control-status")) $("co-control-status").textContent = "Loading…";
    try {
      var res = await fetch("/api/creator-ops/control/pages", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      pagePolicies = data.pages || {};
      if ($("co-control-status")) $("co-control-status").textContent = "";
      if (!controlPage) controlPage = "users";
      renderPageEditor(controlPage);
    } catch (e) {
      if ($("co-control-status")) $("co-control-status").textContent = e.message || String(e);
    }
  }

  async function loadUsers() {
    var q = (($("co-user-q") && $("co-user-q").value) || "").trim();
    var list = $("co-users-list");
    list.textContent = "Loading…";
    try {
      var res = await fetch(
        "/api/creator-ops/control/users" + (q ? "?q=" + encodeURIComponent(q) : ""),
        { credentials: "same-origin", headers: authHeaders() }
      );
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var users = data.users || [];
      if (!users.length) {
        list.textContent = "Keine Nutzer gefunden.";
        return;
      }
      list.innerHTML = "";
      users.forEach(function (u) {
        var el = document.createElement("article");
        el.className = "co-user-card";
        var st = (u.mod && u.mod.status) || "ok";
        el.innerHTML =
          '<div class="co-item-top"><strong>' +
          (u.email || "") +
          '</strong><span class="co-pill status">' +
          st +
          "</span>" +
          (u.is_creator ? '<span class="co-pill">creator</span>' : "") +
          '<span class="co-muted">' +
          (u.name || "") +
          "</span></div>";
        el.addEventListener("click", function () {
          selectedUserEmail = u.email;
          showUserDetail(u.email);
        });
        list.appendChild(el);
      });
    } catch (e) {
      list.textContent = e.message || String(e);
    }
  }

  async function showUserDetail(email) {
    var box = $("co-user-detail");
    box.classList.remove("hidden");
    box.textContent = "Loading…";
    try {
      var res = await fetch("/api/creator-ops/control/users/" + encodeURIComponent(email), {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var mod = data.mod || {};
      var limits = mod.limits || {};
      var help = data.help || {};
      var acc = help.account || data.user || {};
      var problems = help.problems || [];
      var solutions = help.solutions || [];
      var hist = data.history || [];
      var histHtml =
        '<h4>Nutzer-Historie (Chats / Feedback)</h4><ul class="co-history-list">' +
        (hist.length
          ? hist
              .map(function (h) {
                return (
                  "<li><strong>" +
                  (h.type || "item") +
                  "</strong> #" +
                  (h.id || "") +
                  (h.status ? " · " + h.status : "") +
                  "<br/><span class=\"co-muted\">" +
                  (h.preview || "") +
                  "</span></li>"
                );
              })
              .join("")
          : "<li class=\"co-muted\">Keine Inquiry-/Feedback-Historie gefunden.</li>") +
        "</ul>";
      box.innerHTML =
        "<h3>" +
        email +
        '</h3><p class="co-muted">Status: <strong>' +
        (mod.status || "ok") +
        "</strong> · Warnungen: " +
        ((mod.warnings || []).length || 0) +
        " · verified: " +
        (acc.verified ? "yes" : "no") +
        " · password: " +
        (acc.has_password ? "set" : "missing") +
        '</p><div class="co-help-box"><h4>Account Help</h4><p class="co-muted">' +
        (data.password_note ||
          acc.password_note ||
          "Alte Passwörter sind gehasht — nicht einsehbar. Du kannst ein Temp-Passwort setzen und dem Nutzer geben.") +
        '</p><ul class="co-help-list">' +
        problems
          .map(function (p) {
            return "<li>" + p + "</li>";
          })
          .join("") +
        '</ul><div class="co-help-sols">' +
        solutions
          .map(function (s) {
            return (
              '<div class="co-help-sol"><strong>' +
              (s.title || s.id) +
              '</strong><span class="co-muted"> — ' +
              (s.fix || "") +
              "</span></div>"
            );
          })
          .join("") +
        "</div>" +
        histHtml +
        '<div class="co-row">' +
        '<button type="button" class="co-btn" id="co-help-temp">Temp-Passwort</button>' +
        '<button type="button" class="co-btn ghost" id="co-help-reset">Reset-Code</button>' +
        '<button type="button" class="co-btn ghost" id="co-help-verify-code">Verify-Code</button>' +
        '<button type="button" class="co-btn ghost" id="co-help-force">Force Verify</button>' +
        '</div><pre id="co-help-secret" class="co-help-secret hidden"></pre></div>' +
        '<label class="co-field">Warnung / Notiz<textarea id="co-warn-msg" rows="2">' +
        (mod.note || "") +
        '</textarea></label><div class="co-limits">' +
        ["location", "payment", "markets", "liste"]
          .map(function (p) {
            return (
              '<label class="co-check"><input type="checkbox" data-limit="' +
              p +
              '"' +
              (limits[p] ? " checked" : "") +
              " /> Limit " +
              p +
              "</label>"
            );
          })
          .join("") +
        '</div><div class="co-row">' +
        '<button type="button" class="co-btn" id="co-act-warn">Warnen</button>' +
        '<button type="button" class="co-btn" id="co-act-limit">Limits speichern</button>' +
        '<button type="button" class="co-btn ghost" id="co-act-ban">Sperren</button>' +
        '<button type="button" class="co-btn ghost" id="co-act-ok">Entsperren</button>' +
        '<button type="button" class="co-btn ghost" id="co-act-delete">Löschen</button>' +
        '<span id="co-user-act-status" class="co-muted"></span></div>';

      async function helpPost(path, body) {
        var secret = $("co-help-secret");
        secret.classList.remove("hidden");
        secret.textContent = "…";
        try {
          var res = await fetch(
            "/api/creator-ops/control/users/" + encodeURIComponent(email) + "/help/" + path,
            {
              method: "POST",
              credentials: "same-origin",
              headers: authHeaders(),
              body: JSON.stringify(body || {}),
            }
          );
          var d = await res.json().catch(function () {
            return {};
          });
          if (!res.ok) throw new Error(d.detail || res.statusText);
          var lines = [];
          if (d.temporary_password) {
            lines.push("TEMP PASSWORD (once): " + d.temporary_password);
            lines.push(d.note || "Gib das dem Nutzer — danach Passwort ändern lassen.");
          }
          if (d.reset_code) {
            lines.push("RESET CODE: " + d.reset_code);
            lines.push(d.how || "Konto → Passwort vergessen");
            lines.push("gültig " + (d.expires_in_sec || 600) + "s · emailed=" + !!d.emailed);
          }
          if (d.verify_code) {
            lines.push("VERIFY CODE: " + d.verify_code);
            lines.push("gültig " + (d.expires_in_sec || 600) + "s · emailed=" + !!d.emailed);
          }
          if (d.verified) lines.push("Konto ist jetzt verified.");
          if (d.emailed != null && !d.reset_code && !d.verify_code && !d.temporary_password) {
            lines.push("emailed=" + d.emailed);
          }
          secret.textContent = lines.join("\n") || JSON.stringify(d, null, 2);
          if (st) st.textContent = "Help OK — Code/Passwort oben kopieren";
        } catch (e) {
          secret.textContent = e.message || String(e);
        }
      }

      $("co-help-temp").addEventListener("click", function () {
        if (!confirm("Neues Temp-Passwort setzen und hier anzeigen?")) return;
        helpPost("temp-password", { send_email: true, password: "" });
      });
      $("co-help-reset").addEventListener("click", function () {
        helpPost("reset-code", { send_email: true });
      });
      $("co-help-verify-code").addEventListener("click", function () {
        helpPost("verify-code", { send_email: true });
      });
      $("co-help-force").addEventListener("click", function () {
        helpPost("force-verify", {});
      });

      $("co-act-warn").addEventListener("click", async function () {
        await userAction("warn", email, {
          message: ($("co-warn-msg").value || "").trim() || "Bitte beachte die Sparlio Nutzungsregeln.",
          send_email: true,
        });
      });
      $("co-act-limit").addEventListener("click", async function () {
        var lim = {};
        box.querySelectorAll("[data-limit]").forEach(function (cb) {
          lim[cb.getAttribute("data-limit")] = !!cb.checked;
        });
        await userAction("limit", email, {
          limits: lim,
          note: ($("co-warn-msg").value || "").trim(),
        });
      });
      $("co-act-ban").addEventListener("click", async function () {
        if (!confirm("Konto sperren (Login blockiert)?")) return;
        await userAction("status", email, {
          status: "banned",
          note: ($("co-warn-msg").value || "").trim() || "Konto gesperrt",
        });
      });
      $("co-act-ok").addEventListener("click", async function () {
        await userAction("status", email, { status: "ok", note: "" });
      });
      $("co-act-delete").addEventListener("click", async function () {
        if (!confirm("Konto unwiderruflich löschen?")) return;
        var conf = prompt("Tippe DELETE zur Bestätigung");
        if ((conf || "").toUpperCase() !== "DELETE") return;
        await userAction("delete", email, { confirm: "DELETE", wipe: true });
      });
    } catch (e) {
      box.textContent = e.message || String(e);
    }
  }

  async function userAction(kind, email, body) {
    var st = $("co-user-act-status");
    if (st) st.textContent = "…";
    var path =
      kind === "status"
        ? "/api/creator-ops/control/users/" + encodeURIComponent(email) + "/status"
        : "/api/creator-ops/control/users/" + encodeURIComponent(email) + "/" + kind;
    try {
      var res = await fetch(path, {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify(body || {}),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      if (st) st.textContent = "OK";
      loadUsers();
      if (kind !== "delete") showUserDetail(email);
      else {
        $("co-user-detail").classList.add("hidden");
        $("co-control-status").textContent = "Gelöscht: " + email;
      }
    } catch (e) {
      if (st) st.textContent = e.message || String(e);
    }
  }

  function staffName() {
    var s = staffList.find(function (x) {
      return x.id === activeAgent;
    });
    return (s && s.name) || "Nova";
  }

  function renderStaff() {
    var box = $("co-staff");
    if (!box) return;
    box.innerHTML = "";
    staffList.forEach(function (s) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "co-staff-card" + (s.id === activeAgent ? " is-on" : "");
      b.innerHTML = '<span class="nm">' + s.name + '</span><span class="tl">' + s.title + "</span>";
      b.addEventListener("click", function () {
        selectAgent(s.id);
      });
      box.appendChild(b);
    });
    var blurb = $("co-staff-blurb");
    var cur = staffList.find(function (x) {
      return x.id === activeAgent;
    });
    if (blurb) blurb.textContent = cur ? cur.blurb : "";
    renderQuick();
  }

  function renderQuick() {
    var q = $("co-ai-quick");
    if (!q) return;
    var cur = staffList.find(function (x) {
      return x.id === activeAgent;
    });
    q.innerHTML = "";
    ((cur && cur.quick) || []).forEach(function (item) {
      var label = String((item && item.label) || "").toLowerCase();
      if (label.indexOf("pdf") >= 0 || label.indexOf("excel") >= 0 || label.indexOf("email ready") >= 0) {
        return;
      }
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = item.label;
      b.addEventListener("click", function () {
        sendAi(item.q);
      });
      q.appendChild(b);
    });
  }

  function selectAgent(id) {
    activeAgent = id || "nova";
    try {
      localStorage.setItem("sparlio_ops_agent_v1", activeAgent);
    } catch (_) {}
    renderStaff();
    var log = $("co-ai-log");
    if (log) {
      log.innerHTML = "";
      log.dataset.briefed = activeAgent === "nova" ? log.dataset.briefed || "" : "1";
      history().forEach(function (m) {
        appendAi(m.role === "user" ? "user" : "assistant", m.content, { staff: staffName() });
      });
    }
    setDecisions([]);
    if (activeAgent === "nova" && history().length === 0) loadBriefing();
  }

  async function loadStaff() {
    try {
      var res = await fetch("/api/creator-ops/staff", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (res.ok) staffList = data.staff || [];
    } catch (_) {}
    if (!staffList.length) {
      staffList = [
        { id: "nova", name: "Nova", title: "Chief of Staff", blurb: "Reports & Prioritäten", quick: [] },
        { id: "sam", name: "Sam", title: "Support Desk", blurb: "Konten & Passwörter", quick: [] },
        { id: "mira", name: "Mira", title: "Chat tone", blurb: "Antwort-Entwürfe", quick: [] },
      ];
    }
    staffList = staffList.filter(function (s) {
      return s && STAFF_FOCUS[s.id];
    });
    try {
      activeAgent = localStorage.getItem("sparlio_ops_agent_v1") || "nova";
    } catch (_) {
      activeAgent = "nova";
    }
    if (!STAFF_FOCUS[activeAgent]) activeAgent = "nova";
    renderStaff();
  }

  function appendAi(role, text, meta) {
    var log = $("co-ai-log");
    if (!log) return;
    var div = document.createElement("div");
    div.className = "co-bubble " + role;
    var eng = meta && meta.engine ? '<span class="co-engine">' + meta.engine + "</span>" : "";
    var who =
      role === "user"
        ? "Boss"
        : role === "system"
          ? "Auto-Run"
          : (meta && meta.staff) || staffName();
    div.innerHTML =
      '<div class="role">' + who + eng + '</div><div class="co-body"></div>';
    div.querySelector(".co-body").textContent = text;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  function setAutoStatus(text) {
    var el = $("co-auto-status");
    if (el) el.textContent = text;
  }

  function paintAutoRunBtn() {
    var btn = $("co-auto-run");
    if (!btn) return;
    btn.classList.toggle("is-on", !!autoRunOn);
    btn.setAttribute("aria-pressed", autoRunOn ? "true" : "false");
    btn.textContent = autoRunOn ? "Auto-Run An" : "Auto-Run Aus";
  }

  function stopAutoRunTimer() {
    if (autoRunTimer) {
      clearTimeout(autoRunTimer);
      autoRunTimer = null;
    }
  }

  function setAutoRun(on) {
    autoRunOn = !!on;
    paintAutoRunBtn();
    if (!autoRunOn) {
      stopAutoRunTimer();
      if (!autoRunBusy) {
        setAutoStatus("Aus — Nova → Sam → Mira nacheinander, nur Analyse/Entwurf (kein Auto-Send an Kunden).");
      } else {
        setAutoStatus("Stoppe nach aktuellem Staff…");
      }
      return;
    }
    setAutoStatus("An — starte Schicht Nova → Sam → Mira…");
    if (!autoRunBusy) runAutoShift();
  }

  async function askStaff(agentId, msg) {
    activeAgent = agentId || "nova";
    renderStaff();
    var prompt = String(msg || "").trim();
    if (!prompt) return null;
    while (busy) {
      await new Promise(function (r) {
        setTimeout(r, 120);
      });
    }
    busy = true;
    if ($("co-ai-send")) $("co-ai-send").disabled = true;
    appendAi("user", prompt);
    history().push({ role: "user", content: prompt });
    setDecisions([]);
    setTyping(true);
    try {
      var res = await fetch("/api/creator-ops/ai", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({
          message: prompt,
          history: history().slice(-12),
          agent: activeAgent,
        }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      setTyping(false);
      if (!res.ok) throw new Error(data.detail || res.statusText);
      if (data.staff && data.staff.id) activeAgent = data.staff.id;
      var reply = data.reply || "";
      var who = (data.staff && data.staff.name) || staffName();
      appendAi("assistant", reply, { engine: data.engine, staff: who });
      history().push({ role: "assistant", content: reply });
      setDecisions(data.decisions || []);
      renderStaff();
      return data;
    } catch (e) {
      setTyping(false);
      appendAi("assistant", "Fehler: " + (e.message || e));
      return null;
    } finally {
      busy = false;
      if ($("co-ai-send")) $("co-ai-send").disabled = false;
    }
  }

  async function runAutoShift() {
    if (autoRunBusy) return;
    autoRunBusy = true;
    stopAutoRunTimer();
    try {
      var floor = await refreshFloorChip();
      var jobs = autoJobsForFloor(floor);
      appendAi(
        "system",
        floor && floor.idle
          ? "Schicht gestartet — Workboard leer → Desk-Life / kreativ. Kein Auto-Send."
          : "Schicht gestartet — Jobs aus User-Chats/Inquiries. Handoffs erlaubt. Kein Auto-Send."
      );
      for (var i = 0; i < jobs.length; i++) {
        if (!autoRunOn) break;
        var job = jobs[i];
        setAutoStatus("Läuft — " + job.label + " (" + (i + 1) + "/" + jobs.length + ")");
        appendAi("system", job.label + " übernimmt…");
        var data = await askStaff(job.id, job.prompt);
        if (data && data.handoffs && data.handoffs.length && autoRunOn) {
          var h = data.handoffs[0];
          appendAi("system", "Handoff erkannt → " + h.to + ": " + (h.note || ""));
          await askStaff(
            h.to,
            (h.to || "nova").charAt(0).toUpperCase() +
              (h.to || "nova").slice(1) +
              ": Handoff von Teammate. " +
              (h.note || "Übernimm den Job.") +
              " Kurz + Ask."
          );
        }
        if (!autoRunOn) break;
        await new Promise(function (r) {
          setTimeout(r, 450);
        });
      }
      await refreshFloorChip();
      if (autoRunOn && $("co-auto-loop") && $("co-auto-loop").checked) {
        setAutoStatus("Pause — nächste Schicht in 5 Min (Selbst-Regulierung An).");
        appendAi("system", "Schicht fertig. Pause 5 Min, dann erneut — solange Auto-Run An bleibt.");
        autoRunTimer = setTimeout(function () {
          autoRunTimer = null;
          if (autoRunOn) runAutoShift();
        }, AUTO_LOOP_MS);
      } else if (autoRunOn) {
        setAutoStatus("Schicht fertig — Auto-Run An (Stop tippen, oder „Selbst regulieren“).");
        appendAi("system", "Schicht fertig.");
      } else {
        setAutoStatus("Gestoppt.");
        appendAi("system", "Auto-Run gestoppt.");
      }
    } finally {
      autoRunBusy = false;
      if (!autoRunOn) {
        setAutoStatus("Aus — Nova → Sam → Mira · Jobs aus Chats · Idle = Desk-Life · kein Auto-Send.");
        paintAutoRunBtn();
      }
    }
  }

  function setDecisions(list) {
    var box = $("co-decisions");
    if (!box) return;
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
        if (label.indexOf("inbox") >= 0 || label.indexOf("chat") >= 0) {
          switchTab("chats");
          return;
        }
        if (String(d.id || "").indexOf("handoff_") === 0) {
          var to = String(d.id).replace("handoff_", "");
          askStaff(
            to,
            to.charAt(0).toUpperCase() +
              to.slice(1) +
              ": Handoff angenommen. Übernimm den Job vom Workboard / der letzten Notiz. Kurz + Ask."
          );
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

  async function refreshFloorChip() {
    var chip = $("co-floor-chip");
    if (!chip) return null;
    try {
      var res = await fetch("/api/creator-ops/staff/floor", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      chip.classList.toggle("is-idle", !!data.idle);
      chip.textContent = data.idle
        ? "Idle · kreativ ok"
        : "Cabin " +
          (data.cabin_open || 0) +
          " · Chats " +
          (data.open_chats || 0) +
          " · Bugs " +
          (data.open_bugs || 0);
      return data;
    } catch (_) {
      chip.textContent = "Workboard ?";
      return null;
    }
  }

  function setTyping(on) {
    var log = $("co-ai-log");
    var old = document.getElementById("co-typing");
    if (old) old.remove();
    if (!on) return;
    var div = document.createElement("div");
    div.id = "co-typing";
    div.className = "co-bubble assistant typing";
    div.innerHTML =
      '<div class="role">' + staffName() + '</div><div class="co-body">arbeitet…</div>';
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  async function sendAi(text) {
    var msg = String(text || "").trim();
    if (!msg || busy) return;
    busy = true;
    $("co-ai-send").disabled = true;
    appendAi("user", msg);
    history().push({ role: "user", content: msg });
    $("co-ai-input").value = "";
    setDecisions([]);
    setTyping(true);
    try {
      var res = await fetch("/api/creator-ops/ai", {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify({
          message: msg,
          history: history().slice(-12),
          agent: activeAgent,
        }),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      setTyping(false);
      if (!res.ok) throw new Error(data.detail || res.statusText);
      if (data.staff && data.staff.id) activeAgent = data.staff.id;
      var reply = data.reply || "";
      var who = (data.staff && data.staff.name) || staffName();
      appendAi("assistant", reply, { engine: data.engine, staff: who });
      history().push({ role: "assistant", content: reply });
      (data.files || []).forEach(function (f) {
        if (f && f.filename) downloadDeskFile(f.filename);
      });
      setDecisions(data.decisions || []);
      renderStaff();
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
      activeAgent = "nova";
      renderStaff();
      appendAi("assistant", data.report || "Kein Report.", { engine: "briefing", staff: "Nova" });
      history().push({ role: "assistant", content: data.report || "" });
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

  var activeInquiryId = "";
  var chatItems = [];
  var chatPoll = null;
  var NOTIFY_KEY = "sparlio_ops_notify_v1";
  var SEEN_KEY = "sparlio_ops_chat_seen_v1";

  function notifyEnabled() {
    try {
      return localStorage.getItem(NOTIFY_KEY) === "1";
    } catch (_) {
      return false;
    }
  }

  function setNotifyEnabled(on) {
    try {
      localStorage.setItem(NOTIFY_KEY, on ? "1" : "0");
    } catch (_) {}
    var btn = $("co-notify-btn");
    if (btn) btn.textContent = on ? "Notifications ON" : "Notifications";
  }

  function seenMap() {
    try {
      return JSON.parse(localStorage.getItem(SEEN_KEY) || "{}");
    } catch (_) {
      return {};
    }
  }

  function markSeen(id, updated) {
    var m = seenMap();
    m[id] = updated || "";
    try {
      localStorage.setItem(SEEN_KEY, JSON.stringify(m));
    } catch (_) {}
  }

  function maybeNotify(items) {
    if (!notifyEnabled() || typeof Notification === "undefined") return;
    if (Notification.permission !== "granted") return;
    var seen = seenMap();
    items.forEach(function (it) {
      if (!it.unread_staff) return;
      var key = it.id;
      if (seen[key] === it.updated_at) return;
      try {
        new Notification("Sparlio · " + (it.display_name || it.name || "Kunde"), {
          body: (it.preview || it.message || "").slice(0, 120),
          tag: "sparlio-" + key,
        });
      } catch (_) {}
      markSeen(key, it.updated_at);
    });
  }

  function setChatBadge(n) {
    var b = $("co-chat-badge");
    if (!b) return;
    if (n > 0) {
      b.textContent = String(n);
      b.classList.remove("hidden");
    } else {
      b.classList.add("hidden");
    }
  }

  function initials(name) {
    var s = String(name || "?").trim();
    var parts = s.split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
    return s.slice(0, 2).toUpperCase();
  }

  async function loadChats() {
    var list = $("wa-list");
    if (!list) return;
    list.innerHTML = '<div class="co-muted" style="padding:0.75rem">Loading…</div>';
    try {
      var res = await fetch("/api/creator-ops/inquiries?status=open", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      chatItems = data.items || [];
      setChatBadge(data.unread || 0);
      updateChatStats(chatItems, data.unread || 0);
      renderChatList();
      if (!chatPoll) {
        chatPoll = setInterval(function () {
          loadChatsQuiet();
        }, 10000);
      }
    } catch (e) {
      list.innerHTML = '<div class="co-muted" style="padding:0.75rem">' + (e.message || e) + "</div>";
    }
  }

  async function loadChatsQuiet() {
    try {
      var res = await fetch("/api/creator-ops/inquiries?status=open", {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) return;
      chatItems = data.items || [];
      setChatBadge(data.unread || 0);
      updateChatStats(chatItems, data.unread || 0);
      renderChatList();
      if (activeInquiryId) {
        var still = chatItems.some(function (x) {
          return x.id === activeInquiryId;
        });
        if (still) openChat(activeInquiryId, true);
      }
    } catch (_) {}
  }

  function renderChatList() {
    var list = $("wa-list");
    if (!list) return;
    if (!chatItems.length) {
      list.innerHTML = '<div class="co-muted" style="padding:0.75rem">Keine offenen Chats.</div>';
      return;
    }
    list.innerHTML = "";
    chatItems.forEach(function (it) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "wa-item" + (it.id === activeInquiryId ? " is-on" : "");
      var unread = intOr(it.unread_staff, 0) > 0;
      btn.innerHTML =
        '<span class="wa-av">' +
        initials(it.display_name || it.name) +
        '</span><span class="wa-item-main"><span class="wa-item-top"><strong>' +
        (it.display_name || it.name || it.email || it.id) +
        "</strong>" +
        (it.pinned ? '<span class="wa-pin">📌</span>' : "") +
        '<span class="wa-p">P' +
        (it.priority || 3) +
        '</span></span><span class="wa-preview">' +
        (it.preview || it.message || "").slice(0, 70) +
        "</span></span>" +
        (unread ? '<span class="wa-dot"></span>' : "");
      btn.addEventListener("click", function () {
        openChat(it.id, false);
      });
      list.appendChild(btn);
    });
  }

  function intOr(v, d) {
    var n = parseInt(v, 10);
    return isNaN(n) ? d : n;
  }

  function paintWaThread(ticket) {
    var thread = $("wa-thread");
    thread.innerHTML = "";
    (ticket.messages || []).forEach(function (m) {
      var div = document.createElement("div");
      var sender = (m.sender || "user").toLowerCase();
      div.className =
        "wa-bubble " +
        (sender === "staff" ? "staff" : sender === "system" ? "system" : "user");
      div.textContent = m.body || "";
      thread.appendChild(div);
    });
    thread.scrollTop = thread.scrollHeight;
  }

  async function openChat(id, quiet) {
    activeInquiryId = id;
    renderChatList();
    $("wa-empty").classList.add("hidden");
    $("wa-room").classList.remove("hidden");
    if (!quiet) $("wa-status").textContent = "Loading…";
    try {
      var res = await fetch("/api/creator-ops/inquiries/" + encodeURIComponent(id), {
        credentials: "same-origin",
        headers: authHeaders(),
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      var t = data.ticket;
      $("wa-name").textContent = t.display_name || t.name || t.email || t.id;
      $("wa-sub").textContent =
        (t.email || "") + " · " + (t.category || "") + " · " + (t.id || "");
      $("wa-priority").value = String(t.priority || 3);
      var ag = t.assigned_agent || "mira";
      if (!STAFF_FOCUS[ag]) ag = "mira";
      $("wa-agent").value = ag;
      $("wa-pin").textContent = t.pinned ? "Unpin" : "Pin";
      paintWaThread(t);
      $("wa-status").textContent = t.assigned_agent
        ? "Assigned: " + t.assigned_agent
        : "Open";
      markSeen(t.id, t.updated_at);
      loadChatsQuiet();
    } catch (e) {
      $("wa-status").textContent = e.message || String(e);
    }
  }

  async function patchMeta(partial) {
    if (!activeInquiryId) return;
    var res = await fetch(
      "/api/creator-ops/inquiries/" + encodeURIComponent(activeInquiryId) + "/meta",
      {
        method: "POST",
        credentials: "same-origin",
        headers: authHeaders(),
        body: JSON.stringify(partial || {}),
      }
    );
    var data = await res.json().catch(function () {
      return {};
    });
    if (!res.ok) throw new Error(data.detail || res.statusText);
    await loadChats();
    await openChat(activeInquiryId, true);
  }

  async function sendWa(ev) {
    if (ev) ev.preventDefault();
    if (!activeInquiryId) return;
    var text = ($("wa-input").value || "").trim();
    if (!text) return;
    $("wa-send").disabled = true;
    try {
      var res = await fetch(
        "/api/creator-ops/inquiries/" + encodeURIComponent(activeInquiryId) + "/messages",
        {
          method: "POST",
          credentials: "same-origin",
          headers: authHeaders(),
          body: JSON.stringify({
            body: text,
            agent: ($("wa-agent") && $("wa-agent").value) || "mira",
          }),
        }
      );
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      $("wa-input").value = "";
      paintWaThread(data.ticket);
      loadChatsQuiet();
    } catch (e) {
      $("wa-status").textContent = e.message || String(e);
    } finally {
      $("wa-send").disabled = false;
    }
  }

  async function aiHandoff(send) {
    if (!activeInquiryId) return;
    $("wa-status").textContent = send ? "AI sending…" : "AI drafting…";
    try {
      var res = await fetch(
        "/api/creator-ops/inquiries/" + encodeURIComponent(activeInquiryId) + "/ai",
        {
          method: "POST",
          credentials: "same-origin",
          headers: authHeaders(),
          body: JSON.stringify({
            agent: ($("wa-agent") && $("wa-agent").value) || "mira",
            send: !!send,
          }),
        }
      );
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      if (send) {
        paintWaThread(data.ticket);
        $("wa-status").textContent =
          "Sent by " + ((data.staff && data.staff.name) || "AI") + " (" + (data.engine || "") + ")";
      } else {
        $("wa-input").value = data.draft || "";
        $("wa-status").textContent =
          "Draft from " + ((data.staff && data.staff.name) || "AI") + " — edit & Senden, or AI send";
      }
      loadChatsQuiet();
    } catch (e) {
      $("wa-status").textContent = e.message || String(e);
    }
  }

  async function closeWa() {
    if (!activeInquiryId) return;
    if (!confirm("Chat schließen?")) return;
    try {
      var res = await fetch(
        "/api/creator-ops/inquiries/" + encodeURIComponent(activeInquiryId) + "/close",
        { method: "POST", credentials: "same-origin", headers: authHeaders() }
      );
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      activeInquiryId = "";
      $("wa-room").classList.add("hidden");
      $("wa-empty").classList.remove("hidden");
      loadChats();
    } catch (e) {
      $("wa-status").textContent = e.message || String(e);
    }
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
              if ($("desk-to")) $("desk-to").value = it.user_email || "";
              if ($("desk-reply-id")) $("desk-reply-id").value = String(it.id || "");
              if ($("desk-subject")) {
                $("desk-subject").value = "Re: sparlio. (" + (it.kind || "feedback") + ")";
              }
              loadInbox();
            } catch (e) {
              alert(e.message || e);
            }
          });
          addBtn("Mail Desk", function () {
            if ($("desk-to")) $("desk-to").value = it.user_email || "";
            if ($("desk-reply-id")) $("desk-reply-id").value = String(it.id || "");
            if ($("desk-subject")) {
              $("desk-subject").value = "Re: sparlio. (" + (it.kind || "feedback") + ")";
            }
            if ($("desk-body")) {
              $("desk-body").value = lastAssistantText() || ("Danke für dein Feedback:\n\n> " + (it.message || "").slice(0, 280));
            }
            switchTab("desk");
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
    document.querySelectorAll(".co-room").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchRoom(btn.getAttribute("data-room"));
      });
    });
    document.querySelectorAll(".co-tab").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.getAttribute("data-tab"));
      });
    });
    if ($("co-goto-work")) {
      $("co-goto-work").addEventListener("click", function () {
        switchRoom("work");
      });
    }
    if ($("co-back-cabin")) {
      $("co-back-cabin").addEventListener("click", function () {
        switchRoom("cabin");
      });
    }
    if ($("co-goto-access")) {
      $("co-goto-access").addEventListener("click", function () {
        switchRoom("access");
      });
    }
    if ($("co-cabin-form")) {
      $("co-cabin-form").addEventListener("submit", function (ev) {
        ev.preventDefault();
        sendCabinCommand($("co-cabin-input").value);
      });
    }
    if ($("co-cabin-refresh")) {
      $("co-cabin-refresh").addEventListener("click", loadCabinTasks);
    }
    if ($("co-access-assist")) {
      $("co-access-assist").addEventListener("change", async function () {
        try {
          await fetch("/api/creator-ops/access/staff-assist", {
            method: "POST",
            credentials: "same-origin",
            headers: authHeaders(),
            body: JSON.stringify({ enabled: !!$("co-access-assist").checked }),
          });
          if ($("co-access-status")) {
            $("co-access-status").textContent = $("co-access-assist").checked
              ? "Staff-Assist An — Work-Staff darf helfen."
              : "Access bleibt nur Boss (Staff-Assist Aus).";
          }
        } catch (_) {}
      });
    }
    if ($("co-ai-form")) {
      $("co-ai-form").addEventListener("submit", function (ev) {
        ev.preventDefault();
        sendAi($("co-ai-input").value);
      });
    }
    if ($("co-load-briefing")) {
      $("co-load-briefing").addEventListener("click", function () {
        if ($("co-ai-log")) $("co-ai-log").dataset.briefed = "";
        activeAgent = "nova";
        renderStaff();
        loadBriefing();
      });
    }
    if ($("co-user-analysis")) {
      $("co-user-analysis").addEventListener("click", function () {
        exportDocs("user_analysis", "pdf,xlsx");
      });
    }
    if ($("co-survey-pack")) {
      $("co-survey-pack").addEventListener("click", function () {
        exportDocs("survey_pack", "pdf,xlsx");
      });
    }
    if ($("co-auto-run")) {
      paintAutoRunBtn();
      $("co-auto-run").addEventListener("click", function () {
        setAutoRun(!autoRunOn);
      });
    }
    refreshFloorChip();
    if ($("co-auto-loop")) {
      try {
        $("co-auto-loop").checked = localStorage.getItem("sparlio_ops_auto_loop_v1") === "1";
      } catch (_) {}
      $("co-auto-loop").addEventListener("change", function () {
        try {
          localStorage.setItem(
            "sparlio_ops_auto_loop_v1",
            $("co-auto-loop").checked ? "1" : "0"
          );
        } catch (_) {}
      });
    }
    await loadStaff();
    if ($("co-chats-refresh")) $("co-chats-refresh").addEventListener("click", loadChats);
    if ($("wa-form")) $("wa-form").addEventListener("submit", sendWa);
    if ($("wa-pin")) {
      $("wa-pin").addEventListener("click", async function () {
        var cur = chatItems.find(function (x) {
          return x.id === activeInquiryId;
        });
        try {
          await patchMeta({ pinned: !(cur && cur.pinned) });
        } catch (e) {
          if ($("wa-status")) $("wa-status").textContent = e.message || String(e);
        }
      });
    }
    if ($("wa-priority")) {
      $("wa-priority").addEventListener("change", async function () {
        try {
          await patchMeta({ priority: parseInt($("wa-priority").value, 10) || 3 });
        } catch (e) {
          if ($("wa-status")) $("wa-status").textContent = e.message || String(e);
        }
      });
    }
    if ($("wa-agent")) {
      $("wa-agent").addEventListener("change", async function () {
        try {
          await patchMeta({ assigned_agent: $("wa-agent").value });
        } catch (e) {
          if ($("wa-status")) $("wa-status").textContent = e.message || String(e);
        }
      });
    }
    if ($("wa-ai-draft")) {
      $("wa-ai-draft").addEventListener("click", function () {
        aiHandoff(false);
      });
    }
    if ($("wa-ai-send")) {
      $("wa-ai-send").addEventListener("click", function () {
        if (!confirm("AI Antwort direkt an Kunden senden?")) return;
        aiHandoff(true);
      });
    }
    if ($("wa-close")) $("wa-close").addEventListener("click", closeWa);
    loadChatsQuiet();
    if ($("co-control-refresh")) {
      $("co-control-refresh").addEventListener("click", loadControl);
    }
    document.querySelectorAll("#co-page-tabs button").forEach(function (b) {
      b.addEventListener("click", function () {
        document.querySelectorAll("#co-page-tabs button").forEach(function (x) {
          x.classList.remove("is-on");
        });
        b.classList.add("is-on");
        controlPage = b.getAttribute("data-page") || "users";
        renderPageEditor(controlPage);
      });
    });
    if ($("co-user-search")) {
      $("co-user-search").addEventListener("click", loadUsers);
    }
    if ($("co-user-q")) {
      $("co-user-q").addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          loadUsers();
        }
      });
    }
    if ($("co-user-view")) {
      $("co-user-view").addEventListener("click", function () {
        try {
          localStorage.setItem("sparlio_creator_view_mode_v1", "user");
        } catch (_) {}
      });
    }

    if (!u || !u.token) {
      showGate(true);
      if ($("co-who")) $("co-who").textContent = "Not signed in";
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
        if ($("co-who")) $("co-who").textContent = u.email || "No creator access";
        return;
      }
      if ($("co-who")) {
        $("co-who").textContent = (data.name || "Creator") + " · " + (data.email || "");
      }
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
