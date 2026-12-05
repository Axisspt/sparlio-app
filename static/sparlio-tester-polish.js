/**
 * Tester polish — floating feedback + shared copy / timed fetch helpers.
 * Uses existing POST /api/support/rating (no AI manager / core route changes).
 */
(function (global) {
  "use strict";

  var CHAT_TIMEOUT_MS = 55000;

  function isEn() {
    try {
      var lang =
        (global.SparlioI18n && global.SparlioI18n.getLang && global.SparlioI18n.getLang()) ||
        (global.lang || document.documentElement.lang || "de");
      lang = String(lang || "de").toLowerCase();
      return lang === "en" || lang.indexOf("en") === 0;
    } catch (_) {
      return false;
    }
  }

  function t(key) {
    var en = isEn();
    var map = {
      fabLabel: en ? "Feedback" : "Feedback",
      title: en ? "Quick feedback" : "Kurzes Feedback",
      sub: en
        ? "Bug or idea for the Sparlio tester team — one tap."
        : "Bug oder Idee fürs Sparlio-Tester-Team — schnell geschickt.",
      bug: en ? "Bug" : "Bug",
      idea: en ? "Idea" : "Idee",
      other: en ? "Other" : "Sonstiges",
      placeholder: en
        ? "What broke or what would help?"
        : "Was kaputt ging oder was helfen würde?",
      send: en ? "Send" : "Senden",
      sending: en ? "Sending…" : "Senden…",
      ok: en ? "Thanks — saved." : "Danke — gespeichert.",
      needMsg: en ? "Please write a short note." : "Bitte kurz etwas schreiben.",
      fail: en ? "Could not send. Try again." : "Senden fehlgeschlagen. Nochmal versuchen.",
      copy: en ? "Copy" : "Kopieren",
      copied: en ? "Copied" : "Kopiert",
      errTitle: en ? "Connection hiccup" : "Verbindung unterbrochen",
      errBody: en
        ? "The request timed out or the network dropped. You can retry."
        : "Zeitüberschreitung oder Netzwerkproblem. Du kannst es erneut versuchen.",
      retry: en ? "Retry" : "Erneut versuchen",
    };
    return map[key] || key;
  }

  function apiFetch(path, options) {
    if (global.SparlioApi && typeof global.SparlioApi.fetch === "function") {
      return global.SparlioApi.fetch(path, options);
    }
    return fetch(path, options || {});
  }

  function fetchWithTimeout(path, options, timeoutMs) {
    var ms = Number(timeoutMs) > 0 ? Number(timeoutMs) : CHAT_TIMEOUT_MS;
    var opts = Object.assign({}, options || {});
    var ctrl = null;
    if (typeof AbortController !== "undefined") {
      ctrl = new AbortController();
      opts.signal = ctrl.signal;
    }
    var timer = null;
    var timedOut = false;
    if (ctrl) {
      timer = setTimeout(function () {
        timedOut = true;
        try {
          ctrl.abort();
        } catch (_) {}
      }, ms);
    }
    return apiFetch(path, opts)
      .then(function (res) {
        if (timer) clearTimeout(timer);
        return res;
      })
      .catch(function (err) {
        if (timer) clearTimeout(timer);
        if (timedOut) {
          var e = new Error("timeout");
          e.code = "timeout";
          throw e;
        }
        throw err;
      });
  }

  function copyText(text) {
    var raw = String(text || "").trim();
    if (!raw) return Promise.resolve(false);
    if (global.navigator && navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(raw).then(
        function () {
          return true;
        },
        function () {
          return fallbackCopy(raw);
        }
      );
    }
    return Promise.resolve(fallbackCopy(raw));
  }

  function fallbackCopy(raw) {
    try {
      var ta = document.createElement("textarea");
      ta.value = raw;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return !!ok;
    } catch (_) {
      return false;
    }
  }

  function bindCopyButton(btn, getText) {
    if (!btn || btn.__spCopyBound) return;
    btn.__spCopyBound = true;
    var idle = btn.getAttribute("data-idle-label") || t("copy");
    var done = btn.getAttribute("data-done-label") || t("copied");
    btn.textContent = idle;
    btn.addEventListener("click", function () {
      var text = typeof getText === "function" ? getText() : getText;
      copyText(text).then(function (ok) {
        if (!ok) return;
        btn.classList.add("is-copied");
        btn.textContent = done;
        setTimeout(function () {
          btn.classList.remove("is-copied");
          btn.textContent = idle;
        }, 1400);
      });
    });
  }

  function createErrorPanel(onRetry) {
    var wrap = document.createElement("div");
    wrap.className = "sp-ai-error";
    var title = document.createElement("div");
    title.className = "sp-ai-error-title";
    title.textContent = t("errTitle");
    var msg = document.createElement("p");
    msg.className = "sp-ai-error-msg";
    msg.textContent = t("errBody");
    var retry = document.createElement("button");
    retry.type = "button";
    retry.className = "sp-ai-retry";
    retry.textContent = t("retry");
    retry.addEventListener("click", function () {
      if (typeof onRetry === "function") onRetry();
    });
    wrap.appendChild(title);
    wrap.appendChild(msg);
    wrap.appendChild(retry);
    return wrap;
  }

  function currentPage() {
    try {
      var path = String((global.location && location.pathname) || "/");
      var tab = "";
      try {
        tab = new URLSearchParams(location.search || "").get("tab") || "";
      } catch (_) {}
      if (tab) return tab;
      if (path.indexOf("help") >= 0) return "help";
      if (path.indexOf("about") >= 0) return "about";
      if (path.indexOf("admin") >= 0) return "admin";
      return path === "/" ? "start" : path.replace(/^\//, "") || "app";
    } catch (_) {
      return "app";
    }
  }

  function mountFeedback() {
    if (document.getElementById("sp-fb-root")) return;
    if (document.body && document.body.getAttribute("data-sp-no-feedback") === "1") return;

    var root = document.createElement("div");
    root.id = "sp-fb-root";
    root.className = "sp-fb-root";
    root.innerHTML =
      '<button type="button" class="sp-fb-fab" id="sp-fb-fab" aria-expanded="false" aria-controls="sp-fb-panel" title="Feedback">💬</button>' +
      '<div class="sp-fb-panel" id="sp-fb-panel" role="dialog" aria-label="Feedback">' +
      '<p class="sp-fb-title" id="sp-fb-title"></p>' +
      '<p class="sp-fb-sub" id="sp-fb-sub"></p>' +
      '<div class="sp-fb-types" id="sp-fb-types"></div>' +
      '<textarea id="sp-fb-msg" maxlength="2000" rows="4"></textarea>' +
      '<div class="sp-fb-stars" id="sp-fb-stars" aria-label="Rating"></div>' +
      '<div class="sp-fb-actions">' +
      '<button type="button" class="sp-fb-send" id="sp-fb-send"></button>' +
      '<span class="sp-fb-status" id="sp-fb-status"></span>' +
      "</div></div>";
    document.body.appendChild(root);

    var fab = document.getElementById("sp-fb-fab");
    var panel = document.getElementById("sp-fb-panel");
    var typesEl = document.getElementById("sp-fb-types");
    var starsEl = document.getElementById("sp-fb-stars");
    var msgEl = document.getElementById("sp-fb-msg");
    var sendBtn = document.getElementById("sp-fb-send");
    var statusEl = document.getElementById("sp-fb-status");
    var selectedType = "bug";
    var selectedStars = 4;

    function refreshCopy() {
      document.getElementById("sp-fb-title").textContent = t("title");
      document.getElementById("sp-fb-sub").textContent = t("sub");
      msgEl.placeholder = t("placeholder");
      sendBtn.textContent = t("send");
      fab.setAttribute("aria-label", t("fabLabel"));
      typesEl.innerHTML = "";
      ["bug", "idea", "other"].forEach(function (key) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "sp-fb-type" + (selectedType === key ? " is-on" : "");
        b.textContent = t(key);
        b.addEventListener("click", function () {
          selectedType = key;
          refreshCopy();
        });
        typesEl.appendChild(b);
      });
      starsEl.innerHTML = "";
      for (var i = 1; i <= 5; i++) {
        (function (n) {
          var s = document.createElement("button");
          s.type = "button";
          s.className = "sp-fb-star" + (n <= selectedStars ? " is-on" : "");
          s.textContent = "★";
          s.setAttribute("aria-label", String(n));
          s.addEventListener("click", function () {
            selectedStars = n;
            refreshCopy();
          });
          starsEl.appendChild(s);
        })(i);
      }
    }
    refreshCopy();

    function setOpen(open) {
      panel.classList.toggle("is-open", !!open);
      fab.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        statusEl.textContent = "";
        statusEl.className = "sp-fb-status";
        setTimeout(function () {
          try {
            msgEl.focus();
          } catch (_) {}
        }, 40);
      }
    }

    fab.addEventListener("click", function () {
      setOpen(!panel.classList.contains("is-open"));
    });

    document.addEventListener("click", function (ev) {
      if (!panel.classList.contains("is-open")) return;
      if (root.contains(ev.target)) return;
      setOpen(false);
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && panel.classList.contains("is-open")) setOpen(false);
    });

    sendBtn.addEventListener("click", async function () {
      var note = (msgEl.value || "").trim();
      if (!note) {
        statusEl.textContent = t("needMsg");
        statusEl.className = "sp-fb-status is-err";
        return;
      }
      sendBtn.disabled = true;
      sendBtn.textContent = t("sending");
      statusEl.textContent = "";
      statusEl.className = "sp-fb-status";
      var typeLabel = selectedType === "idea" ? "idea" : selectedType === "other" ? "other" : "bug";
      var noteBody = note.slice(0, 3900);
      try {
        // Primary: public admin_store feedback (visible in /admin)
        var res = await apiFetch("/api/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: noteBody,
            rating: selectedStars,
            page: currentPage(),
            kind: typeLabel,
            honeypot: "",
            meta: { source: "fab" },
          }),
        });
        var data = await res.json().catch(function () {
          return {};
        });
        if (!res.ok) throw new Error(data.detail || "fail");
        // Best-effort dual-write into legacy support ratings (unchanged path)
        try {
          await apiFetch("/api/support/rating", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              stars: selectedStars,
              comment: ("[" + typeLabel + " · " + currentPage() + "] " + noteBody).slice(0, 2000),
            }),
          });
        } catch (_) {}
        statusEl.textContent = t("ok");
        statusEl.className = "sp-fb-status is-ok";
        msgEl.value = "";
        setTimeout(function () {
          setOpen(false);
        }, 900);
      } catch (_) {
        statusEl.textContent = t("fail");
        statusEl.className = "sp-fb-status is-err";
      } finally {
        sendBtn.disabled = false;
        sendBtn.textContent = t("send");
      }
    });

    try {
      global.addEventListener("sparlio:lang", refreshCopy);
    } catch (_) {}
  }

  function boot() {
    mountFeedback();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  global.SparlioTesterPolish = {
    copyText: copyText,
    bindCopyButton: bindCopyButton,
    fetchWithTimeout: fetchWithTimeout,
    createErrorPanel: createErrorPanel,
    chatTimeoutMs: CHAT_TIMEOUT_MS,
    t: t,
    mountFeedback: mountFeedback,
  };
})(typeof window !== "undefined" ? window : globalThis);
