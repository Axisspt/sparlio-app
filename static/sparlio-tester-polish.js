/**
 * Tester polish — floating feedback + shared copy / timed fetch helpers.
 * Feedback modal: FAB + X only toggle; page URL + optional viewport screenshot on submit.
 */
(function (global) {
  "use strict";

  var CHAT_TIMEOUT_MS = 55000;
  var HTML2CANVAS_SRC =
    "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js";
  var MAX_SHOT_CHARS = 900000; // ~675KB binary after base64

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
      close: en ? "Close" : "Schließen",
      shot: en ? "Attach screenshot" : "Screenshot anhängen",
      capturing: en ? "Capturing page…" : "Seite wird erfasst…",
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

  function currentRouteName() {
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
      if (path.indexOf("impressum") >= 0) return "impressum";
      if (path.indexOf("datenschutz") >= 0) return "datenschutz";
      if (path.indexOf("nutzungsbedingungen") >= 0) return "nutzungsbedingungen";
      return path === "/" || path === "" ? "start" : path.replace(/^\//, "").replace(/\.html$/, "") || "app";
    } catch (_) {
      return "app";
    }
  }

  function currentPageUrl() {
    try {
      return String((global.location && location.href) || "");
    } catch (_) {
      return "";
    }
  }

  function loggedInEmail() {
    try {
      if (global.SparlioAuth && typeof global.SparlioAuth.getSession === "function") {
        var s = global.SparlioAuth.getSession();
        if (s && s.email) return String(s.email);
      }
    } catch (_) {}
    try {
      var raw =
        localStorage.getItem("sparlio_active_user_v1") ||
        localStorage.getItem("sparlio_session") ||
        "";
      if (!raw) return "";
      var u = JSON.parse(raw);
      return (u && u.email) || "";
    } catch (_) {
      return "";
    }
  }

  function loadHtml2Canvas() {
    if (global.html2canvas) return Promise.resolve(global.html2canvas);
    if (global.__spHtml2CanvasPromise) return global.__spHtml2CanvasPromise;
    global.__spHtml2CanvasPromise = new Promise(function (resolve, reject) {
      var s = document.createElement("script");
      s.src = HTML2CANVAS_SRC;
      s.async = true;
      s.onload = function () {
        if (global.html2canvas) resolve(global.html2canvas);
        else reject(new Error("html2canvas missing"));
      };
      s.onerror = function () {
        reject(new Error("html2canvas load failed"));
      };
      document.head.appendChild(s);
    });
    return global.__spHtml2CanvasPromise;
  }

  function captureViewportShot(rootEl) {
    return loadHtml2Canvas()
      .then(function (html2canvas) {
        var prevVis = rootEl ? rootEl.style.visibility : "";
        if (rootEl) rootEl.style.visibility = "hidden";
        return html2canvas(document.body, {
          scale: Math.min(1, 960 / Math.max(window.innerWidth || 960, 1)),
          useCORS: true,
          allowTaint: true,
          logging: false,
          backgroundColor: "#ffffff",
          width: window.innerWidth,
          height: window.innerHeight,
          windowWidth: window.innerWidth,
          windowHeight: window.innerHeight,
          x: window.scrollX || 0,
          y: window.scrollY || 0,
          scrollX: 0,
          scrollY: 0,
        }).then(function (canvas) {
          if (rootEl) rootEl.style.visibility = prevVis;
          var dataUrl = "";
          try {
            dataUrl = canvas.toDataURL("image/jpeg", 0.55);
          } catch (_) {
            try {
              dataUrl = canvas.toDataURL("image/png");
            } catch (_) {
              dataUrl = "";
            }
          }
          if (dataUrl && dataUrl.length > MAX_SHOT_CHARS) {
            try {
              dataUrl = canvas.toDataURL("image/jpeg", 0.35);
            } catch (_) {}
          }
          if (dataUrl && dataUrl.length > MAX_SHOT_CHARS) dataUrl = "";
          return dataUrl;
        });
      })
      .catch(function () {
        if (rootEl) rootEl.style.visibility = "";
        return "";
      });
  }

  function mountFeedback() {
    if (document.getElementById("sp-fb-root")) return;
    if (document.body && document.body.getAttribute("data-sp-no-feedback") === "1") return;

    var root = document.createElement("div");
    root.id = "sp-fb-root";
    root.className = "sp-fb-root";
    root.innerHTML =
      '<button type="button" class="sp-fb-fab" id="sp-fb-fab" aria-expanded="false" aria-controls="sp-fb-panel" title="Feedback">💬</button>' +
      '<div class="sp-fb-panel" id="sp-fb-panel" role="dialog" aria-modal="true" aria-labelledby="sp-fb-title" hidden>' +
      '<div class="sp-fb-head">' +
      '<div class="sp-fb-head-text">' +
      '<p class="sp-fb-title" id="sp-fb-title"></p>' +
      '<p class="sp-fb-sub" id="sp-fb-sub"></p>' +
      "</div>" +
      '<button type="button" class="sp-fb-close" id="sp-fb-close" aria-label="Close">×</button>' +
      "</div>" +
      '<div class="sp-fb-types" id="sp-fb-types" role="group"></div>' +
      '<textarea id="sp-fb-msg" maxlength="2000" rows="4"></textarea>' +
      '<div class="sp-fb-stars" id="sp-fb-stars" role="group" aria-label="Rating"></div>' +
      '<label class="sp-fb-shot"><input type="checkbox" id="sp-fb-shot" checked /> <span id="sp-fb-shot-label"></span></label>' +
      '<div class="sp-fb-actions">' +
      '<button type="button" class="sp-fb-send" id="sp-fb-send"></button>' +
      '<span class="sp-fb-status" id="sp-fb-status"></span>' +
      "</div></div>";
    document.body.appendChild(root);

    var fab = document.getElementById("sp-fb-fab");
    var panel = document.getElementById("sp-fb-panel");
    var closeBtn = document.getElementById("sp-fb-close");
    var typesEl = document.getElementById("sp-fb-types");
    var starsEl = document.getElementById("sp-fb-stars");
    var msgEl = document.getElementById("sp-fb-msg");
    var sendBtn = document.getElementById("sp-fb-send");
    var statusEl = document.getElementById("sp-fb-status");
    var shotCb = document.getElementById("sp-fb-shot");
    var shotLabel = document.getElementById("sp-fb-shot-label");
    var selectedType = "bug";
    var selectedStars = 4;
    var cachedShot = "";
    var capturing = false;
    var open = false;

    function syncTypeButtons() {
      var buttons = typesEl.querySelectorAll(".sp-fb-type");
      for (var i = 0; i < buttons.length; i++) {
        var b = buttons[i];
        b.classList.toggle("is-on", b.getAttribute("data-type") === selectedType);
      }
    }

    function syncStars() {
      var buttons = starsEl.querySelectorAll(".sp-fb-star");
      for (var i = 0; i < buttons.length; i++) {
        var n = Number(buttons[i].getAttribute("data-n") || 0);
        buttons[i].classList.toggle("is-on", n <= selectedStars);
      }
    }

    function buildControlsOnce() {
      typesEl.innerHTML = "";
      ["bug", "idea", "other"].forEach(function (key) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "sp-fb-type";
        b.setAttribute("data-type", key);
        b.textContent = t(key);
        b.addEventListener("click", function (ev) {
          ev.preventDefault();
          ev.stopPropagation();
          selectedType = key;
          syncTypeButtons();
        });
        typesEl.appendChild(b);
      });
      starsEl.innerHTML = "";
      for (var i = 1; i <= 5; i++) {
        (function (n) {
          var s = document.createElement("button");
          s.type = "button";
          s.className = "sp-fb-star";
          s.setAttribute("data-n", String(n));
          s.textContent = "★";
          s.setAttribute("aria-label", String(n));
          s.addEventListener("click", function (ev) {
            ev.preventDefault();
            ev.stopPropagation();
            selectedStars = n;
            syncStars();
          });
          starsEl.appendChild(s);
        })(i);
      }
      syncTypeButtons();
      syncStars();
    }

    function refreshCopy() {
      document.getElementById("sp-fb-title").textContent = t("title");
      document.getElementById("sp-fb-sub").textContent = t("sub");
      msgEl.placeholder = t("placeholder");
      sendBtn.textContent = t("send");
      fab.setAttribute("aria-label", t("fabLabel"));
      closeBtn.setAttribute("aria-label", t("close"));
      shotLabel.textContent = t("shot");
      var typeBtns = typesEl.querySelectorAll(".sp-fb-type");
      for (var i = 0; i < typeBtns.length; i++) {
        var key = typeBtns[i].getAttribute("data-type");
        typeBtns[i].textContent = t(key);
      }
    }

    buildControlsOnce();
    refreshCopy();

    function prefetchShot() {
      if (!shotCb.checked || capturing) return;
      capturing = true;
      captureViewportShot(root).then(function (dataUrl) {
        cachedShot = dataUrl || "";
        capturing = false;
      });
    }

    function setOpen(next) {
      open = !!next;
      panel.classList.toggle("is-open", open);
      if (open) panel.removeAttribute("hidden");
      else panel.setAttribute("hidden", "");
      fab.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        statusEl.textContent = "";
        statusEl.className = "sp-fb-status";
        cachedShot = "";
        prefetchShot();
        setTimeout(function () {
          try {
            msgEl.focus();
          } catch (_) {}
        }, 40);
      }
    }

    // Only FAB and X toggle the panel — never type/star/textarea/outside clicks.
    fab.addEventListener("click", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      setOpen(!open);
    });
    closeBtn.addEventListener("click", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      setOpen(false);
    });

    // Stop bubbling from panel interactions so nothing else can close it.
    panel.addEventListener("click", function (ev) {
      ev.stopPropagation();
    });
    panel.addEventListener("mousedown", function (ev) {
      ev.stopPropagation();
    });

    sendBtn.addEventListener("click", async function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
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
      var page = currentRouteName();
      var pageUrl = currentPageUrl();
      var email = loggedInEmail();
      var screenshot = "";
      if (shotCb.checked) {
        statusEl.textContent = t("capturing");
        if (cachedShot) {
          screenshot = cachedShot;
        } else {
          screenshot = (await captureViewportShot(root)) || "";
        }
      }
      try {
        var res = await apiFetch("/api/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: noteBody,
            rating: selectedStars,
            page: page,
            page_url: pageUrl,
            kind: typeLabel,
            user_email: email,
            screenshot: screenshot,
            honeypot: "",
            meta: {
              source: "fab",
              route: page,
              page_url: pageUrl,
              has_screenshot: !!screenshot,
            },
          }),
        });
        var data = await res.json().catch(function () {
          return {};
        });
        if (!res.ok) throw new Error(data.detail || "fail");
        try {
          await apiFetch("/api/support/rating", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              stars: selectedStars,
              comment: ("[" + typeLabel + " · " + page + "] " + noteBody).slice(0, 2000),
            }),
          });
        } catch (_) {}
        statusEl.textContent = t("ok");
        statusEl.className = "sp-fb-status is-ok";
        msgEl.value = "";
        cachedShot = "";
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
