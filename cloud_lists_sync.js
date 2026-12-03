(function () {
  const SESSION_KEY = "sparlio_active_user_v1";
  const LISTS_KEY = "sparlio_multi_lists_v1";
  let lastSavedSnapshot = "";

  function getActiveEmail() {
    try {
      const u = JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
      return u && u.email ? String(u.email).trim().toLowerCase() : "";
    } catch (e) {
      return "";
    }
  }

  async function pullCloudListsIfLoggedIn() {
    const email = getActiveEmail();
    if (!email) return;
    try {
      const res = await fetch(`/api/user-lists/${encodeURIComponent(email)}`);
      if (!res.ok) return;
      const data = await res.json();
      if (data.ok && Array.isArray(data.lists) && data.lists.length > 0) {
        const serialized = JSON.stringify(data.lists);
        localStorage.setItem(LISTS_KEY, serialized);
        lastSavedSnapshot = serialized;
        if (typeof window.renderAll === "function") window.renderAll();
      }
    } catch (e) {}
  }

  async function pushLocalListsIfChanged() {
    const email = getActiveEmail();
    if (!email) return;
    const raw = localStorage.getItem(LISTS_KEY);
    if (!raw || raw === lastSavedSnapshot) return;

    try {
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return;
      const res = await fetch("/api/user-lists/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, lists_data: parsed })
      });
      if (res.ok) {
        lastSavedSnapshot = raw;
      }
    } catch (e) {}
  }

  window.addEventListener("DOMContentLoaded", () => {
    pullCloudListsIfLoggedIn();
    setInterval(pushLocalListsIfChanged, 2500);
  });

  window.addEventListener("storage", (e) => {
    if (e.key === SESSION_KEY) {
      lastSavedSnapshot = "";
      pullCloudListsIfLoggedIn();
    }
  });
})();
