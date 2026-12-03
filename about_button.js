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
      "flex-direction:column",
      "align-items:center",
      "justify-content:center",
      "min-width:48px",
      "min-height:48px",
      "padding:4px 10px",
      "border-radius:10px",
      "border:1px solid #dfe3ea",
      "background:#ffffff",
      "text-decoration:none",
      "box-shadow:0 1px 2px rgba(0,0,0,0.05)",
      "flex-shrink:0"
    ].join(";");

    const q = document.createElement("span");
    q.textContent = "?";
    q.style.cssText = "color:#1f6feb;font-size:18px;font-weight:900;line-height:1.05;";

    const label = document.createElement("span");
    label.textContent = "About";
    label.style.cssText = "color:#111111;font-size:11px;font-weight:700;line-height:1.1;";

    btn.appendChild(q);
    btn.appendChild(label);

    const candidates = Array.from(
      document.querySelectorAll("header *, nav *, h1, h2, .brand, .logo, div, span")
    );
    const brandEl = candidates.find(
      (el) =>
        el.children.length === 0 &&
        el.textContent &&
        el.textContent.trim().toLowerCase().startsWith("sparlio")
    );

    if (brandEl) {
      let row = brandEl.parentElement;
      while (row && row !== document.body) {
        const rect = row.getBoundingClientRect();
        if (rect.height >= 40 && rect.height <= 140 && rect.width > 120) {
          row.style.display = "flex";
          row.style.alignItems = "center";
          row.style.justifyContent = "space-between";
          row.style.gap = "12px";
          row.appendChild(btn);
          return;
        }
        row = row.parentElement;
      }
    }

    btn.style.position = "fixed";
    btn.style.top = "12px";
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
