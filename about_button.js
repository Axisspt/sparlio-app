(function () {
  function injectResponsiveStyle() {
    if (document.getElementById("sparlio-about-btn-style")) return;
    const style = document.createElement("style");
    style.id = "sparlio-about-btn-style";
    style.textContent = `
      html, body {
        max-width: 100%;
        overflow-x: hidden;
      }
      #sparlio-about-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        min-height: 44px;
        padding: 0 14px;
        margin-left: 8px;
        border-radius: 999px;
        border: 1px solid #e2e0d8;
        background: #ffffff;
        text-decoration: none;
        box-shadow: 0 1px 3px rgba(22, 51, 28, 0.06);
        flex-shrink: 0;
        vertical-align: middle;
        cursor: pointer;
        transition: transform 0.12s ease, background 0.12s ease;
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
        font-size: 13px;
        font-weight: 900;
        line-height: 1;
      }
      #sparlio-about-btn .sp-lbl {
        color: #16331c;
        font-size: 13px;
        font-weight: 700;
        line-height: 1;
      }
      @media (max-width: 680px) {
        header, nav, .topbar, .header {
          max-width: 100vw !important;
          box-sizing: border-box !important;
        }
        #sparlio-about-btn {
          min-height: 48px;
          min-width: 48px;
          padding: 4px 10px;
          margin-left: 4px;
          flex-direction: column;
          gap: 2px;
        }
        #sparlio-about-btn .sp-lbl {
          font-size: 10px;
        }
      }
    `;
    document.head.appendChild(style);
  }

  function mountSparlioAboutButton() {
    injectResponsiveStyle();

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
      const parent = loginBtn.parentElement;
      if (parent && window.innerWidth <= 680) {
        parent.style.flexWrap = "wrap";
        parent.style.justifyContent = "flex-end";
        parent.style.rowGap = "6px";
      }
      loginBtn.insertAdjacentElement("afterend", btn);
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
