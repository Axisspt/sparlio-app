(function () {
  const SESSION_KEY = "sparlio_active_user_v1";
  const STATE_KEY = "sparlio_full_state_v2";
  let lastSavedSnapshot = "";
  let mergeInFlight = false;

  function getActiveUser() {
    try {
      return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
    } catch (e) {
      return null;
    }
  }

  function authHeaders(extra) {
    const headers = Object.assign({ "Content-Type": "application/json" }, extra || {});
    const u = getActiveUser();
    if (u && u.token) {
      headers["Authorization"] = "Bearer " + u.token;
      headers["X-Sparlio-Token"] = u.token;
    }
    return headers;
  }

  function readLocalGuestState() {
    try {
      const st = JSON.parse(localStorage.getItem(STATE_KEY) || "null");
      if (!st || typeof st !== "object") {
        return { activeId: null, defaultListId: null, lists: {} };
      }
      return {
        activeId: st.activeId || null,
        defaultListId: st.defaultListId || st.activeId || null,
        lists: st.lists && typeof st.lists === "object" ? st.lists : {}
      };
    } catch (e) {
      return { activeId: null, defaultListId: null, lists: {} };
    }
  }

  function applyCloudState(cloudState) {
    if (!cloudState || typeof cloudState !== "object") return;
    let local;
    try {
      local = JSON.parse(localStorage.getItem(STATE_KEY) || "null") || {};
    } catch (e) {
      local = {};
    }
    local.lists = cloudState.lists || {};
    if (cloudState.activeId) local.activeId = cloudState.activeId;
    if (cloudState.defaultListId) local.defaultListId = cloudState.defaultListId;
    // Keep radius / other local prefs
    localStorage.setItem(STATE_KEY, JSON.stringify(local));
    lastSavedSnapshot = JSON.stringify({
      activeId: local.activeId,
      defaultListId: local.defaultListId,
      lists: local.lists
    });
    try {
      if (typeof window.state === "object" && window.state) {
        window.state.lists = local.lists;
        window.state.activeId = local.activeId;
        window.state.defaultListId = local.defaultListId;
      }
    } catch (e) {}
    // index.html uses module-scoped `state` — reload from storage via renderAll path
    try {
      const raw = localStorage.getItem(STATE_KEY);
      if (raw && typeof window !== "undefined") {
        // Force page state refresh without full reload when possible
        const parsed = JSON.parse(raw);
        if (typeof window.__sparlioApplyCloudState === "function") {
          window.__sparlioApplyCloudState(parsed);
        } else if (typeof window.renderAll === "function") {
          // Fallback: soft assign if exposed
          try {
            // eslint-disable-next-line no-undef
            if (typeof state !== "undefined") {
              state.lists = parsed.lists || state.lists;
              if (parsed.activeId) state.activeId = parsed.activeId;
              if (parsed.defaultListId) state.defaultListId = parsed.defaultListId;
            }
          } catch (e2) {}
          window.renderAll();
        }
      }
    } catch (e) {}
  }

  async function mergeGuestIntoAccount() {
    const u = getActiveUser();
    if (!u || !u.token || mergeInFlight) return;
    mergeInFlight = true;
    try {
      const guest_state = readLocalGuestState();
      const res = await fetch("/api/user-lists/merge", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ guest_state })
      });
      if (!res.ok) return;
      const data = await res.json();
      const merged = data.state || data.lists;
      if (merged && merged.lists) {
        applyCloudState(merged);
        if (typeof window.renderAll === "function") window.renderAll();
      }
    } catch (e) {
    } finally {
      mergeInFlight = false;
    }
  }

  async function pushLocalListsIfChanged() {
    const u = getActiveUser();
    if (!u || !u.token) return;
    const slice = readLocalGuestState();
    const raw = JSON.stringify(slice);
    if (!raw || raw === lastSavedSnapshot) return;
    try {
      const res = await fetch("/api/user-lists/save", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ state: slice, email: u.email || "", user_id: u.user_id || "" })
      });
      if (res.ok) lastSavedSnapshot = raw;
    } catch (e) {}
  }

  window.sparlioMergeGuestLists = mergeGuestIntoAccount;

  window.addEventListener("DOMContentLoaded", () => {
    if (getActiveUser() && getActiveUser().token) {
      mergeGuestIntoAccount();
    }
    setInterval(pushLocalListsIfChanged, 2500);
  });

  window.addEventListener("sparlio-auth-changed", () => {
    lastSavedSnapshot = "";
    mergeGuestIntoAccount();
  });

  window.addEventListener("storage", (e) => {
    if (e.key === SESSION_KEY) {
      lastSavedSnapshot = "";
      if (getActiveUser() && getActiveUser().token) mergeGuestIntoAccount();
    }
  });
})();
