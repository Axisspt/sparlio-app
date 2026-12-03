(function () {
  function injectHeaderLayoutStyle() {
    if (document.getElementById("sparlio-about-btn-style")) return;
    const style = document.createElement("style");
    style.id = "sparlio-about-btn-style";
    style.textContent = `
      html, body {
        max-width: 100%;
        overflow-x: hidden;
      }

      /* Shared ? About pill styling */
      #sparlio-about-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        height: 40px;
        padding: 0 14px;
        border-radius: 999px;
        border: 1px solid #e2e0d8;
        background: #ffffff;
        text-decoration: none;
        box-shadow: 0 1px 3px rgba(22, 51, 28, 0.06);
        flex-shrink: 0;
        cursor: pointer;
        transition: background 0.15s ease, transform 0.12s ease;
        box-sizing: border-box;
      }
      #sparlio-about-btn:hover {
        background: #f6f5f0;
      }
      #sparlio-about-btn .sp-q {
        color: #16331c;
        background: #b8f34d;
        width: 20px;
        height: 20px;
        border-radius: 999px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 12px;
        font-weight: 900;
        line-height: 1;
        flex-shrink: 0;
      }
      #sparlio-about-btn .sp-lbl {
        color: #16331c;
        font-size: 13px;
        font-weight: 700;
        line-height: 1;
        white-space: nowrap;
      }

      /* Desktop (> 768px): All controls cleanly on 1 single line */
      @media (min-width: 769px) {
        .sp-header-controls {
          display: inline-flex !important;
          flex-wrap: nowrap !important;
          align-items: center !important;
          gap: 8px !important;
        }
      }

      /* Mobile (<= 768px): Organized 2-row layout, zero staircase mess, zero overflow */
      @media (max-width: 768px) {
        .sp-header-bar {
          display: flex !important;
          flex-wrap: wrap !important;
          align-items: center !important;
          justify-content: space-between !important;
          gap: 10px 8px !important;
          width: 100% !important;
          max-width: 100vw !important;
          box-sizing: border-box !important;
        }
        .sp-header-controls {
          display: contents !important;
        }
        /* Keep Login + ? About on Row 1 (top-right next to sparlio.) */
        .sp-ctrl-login {
          order: 1 !important;
          margin-left: auto !important;
          height: 40px !important;
          padding: 0 13px !important;
          display: inline-flex !important;
          align-items: center !important;
        }
        #sparlio-about-btn {
          order: 2 !important;
          height: 40px !important;
          padding: 0 12px !important;
          margin-left: 0 !important;
        }
        /* Place Standort + DE/EN neatly together on Row 2 */
        .sp-ctrl-location {
          order: 3 !important;
          flex: 1 1 auto !important;
          justify-content: center !important;
          min-height: 42px !important;
        }
        .sp-ctrl-lang {
          order: 4 !important;
          flex: 0 0 auto !important;
          min-height: 42px !important;
        }
      }
    `;
    document.head.appendChild(style);
  }

  function mountSparlioAboutButton() {
    injectHeaderLayoutStyle();

    const existing = document.getElementById("sparlio-about-btn");
    if (existing) existing.remove();

    const btn = document.createElement("a");
    btn.id = "sparlio-about-btn";
    btn.href = "/about.html";
    btn.setAttribute("aria-label", "About und Kurz erklärt öffnen");

    const q = document.createElement("span");
    q.className = "sp-q";
    q.textContent = "?";

    const label = document.createElement("span");
    label.className = "sp-lbl";
    label.textContent = "About";

    btn.appendChild(q);
    btn.appendChild(label);

    const buttons = Array.from(document.querySelectorAll("button, a, [role='button']"));
    const loginBtn = buttons.find((el) => {
      const txt = (el.textContent || "").trim().toLowerCase();
      return txt === "login" || txt.endsWith("login");
    });

    if (loginBtn) {
      loginBtn.classList.add("sp-ctrl-login");
      loginBtn.insertAdjacentElement("afterend", btn);

      const controlsGroup = loginBtn.parentElement;
      if (controlsGroup) {
        controlsGroup.classList.add("sp-header-controls");
        Array.from(controlsGroup.children).forEach((child) => {
          if (child === loginBtn || child === btn) return;
          const t = (child.textContent || "").trim().toLowerCase();
          if (t.includes("standort")) {
            child.classList.add("sp-ctrl-location");
          } else if (t.includes("de") && t.includes("en")) {
            child.classList.add("sp-ctrl-lang");
          }
        });

        const topHeader = controlsGroup.parentElement;
        if (topHeader && topHeader !== document.body) {
          topHeader.classList.add("sp-header-bar");
        }
      }
      return;
    }

    btn.style.position = "fixed";
    btn.style.top = "12px";
    btn.style.right = "12px";
    btn.style.zIndex = "9999";
    document.body.appendChild(btn);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountSparlioAboutButton);
  } else {
    mountSparlioAboutButton();
  }
})();
