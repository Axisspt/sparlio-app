/**
 * sparlio. text size: Small / Medium / Large (ideal ~14 / 16 / 18.5 px root)
 * Persists in localStorage; scales rem-based UI via html font-size.
 */
(function () {
  var KEY = "sparlio_text_size_v1";
  var SIZES = {
    s: { px: "14px", label: "S", titleDe: "Klein", titleEn: "Small" },
    m: { px: "16px", label: "M", titleDe: "Mittel", titleEn: "Medium" },
    l: { px: "18.5px", label: "L", titleDe: "Groß", titleEn: "Large" },
  };

  function normalize(v) {
    v = String(v || "").toLowerCase();
    if (v === "s" || v === "small") return "s";
    if (v === "l" || v === "large") return "l";
    return "m";
  }

  function current() {
    try {
      return normalize(localStorage.getItem(KEY) || "m");
    } catch (_) {
      return "m";
    }
  }

  function apply(size) {
    size = normalize(size);
    try {
      localStorage.setItem(KEY, size);
    } catch (_) {}
    document.documentElement.setAttribute("data-text-size", size);
    document.documentElement.style.fontSize = SIZES[size].px;
    // Sync legacy help toggle class
    document.documentElement.classList.toggle("large-text", size === "l");
    paint();
    try {
      window.dispatchEvent(new CustomEvent("sparlio-text-size", { detail: { size: size } }));
    } catch (_) {}
  }

  function paint() {
    var size = current();
    document.querySelectorAll("[data-text-size-btn]").forEach(function (btn) {
      var on = normalize(btn.getAttribute("data-text-size-btn")) === size;
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.classList.toggle("is-active", on);
    });
  }

  function bind() {
    document.querySelectorAll("[data-text-size-btn]").forEach(function (btn) {
      if (btn.__spTextBound) return;
      btn.__spTextBound = true;
      btn.addEventListener("click", function () {
        apply(btn.getAttribute("data-text-size-btn"));
      });
    });
    paint();
  }

  function boot() {
    apply(current());
    bind();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  // Re-bind when About/Help panels inject late
  window.sparlioTextSizeRefresh = function () {
    bind();
    paint();
  };
  window.sparlioSetTextSize = apply;
  window.sparlioGetTextSize = current;
})();
