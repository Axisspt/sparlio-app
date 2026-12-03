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
      "flex-shrink:0",
      "margin-left:6px"
    ].join(";");

    const q = document.createElement("span");
    q.textContent = "?";
    q.style.cssText = "color:#1f6feb;font-size:18px;font-weight:900;line-height:1.05;";

    const label = document.createElement("span");
    label.textContent = "About";
    label.style.cssText = "color:#111111;font-size:11px;font-weight:700;line-height:1.1;";

    btn.appendChild(q);
    btn.appendChild(label);

    const keywords = ["login", "anmelden", "standort", "de", "en"];
    const clickables = Array.from(document.querySelectorAll("button, a, select, [role='button']"));
    const utilityTarget = clickables.find((el) => {
      const txt = (el.textContent || "").trim().toLowerCase();
      return txt.length > 0 && txt.length <= 20 && keywords.some((k) => txt === k || txt.startsWith(k));
    });

    if (utilityTarget) {
      let group = utilityTarget.parentElement;
      while (group && group !== document.body) {
        const children = Array.from(group.children);
        const hasMultipleControls = children.length >= 2 && children.length <= 6;
        const rect = group.getBoundingClientRect();
        if (hasMultipleControls && rect.height >= 28 && rect.height <= 120) {
          group.style.display = "flex";
          group.style.alignItems = "center";
          group.style.flexWrap = "nowrap";
          group.appendChild(btn);
          return;
        }
        group = group.parentElement;
      }
      utilityTarget.insertAdjacentElement("afterend", btn);
      return;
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
