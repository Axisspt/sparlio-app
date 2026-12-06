/**
 * sparlio. Hilfe & Kontakt — interactive sections
 * Uses SparlioHelpI18n for UI strings + AI preferred language.
 */
(function () {
  const SESSION_KEY = "sparlio_active_user_v1";
  const chatHistory = [];
  let greetingBubble = null;
  let helpAiMulti = null;

  function i18n() {
    return window.SparlioHelpI18n || null;
  }

  function t(key, vars) {
    const api = i18n();
    if (api && typeof api.t === "function") return api.t(key, vars);
    return key;
  }

  function apiFetch(path, options) {
    if (window.SparlioApi && typeof window.SparlioApi.fetch === "function") {
      return window.SparlioApi.fetch(path, options);
    }
    return fetch(path, options);
  }

  function helpLang() {
    if (window.SparlioI18n && typeof window.SparlioI18n.getLang === "function") {
      return window.SparlioI18n.getLang();
    }
    const api = i18n();
    if (api && typeof api.getLang === "function") return api.getLang();
    try {
      return (
        localStorage.getItem("sparlio_app_lang") ||
        localStorage.getItem("sparlio_help_lang") ||
        "de"
      );
    } catch (_) {
      return "de";
    }
  }

  function authHeaders(extra) {
    const headers = Object.assign({ "Content-Type": "application/json" }, extra || {});
    try {
      const u = JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
      if (u && u.token) {
        headers.Authorization = "Bearer " + u.token;
        headers["X-Sparlio-Token"] = u.token;
      }
    } catch (_) {}
    return headers;
  }

  function getSessionUser() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function $(id) {
    return document.getElementById(id);
  }

  function setAlert(el, msg, ok) {
    if (!el) return;
    if (!msg) {
      el.className = "hc-alert";
      el.textContent = "";
      return;
    }
    el.className = "hc-alert " + (ok ? "is-ok" : "is-err");
    el.textContent = msg;
  }

  function initFontToggle() {
    const btn = $("hc-font-toggle");
    if (!btn) return;
    const saved = localStorage.getItem("sparlio_about_large_text") === "1";
    if (saved) {
      document.documentElement.classList.add("large-text");
      btn.setAttribute("aria-pressed", "true");
    }
    btn.addEventListener("click", function () {
      const isLarge = document.documentElement.classList.toggle("large-text");
      btn.setAttribute("aria-pressed", String(isLarge));
      localStorage.setItem("sparlio_about_large_text", isLarge ? "1" : "0");
    });
  }

  function prefillContact() {
    const u = getSessionUser();
    if (!u) return;
    const name = $("hc-contact-name");
    const email = $("hc-contact-email");
    if (name && !name.value) name.value = u.name || "";
    if (email && !email.value) email.value = u.email || "";
  }

  function updateAuthUi() {
    const u = getSessionUser();
    const guest = $("hc-delete-guest");
    const authed = $("hc-delete-authed");
    if (guest) guest.style.display = u && u.token ? "none" : "block";
    if (authed) authed.style.display = u && u.token ? "block" : "none";
    const who = $("hc-delete-who");
    if (who && u) who.textContent = u.email || "";
  }

  async function submitContact(e) {
    e.preventDefault();
    const alert = $("hc-contact-alert");
    const btn = $("hc-contact-submit");
    const payload = {
      name: ($("hc-contact-name") || {}).value || "",
      email: ($("hc-contact-email") || {}).value || "",
      category: ($("hc-contact-category") || {}).value || t("cat.general"),
      message: ($("hc-contact-message") || {}).value || "",
      lang: helpLang(),
    };
    btn.disabled = true;
    setAlert(alert, "");
    try {
      const res = await apiFetch("/api/support/contact", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || t("contact.fail"));
      setAlert(alert, t("contact.ok", { id: data.ticket_id || "" }), true);
      if ($("hc-contact-message")) $("hc-contact-message").value = "";
      try {
        localStorage.setItem(
          "sparlio_open_inquiry_v1",
          JSON.stringify({
            id: data.ticket_id,
            email: (payload.email || "").toLowerCase(),
            at: Date.now(),
          })
        );
      } catch (_) {}
      refreshOpenInquiry();
      if (data.chat_url) {
        setAlert(
          alert,
          (t("contact.ok", { id: data.ticket_id || "" }) || "") +
            " — " +
            (t("inquiry.chatReady") || "Chat ist bereit."),
          true
        );
      }
    } catch (err) {
      setAlert(alert, err.message || t("err.generic"), false);
    } finally {
      btn.disabled = false;
    }
  }

  function claimEmail() {
    const u = getSessionUser();
    if (u && u.email) return String(u.email).toLowerCase();
    try {
      const c = JSON.parse(localStorage.getItem("sparlio_open_inquiry_v1") || "null");
      if (c && c.email) return String(c.email).toLowerCase();
    } catch (_) {}
    return (($("hc-contact-email") || {}).value || "").trim().toLowerCase();
  }

  async function refreshOpenInquiry() {
    const wrap = $("hc-open-inquiry");
    const meta = $("hc-open-inquiry-meta");
    const link = $("hc-open-inquiry-link");
    if (!wrap) return;
    let open = null;
    try {
      const email = claimEmail();
      const q = email ? "?email=" + encodeURIComponent(email) : "";
      const res = await apiFetch("/api/support/inquiries/open" + q, {
        headers: authHeaders(),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) open = data.open || null;
    } catch (_) {
      open = null;
    }
    // Guest fallback: localStorage ticket id
    if (!open) {
      try {
        const c = JSON.parse(localStorage.getItem("sparlio_open_inquiry_v1") || "null");
        if (c && c.id) {
          const q = c.email ? "?email=" + encodeURIComponent(c.email) : "";
          const res = await apiFetch("/api/support/inquiries/" + encodeURIComponent(c.id) + q, {
            headers: authHeaders(),
          });
          const data = await res.json().catch(() => ({}));
          if (res.ok && data.ticket && String(data.ticket.status || "open").toLowerCase() !== "closed") {
            open = data.ticket;
          } else if (res.ok && data.ticket && String(data.ticket.status).toLowerCase() === "closed") {
            localStorage.removeItem("sparlio_open_inquiry_v1");
          }
        }
      } catch (_) {}
    }
    if (!open || !open.id) {
      wrap.classList.add("hidden");
      return;
    }
    wrap.classList.remove("hidden");
    if (meta) {
      const unread =
        Number(open.unread_user || 0) > 0 ? " · Neue Antwort" : "";
      meta.textContent =
        (open.id || "") +
        " · " +
        (open.category || "") +
        unread +
        " · " +
        (open.status || "open");
    }
    if (link) link.href = open.chat_url || "/inquiry.html?id=" + encodeURIComponent(open.id);
  }

  function appendBubble(role, text) {
    const box = $("hc-chat-log");
    if (!box) return null;
    const div = document.createElement("div");
    div.className = "hc-bubble " + (role === "user" ? "user" : "bot");
    const body = document.createElement("div");
    body.className = "hc-bubble-text";
    body.textContent = text;
    div.appendChild(body);
    if (role !== "user" && window.SparlioAiMulti && typeof window.SparlioAiMulti.attachSpeakButton === "function") {
      window.SparlioAiMulti.attachSpeakButton(div, text, helpLang);
    }
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
  }

  function helpGreetingText() {
    const lang = helpLang();
    const en = window.SparlioAiMulti && window.SparlioAiMulti.isEn
      ? window.SparlioAiMulti.isEn(lang)
      : String(lang || "").toLowerCase().indexOf("en") === 0;
    const base = t("ai.greeting");
    const role = en
      ? " I'm Sparlio AI Hilfsdienst — full app help for lists, markets, smart basket splits, checkout, and account. (Cooking-only? Use Rezept AI on Home.)"
      : " Ich bin der Sparlio AI Hilfsdienst — volle App-Hilfe zu Listen, Märkten, Smart-Basket-Aufteilung, Checkout und Konto. (Nur Kochen? Nutze die Rezept AI auf Start.)";
    return (base || (en ? "Hi! How can I help?" : "Hi! Wie kann ich helfen?")) + role;
  }

  function openHilfsdienstSection() {
    const sec = $("sparlio-ai-hilfsdienst");
    if (!sec) return;
    try { sec.open = true; } catch (_) {}
    sec.setAttribute("open", "");
    try { sec.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (_) {
      sec.scrollIntoView();
    }
    const input = $("hc-chat-input");
    if (input) setTimeout(function () { input.focus(); }, 120);
  }

  function refreshGreeting() {
    const text = helpGreetingText();
    if (greetingBubble && greetingBubble.isConnected) {
      const body = greetingBubble.querySelector(".hc-bubble-text");
      if (body) body.textContent = text;
      else greetingBubble.textContent = text;
      if (window.SparlioAiMulti && typeof window.SparlioAiMulti.attachSpeakButton === "function") {
        const old = greetingBubble.querySelector(".sai-bubble-speak");
        if (old) old.remove();
        const actions = greetingBubble.querySelector(".sai-bubble-actions");
        if (actions) actions.remove();
        window.SparlioAiMulti.attachSpeakButton(greetingBubble, text, helpLang);
      }
      return;
    }
    greetingBubble = appendBubble("bot", text);
  }

  function mountHelpAiMulti() {
    if (helpAiMulti || !window.SparlioAiMulti || typeof window.SparlioAiMulti.mountControls !== "function") return;
    if (!$("hc-chat-attach")) return;
    helpAiMulti = window.SparlioAiMulti.mountControls({
      scope: "help",
      langFn: helpLang,
      input: $("hc-chat-input"),
      fileInput: $("hc-chat-file"),
      preview: $("hc-chat-attach-preview"),
      attachBtn: $("hc-chat-attach"),
      micBtn: $("hc-chat-mic"),
      speakBtn: $("hc-chat-speak"),
    });
  }

  async function sendChat(opts) {
    opts = opts || {};
    const input = $("hc-chat-input");
    const btn = $("hc-chat-send");
    if (!input || !btn || btn.disabled) return;

    let msg = opts.retryMessage || "";
    if (!opts.retryMessage) {
      const typed = (input.value || "").trim();
      const pendingAtts = helpAiMulti && typeof helpAiMulti.getAttachments === "function"
        ? helpAiMulti.getAttachments()
        : [];
      if (!typed && !(pendingAtts && pendingAtts.length)) return;

      const attachments = helpAiMulti && typeof helpAiMulti.takeAttachments === "function"
        ? helpAiMulti.takeAttachments()
        : [];
      msg = typed;
      if (window.SparlioAiMulti && attachments.length) {
        const enriched = await window.SparlioAiMulti.enrichMessageWithAttachments(typed, attachments, {
          lang: helpLang(),
          scanImages: true,
        });
        msg = enriched.message || typed;
      }
      if (!msg) {
        const en = String(helpLang() || "").toLowerCase().indexOf("en") === 0;
        msg = en
          ? "Please review my attachment and help me with Sparlio."
          : "Bitte schau dir meinen Anhang an und hilf mir mit Sparlio.";
      }

      const displayUser = typed || ("📎 " + attachments.map(function (a) { return a.name; }).join(", "));
      appendBubble("user", displayUser);
      chatHistory.push({ role: "user", content: msg });
      if (chatHistory.length > 32) chatHistory.splice(0, chatHistory.length - 32);
      input.value = "";
    } else {
      const last = chatHistory[chatHistory.length - 1];
      if (!last || last.role !== "user") {
        chatHistory.push({ role: "user", content: msg });
      }
    }

    btn.disabled = true;

    const pending = appendBubble(
      "bot",
      String(helpLang() || "").toLowerCase().indexOf("en") === 0
        ? "One moment — quick answer coming…"
        : "Einen Moment — kurze Antwort kommt…"
    );
    if (pending) pending.classList.add("hc-bubble-pending");

    try {
      const prior = chatHistory.slice(0, -1);
      const payload = {
        message: msg,
        history: prior.slice(Math.max(0, prior.length - 12)),
        lang: helpLang(),
        mode: "help",
      };
      const polish = window.SparlioTesterPolish;
      const timedFetch =
        polish && typeof polish.fetchWithTimeout === "function"
          ? (path, o) => polish.fetchWithTimeout(path, o, polish.chatTimeoutMs || 45000)
          : apiFetch;
      const res = await timedFetch("/api/chat", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || t("ai.fail"));
      const reply = data.reply || "";
      if (pending && pending.isConnected) {
        pending.classList.remove("hc-bubble-pending");
        pending.classList.remove("hc-bubble-error");
        pending.innerHTML = "";
        const body = document.createElement("div");
        body.className = "hc-bubble-text";
        body.textContent = reply;
        pending.appendChild(body);
        if (window.SparlioAiMulti && typeof window.SparlioAiMulti.attachSpeakButton === "function") {
          window.SparlioAiMulti.attachSpeakButton(pending, reply, helpLang);
        }
      } else {
        appendBubble("bot", reply);
      }
      chatHistory.push({ role: "assistant", content: reply });
      if (helpAiMulti) helpAiMulti.speakReply(reply);
    } catch (err) {
      const networkFail =
        !err ||
        err.code === "timeout" ||
        /timeout|network|failed to fetch|abort/i.test(String(err.message || err || ""));
      if (pending && pending.isConnected) {
        pending.classList.remove("hc-bubble-pending");
        pending.classList.add("hc-bubble-error");
        pending.innerHTML = "";
        const polish = window.SparlioTesterPolish;
        if (networkFail && polish && typeof polish.createErrorPanel === "function") {
          pending.appendChild(
            polish.createErrorPanel(function () {
              try {
                pending.remove();
              } catch (_) {}
              sendChat({ retryMessage: msg });
            })
          );
        } else {
          const body = document.createElement("div");
          body.className = "hc-bubble-text";
          body.textContent = (err && err.message) || t("err.generic");
          pending.appendChild(body);
        }
      } else {
        appendBubble("bot", (err && err.message) || t("err.generic"));
      }
    } finally {
      btn.disabled = false;
      input.focus();
    }
  }

  let selectedStars = 0;

  function wireStars() {
    const wrap = $("hc-stars");
    if (!wrap) return;
    wrap.querySelectorAll(".hc-star").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedStars = Number(btn.getAttribute("data-star") || 0);
        wrap.querySelectorAll(".hc-star").forEach((b) => {
          b.classList.toggle("is-on", Number(b.getAttribute("data-star")) <= selectedStars);
        });
      });
    });
  }

  async function submitRating(e) {
    e.preventDefault();
    const alert = $("hc-rating-alert");
    if (selectedStars < 1) {
      setAlert(alert, t("rating.needStars"), false);
      return;
    }
    const btn = $("hc-rating-submit");
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/support/rating", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          stars: selectedStars,
          comment: ($("hc-rating-comment") || {}).value || "",
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || t("rating.fail"));
      setAlert(alert, t("rating.ok"), true);
    } catch (err) {
      setAlert(alert, err.message || t("err.generic"), false);
    } finally {
      btn.disabled = false;
    }
  }

  function showDeleteStep(step) {
    ["hc-delete-step1", "hc-delete-step2", "hc-delete-step3"].forEach((id, i) => {
      const el = $(id);
      if (el) el.classList.toggle("is-on", i + 1 === step);
    });
  }

  async function submitExitSurvey() {
    const alert = $("hc-delete-alert");
    setAlert(alert, "");
    try {
      await apiFetch("/api/support/exit-survey", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          reason: ($("hc-exit-reason") || {}).value || "",
          improve: ($("hc-exit-improve") || {}).value || "",
        }),
      });
    } catch (_) {}
    showDeleteStep(2);
  }

  async function confirmDelete() {
    const alert = $("hc-delete-alert");
    const confirmText = ((($("hc-delete-confirm-text") || {}).value) || "").trim();
    const checked = ($("hc-delete-confirm-check") || {}).checked;
    if (!checked) {
      setAlert(alert, t("delete.needCheck"), false);
      return;
    }
    const btn = $("hc-delete-final");
    btn.disabled = true;
    setAlert(alert, "");
    try {
      const res = await apiFetch("/api/support/delete-account", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ confirm_text: confirmText, confirmed: true }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || t("delete.fail"));
      localStorage.removeItem(SESSION_KEY);
      showDeleteStep(3);
      updateAuthUi();
      setAlert($("hc-delete-done-alert"), t("delete.doneMsg"), true);
    } catch (err) {
      setAlert(alert, err.message || t("err.generic"), false);
    } finally {
      btn.disabled = false;
    }
  }

  let helpBooted = false;

  function bootHelpCenter() {
    if (helpBooted) return true;
    if (!$("hc-chat-log") && !$("hc-contact-form")) return false;
    helpBooted = true;

    initFontToggle();
    prefillContact();
    updateAuthUi();
    wireStars();
    refreshOpenInquiry();
    window.addEventListener("sparlio-auth-changed", refreshOpenInquiry);

    const contactForm = $("hc-contact-form");
    if (contactForm) contactForm.addEventListener("submit", submitContact);

    const chatSend = $("hc-chat-send");
    const chatInput = $("hc-chat-input");
    if (chatSend) chatSend.addEventListener("click", sendChat);
    if (chatInput) {
      chatInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendChat();
        }
      });
    }
    mountHelpAiMulti();

    // Wait a tick so help-i18n.js can boot (both deferred, i18n loads first in HTML)
    setTimeout(refreshGreeting, 0);
    if (String(location.hash || "").indexOf("sparlio-ai-hilfsdienst") >= 0) {
      setTimeout(openHilfsdienstSection, 30);
      setTimeout(openHilfsdienstSection, 200);
    }
    window.addEventListener("hashchange", function () {
      if (String(location.hash || "").indexOf("sparlio-ai-hilfsdienst") >= 0) {
        openHilfsdienstSection();
      }
    });
    const api = i18n();
    if (api && typeof api.onChange === "function") {
      api.onChange(function () {
        refreshGreeting();
      });
    }

    const ratingForm = $("hc-rating-form");
    if (ratingForm) ratingForm.addEventListener("submit", submitRating);

    const startDelete = $("hc-delete-start");
    if (startDelete) startDelete.addEventListener("click", () => showDeleteStep(1));
    const skipSurvey = $("hc-exit-skip");
    if (skipSurvey) skipSurvey.addEventListener("click", () => showDeleteStep(2));
    const sendSurvey = $("hc-exit-continue");
    if (sendSurvey) sendSurvey.addEventListener("click", submitExitSurvey);
    const finalDel = $("hc-delete-final");
    if (finalDel) finalDel.addEventListener("click", confirmDelete);
    return true;
  }

  window.SparlioHelpCenter = { boot: bootHelpCenter };
  window.SparlioHelpCenterBoot = bootHelpCenter;

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootHelpCenter);
  } else {
    bootHelpCenter();
  }
})();
