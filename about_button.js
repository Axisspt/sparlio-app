(function () {
  function mountSparlioAboutButton() {
    const existing = document.getElementById("sparlio-about-btn");
    if (existing) existing.remove();

    const btn = document.createElement("a");
    btn.id = "sparlio-about-btn";
    btn.href = "/about.html";
    btn.setAttribute("aria-label", "About und Kurz erklärt öffnen");
    btn.style.cssText = [
      "display:inline-flex",
      "align-items:center",
      "justify-content:center",
      "gap:6px",
      "min-height:42px",
      "padding:0 14px",
      "margin-left:8px",
      "border-radius:999px",
      "border:1px solid #dfe3ea",
      "background:#ffffff",
      "text-decoration:none",
      "box-shadow:0 1px 2px rgba(0,0,0,0.05)",
      "flex-shrink:0",
      "vertical-align:middle",
      "cursor:pointer"
    ].join(";");

    const q = document.createElement("span");
    q.textContent = "?";
    q.style.cssText = "color:#1f6feb;font-size:16px;font-weight:900;line-height:1;";

    const label = document.createElement("span");
    label.textContent = "About";
    label.style.cssText = "color:#111111;font-size:13px;font-weight:700;line-height:1;";

    btn.appendChild(q);
    btn.appendChild(label);

    const buttons = Array.from(document.querySelectorAll("button, a, [role='button']"));
    const loginBtn = buttons.find((el) => {
      const txt = (el.textContent || "").trim().toLowerCase();
      return txt === "login" || txt.endsWith("login");
    });

    if (loginBtn) {
      loginBtn.insertAdjacentElement("afterend", btn);
      return;
    }

    btn.style.position = "fixed";
    btn.style.top = "14px";
    btn.style.right = "16px";
    btn.style.zIndex = "9999";
    document.body.appendChild(btn);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountSparlioAboutButton);
  } else {
    mountSparlioAboutButton();
  }
})();
