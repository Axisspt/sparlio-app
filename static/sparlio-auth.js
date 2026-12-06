/**
 * sparlio. account — email signup / verify / login / forgot / reset
 * Server-backed only (no local fake users / fake social).
 */
(function () {
  const SESSION_KEY = "sparlio_active_user_v1";
  const USERS_KEY = "sparlio_users_db_v1";
  const MIN_PASS = 8;

  let authMode = "login"; // login | signup | verify | forgot | reset | changepass
  let pendingEmail = "";

  function t(de, en) {
    try {
      if (typeof window.lang === "string" && window.lang === "en") return en;
    } catch (_) {}
    return de;
  }

  function apiDetail(d, fallback) {
    if (!d) return fallback;
    if (typeof d.detail === "string") return d.detail;
    if (Array.isArray(d.detail) && d.detail[0] && d.detail[0].msg) return d.detail[0].msg;
    return d.message || fallback;
  }

  async function api(path, body) {
    const r = await fetch(path, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    const d = await r.json().catch(() => ({}));
    return { r, d };
  }

  function getSession() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (_) {
      return null;
    }
  }

  function setSession(user) {
    if (!user || !user.token) {
      localStorage.removeItem(SESSION_KEY);
      return;
    }
    localStorage.setItem(SESSION_KEY, JSON.stringify(user));
    try {
      window.dispatchEvent(new Event("sparlio-auth-changed"));
    } catch (_) {}
  }

  function clearLegacyUsersDb() {
    try {
      localStorage.removeItem(USERS_KEY);
    } catch (_) {}
  }

  function showAuthMsg(text, isErr) {
    const el = document.getElementById("auth-msg");
    if (!el) return;
    el.textContent = text;
    el.className = isErr
      ? "text-xs p-3 rounded-xl font-semibold bg-red-50 text-red-700"
      : "text-xs p-3 rounded-xl font-semibold bg-emerald-50 text-emerald-800";
    el.classList.remove("hidden");
  }

  function setAuthMode(mode) {
    authMode = mode;
    const tabs = {
      login: document.getElementById("auth-tab-login"),
      signup: document.getElementById("auth-tab-signup"),
      forgot: document.getElementById("auth-tab-forgot"),
    };
    const activeTab =
      mode === "verify"
        ? "signup"
        : mode === "reset"
          ? "forgot"
          : mode === "changepass"
            ? "login"
            : mode;
    Object.keys(tabs).forEach((k) => {
      if (!tabs[k]) return;
      const base =
        k === "forgot"
          ? "flex-1 py-2 rounded-xl text-[11px] sm:text-xs leading-tight "
          : "flex-1 py-2 rounded-xl ";
      tabs[k].className =
        base +
        (k === activeTab
          ? "bg-white shadow-sm text-slate-900"
          : "text-slate-600");
    });
    if (tabs.login) tabs.login.textContent = t("Anmelden", "Log in");
    if (tabs.signup) tabs.signup.textContent = t("Registrieren", "Sign up");
    if (tabs.forgot) tabs.forgot.textContent = t("Passwort vergessen", "Forgot password");

    const nameWrap = document.getElementById("auth-name-wrap");
    const passWrap = document.getElementById("auth-pass-wrap");
    const oldPassWrap = document.getElementById("auth-oldpass-wrap");
    const codeWrap = document.getElementById("auth-code-wrap");
    const newPassWrap = document.getElementById("auth-newpass-wrap");
    const resend = document.getElementById("auth-resend-wrap");
    const changeLinkWrap = document.getElementById("auth-change-link-wrap");
    const changeLink = document.getElementById("auth-change-link");
    const hint = document.getElementById("auth-hint");
    const submit = document.getElementById("auth-submit-btn");
    const emailInput = document.getElementById("auth-email");

    if (nameWrap) nameWrap.classList.toggle("hidden", mode !== "signup");
    if (passWrap) passWrap.classList.toggle("hidden", !(mode === "login" || mode === "signup"));
    if (oldPassWrap) oldPassWrap.classList.toggle("hidden", mode !== "changepass");
    if (codeWrap) codeWrap.classList.toggle("hidden", !(mode === "verify" || mode === "reset"));
    if (newPassWrap) newPassWrap.classList.toggle("hidden", !(mode === "reset" || mode === "changepass"));
    if (resend) resend.classList.toggle("hidden", !(mode === "verify" || mode === "reset"));
    if (changeLinkWrap) changeLinkWrap.classList.toggle("hidden", !(mode === "login" || mode === "changepass"));
    if (changeLink) {
      changeLink.textContent =
        mode === "changepass"
          ? t("← Zurück zur Anmeldung", "← Back to log in")
          : t("Passwort ändern", "Change password");
      changeLink.onclick = function () {
        setAuthMode(mode === "changepass" ? "login" : "changepass");
      };
    }
    const socialLabel = document.querySelector("#auth-social .relative");
    if (socialLabel) {
      socialLabel.textContent = t("oder direkt anmelden mit", "or sign in directly with");
    }
    applyOAuthVisibility(mode === "login" || mode === "signup");

    if (emailInput && pendingEmail && (mode === "verify" || mode === "reset" || mode === "login" || mode === "changepass")) {
      emailInput.value = pendingEmail;
    }

    if (submit) {
      submit.textContent =
        mode === "login"
          ? t("Anmelden", "Log in")
          : mode === "signup"
            ? t("Konto erstellen", "Create account")
            : mode === "verify"
              ? t("E-Mail bestätigen", "Confirm email")
              : mode === "forgot"
                ? t("Code senden", "Send code")
                : mode === "changepass"
                  ? t("Passwort speichern", "Save password")
                  : t("Neues Passwort speichern", "Save new password");
    }

    if (hint) {
      const map = {
        login: t("Melde dich mit E-Mail und Passwort an.", "Sign in with email and password."),
        signup: t(
          "Wir senden dir einen 6-stelligen Code zur Bestätigung.",
          "We’ll email you a 6-digit confirmation code."
        ),
        verify: t(
          "Code aus der E-Mail eingeben (10 Min. gültig).",
          "Enter the code from your email (valid 10 min)."
        ),
        forgot: t(
          "Wir senden einen Reset-Code an deine E-Mail.",
          "We’ll send a reset code to your email."
        ),
        reset: t(
          "Code + neues Passwort (min. 8 Zeichen).",
          "Code + new password (min. 8 characters)."
        ),
        changepass: t(
          "Aktuelles Passwort + neues Passwort (min. 8 Zeichen).",
          "Current password + new password (min. 8 characters)."
        ),
      };
      hint.textContent = map[mode] || "";
    }

    const msg = document.getElementById("auth-msg");
    if (msg) msg.classList.add("hidden");
  }

  async function afterLogin(user) {
    setSession(user);
    clearLegacyUsersDb();
    if (typeof window.sparlioMergeGuestLists === "function") {
      try {
        await window.sparlioMergeGuestLists();
      } catch (_) {}
    }
    renderAccountView();
    if (typeof window.renderAll === "function") window.renderAll();
  }

  async function submitAuth() {
    const email = (document.getElementById("auth-email")?.value || "").trim().toLowerCase();
    const pass = document.getElementById("auth-pass")?.value || "";
    const code = (document.getElementById("auth-code")?.value || "").trim();
    const newPass = document.getElementById("auth-newpass")?.value || "";
    const name =
      (document.getElementById("auth-name")?.value || "").trim() ||
      (email ? email.split("@")[0] : "");

    if (!email) {
      showAuthMsg(t("Bitte E-Mail eingeben.", "Please enter your email."), true);
      return;
    }

    const submit = document.getElementById("auth-submit-btn");
    if (submit) {
      submit.disabled = true;
      submit.classList.add("opacity-70");
    }

    try {
      if (authMode === "signup") {
        if (pass.length < MIN_PASS) {
          showAuthMsg(
            t(`Passwort min. ${MIN_PASS} Zeichen.`, `Password min. ${MIN_PASS} characters.`),
            true
          );
          return;
        }
        const { r, d } = await api("/api/auth/signup", { name, email, password: pass });
        if (!r.ok) {
          showAuthMsg(apiDetail(d, t("Registrierung fehlgeschlagen.", "Signup failed.")), true);
          return;
        }
        pendingEmail = email;
        setAuthMode("verify");
        let msg = t(
          "Bestätigungscode gesendet — prüfe deine E-Mail.",
          "Confirmation code sent — check your email."
        );
        if (d.dev_hint) msg += ` [dev: ${d.dev_hint}]`;
        showAuthMsg(msg, false);
        return;
      }

      if (authMode === "verify") {
        if (!/^\d{6}$/.test(code)) {
          showAuthMsg(t("Bitte 6-stelligen Code eingeben.", "Enter the 6-digit code."), true);
          return;
        }
        const { r, d } = await api("/api/auth/verify", { email, code });
        if (!r.ok) {
          showAuthMsg(apiDetail(d, t("Code ungültig.", "Invalid code.")), true);
          return;
        }
        await afterLogin(d.user);
        return;
      }

      if (authMode === "login") {
        const { r, d } = await api("/api/auth/login", { email, password: pass });
        if (r.status === 403) {
          pendingEmail = email;
          setAuthMode("verify");
          showAuthMsg(
            apiDetail(
              d,
              t("Bitte zuerst E-Mail bestätigen.", "Please confirm your email first.")
            ),
            true
          );
          return;
        }
        if (!r.ok) {
          showAuthMsg(apiDetail(d, t("Login fehlgeschlagen.", "Login failed.")), true);
          return;
        }
        await afterLogin(d.user);
        return;
      }

      if (authMode === "forgot") {
        const { r, d } = await api("/api/auth/forgot-password", { email });
        if (!r.ok) {
          showAuthMsg(apiDetail(d, t("Anfrage fehlgeschlagen.", "Request failed.")), true);
          return;
        }
        pendingEmail = email;
        setAuthMode("reset");
        let msg = t(
          "Wenn ein Konto existiert, wurde ein Code gesendet.",
          "If an account exists, a code was sent."
        );
        if (d.dev_hint) msg += ` [dev: ${d.dev_hint}]`;
        showAuthMsg(msg, false);
        return;
      }

      if (authMode === "reset") {
        if (!/^\d{6}$/.test(code)) {
          showAuthMsg(t("Bitte 6-stelligen Code eingeben.", "Enter the 6-digit code."), true);
          return;
        }
        if (newPass.length < MIN_PASS) {
          showAuthMsg(
            t(`Neues Passwort min. ${MIN_PASS} Zeichen.`, `New password min. ${MIN_PASS} characters.`),
            true
          );
          return;
        }
        const { r, d } = await api("/api/auth/reset-password", {
          email,
          code,
          new_password: newPass,
        });
        if (!r.ok) {
          showAuthMsg(apiDetail(d, t("Reset fehlgeschlagen.", "Reset failed.")), true);
          return;
        }
        if (d.user && d.user.token) {
          await afterLogin(d.user);
          showAuthMsg(t("Passwort geändert — du bist angemeldet.", "Password updated — you’re signed in."), false);
          return;
        }
        setAuthMode("login");
        showAuthMsg(t("Passwort geändert. Bitte anmelden.", "Password updated. Please log in."), false);
        return;
      }

      if (authMode === "changepass") {
        const oldPass = (document.getElementById("auth-oldpass")?.value || "").trim();
        if (!oldPass) {
          showAuthMsg(t("Bitte aktuelles Passwort eingeben.", "Please enter your current password."), true);
          return;
        }
        if (newPass.length < MIN_PASS) {
          showAuthMsg(
            t(`Neues Passwort min. ${MIN_PASS} Zeichen.`, `New password min. ${MIN_PASS} characters.`),
            true
          );
          return;
        }
        if (oldPass === newPass) {
          showAuthMsg(
            t("Neues Passwort muss anders sein.", "New password must be different."),
            true
          );
          return;
        }
        const { r, d } = await api("/api/auth/change-password", {
          email,
          old_password: oldPass,
          new_password: newPass,
        });
        if (!r.ok) {
          showAuthMsg(apiDetail(d, t("Passwort ändern fehlgeschlagen.", "Could not change password.")), true);
          return;
        }
        if (d.user && d.user.token) {
          await afterLogin(d.user);
        }
        const op = document.getElementById("auth-oldpass");
        const np = document.getElementById("auth-newpass");
        if (op) op.value = "";
        if (np) np.value = "";
        showAuthMsg(
          t("Passwort geändert — du kannst dich damit anmelden.", "Password changed — you can sign in with it."),
          false
        );
        setAuthMode("login");
      }
    } catch (_) {
      showAuthMsg(t("Server nicht erreichbar.", "Server unreachable."), true);
    } finally {
      if (submit) {
        submit.disabled = false;
        submit.classList.remove("opacity-70");
      }
    }
  }

  async function resendAuthCode() {
    const email = (document.getElementById("auth-email")?.value || pendingEmail || "")
      .trim()
      .toLowerCase();
    if (!email) {
      showAuthMsg(t("Bitte E-Mail eingeben.", "Please enter your email."), true);
      return;
    }
    const purpose = authMode === "reset" ? "reset" : "verify";
    try {
      const { r, d } = await api("/api/auth/resend-code", { email, purpose });
      if (!r.ok) {
        showAuthMsg(apiDetail(d, t("Erneut senden fehlgeschlagen.", "Resend failed.")), true);
        return;
      }
      let msg = t("Neuer Code gesendet.", "New code sent.");
      if (d.dev_hint) msg += ` [dev: ${d.dev_hint}]`;
      showAuthMsg(msg, false);
    } catch (_) {
      showAuthMsg(t("Server nicht erreichbar.", "Server unreachable."), true);
    }
  }

  let oauthStatus = { google: false, apple: false, loaded: false };

  function applyOAuthVisibility(allowSocialModes) {
    const social = document.getElementById("auth-social");
    const googleBtn = document.getElementById("auth-btn-google");
    const appleBtn = document.getElementById("auth-btn-apple");
    const btnRow = document.getElementById("auth-social-btns");
    const showMode = allowSocialModes !== false;
    // Always show Google + Apple on login/signup. Real OAuth only when keys exist;
    // otherwise click shows a short “use email” / prototype note.
    if (googleBtn) googleBtn.classList.remove("hidden");
    if (appleBtn) appleBtn.classList.remove("hidden");
    if (btnRow) {
      btnRow.classList.add("grid-cols-2");
      btnRow.classList.remove("grid-cols-1");
    }
    if (social) social.classList.toggle("hidden", !showMode);
  }

  async function refreshOAuthStatus() {
    try {
      const r = await fetch("/api/auth/oauth/status", { credentials: "same-origin" });
      const d = await r.json().catch(() => ({}));
      oauthStatus = {
        google: !!(r.ok && d && d.google),
        apple: !!(r.ok && d && d.apple),
        loaded: true,
      };
    } catch (_) {
      oauthStatus = { google: false, apple: false, loaded: true };
    }
    applyOAuthVisibility(authMode === "login" || authMode === "signup");
  }

  function socialLogin(provider) {
    const p = String(provider || "").toLowerCase();
    if (p !== "google" && p !== "apple") {
      showAuthMsg(t("Unbekannter Login.", "Unknown login."), true);
      return;
    }
    if (p === "apple" && oauthStatus.loaded && !oauthStatus.apple) {
      showAuthMsg(
        t(
          "Prototype: Apple-Login ist noch nicht verbunden (Apple Developer-Konto kostet jährlich). Bitte melde dich per E-Mail-Code an.",
          "Prototype: Apple Sign-In isn’t connected yet (Apple Developer account has a yearly fee). Please log in with email verification."
        ),
        true
      );
      return;
    }
    if (p === "google" && oauthStatus.loaded && !oauthStatus.google) {
      showAuthMsg(
        t(
          "Google-Login ist noch nicht eingerichtet. Bitte melde dich per E-Mail an.",
          "Google login is not set up yet. Please sign in with email."
        ),
        true
      );
      return;
    }
    window.location.href = "/api/auth/oauth/" + p + "/start";
  }

  function consumeOAuthReturn() {
    try {
      const params = new URLSearchParams(window.location.search || "");
      const code = (params.get("oauth_code") || "").trim();
      const legacyToken = (params.get("oauth_token") || "").trim();
      const err = (params.get("oauth_error") || "").trim();
      const auth = (params.get("auth") || "").toLowerCase();
      if (!code && !legacyToken && !err && auth !== "oauth") return;
      const url = new URL(window.location.href);
      ["oauth_code", "oauth_token", "oauth_error", "auth"].forEach((k) => url.searchParams.delete(k));
      window.history.replaceState({}, "", url.pathname + url.search + url.hash);
      if (err) {
        if (typeof switchTab === "function") {
          try {
            switchTab("konto");
          } catch (_) {}
        }
        setAuthMode("login");
        showAuthMsg(err, true);
        return;
      }
      const finish = (user) => {
        setSession(user);
        clearLegacyUsersDb();
        if (typeof switchTab === "function") {
          try {
            switchTab("konto");
          } catch (_) {}
        }
        renderAccountView();
        if (typeof window.renderAll === "function") window.renderAll();
        if (typeof window.sparlioMergeGuestLists === "function") {
          try {
            window.sparlioMergeGuestLists();
          } catch (_) {}
        }
      };
      if (code) {
        fetch("/api/auth/oauth/exchange", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code }),
        })
          .then((r) => r.json().then((d) => ({ r, d })))
          .then(({ r, d }) => {
            if (!r.ok || !d.user || !d.user.token) {
              setAuthMode("login");
              showAuthMsg(apiDetail(d, t("Social-Login fehlgeschlagen.", "Social login failed.")), true);
              return;
            }
            finish(d.user);
          })
          .catch(() => {
            setAuthMode("login");
            showAuthMsg(t("Social-Login fehlgeschlagen.", "Social login failed."), true);
          });
        return;
      }
      if (!legacyToken) return;
      fetch("/api/auth/me", {
        credentials: "same-origin",
        headers: { Authorization: "Bearer " + legacyToken, "X-Sparlio-Token": legacyToken },
      })
        .then((r) => r.json().then((d) => ({ r, d })))
        .then(({ r, d }) => {
          finish(r.ok && d.user ? { ...d.user, token: legacyToken } : { token: legacyToken });
        })
        .catch(() => finish({ token: legacyToken }));
    } catch (_) {}
  }

  async function logoutUser() {
    const user = getSession();
    const headers = { "Content-Type": "application/json" };
    if (user && user.token) {
      headers.Authorization = "Bearer " + user.token;
      headers["X-Sparlio-Token"] = user.token;
    }
    try {
      await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin", headers });
    } catch (_) {}
    localStorage.removeItem(SESSION_KEY);
    clearLegacyUsersDb();
    try {
      window.dispatchEvent(new Event("sparlio-auth-changed"));
    } catch (_) {}
    renderAccountView();
    if (typeof window.renderAll === "function") window.renderAll();
  }

  async function saveProfileAddress() {
    const user = getSession();
    if (!user || !user.token) {
      alert(t("Bitte zuerst anmelden.", "Please sign in first."));
      return;
    }
    const addr = (document.getElementById("prof-address")?.value || "").trim();
    try {
      const r = await fetch("/api/auth/address", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + user.token,
          "X-Sparlio-Token": user.token,
        },
        body: JSON.stringify({ address: addr }),
      });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        alert(apiDetail(d, t("Speichern fehlgeschlagen.", "Save failed.")));
        return;
      }
      user.address = addr;
      setSession(user);
      alert(t("Adresse gespeichert.", "Address saved."));
    } catch (_) {
      alert(t("Server nicht erreichbar.", "Server unreachable."));
    }
  }

  const VIEW_MODE_KEY = "sparlio_creator_view_mode_v1"; // admin | user

  function isCreatorUser(user) {
    if (!user) return false;
    if (user.is_creator === true) return true;
    return String(user.email || "").trim().toLowerCase() === "sap.yubraj@gmail.com";
  }

  function getCreatorViewMode() {
    try {
      const m = String(localStorage.getItem(VIEW_MODE_KEY) || "admin").toLowerCase();
      return m === "user" ? "user" : "admin";
    } catch (_) {
      return "admin";
    }
  }

  function setCreatorViewMode(mode) {
    const next = mode === "user" ? "user" : "admin";
    try {
      localStorage.setItem(VIEW_MODE_KEY, next);
    } catch (_) {}
    applyCreatorViewMode(next);
    try {
      window.dispatchEvent(
        new CustomEvent("sparlio:creator-view", { detail: { mode: next } })
      );
    } catch (_) {}
  }

  function applyCreatorViewMode(mode) {
    const user = getSession();
    const creator = isCreatorUser(user);
    const m = mode === "user" ? "user" : "admin";
    const switchEl = document.getElementById("creator-view-switch");
    const adminBtn = document.getElementById("creator-mode-admin");
    const userBtn = document.getElementById("creator-mode-user");
    const hint = document.getElementById("creator-mode-hint");
    const panel = document.getElementById("creator-admin-panel");

    if (switchEl) switchEl.classList.toggle("hidden", !creator);
    if (!creator) {
      document.body.removeAttribute("data-sp-view");
      document.body.removeAttribute("data-sp-creator");
      return;
    }

    document.body.setAttribute("data-sp-creator", "1");
    document.body.setAttribute("data-sp-view", m);

    if (adminBtn) {
      adminBtn.classList.toggle("bg-[#163020]", m === "admin");
      adminBtn.classList.toggle("text-lime-200", m === "admin");
      adminBtn.classList.toggle("border-emerald-800", m === "admin");
      adminBtn.classList.toggle("bg-white", m !== "admin");
      adminBtn.classList.toggle("text-[#163020]", m !== "admin");
    }
    if (userBtn) {
      userBtn.classList.toggle("bg-[#163020]", m === "user");
      userBtn.classList.toggle("text-lime-200", m === "user");
      userBtn.classList.toggle("border-emerald-800", m === "user");
      userBtn.classList.toggle("bg-white", m !== "user");
      userBtn.classList.toggle("text-slate-700", m !== "user");
    }
    if (panel) panel.classList.toggle("hidden", m !== "admin");
    if (hint) {
      hint.textContent =
        m === "admin"
          ? t(
              "Admin/Ops: Feedback, Bugs, Monitoring, volle Kontrolle. Kunden-UI bleibt unverändert.",
              "Admin/Ops: feedback, bugs, monitoring, full control. Customer UI stays unchanged."
            )
          : t(
              "User-Ansicht: du nutzt Sparlio genau wie ein normaler Kunde (gleiche UI & Funktionen).",
              "User view: you use Sparlio exactly like a normal customer (same UI & functions)."
            );
    }
  }

  function bindCreatorViewSwitch() {
    const adminBtn = document.getElementById("creator-mode-admin");
    const userBtn = document.getElementById("creator-mode-user");
    if (adminBtn && !adminBtn.__spBound) {
      adminBtn.__spBound = true;
      adminBtn.addEventListener("click", function () {
        setCreatorViewMode("admin");
      });
    }
    if (userBtn && !userBtn.__spBound) {
      userBtn.__spBound = true;
      userBtn.addEventListener("click", function () {
        setCreatorViewMode("user");
      });
    }
  }

  function renderAccountView() {
    const user = getSession();
    const out = document.getElementById("auth-logged-out");
    const inn = document.getElementById("auth-logged-in");
    if (out) out.classList.toggle("hidden", !!user);
    if (inn) inn.classList.toggle("hidden", !user);
    if (user) {
      const pn = document.getElementById("prof-name");
      const pe = document.getElementById("prof-email");
      const pa = document.getElementById("prof-address");
      if (pn) pn.textContent = t(`Hallo, ${user.name}!`, `Hi, ${user.name}!`);
      if (pe) pe.textContent = user.email || "";
      if (pa) pa.value = user.address || "";
      const badge = document.getElementById("prof-verified");
      if (badge) badge.classList.remove("hidden");
    }
    bindCreatorViewSwitch();
    applyCreatorViewMode(getCreatorViewMode());
  }

  async function hydrateSession() {
    const user = getSession();
    if (!user || !user.token) {
      // Drop legacy fake sessions without token
      if (user && !user.token) localStorage.removeItem(SESSION_KEY);
      renderAccountView();
      return;
    }
    try {
      const r = await fetch("/api/auth/me", {
        credentials: "same-origin",
        headers: {
          Authorization: "Bearer " + user.token,
          "X-Sparlio-Token": user.token,
        },
      });
      if (!r.ok) {
        localStorage.removeItem(SESSION_KEY);
        renderAccountView();
        return;
      }
      const d = await r.json();
      if (d.user) {
        setSession({ ...d.user, token: user.token });
      }
    } catch (_) {
      /* keep cached session offline */
    }
    renderAccountView();
  }

  function applyDeepLink() {
    try {
      const params = new URLSearchParams(window.location.search || "");
      const mode = (params.get("auth") || "").toLowerCase();
      const emailParam = (params.get("email") || "").trim().toLowerCase();
      if (!mode) return;
      if (mode === "verify" || mode === "reset" || mode === "login" || mode === "signup" || mode === "forgot") {
        if (emailParam) pendingEmail = emailParam;
        setAuthMode(mode === "login" ? "login" : mode);
        if (typeof window.switchTab === "function") {
          try {
            window.switchTab("konto");
          } catch (_) {}
        }
        const url = new URL(window.location.href);
        url.searchParams.delete("auth");
        url.searchParams.delete("email");
        window.history.replaceState({}, "", url.pathname + url.search + url.hash);
      }
    } catch (_) {}
  }

  // Public API (index.html onclick + other scripts)
  window.setAuthMode = setAuthMode;
  window.submitAuth = submitAuth;
  window.resendAuthCode = resendAuthCode;
  window.socialLogin = socialLogin;
  window.logoutUser = logoutUser;
  window.saveProfileAddress = saveProfileAddress;
  window.renderAccountView = renderAccountView;
  window.sparlioHydrateAuth = hydrateSession;
  window.sparlioSetCreatorView = setCreatorViewMode;
  window.sparlioGetCreatorView = getCreatorViewMode;
  window.sparlioIsCreatorUser = function () {
    return isCreatorUser(getSession());
  };

  clearLegacyUsersDb();
  applyDeepLink();
  consumeOAuthReturn();
  refreshOAuthStatus();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      setAuthMode(authMode);
      hydrateSession();
      refreshOAuthStatus();
    });
  } else {
    setAuthMode(authMode);
    hydrateSession();
  }
})();
