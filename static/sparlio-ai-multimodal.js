/**
 * Shared multimodal controls for Rezept AI and Help AI
 * (attach / mic / TTS). Policy & routing live in Gemini /api/chat system prompts.
 */
(function (global) {
  "use strict";

  function isEn(lang) {
    var l = String(lang || "de").toLowerCase();
    return l === "en" || l.indexOf("en") === 0;
  }

  // Stubs kept for API compatibility — no client-side keyword intercepts
  function matchCreatorGuard() {
    return { tier: 0, reply: "" };
  }
  function resetCreatorSession() {}
  function isRecipeOffTopic() {
    return false;
  }
  function recipeRedirectReply(lang) {
    return {
      text: "",
      buttonLabel: isEn(lang)
        ? "Open Sparlio AI Hilfsdienst →"
        : "Sparlio AI Hilfsdienst öffnen →",
    };
  }
  function isUnsafeContent() {
    return false;
  }
  function unsafeReply() {
    return "";
  }

  function openSparlioHilfsdienst() {
    try {
      global.location.href = "/help.html#sparlio-ai-hilfsdienst";
    } catch (_) {
      global.location.assign("/help.html#sparlio-ai-hilfsdienst");
    }
  }

  function SpeechRec() {
    return global.SpeechRecognition || global.webkitSpeechRecognition || null;
  }

  var activeSpeakBtn = null;

  function clearSpeakUi() {
    if (activeSpeakBtn) {
      try {
        activeSpeakBtn.classList.remove("is-speaking");
        activeSpeakBtn.setAttribute("aria-pressed", "false");
      } catch (_) {}
      activeSpeakBtn = null;
    }
    try {
      document.querySelectorAll(".sai-bubble-speak.is-speaking").forEach(function (el) {
        el.classList.remove("is-speaking");
        el.setAttribute("aria-pressed", "false");
      });
    } catch (_) {}
  }

  function stopSpeak() {
    try {
      if (global.speechSynthesis) global.speechSynthesis.cancel();
    } catch (_) {}
    clearSpeakUi();
  }

  function speakText(text, lang, opts) {
    opts = opts || {};
    stopSpeak();
    var raw = String(text || "").trim();
    if (!raw || !global.speechSynthesis || !global.SpeechSynthesisUtterance) return false;
    var u = new global.SpeechSynthesisUtterance(raw);
    u.lang = isEn(lang) ? "en-US" : "de-DE";
    u.onend = function () {
      clearSpeakUi();
      if (typeof opts.onend === "function") opts.onend();
    };
    u.onerror = function () {
      clearSpeakUi();
    };
    if (opts.button) {
      activeSpeakBtn = opts.button;
      try {
        opts.button.classList.add("is-speaking");
        opts.button.setAttribute("aria-pressed", "true");
      } catch (_) {}
    }
    try {
      global.speechSynthesis.speak(u);
      return true;
    } catch (_) {
      clearSpeakUi();
      return false;
    }
  }

  function attachSpeakButton(bubble, text, langFn, opts) {
    if (!bubble) return;
    opts = opts || {};
    var existing = bubble.querySelector(".sai-bubble-speak");
    if (existing) existing.remove();
    var actions = bubble.querySelector(".sai-bubble-actions");
    if (actions) actions.remove();
    var wrap = document.createElement("div");
    wrap.className = "sai-bubble-actions";
    var wantCopy = opts.copy !== false;
    if (wantCopy) {
      var copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "sai-bubble-copy";
      var en = isEn(typeof langFn === "function" ? langFn() : langFn);
      var idle = en ? "Copy" : "Kopieren";
      var done = en ? "Copied" : "Kopiert";
      copyBtn.setAttribute("aria-label", idle);
      copyBtn.setAttribute("data-idle-label", idle);
      copyBtn.setAttribute("data-done-label", done);
      copyBtn.textContent = idle;
      copyBtn.addEventListener("click", function () {
        var polish = global.SparlioTesterPolish;
        var runner =
          polish && typeof polish.copyText === "function"
            ? polish.copyText(text)
            : Promise.resolve(false);
        Promise.resolve(runner).then(function (ok) {
          if (!ok) return;
          copyBtn.classList.add("is-copied");
          copyBtn.textContent = done;
          setTimeout(function () {
            copyBtn.classList.remove("is-copied");
            copyBtn.textContent = idle;
          }, 1400);
        });
      });
      wrap.appendChild(copyBtn);
    }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sai-bubble-speak";
    btn.setAttribute("aria-label", "Speak");
    btn.setAttribute("aria-pressed", "false");
    btn.textContent = "🔊";
    btn.addEventListener("click", function () {
      var lang = typeof langFn === "function" ? langFn() : langFn;
      if (btn.classList.contains("is-speaking")) {
        stopSpeak();
        return;
      }
      speakText(text, lang, { button: btn });
    });
    wrap.appendChild(btn);
    bubble.appendChild(wrap);
  }

  function mountControls(cfg) {
    cfg = cfg || {};
    var input = cfg.input;
    var fileInput = cfg.fileInput;
    var preview = cfg.preview;
    var attachBtn = cfg.attachBtn;
    var micBtn = cfg.micBtn;
    var speakBtn = cfg.speakBtn;
    var langFn = cfg.langFn || function () { return "de"; };
    var attachments = [];
    var recognition = null;
    var listening = false;

    function renderPreview() {
      if (!preview) return;
      preview.innerHTML = "";
      if (!attachments.length) {
        preview.classList.add("sai-hidden");
        return;
      }
      preview.classList.remove("sai-hidden");
      attachments.forEach(function (att, idx) {
        var chip = document.createElement("div");
        chip.className = "sai-attach-chip";
        chip.textContent = att.name || ("file-" + (idx + 1));
        var x = document.createElement("button");
        x.type = "button";
        x.className = "sai-attach-x";
        x.textContent = "×";
        x.addEventListener("click", function () {
          attachments.splice(idx, 1);
          renderPreview();
        });
        chip.appendChild(x);
        preview.appendChild(chip);
      });
    }

    function addFiles(fileList) {
      Array.prototype.forEach.call(fileList || [], function (file) {
        if (!file) return;
        attachments.push({
          name: file.name || "upload",
          type: file.type || "",
          file: file,
        });
      });
      renderPreview();
    }

    if (attachBtn && fileInput) {
      attachBtn.addEventListener("click", function () {
        fileInput.click();
      });
      fileInput.addEventListener("change", function () {
        addFiles(fileInput.files);
        try { fileInput.value = ""; } catch (_) {}
      });
    }

    function stopListening() {
      listening = false;
      if (micBtn) {
        micBtn.classList.remove("is-on");
        micBtn.setAttribute("aria-pressed", "false");
      }
      try {
        if (recognition) recognition.stop();
      } catch (_) {}
    }

    if (micBtn) {
      micBtn.addEventListener("click", function () {
        var SR = SpeechRec();
        if (!SR) return;
        if (listening) {
          stopListening();
          return;
        }
        recognition = new SR();
        recognition.lang = isEn(langFn()) ? "en-US" : "de-DE";
        recognition.interimResults = false;
        recognition.onresult = function (ev) {
          var text = "";
          try {
            text = (ev.results[0][0].transcript || "").trim();
          } catch (_) {}
          if (text && input) {
            input.value = (input.value ? input.value + " " : "") + text;
          }
        };
        recognition.onend = function () {
          stopListening();
        };
        recognition.onerror = function () {
          stopListening();
        };
        listening = true;
        micBtn.classList.add("is-on");
        micBtn.setAttribute("aria-pressed", "true");
        try {
          recognition.start();
        } catch (_) {
          stopListening();
        }
      });
    }

    if (speakBtn) {
      speakBtn.addEventListener("click", function () {
        // Last-reply speak is handled per bubble; this toggles stop
        if (speakBtn.classList.contains("is-speaking") || (global.speechSynthesis && global.speechSynthesis.speaking)) {
          stopSpeak();
          return;
        }
      });
    }

    return {
      getAttachments: function () {
        return attachments.slice();
      },
      takeAttachments: function () {
        var out = attachments.slice();
        attachments = [];
        renderPreview();
        return out;
      },
      clearAttachments: function () {
        attachments = [];
        renderPreview();
      },
      stopListening: stopListening,
      stopSpeak: stopSpeak,
      speakReply: function (text) {
        speakText(text, langFn(), { button: speakBtn || null });
      },
    };
  }

  async function enrichMessageWithAttachments(message, attachments, opts) {
    opts = opts || {};
    var lang = opts.lang || "de";
    var scanImages = opts.scanImages !== false;
    attachments = attachments || [];
    var notes = [];
    var scannedItems = [];

    for (var i = 0; i < attachments.length; i++) {
      var att = attachments[i];
      if (!att) continue;
      notes.push(att.name || "file");
      var isImage = String(att.type || "").indexOf("image/") === 0;
      if (scanImages && isImage && att.file) {
        try {
          var fd = new FormData();
          fd.append("file", att.file, att.name || "upload.jpg");
          fd.append("lang", lang);
          var apiFetch =
            global.SparlioApi && typeof global.SparlioApi.fetch === "function"
              ? global.SparlioApi.fetch.bind(global.SparlioApi)
              : fetch;
          var res = await apiFetch("/api/scan/image", { method: "POST", body: fd });
          if (res.ok) {
            var data = await res.json();
            var items = (data && data.items) || [];
            items.forEach(function (it) {
              var name = typeof it === "string" ? it : it && it.name;
              if (name) scannedItems.push(String(name).trim());
            });
          }
        } catch (_) {}
      }
    }

    var note = notes.length
      ? isEn(lang)
        ? "[User attached " + notes.join("; ") + "]"
        : "[Nutzer hat angehängt: " + notes.join("; ") + "]"
      : "";
    var scanNote = "";
    if (scannedItems.length) {
      scanNote = isEn(lang)
        ? "\n[Detected from photo: " + scannedItems.join(", ") + "]"
        : "\n[Aus Foto erkannt: " + scannedItems.join(", ") + "]";
    }
    var combined = [message, note + scanNote].filter(Boolean).join("\n").trim();
    return { message: combined, scannedItems: scannedItems, attachmentNote: note };
  }

  global.SparlioAiMulti = {
    matchCreatorGuard: matchCreatorGuard,
    resetCreatorSession: resetCreatorSession,
    isRecipeOffTopic: isRecipeOffTopic,
    recipeRedirectReply: recipeRedirectReply,
    openSparlioHilfsdienst: openSparlioHilfsdienst,
    isUnsafeContent: isUnsafeContent,
    unsafeReply: unsafeReply,
    attachSpeakButton: attachSpeakButton,
    mountControls: mountControls,
    enrichMessageWithAttachments: enrichMessageWithAttachments,
    speakText: speakText,
    stopSpeak: stopSpeak,
    isEn: isEn,
  };
})(typeof window !== "undefined" ? window : globalThis);
