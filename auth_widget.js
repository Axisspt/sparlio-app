(function () {
  const SESSION_KEY = "sparlio_active_user_v1";
  let mode = "login"; // login | signup | verify | forgot | reset
  let pendingEmail = "";

  function renderAuthModule() {
    const container = document.getElementById("view-konto");
    if (!container) return;
    const user = JSON.parse(localStorage.getItem(SESSION_KEY) || "null");

    if (user) {
      container.innerHTML = `
        <div class="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 space-y-4">
          <div class="flex items-center justify-between">
            <div>
              <span class="text-[11px] bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full font-extrabold">✓ Verifiziertes Konto</span>
              <h2 class="text-xl font-extrabold text-slate-900 mt-1">Hallo, ${user.name}!</h2>
              <p class="text-xs text-slate-500">${user.email}</p>
            </div>
            <button id="ma-logout" class="px-3.5 py-1.5 rounded-xl bg-red-50 text-red-700 text-xs font-extrabold">Abmelden</button>
          </div>
          <div class="space-y-2 pt-2 border-t border-slate-100">
            <label class="text-xs font-bold text-slate-600">Standard-Lieferadresse</label>
            <input id="ma-address" type="text" value="${user.address || ""}" placeholder="Straße, Hausnummer, PLZ, Stadt" class="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm">
            <button id="ma-save-addr" class="px-4 py-2 bg-[#163020] text-white text-xs font-extrabold rounded-xl">Adresse speichern</button>
          </div>
        </div>
      `;
      document.getElementById("ma-logout").onclick = () => {
        localStorage.removeItem(SESSION_KEY);
        renderAuthModule();
        if (window.renderAll) window.renderAll();
      };
      document.getElementById("ma-save-addr").onclick = async () => {
        const addr = document.getElementById("ma-address").value.trim();
        const headers = { "Content-Type": "application/json" };
        if (user.token) {
          headers["Authorization"] = "Bearer " + user.token;
          headers["X-Sparlio-Token"] = user.token;
        }
        await fetch("/api/auth/address", {
          method: "POST",
          headers,
          body: JSON.stringify({ email: user.email, address: addr })
        });
        user.address = addr;
        localStorage.setItem(SESSION_KEY, JSON.stringify(user));
        alert("Adresse gespeichert!");
      };
      return;
    }

    container.innerHTML = `
      <div class="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 space-y-4">
        <div class="flex gap-1.5 bg-slate-100 p-1 rounded-2xl text-xs font-extrabold">
          <button id="ma-tab-login" class="flex-1 py-2 rounded-xl ${mode === "login" ? "bg-white shadow-sm" : "text-slate-600"}">Anmelden</button>
          <button id="ma-tab-signup" class="flex-1 py-2 rounded-xl ${mode === "signup" || mode === "verify" ? "bg-white shadow-sm" : "text-slate-600"}">Registrieren</button>
          <button id="ma-tab-forgot" class="flex-1 py-2 rounded-xl ${mode === "forgot" || mode === "reset" ? "bg-white shadow-sm" : "text-slate-600"}">Passwort vergessen</button>
        </div>

        <div id="ma-alert" class="hidden text-xs p-3 rounded-xl font-semibold"></div>

        ${mode === "signup" ? `<input id="ma-name" type="text" placeholder="Dein Name" class="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm">` : ""}
        <input id="ma-email" type="email" value="${pendingEmail}" placeholder="E-Mail-Adresse" class="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm">
        ${(mode === "login" || mode === "signup") ? `<input id="ma-pass" type="password" placeholder="Passwort (min. 6 Zeichen)" class="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm">` : ""}
        ${(mode === "verify" || mode === "reset") ? `<input id="ma-code" type="text" maxlength="6" placeholder="6-stelliger E-Mail-Code" class="w-full border border-emerald-400 bg-emerald-50/40 rounded-xl px-3.5 py-2.5 text-sm font-mono tracking-widest">` : ""}
        ${mode === "reset" ? `<input id="ma-newpass" type="password" placeholder="Neues Passwort (min. 6 Zeichen)" class="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm">` : ""}

        <button id="ma-submit" class="w-full py-3 rounded-xl bg-[#163020] text-white font-extrabold text-sm">
          ${mode === "login" ? "Anmelden" : mode === "signup" ? "Code an E-Mail senden" : mode === "verify" ? "E-Mail bestätigen" : mode === "forgot" ? "Reset-Code senden" : "Neues Passwort speichern"}
        </button>
      </div>
    `;

    document.getElementById("ma-tab-login").onclick = () => { mode = "login"; renderAuthModule(); };
    document.getElementById("ma-tab-signup").onclick = () => { mode = "signup"; renderAuthModule(); };
    document.getElementById("ma-tab-forgot").onclick = () => { mode = "forgot"; renderAuthModule(); };

    const showMsg = (txt, err = false) => {
      const el = document.getElementById("ma-alert");
      el.textContent = txt;
      el.className = err ? "text-xs p-3 rounded-xl font-semibold bg-red-50 text-red-700" : "text-xs p-3 rounded-xl font-semibold bg-emerald-50 text-emerald-800";
      el.classList.remove("hidden");
    };

    document.getElementById("ma-submit").onclick = async () => {
      const email = document.getElementById("ma-email").value.trim().toLowerCase();
      pendingEmail = email;

      try {
        if (mode === "signup") {
          const name = document.getElementById("ma-name").value.trim();
          const password = document.getElementById("ma-pass").value;
          const r = await fetch("/api/auth/signup", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, email, password }) });
          const d = await r.json();
          if (!r.ok) return showMsg(d.detail || "Fehler", true);
          mode = "verify";
          renderAuthModule();
          showMsg("6-stelliger Bestätigungscode wurde an deine E-Mail gesendet!");
        } else if (mode === "verify") {
          const code = document.getElementById("ma-code").value.trim();
          const r = await fetch("/api/auth/verify", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, code }) });
          const d = await r.json();
          if (!r.ok) return showMsg(d.detail || "Code ungültig", true);
          localStorage.setItem(SESSION_KEY, JSON.stringify(d.user));
          try { window.dispatchEvent(new Event("sparlio-auth-changed")); } catch (_) {}
          if (typeof window.sparlioMergeGuestLists === "function") {
            try { await window.sparlioMergeGuestLists(); } catch (_) {}
          }
          renderAuthModule();
          if (window.renderAll) window.renderAll();
        } else if (mode === "login") {
          const password = document.getElementById("ma-pass").value;
          const r = await fetch("/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) });
          const d = await r.json();
          if (!r.ok) {
            if (r.status === 403) { mode = "verify"; renderAuthModule(); }
            return showMsg(d.detail || "Login fehlgeschlagen", true);
          }
          localStorage.setItem(SESSION_KEY, JSON.stringify(d.user));
          try { window.dispatchEvent(new Event("sparlio-auth-changed")); } catch (_) {}
          if (typeof window.sparlioMergeGuestLists === "function") {
            try { await window.sparlioMergeGuestLists(); } catch (_) {}
          }
          renderAuthModule();
          if (window.renderAll) window.renderAll();
        } else if (mode === "forgot") {
          const r = await fetch("/api/auth/forgot-password", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email }) });
          const d = await r.json();
          if (!r.ok) return showMsg(d.detail || "Fehler", true);
          mode = "reset";
          renderAuthModule();
          showMsg("Reset-Code wurde an deine E-Mail gesendet!");
        } else if (mode === "reset") {
          const code = document.getElementById("ma-code").value.trim();
          const new_password = document.getElementById("ma-newpass").value;
          const r = await fetch("/api/auth/reset-password", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, code, new_password }) });
          const d = await r.json();
          if (!r.ok) return showMsg(d.detail || "Fehler", true);
          mode = "login";
          renderAuthModule();
          showMsg("Passwort geändert! Bestätigungs-E-Mail wurde versendet. Bitte anmelden.");
        }
      } catch (e) {
        showMsg("Server nicht erreichbar.", true);
      }
    };
  }

  // Deep-link support: /?auth=verify|reset|login&email=... (works on localhost + Render)
  try {
    const params = new URLSearchParams(window.location.search || "");
    const authMode = (params.get("auth") || "").toLowerCase();
    const emailParam = (params.get("email") || "").trim().toLowerCase();
    if (authMode === "verify" || authMode === "reset" || authMode === "login") {
      mode = authMode === "login" ? "login" : authMode;
      if (emailParam) pendingEmail = emailParam;
      const url = new URL(window.location.href);
      url.searchParams.delete("auth");
      url.searchParams.delete("email");
      window.history.replaceState({}, "", url.pathname + url.search + url.hash);
      if (typeof switchTab === "function") {
        try { switchTab("konto"); } catch (_) {}
      }
    }
  } catch (_) {}

  window.addEventListener("DOMContentLoaded", renderAuthModule);
  setTimeout(renderAuthModule, 400);
})();
