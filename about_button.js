(function () {
  function mountSparlioAboutButton() {
    if (document.getElementById("sparlio-about-btn")) return;

    const btn = document.createElement("a");
    btn.id = "sparlio-about-btn";
    btn.href = "/about.html";
    btn.setAttribute("aria-label", "About und Kurz erklärt öffnen");
    btn.style.cssText = [
      "display:inline-flex",
      "flex-direction:column",
      "align-items:center",
      "justify-content:center",
      "min-width:46px",
      "min-height:46px",
      "padding:4px 9px",
      "margin-left:8px",
      "border-radius:10px",
      "border:1px solid #dfe3ea",
      "background:#ffffff",
      "text-decoration:none",
      "vertical-align:middle",
      "box-shadow:0 1px 2px rgba(0,0,0,0.05)"
    ].join(";");

    const q = document.createElement("span");
    q.textContent = "?";
    q.style.cssText = "color:#1f6feb;font-size:18px;font-weight:900;line-height:1.05;";

    const label = document.createElement("span");
    label.textContent = "About";
    label.style.cssText = "color:#111111;font-size:11px;font-weight:700;line-height:1.1;";

    btn.appendChild(q);
    btn.appendChild(label);

    // Find the first element containing "sparlio" in the header/top area
    const candidates = document.querySelectorAll("header *, nav *, h1, h2, .brand, .logo, div, span");
    for (const el of candidates) {
      if (
        el.children.length === 0 &&
        el.textContent &&
        el.textContent.trim().toLowerCase().startsWith("sparlio")
      ) {
        el.insertAdjacentElement("afterend", btn);
        return;
      }
    }

    // Fallback: top-left fixed pill if no matching brand node is found
    btn.style.position = "fixed";
    btn.style.top = "10px";
    btn.style.left = "12px";
    btn.style.zIndex = "9999";
    document.body.appendChild(btn);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountSparlioAboutButton);
  } else {
    mountSparlioAboutButton();
  }
})();