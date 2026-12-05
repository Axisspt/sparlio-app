/**
 * Compatibility shim — implementation lives in pricing-provider.js.
 * Keeps older script tags / references to SparlioPricing working.
 */
(function () {
  if (window.SparlioPricingProvider && !window.SparlioPricing) {
    window.SparlioPricing = window.SparlioPricingProvider;
  }
})();
