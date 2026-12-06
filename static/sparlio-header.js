/**
 * Header layout: logo + globe/Login stay on row 1.
 * Nav (DE/EN + links) and address move between slots by available width.
 *
 * wide   → row1: logo | nav + address | globe Login
 * mid    → row1: logo | nav | globe Login ; row2: address
 * narrow → row1: logo | globe Login ; row2: nav ; row3: address
 */
(function () {
  const GAP = 16;
  const LOC_FIT = 240; // min room needed beside nav for address on row 1
  const NAV_MIN = 210;

  function contentWidth(el) {
    if (!el) return 0;
    return Math.ceil(Math.max(el.scrollWidth || 0, el.offsetWidth || 0));
  }

  function place(header, mode) {
    const inline = header.querySelector(".sp-hdr-slot-inline");
    const slotNav = header.querySelector(".sp-hdr-slot-nav");
    const slotLoc = header.querySelector(".sp-hdr-slot-loc");
    const nav = header.querySelector(".sp-header-nav");
    const loc = header.querySelector(".sp-header-loc");
    if (!inline || !slotNav || !slotLoc || !nav || !loc) return;

    if (mode === "wide") {
      inline.appendChild(nav);
      inline.appendChild(loc);
    } else if (mode === "mid") {
      inline.appendChild(nav);
      slotLoc.appendChild(loc);
    } else {
      slotNav.appendChild(nav);
      slotLoc.appendChild(loc);
    }
    header.setAttribute("data-sp-hdr", mode);
  }

  function measure(header) {
    const row1 = header.querySelector(".sp-header-row1");
    const brand = header.querySelector(".sp-brand");
    const right = header.querySelector(".sp-header-right");
    const inline = header.querySelector(".sp-hdr-slot-inline");
    const nav = header.querySelector(".sp-header-nav");
    const loc = header.querySelector(".sp-header-loc");
    if (!row1 || !brand || !right || !inline || !nav || !loc) return;

    // Park nav inline alone so its width isn't affected by a stretched address
    inline.appendChild(nav);
    slotParkLoc(header, loc);

    const brandW = contentWidth(brand);
    const rightW = contentWidth(right);
    const navW = Math.max(contentWidth(nav), NAV_MIN);
    const locBtn = loc.querySelector("#sp-header-location-btn, #sp-static-location") || loc;
    const locNatural = contentWidth(locBtn);
    const locNeed = Math.max(180, Math.min(360, locNatural));
    const avail = Math.floor(row1.getBoundingClientRect().width);
    const inner = avail - brandW - rightW - GAP * 2;
    const page = header.getAttribute("data-sp-page") || "start";
    const wantLoc = page !== "other" && page !== "bestellen";

    let mode = "wide";
    if (inner < navW || inner < NAV_MIN) mode = "narrow";
    else if (wantLoc && inner < navW + locNeed + GAP) mode = "mid";
    place(header, mode);
  }

  function slotParkLoc(header, loc) {
    const slotLoc = header.querySelector(".sp-hdr-slot-loc");
    if (slotLoc) slotLoc.appendChild(loc);
  }

  function bind(header) {
    if (header.__spHdrBound) return;
    header.__spHdrBound = true;
    let raf = 0;
    const schedule = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        measure(header);
      });
    };
    measure(header);
    if (typeof ResizeObserver !== "undefined") {
      const ro = new ResizeObserver(schedule);
      ro.observe(header);
      const row1 = header.querySelector(".sp-header-row1");
      if (row1) ro.observe(row1);
      header.__spHdrRo = ro;
    }
    window.addEventListener("resize", schedule);
    window.addEventListener("load", schedule);
    setTimeout(schedule, 60);
    setTimeout(schedule, 400);
  }

  function boot() {
    document.querySelectorAll(".sp-site-header").forEach(bind);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  window.sparlioHeaderLayoutRefresh = function () {
    document.querySelectorAll(".sp-site-header").forEach(measure);
  };

  window.sparlioHeaderSetPage = function (page) {
    const allowed = { start: 1, liste: 1, other: 1, bestellen: 1 };
    const p = allowed[page] ? page : "start";
    document.querySelectorAll(".sp-site-header").forEach((header) => {
      header.setAttribute("data-sp-page", p);
      measure(header);
    });
  };
})();
