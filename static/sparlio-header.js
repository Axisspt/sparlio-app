/**
 * Responsive header modes (measured, not fixed breakpoints):
 *  wide   — 1 row: logo | nav+Aa | address | langs+Login
 *  mid    — 2 rows: logo | nav+Aa | langs+Login ; address full width
 *  tablet — 3 rows: logo | langs+Login ; Home…About Help…Aa ; address
 *  phone  — compact 3 rows; Help may sit beside address if it won't fit on nav row
 */
(function () {
  const GAP = 12;

  function contentWidth(el) {
    if (!el) return 0;
    return Math.ceil(Math.max(el.scrollWidth || 0, el.offsetWidth || 0));
  }

  function wantLoc(header) {
    const page = header.getAttribute("data-sp-page") || "start";
    return page !== "other" && page !== "bestellen" && page !== "konto";
  }

  function ensureLocInner(slotLoc, loc) {
    let inner = slotLoc.querySelector(".sp-header-locrow-inner");
    if (!inner) {
      inner = document.createElement("div");
      inner.className = "sp-header-locrow-inner";
      slotLoc.appendChild(inner);
    }
    if (loc && loc.parentElement !== inner) inner.appendChild(loc);
    return inner;
  }

  function parkHelpInMid(header, help) {
    const mid = header.querySelector(".sp-nav-mid");
    if (!mid || !help) return;
    mid.appendChild(help);
  }

  function place(header, mode, helpOnLoc) {
    const inline = header.querySelector(".sp-hdr-slot-inline");
    const slotNav = header.querySelector(".sp-hdr-slot-nav");
    const slotLoc = header.querySelector(".sp-hdr-slot-loc");
    const tools = header.querySelector(".sp-header-navtools");
    const loc = header.querySelector(".sp-header-loc");
    const help = header.querySelector("#sp-nav-help");
    const right = header.querySelector(".sp-header-right");
    const cluster = header.querySelector(".sp-header-lang-cluster");
    const login = right && right.querySelector(
      "#hdr-konto, .sp-ctrl-login, a[href*='konto'], a[href*='view-konto']"
    );
    if (!inline || !slotNav || !slotLoc || !tools || !loc || !right) return;

    // Langs always with Login on row 1
    if (cluster) {
      if (login) login.insertAdjacentElement("beforebegin", cluster);
      else right.appendChild(cluster);
    }

    if (help && !helpOnLoc) parkHelpInMid(header, help);

    if (mode === "wide") {
      inline.appendChild(tools);
      if (wantLoc(header)) inline.appendChild(loc);
      else slotLoc.appendChild(loc);
    } else if (mode === "mid") {
      inline.appendChild(tools);
      ensureLocInner(slotLoc, loc);
    } else {
      // tablet / phone — nav tools on dedicated row
      slotNav.appendChild(tools);
      const inner = ensureLocInner(slotLoc, loc);
      if (help && helpOnLoc) inner.appendChild(help);
      else if (help) parkHelpInMid(header, help);
    }

    header.setAttribute("data-sp-hdr", mode);
    header.classList.toggle("is-help-on-loc", !!helpOnLoc);
  }

  function measure(header) {
    const row1 = header.querySelector(".sp-header-row1");
    const brand = header.querySelector(".sp-brand");
    const right = header.querySelector(".sp-header-right");
    const inline = header.querySelector(".sp-hdr-slot-inline");
    const slotNav = header.querySelector(".sp-hdr-slot-nav");
    const slotLoc = header.querySelector(".sp-hdr-slot-loc");
    const tools = header.querySelector(".sp-header-navtools");
    const loc = header.querySelector(".sp-header-loc");
    const help = header.querySelector("#sp-nav-help");
    const cluster = header.querySelector(".sp-header-lang-cluster");
    if (!row1 || !brand || !right || !inline || !slotNav || !slotLoc || !tools || !loc) return;

    // Normalize: tools + loc inline (un-stretched) for natural widths; langs with Login
    parkHelpInMid(header, help);
    inline.appendChild(tools);
    inline.appendChild(loc);
    loc.style.flex = "0 0 auto";
    loc.style.width = "auto";
    loc.style.minWidth = "0";
    if (cluster) {
      const login = right.querySelector(
        "#hdr-konto, .sp-ctrl-login, a[href*='konto'], a[href*='view-konto']"
      );
      if (login) login.insertAdjacentElement("beforebegin", cluster);
      else right.appendChild(cluster);
    }

    // Always measure full bag + "sparlio." — never under-reserve (that caused clip)
    const brandName = brand.querySelector(".sp-brand-name");
    const prevNameDisplay = brandName ? brandName.style.display : "";
    const prevBrandFlex = brand.style.flex;
    const prevBrandMin = brand.style.minWidth;
    if (brandName) brandName.style.display = "block";
    brand.style.flex = "0 0 auto";
    brand.style.minWidth = "max-content";

    const rowW = Math.floor(row1.getBoundingClientRect().width);
    const brandW = Math.max(Math.ceil(contentWidth(brand)), 120);
    const rightW = contentWidth(right);
    const toolsW = contentWidth(tools);
    const locBtn = loc.querySelector("#sp-header-location-btn, #sp-static-location") || loc;
    // Address may ellipsis on row 1 — budget a compact chip, not full text width
    const locW = Math.min(Math.max(contentWidth(locBtn), 150), 200);

    brand.style.flex = prevBrandFlex;
    brand.style.minWidth = prevBrandMin;
    if (brandName) brandName.style.display = prevNameDisplay;
    loc.style.flex = "";
    loc.style.width = "";
    loc.style.minWidth = "";

    const showLoc = wantLoc(header);
    const inner = rowW - brandW - rightW - GAP * 2;

    let mode = "wide";
    if (showLoc && inner < toolsW + locW + GAP) mode = "mid";
    if (inner < toolsW + GAP || (!showLoc && inner < toolsW)) mode = "tablet";

    // Phone: tighter top bar (logo + right only) — treat as tablet layout + compact CSS
    // Switch to phone when tools don't fit beside logo+right even without address
    // (already tablet). Use width heuristic for compact sizing + Help overflow.
    const phone = rowW < 520 || mode === "tablet" && rowW < 640;
    if (phone && mode !== "wide" && mode !== "mid") mode = "phone";
    // If mid but very narrow, escalate
    if (mode === "mid" && rowW < 560) mode = "tablet";
    if (mode === "tablet" && rowW < 520) mode = "phone";

    let helpOnLoc = false;
    if (mode === "phone" && help) {
      // Probe: Home + About + Help + Aa on nav row?
      place(header, "phone", false);
      const navW = Math.floor(slotNav.getBoundingClientRect().width) || rowW;
      const home = header.querySelector("#sp-nav-home");
      const about = header.querySelector("#sp-nav-about");
      const aa = tools.querySelector(".sp-text-size");
      const need =
        contentWidth(home) +
        contentWidth(about) +
        contentWidth(help) +
        contentWidth(aa) +
        GAP * 3;
      helpOnLoc = need > navW - 8;
    }

    place(header, mode, helpOnLoc);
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
    window.addEventListener("sparlio-text-size", schedule);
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
    const allowed = { start: 1, liste: 1, other: 1, bestellen: 1, konto: 1 };
    const p = allowed[page] ? page : "start";
    document.querySelectorAll(".sp-site-header").forEach((header) => {
      header.setAttribute("data-sp-page", p);
    });
    // Batch measure in one frame to avoid sticky-header height flicker mid-tab-switch
    requestAnimationFrame(function () {
      document.querySelectorAll(".sp-site-header").forEach(measure);
    });
  };
})();
