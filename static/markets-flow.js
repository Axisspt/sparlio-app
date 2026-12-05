/**
 * Markets page helpers: Start → Märkte wiring.
 * Jump pill / specialty accordion removed (one ranked list).
 */
(function () {
  function jumpToNearby() {
    var target = document.getElementById("alt-markets-cards");
    if (!target || typeof target.scrollIntoView !== "function") return;
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function wireStartAltMarkets() {
    var btn = document.getElementById("t-alt-markets");
    if (!btn || btn.__mfBound) return;
    btn.__mfBound = true;
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      if (typeof window.switchTab === "function") window.switchTab("maerkte");
    });
  }

  function boot() {
    wireStartAltMarkets();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  window.SparlioMarketsFlow = {
    jumpToNearby: jumpToNearby,
    syncJumpLabel: function () {},
  };
})();
