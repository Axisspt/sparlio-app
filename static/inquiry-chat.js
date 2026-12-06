(function () {
  "use strict";

  var SESSION_KEY = "sparlio_active_user_v1";
  var CLAIM_KEY = "sparlio_open_inquiry_v1";
  var ticketId = "";
  var claimEmail = "";
  var pollTimer = null;

  function $(id) {
    return document.getElementById(id);
  }

  function session() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function savedClaim() {
    try {
      return JSON.parse(localStorage.getItem(CLAIM_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function saveClaim(id, email) {
    try {
      localStorage.setItem(
        CLAIM_KEY,
        JSON.stringify({ id: id, email: (email || "").toLowerCase(), at: Date.now() })
      );
    } catch (_) {}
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

  function qsId() {
    try {
      return new URLSearchParams(location.search || "").get("id") || "";
    } catch (_) {
      return "";
    }
  }

  function fmtTime(iso) {
    try {
      return new Date(iso).toLocaleString();
    } catch (_) {
      return "";
    }
  }

  function renderMessages(ticket) {
    var box = $("iq-thread");
    box.innerHTML = "";
    (ticket.messages || []).forEach(function (m) {
      var div = document.createElement("div");
      var sender = (m.sender || "user").toLowerCase();
      div.className =
        "iq-bubble " +
        (sender === "staff" ? "staff" : sender === "system" ? "system" : "user");
      div.textContent = m.body || "";
      var when = document.createElement("span");
      when.className = "when";
      when.textContent =
        (sender === "staff" ? "Support" : sender === "system" ? "System" : "Du") +
        " · " +
        fmtTime(m.created_at);
      div.appendChild(when);
      box.appendChild(div);
    });
    box.scrollTop = box.scrollHeight;
  }

  function paintTicket(ticket) {
    $("iq-title").textContent = ticket.id || "Anfrage";
    $("iq-meta").textContent =
      (ticket.category || "") +
      " · " +
      (ticket.status || "open") +
      (ticket.email ? " · " + ticket.email : "");
    renderMessages(ticket);
    var closed = String(ticket.status || "").toLowerCase() === "closed";
    $("iq-form").classList.toggle("hidden", closed);
    $("iq-close").disabled = closed;
    var unread = intOr(ticket.unread_user, 0) > 0;
    $("iq-status").textContent = closed
      ? "Diese Anfrage ist geschlossen."
      : unread
        ? "Neue Antwort vom Support — unten im Chat."
        : "Offen — Support antwortet hier im Chat (Live).";
  }

  function intOr(v, d) {
    var n = parseInt(v, 10);
    return isNaN(n) ? d : n;
  }

  async function loadTicket() {
    var url =
      "/api/support/inquiries/" +
      encodeURIComponent(ticketId) +
      (claimEmail ? "?email=" + encodeURIComponent(claimEmail) : "");
    var res = await fetch(url, { credentials: "same-origin", headers: authHeaders() });
    var data = await res.json().catch(function () {
      return {};
    });
    if (res.status === 403) {
      $("iq-gate").classList.remove("hidden");
      $("iq-form").classList.add("hidden");
      return null;
    }
    if (!res.ok) throw new Error(data.detail || res.statusText);
    $("iq-gate").classList.add("hidden");
    paintTicket(data.ticket);
    return data.ticket;
  }

  async function sendMsg(ev) {
    if (ev) ev.preventDefault();
    var text = ($("iq-input").value || "").trim();
    if (!text) return;
    $("iq-send").disabled = true;
    try {
      var res = await fetch(
        "/api/support/inquiries/" + encodeURIComponent(ticketId) + "/messages",
        {
          method: "POST",
          credentials: "same-origin",
          headers: authHeaders(),
          body: JSON.stringify({ body: text, email: claimEmail }),
        }
      );
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      $("iq-input").value = "";
      paintTicket(data.ticket);
    } catch (e) {
      $("iq-status").textContent = e.message || String(e);
    } finally {
      $("iq-send").disabled = false;
    }
  }

  async function closeTicket() {
    if (!confirm("Anfrage schließen?")) return;
    try {
      var res = await fetch(
        "/api/support/inquiries/" + encodeURIComponent(ticketId) + "/close",
        {
          method: "POST",
          credentials: "same-origin",
          headers: authHeaders(),
          body: JSON.stringify({ email: claimEmail }),
        }
      );
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok) throw new Error(data.detail || res.statusText);
      paintTicket(data.ticket);
      try {
        localStorage.removeItem(CLAIM_KEY);
      } catch (_) {}
    } catch (e) {
      $("iq-status").textContent = e.message || String(e);
    }
  }

  function startPoll() {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(function () {
      loadTicket().catch(function () {});
    }, 4000);
  }

  async function boot() {
    ticketId = qsId();
    if (!ticketId) {
      $("iq-status").textContent = "Keine Ticket-ID in der URL.";
      return;
    }
    var u = session();
    var claim = savedClaim();
    if (claim && claim.id === ticketId && claim.email) claimEmail = claim.email;
    if (u && u.email) claimEmail = claimEmail || u.email;

    $("iq-form").addEventListener("submit", sendMsg);
    $("iq-close").addEventListener("click", closeTicket);
    $("iq-claim-btn").addEventListener("click", async function () {
      claimEmail = ($("iq-email-claim").value || "").trim().toLowerCase();
      $("iq-gate-err").textContent = "";
      try {
        var t = await loadTicket();
        if (t) {
          saveClaim(ticketId, claimEmail);
          $("iq-form").classList.remove("hidden");
          startPoll();
        } else {
          $("iq-gate-err").textContent = "E-Mail stimmt nicht oder kein Zugriff.";
        }
      } catch (e) {
        $("iq-gate-err").textContent = e.message || String(e);
      }
    });

    try {
      var t = await loadTicket();
      if (t) {
        if (claimEmail) saveClaim(ticketId, claimEmail);
        $("iq-form").classList.remove("hidden");
        startPoll();
      } else if ($("iq-email-claim") && claimEmail) {
        $("iq-email-claim").value = claimEmail;
      }
    } catch (e) {
      $("iq-status").textContent = e.message || String(e);
      $("iq-gate").classList.remove("hidden");
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
