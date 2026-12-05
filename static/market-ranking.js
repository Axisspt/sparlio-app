/**
 * Browser mirror of services/marketRanking — one ranked list, no type grouping.
 * Sort: most ticked available → nearest → open before closed.
 * Empty ticked list → distance only (then open before closed).
 */
(function (global) {
  "use strict";

  function norm(s) {
    return String(s == null ? "" : s).trim().toLowerCase();
  }

  function availCount(shop, ticked) {
    if (!ticked || !ticked.length) return 0;
    if (shop.hasStockData === false || shop.has_stock_data === false) return 0;
    var avail = shop.availableNames || shop.available_names || [];
    var set = Object.create(null);
    for (var i = 0; i < avail.length; i++) set[norm(avail[i])] = true;
    var n = 0;
    for (var j = 0; j < ticked.length; j++) {
      if (set[norm(ticked[j])]) n++;
    }
    return n;
  }

  function distOf(shop) {
    var d = shop.distKm != null ? shop.distKm : shop.dist_km != null ? shop.dist_km : shop.distNum;
    var n = Number(d);
    return isFinite(n) ? n : 9999;
  }

  function isOpenOf(shop) {
    if (typeof shop.isOpenNow === "boolean") return shop.isOpenNow;
    if (typeof shop.is_open === "boolean") return shop.is_open;
    if (typeof shop.isOpen === "boolean") return shop.isOpen;
    return true;
  }

  /**
   * @param {Array<object>} shops
   * @param {Array<string>} tickedItemNames
   * @returns {Array<object>}
   */
  function rankShops(shops, tickedItemNames) {
    var ticked = (tickedItemNames || [])
      .map(function (n) { return String(n == null ? "" : n).trim(); })
      .filter(Boolean);
    var empty = ticked.length === 0;
    var list = (shops || []).slice();

    list.sort(function (a, b) {
      var da = distOf(a);
      var db = distOf(b);
      var oa = isOpenOf(a) ? 0 : 1;
      var ob = isOpenOf(b) ? 0 : 1;
      if (empty) {
        if (da !== db) return da - db;
        if (oa !== ob) return oa - ob;
        return String(a.name || "").localeCompare(String(b.name || ""));
      }
      var aa = availCount(a, ticked);
      var ab = availCount(b, ticked);
      if (aa !== ab) return ab - aa;
      if (da !== db) return da - db;
      if (oa !== ob) return oa - ob;
      return String(a.name || "").localeCompare(String(b.name || ""));
    });

    return list.map(function (shop, idx) {
      var out = Object.assign({}, shop);
      var ac = availCount(shop, ticked);
      out.availCount = ac;
      out.avail_count = ac;
      out.availTotal = ticked.length;
      out.avail_total = ticked.length;
      out.rankIndex = idx;
      out.rank_index = idx;
      out.isBestForList = idx === 0 && list.length > 0;
      out.is_best_for_list = out.isBestForList;
      out.distKm = distOf(shop);
      out.dist_km = out.distKm;
      out.isOpenNow = isOpenOf(shop);
      out.is_open = out.isOpenNow;
      return out;
    });
  }

  function nextRadiusKm(current, options) {
    var opts = options || [1, 2.5, 5, 10];
    var cur = Number(current);
    for (var i = 0; i < opts.length; i++) {
      if (opts[i] > cur + 0.001) return opts[i];
    }
    return null;
  }

  global.SparlioMarketRanking = {
    rankShops: rankShops,
    availCount: availCount,
    nextRadiusKm: nextRadiusKm,
  };
})(typeof window !== "undefined" ? window : globalThis);
