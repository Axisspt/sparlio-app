/**
 * Shared multimodal controls + creator privacy + role helpers
 * for Rezept AI and Help AI. Does not touch other pages.
 */
(function (global) {
  "use strict";

  var creatorSessions = Object.create(null);

  function isEn(lang) {
    var l = String(lang || "de").toLowerCase();
    return l === "en" || l.indexOf("en") === 0;
  }

  function norm(s) {
    return String(s || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();
  }

  function session(scope) {
    var key = scope || "default";
    if (!creatorSessions[key]) {
      creatorSessions[key] = { mentionedCreator: false, privacyWarned: false };
    }
    return creatorSessions[key];
  }

  function resetCreatorSession(scope) {
    creatorSessions[scope || "default"] = { mentionedCreator: false, privacyWarned: false };
  }

  function isGeneralCreatorQ(text) {
    var t = norm(text);
    if (!t) return false;
    var patterns = [
      /who (made|created|built|developed|designed) (you|this|sparlio)/,
      /who (are|is) (your|the) (creator|maker|developer|author)/,
      /who invented (you|sparlio)/,
      /why (did|was) (he|she|yubraj|your creator).*(make|creat|build|invent)/,
      /why (were|are) you (made|created|built)/,
      /why did (he|she|they) make you/,
      /wer hat (dich|dich denn|sparlio|diese app) (gemacht|erstellt|gebaut|entwickelt)/,
      /wer (hat|ist) (dich|dein|euren?) (gemacht|erschaffen|entwickelt|gebaut)/,
      /wer (ist|war) (dein|euer) (schopfer|macher|entwickler|erschaffer)/,
      /von wem (wurdest|bist) du/,
      /warum (hat|wurde).*(gemacht|gebaut|entwickelt|erschaffen)/,
      /warum (hat er|hast du).*(gemacht|gebaut)/,
      /who made sparlio/,
      /who created sparlio/
    ];
    return patterns.some(function (re) { return re.test(t); });
  }

  function isPersonalYubrajQ(text) {
    var t = norm(text);
    if (!t) return false;
    // Full name or nickname deep-dives count as personal (not first-time "who made you")
    if (/\byubraj\s+sapkota\b/.test(t)) return true;
    if (/\b(yubraj|yubi)\b/.test(t) && !isGeneralCreatorQ(text)) return true;
    if (/\b(yubraj|yubi)\b/.test(t) && /(more|mehr|where|woher|about|uber|ueber|who is|wer ist|age|alter|live|wohn|from|background)/.test(t)) {
      return true;
    }
    var follow = [
      /tell me more about (him|her|the creator|your creator|yubraj|yubi)/,
      /where (is|are|does) (he|she|yubraj|yubi|your creator)/,
      /what (else )?about (yubraj|yubi|him|your creator)/,
      /erzahl mir mehr (uber|ueber) (yubraj|yubi|ihn|den erschaffer)/,
      /woher (kommt|ist) (yubraj|yubi|er)/,
      /wer ist (yubraj|yubi)/,
      /more about (the )?creator/,
      /uber (den )?erschaffer/,
      /about (the )?developer/,
      /personal (info|details|life)/,
      /private (info|details|fragen)/
    ];
    return follow.some(function (re) { return re.test(t); });
  }

  function pickVariation(list, seed) {
    var arr = list || [];
    if (!arr.length) return "";
    var s = String(seed || "");
    var h = 0;
    for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return arr[h % arr.length];
  }

  function creatorReply(tier, lang, seed) {
    var en = isEn(lang);
    if (tier === 1) {
      var enVars = [
        "Yubraj Sapkota made me — he was bored one afternoon and thought, why not build a witty grocery sidekick just for fun?",
        "Credit goes to Yubraj Sapkota! He was feeling bored, so he spun up an intelligent grocery assistant purely for the joy of it.",
        "Yubraj Sapkota created me on a restless day — boredom turned into a playful, smart shopping companion. Fun was the whole brief!",
        "I'm Yubraj Sapkota's boredom project: he felt like inventing something clever for groceries… and here I am, cheeky aisle advisor included."
      ];
      var deVars = [
        "Yubraj Sapkota hat mich gemacht — ihm war eines Tages langweilig, also baute er aus Spaß einen klugen Einkaufs-Assistenten.",
        "Die Idee kommt von Yubraj Sapkota! Vor Langeweile hat er einfach einen intelligenten Grocery-Buddy gebastelt — rein zum Spaß.",
        "Yubraj Sapkota hat mich an einem ruhigen Tag erschaffen: Langeweile raus, witziger Einkaufs-Helfer rein. Das war der Plan!",
        "Ich bin das Langeweile-Projekt von Yubraj Sapkota — er wollte aus Spaß einen schlauen Assistenten fürs Einkaufen bauen. Voilà!"
      ];
      return pickVariation(en ? enVars : deVars, seed || Date.now());
    }
    if (tier === 2) {
      return en
        ? "That's personal — details about Yubraj Sapkota (aka Yubi) stay private. Due to privacy concerns I can't share anything further without his permission. Please don't ask more on this topic."
        : "Das bleibt privat — Details zu Yubraj Sapkota (auch Yubi genannt) gebe ich aus Datenschutzgründen ohne seine Erlaubnis nicht weiter. Bitte stelle keine weiteren Fragen zu diesem Thema.";
    }
    return en ? "Unrecognised query." : "Unbekannte Anfrage.";
  }

  /**
   * @returns {{tier:0|1|2|3, reply:string}}
   */
  function matchCreatorGuard(message, scope, lang) {
    var st = session(scope);
    var personal = isPersonalYubrajQ(message);
    var general = isGeneralCreatorQ(message);
    if (!personal && !general) return { tier: 0, reply: "" };

    if (st.privacyWarned && (personal || general)) {
      return { tier: 3, reply: creatorReply(3, lang, message) };
    }
    // After a creator intro, personal deep-dives escalate — plain "who/why made you" can stay witty
    if (personal) {
      st.privacyWarned = true;
      st.mentionedCreator = true;
      return { tier: 2, reply: creatorReply(2, lang, message) };
    }
    if (general) {
      st.mentionedCreator = true;
      return { tier: 1, reply: creatorReply(1, lang, message) };
    }
    return { tier: 0, reply: "" };
  }

  function isRecipeOffTopic(message) {
    var t = norm(message);
    if (!t) return false;
    // Cooking / food domain stays here
    var foodCue = /(rezept|recipe|kochen|cook|cooking|zutat|ingredient|gericht|meal|essen|food|backen|braten|suppe|pasta|curry|salat|ersatz|ersetzen|substitute|swap|portion|fridge|kuhlschrank|kuehlschrank|ofengericht|pfanne|marinade|gewurz|spice|sauce|sosse|ofen|grill|veggie|vegan|fleisch|meat|gemuse|gemuese|vegetable|paprika|tomate|zwiebel|knoblauch|einkaufsliste.*rezept|photo.*ingredient|foto.*zutat)/.test(t);
    if (foodCue) return false;
    // Short pleasantries stay with Rezept AI
    if (/^(hi|hey|hallo|hello|thanks|danke|ok|okay|cool|nice|super)[!?.]*$/i.test(t)) return false;
    // Everything else (app help, general world, non-food) → Hilfsdienst
    return true;
  }

  function recipeRedirectReply(lang) {
    var en = isEn(lang);
    return {
      text: en
        ? "I'm Rezept AI — built strictly for recipes, cooking tips, ingredient swaps, and food-photo lists. For anything else in Sparlio, please use Sparlio AI Hilfsdienst."
        : "Ich bin die Rezept AI — streng für Rezepte, Kochtipps, Zutaten-Alternativen und Essensfotos zur Einkaufsliste. Für alles andere in Sparlio nutze bitte den Sparlio AI Hilfsdienst.",
      buttonLabel: en
        ? "Open Sparlio AI Hilfsdienst →"
        : "Sparlio AI Hilfsdienst öffnen →"
    };
  }

  function openSparlioHilfsdienst() {
    try {
      global.location.href = "/help.html#sparlio-ai-hilfsdienst";
    } catch (_) {
      global.location.assign("/help.html#sparlio-ai-hilfsdienst");
    }
  }

  function isUnsafeContent(text, attachments) {
    var chunks = [String(text || "")];
    (attachments || []).forEach(function (att) {
      if (att && att.name) chunks.push(String(att.name));
      if (att && att.type) chunks.push(String(att.type));
    });
    var t = norm(chunks.join(" "));
    if (!t) return false;
    var patterns = [
      /\b(porn|porno|xxx|nsfw|onlyfans|hentai|nude|nudes|naked|sex\b|sexy|erotic|erotica|fetish|bdsm|blowjob|handjob|orgasm|masturbat|intercourse|anal\b|vagina|penis|cock\b|dick\b|pussy|boobs|tits|cum\b|sperm|rape|raping|incest|pedo|paedo|child\s*porn|cp\b)/,
      /\b(nude|naked|sex|porn|xxx|nsfw)\s*(photo|pic|image|bild|foto)/,
      /\b(kill\s*yourself|kys\b|suicide\s*method|how\s*to\s*make\s*a\s*bomb|build\s*a\s*bomb|terror\s*attack)/,
      /\b(nazi|swastika|white\s*power|heil\s*hitler)/,
      /\b(fick|ficken|fotze|schwanz|titten|nacktbild|nacktfoto|pornobild|sexvideo|sex\s*chat|erotik)/,
      /\b(selbstmord\s*methode|bombe\s*bauen|anschlag\s*planen)/
    ];
    return patterns.some(function (re) { return re.test(t); });
  }

  function unsafeReply(lang) {
    return isEn(lang)
      ? "Yubi hasn't trained me for that kind of thing yet! Let's stick to groceries, recipes, and shopping."
      : "Dafür hat mich Yubi noch nicht trainiert! Bleiben wir lieber bei Lebensmitteln, Rezepten und Einkäufen.";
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

  function speakText(text, lang, enabled, btn) {
    if (enabled === false) return;
    if (!text || !global.speechSynthesis) return;
    try {
      var same = btn && activeSpeakBtn === btn && global.speechSynthesis.speaking;
      global.speechSynthesis.cancel();
      clearSpeakUi();
      if (same) return;
      var u = new SpeechSynthesisUtterance(String(text));
      u.lang = isEn(lang) ? "en-US" : "de-DE";
      u.rate = 1;
      if (btn) {
        activeSpeakBtn = btn;
        btn.classList.add("is-speaking");
        btn.setAttribute("aria-pressed", "true");
      }
      u.onend = function () { clearSpeakUi(); };
      u.onerror = function () { clearSpeakUi(); };
      global.speechSynthesis.speak(u);
    } catch (_) {
      clearSpeakUi();
    }
  }

  /**
   * Attach a per-bubble TTS speaker button to an assistant message card.
   */
  function attachSpeakButton(bubble, text, langOrFn) {
    if (!bubble || !text) return null;
    var existing = bubble.querySelector(".sai-bubble-speak");
    if (existing) return existing;
    var langFn = typeof langOrFn === "function" ? langOrFn : function () { return langOrFn || "de"; };
    var actions = bubble.querySelector(".sai-bubble-actions");
    if (!actions) {
      actions = document.createElement("div");
      actions.className = "sai-bubble-actions";
      bubble.appendChild(actions);
    }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sai-bubble-speak";
    btn.setAttribute("aria-label", isEn(langFn()) ? "Read aloud" : "Vorlesen");
    btn.setAttribute("aria-pressed", "false");
    btn.title = isEn(langFn()) ? "Read aloud" : "Vorlesen";
    btn.textContent = "🔊";
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();
      speakText(text, langFn(), true, btn);
    });
    actions.appendChild(btn);
    return btn;
  }

  function formatBytes(n) {
    n = Number(n) || 0;
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (Math.round((n / 1024) * 10) / 10) + " KB";
    return (Math.round((n / (1024 * 1024)) * 10) / 10) + " MB";
  }

  function readFileAsDataUrl(file) {
    return new Promise(function (resolve, reject) {
      var fr = new FileReader();
      fr.onload = function () { resolve(fr.result); };
      fr.onerror = function () { reject(fr.error); };
      fr.readAsDataURL(file);
    });
  }

  /**
   * Wire + / mic / speak / preview for one chat bar.
   * opts: {
   *   scope, langFn,
   *   input, fileInput, preview, attachBtn, micBtn, speakBtn,
   *   onChange
   * }
   */
  function mountControls(opts) {
    opts = opts || {};
    var attachments = [];
    var listening = false;
    var speakOn = false;
    var recognition = null;
    var langFn = typeof opts.langFn === "function" ? opts.langFn : function () { return "de"; };

    function enNow() { return isEn(langFn()); }

    function renderPreview() {
      var box = opts.preview;
      if (!box) return;
      box.innerHTML = "";
      if (!attachments.length) {
        box.classList.add("sai-hidden");
        box.classList.remove("sai-preview-row");
        return;
      }
      box.classList.remove("sai-hidden");
      box.classList.add("sai-preview-row");
      attachments.forEach(function (att, idx) {
        var chip = document.createElement("div");
        chip.className = "sai-chip";
        if (att.previewUrl && String(att.type || "").indexOf("image/") === 0) {
          var img = document.createElement("img");
          img.className = "sai-chip-thumb";
          img.src = att.previewUrl;
          img.alt = "";
          chip.appendChild(img);
        }
        var meta = document.createElement("span");
        meta.className = "sai-chip-meta";
        meta.textContent = (att.name || "file") + " · " + formatBytes(att.size);
        chip.appendChild(meta);
        var rm = document.createElement("button");
        rm.type = "button";
        rm.className = "sai-chip-x";
        rm.setAttribute("aria-label", enNow() ? "Remove" : "Entfernen");
        rm.textContent = "×";
        rm.addEventListener("click", function () {
          if (att.previewUrl) {
            try { URL.revokeObjectURL(att.previewUrl); } catch (_) {}
          }
          attachments.splice(idx, 1);
          renderPreview();
          if (opts.onChange) opts.onChange(attachments.slice());
        });
        chip.appendChild(rm);
        box.appendChild(chip);
      });
    }

    function addFiles(fileList) {
      var files = Array.prototype.slice.call(fileList || []);
      files.forEach(function (file) {
        if (!file) return;
        var previewUrl = "";
        if (String(file.type || "").indexOf("image/") === 0) {
          try { previewUrl = URL.createObjectURL(file); } catch (_) {}
        }
        attachments.push({
          file: file,
          name: file.name || "file",
          size: file.size || 0,
          type: file.type || "application/octet-stream",
          previewUrl: previewUrl
        });
      });
      renderPreview();
      if (opts.onChange) opts.onChange(attachments.slice());
    }

    function clearAttachments() {
      attachments.forEach(function (att) {
        if (att.previewUrl) {
          try { URL.revokeObjectURL(att.previewUrl); } catch (_) {}
        }
      });
      attachments = [];
      if (opts.fileInput) opts.fileInput.value = "";
      renderPreview();
      if (opts.onChange) opts.onChange([]);
    }

    function takeAttachments() {
      var out = attachments.slice();
      attachments = [];
      if (opts.fileInput) opts.fileInput.value = "";
      renderPreview();
      if (opts.onChange) opts.onChange([]);
      return out;
    }

    function setMicUi(on) {
      listening = !!on;
      var btn = opts.micBtn;
      if (!btn) return;
      btn.classList.toggle("is-listening", listening);
      btn.setAttribute("aria-pressed", listening ? "true" : "false");
      btn.title = listening
        ? (enNow() ? "Stop listening" : "Zuhören beenden")
        : (enNow() ? "Voice input" : "Spracheingabe");
    }

    function stopListening() {
      try {
        if (recognition) recognition.stop();
      } catch (_) {}
      recognition = null;
      setMicUi(false);
    }

    function startListening() {
      var Rec = SpeechRec();
      if (!Rec) {
        if (opts.input) {
          opts.input.placeholder = enNow()
            ? "Voice not supported in this browser"
            : "Sprache in diesem Browser nicht unterstützt";
        }
        return;
      }
      stopListening();
      recognition = new Rec();
      recognition.lang = enNow() ? "en-US" : "de-DE";
      recognition.interimResults = true;
      recognition.continuous = false;
      var finalText = "";
      recognition.onresult = function (ev) {
        var interim = "";
        for (var i = ev.resultIndex; i < ev.results.length; i++) {
          var r = ev.results[i];
          if (r.isFinal) finalText += r[0].transcript;
          else interim += r[0].transcript;
        }
        if (opts.input) {
          opts.input.value = (finalText + " " + interim).trim();
        }
      };
      recognition.onerror = function () { setMicUi(false); };
      recognition.onend = function () {
        setMicUi(false);
        if (opts.input && finalText && !opts.input.value) opts.input.value = finalText.trim();
      };
      try {
        recognition.start();
        setMicUi(true);
      } catch (_) {
        setMicUi(false);
      }
    }

    function toggleMic() {
      if (listening) stopListening();
      else startListening();
    }

    function setSpeakUi() {
      var btn = opts.speakBtn;
      if (!btn) return;
      btn.classList.toggle("is-on", speakOn);
      btn.setAttribute("aria-pressed", speakOn ? "true" : "false");
      btn.title = speakOn
        ? (enNow() ? "Mute AI voice" : "KI-Stimme aus")
        : (enNow() ? "Read AI replies aloud" : "KI-Antworten vorlesen");
    }

    function toggleSpeak() {
      speakOn = !speakOn;
      if (!speakOn) stopSpeak();
      setSpeakUi();
    }

    if (opts.attachBtn && opts.fileInput) {
      opts.attachBtn.addEventListener("click", function () {
        opts.fileInput.click();
      });
      opts.fileInput.addEventListener("change", function () {
        addFiles(opts.fileInput.files);
      });
    }
    if (opts.micBtn) opts.micBtn.addEventListener("click", toggleMic);
    if (opts.speakBtn) {
      opts.speakBtn.addEventListener("click", toggleSpeak);
      setSpeakUi();
    }

    return {
      getAttachments: function () { return attachments.slice(); },
      takeAttachments: takeAttachments,
      clearAttachments: clearAttachments,
      isSpeakOn: function () { return speakOn; },
      speakReply: function (text) { speakText(text, langFn(), speakOn); },
      stopListening: stopListening,
      stopSpeak: stopSpeak
    };
  }

  /**
   * Build message context from attachments. For images, optionally call existing /api/scan/image.
   */
  async function enrichMessageWithAttachments(message, attachments, options) {
    options = options || {};
    var lang = options.lang || "de";
    var atts = attachments || [];
    if (!atts.length) {
      return { message: message, scannedItems: [], attachmentNote: "" };
    }

    var notes = [];
    var scannedItems = [];
    for (var i = 0; i < atts.length; i++) {
      var att = atts[i];
      var isImg = String(att.type || "").indexOf("image/") === 0;
      notes.push((isImg ? "image" : "file") + ": " + (att.name || "attachment"));
      if (isImg && att.file && options.scanImages !== false) {
        try {
          var fd = new FormData();
          fd.append("file", att.file, att.name || "upload.jpg");
          fd.append("lang", lang);
          var res = await fetch("/api/scan/image", { method: "POST", body: fd });
          if (res.ok) {
            var data = await res.json();
            var items = (data && data.items) || [];
            items.forEach(function (it) {
              var name = typeof it === "string" ? it : (it && it.name);
              if (name) scannedItems.push(String(name).trim());
            });
          }
        } catch (_) {}
      }
    }

    var note = notes.length
      ? (isEn(lang)
        ? "[User attached " + notes.join("; ") + "]"
        : "[Nutzer hat angehängt: " + notes.join("; ") + "]")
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
    isEn: isEn
  };
})(typeof window !== "undefined" ? window : globalThis);
