/**
 * Legacy About/Hilfe header inject — disabled.
 * Center nav links in sparlio-header.css / page markup own Home · About · Hilfe.
 */
(function () {
  function cleanup() {
    document.querySelectorAll("#sparlio-about-btn, #sparlio-help-btn").forEach((el) => el.remove());
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", cleanup);
  } else {
    cleanup();
  }
})();
