/**
 * Märkte shop detail sheet (bottom sheet mobile / side panel desktop).
 * Typisch categories only from shop data — never invented.
 */
(function () {
  "use strict";

  var KEYWORD_CATEGORY_MAP = [
    { label: "Gewürze", re: /gewürz|spice|masala|garam|cumin|kurkuma|paprika|sumac|zaatar|ras el|baharat/i },
    { label: "Reis", re: /reis|rice|basmati|jasmine|sushi.?reis/i },
    { label: "Nudeln", re: /nudel|noodle|ramen|udon|soba|mie|pasta|vermicelli/i },
    { label: "Halal-Fleisch", re: /halal|lamm|lamb|döner|kuzu/i },
    { label: "Fisch & Meeresfrüchte", re: /fisch|fish|shrimp|prawn|meeresfrüchte|seafood/i },
    { label: "Soße & Paste", re: /soße|sauce|paste|miso|gochujang|sambal|tahini|harissa/i },
    { label: "Tee", re: /tee|tea|chai|matcha/i },
    { label: "Öl & Essig", re: /öl|oil|sesamöl|sesame oil|vinegar|essig/i },
    { label: "Gemüse", re: /gemüse|bok choy|pak choi|okra|aubergine|eggplant|bitter.?gourd|yam|taro/i },
    { label: "Käse & Joghurt", re: /käse|cheese|feta|halloumi|joghurt|labneh|ayran/i },
    { label: "Brot & Fladen", re: /brot|bread|naan|roti|pide|lavash|yufka|chapati/i },
    { label: "Hülsenfrüchte", re: /linse|lentil|kicher|chickpea|dal|bohne|bean|tofu/i },
    { label: "Süßes", re: /süß|sweet|baklava|mochi|dessert/i },
    { label: "Bio-Produkte", re: /bio|organic|ökologisch/i }
  ];

  var TYPE_LABELS = {
    supermarket: "Supermarkt",
    asian: "Asiatisch",
    indian: "Indisch",
    turkish: "Türkisch",
    bio: "Bio",
    specialty: "Fachgeschäft"
  };

  var PRESUME_BY_TYPE = {
    asian: "asiatische Grundzutaten (Reis, Soßen, Nudeln)",
    indian: "indische Gewürze, Dal, Basmati",
    turkish: "Halal-Fleisch, Fladenbrot, Joghurt",
    bio: "Bio- und Naturkostprodukte",
    specialty: "typische Fachsortimente",
    supermarket: "übliche Supermarkt-Artikel"
  };

  var prevMarketSnapshot = null;
  var sheetEl = null;
  var lastPool = [];

  function en() {
    return document.documentElement.lang === "en";
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function escapeAttr(s) {
    return escapeHtml(s).replace(/'/g, "&#39;");
  }

  function shopBlob(shop) {
    return [
      shop && shop.name,
      shop && shop.type,
      shop && shop.raw,
      shop && shop.chain,
      Array.isArray(shop && shop.keywords) ? shop.keywords.join(" ") : "",
      Array.isArray(shop && shop.categories) ? shop.categories.join(" ") : ""
    ].join(" ").toLowerCase();
  }

  function classifyShop(shop) {
    var blob = shopBlob(shop);
    var name = String((shop && shop.name) || "").toLowerCase();
    if (/bio|organic|denn'?s|alnatura|basic\b|superbiomarkt|biomarkt|naturkost/.test(blob) || /bio/.test(name)) {
      return "bio";
    }
    if (/indisch|indian|bollywood|punjabi|taj\b|delhi|bombay|mumbai|masala|thali/.test(blob)) {
      return "indian";
    }
    if (/türk|turk|anatolia|osman|halal|döner|doner|bakkal|gida|gıda|migros|bim\b/.test(blob)) {
      return "turkish";
    }
    if (/asia|asiat|chines|japan|korean|thai|vietnam|philippin|orient.?gourmet|go asia|dong\b|tokyo|hanam|sushi|ramen|kimchi/.test(blob)) {
      return "asian";
    }
    if (typeof window.isMajorSupermarket === "function" && window.isMajorSupermarket(shop)) {
      return "supermarket";
    }
    if (/supermarkt|supermarket|rewe|edeka|aldi|lidl|penny|netto|kaufland|norma|real\b/.test(blob)) {
      return "supermarket";
    }
    return "specialty";
  }

  function typeLabel(key) {
    return TYPE_LABELS[key] || "";
  }

  function isSpecialtyShop(shop) {
    return classifyShop(shop) !== "supermarket";
  }

  function getTypicalCategories(shop) {
    if (!shop) return [];
    if (Array.isArray(shop.categories) && shop.categories.length) {
      return shop.categories.map(function (c) { return String(c || "").trim(); }).filter(Boolean).slice(0, 4);
    }
    var cuisine = shop.cuisine ? String(shop.cuisine) : "";
    if (!cuisine && shop.type && /·/.test(shop.type)) {
      cuisine = String(shop.type).split("·").slice(1).join("·").trim();
    }
    if (cuisine) {
      var fromCuisine = cuisine.split(/[;,/|]+/).map(function (s) { return s.trim(); }).filter(Boolean);
      if (fromCuisine.length) {
        return fromCuisine.slice(0, 4).map(function (c) {
          return c.charAt(0).toUpperCase() + c.slice(1);
        });
      }
    }
    var kws = Array.isArray(shop.keywords) ? shop.keywords : [];
    if (!kws.length) return [];
    var joined = kws.join(" ");
    var cats = [];
    KEYWORD_CATEGORY_MAP.forEach(function (row) {
      if (cats.length >= 4) return;
      if (row.re.test(joined)) cats.push(row.label);
    });
    return cats.slice(0, 4);
  }

  function hasStockData(shop) {
    if (!shop) return false;
    if (shop.hasStockData === false || shop.has_stock_data === false) return false;
    if (shop.hasStockData === true || shop.has_stock_data === true) return true;
    // Heuristic: real enrichment always sets availableNames array (possibly empty)
    // Fallback specialty without scoring may lack both arrays
    if (shop._noStockData) return false;
    return Array.isArray(shop.availableNames) || Array.isArray(shop.available_names) ||
      Array.isArray(shop.missingNames) || Array.isArray(shop.missing_names);
  }

  function formatAvailTime() {
    try {
      return new Date().toLocaleTimeString(en() ? "en-GB" : "de-DE", { hour: "2-digit", minute: "2-digit" });
    } catch (_) {
      return "";
    }
  }

  function findNextBestForItem(itemName, excludeShop, pool) {
    var low = String(itemName || "").toLowerCase().trim();
    if (!low) return null;
    var best = null;
    (pool || []).forEach(function (s) {
      if (!s || s === excludeShop) return;
      if (excludeShop && s.name === excludeShop.name &&
          Math.abs((s.distNum || s.distKm || 0) - (excludeShop.distNum || excludeShop.distKm || 0)) < 0.05) {
        return;
      }
      if (s.hasStockData === false || s.has_stock_data === false) return;
      var avail = s.availableNames || s.available_names || [];
      var hit = avail.some(function (n) { return String(n).toLowerCase().trim() === low; });
      if (!hit) return;
      var d = typeof s.distNum === "number" ? s.distNum : (typeof s.distKm === "number" ? s.distKm : 999);
      if (!best || d < (best.distNum != null ? best.distNum : best.distKm || 999)) best = s;
    });
    return best;
  }

  function ensureSheet() {
    if (sheetEl) return sheetEl;
    sheetEl = document.createElement("div");
    sheetEl.id = "market-shop-sheet";
    sheetEl.className = "mss-root";
    sheetEl.hidden = true;
    sheetEl.setAttribute("aria-hidden", "true");
    sheetEl.innerHTML =
      '<div class="mss-backdrop" data-mss-close="1"></div>' +
      '<div class="mss-sheet" role="dialog" aria-modal="true" aria-labelledby="mss-title">' +
      '<div class="mss-top">' +
      '<button type="button" class="mss-close" data-mss-close="1" aria-label="Schließen">✕</button>' +
      '<h2 class="mss-title" id="mss-title"></h2>' +
      "</div>" +
      '<div class="mss-body" id="mss-body"></div>' +
      "</div>";
    document.body.appendChild(sheetEl);
    sheetEl.addEventListener("click", function (e) {
      var t = e.target;
      if (t && t.closest && t.closest("[data-mss-close]")) closeSheet();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && sheetEl && !sheetEl.hidden) closeSheet();
    });
    return sheetEl;
  }

  function closeSheet() {
    if (!sheetEl) return;
    sheetEl.classList.remove("is-open");
    sheetEl.hidden = true;
    sheetEl.setAttribute("aria-hidden", "true");
  }

  function resolveFromPool(shopOrMarket) {
    if (!shopOrMarket) return null;
    var name = shopOrMarket.name || shopOrMarket.displayName || shopOrMarket.shopName;
    var dist = shopOrMarket.distNum != null ? shopOrMarket.distNum : shopOrMarket.distKm;
    var found = lastPool.find(function (s) {
      return s && s.name === name &&
        (dist == null || Math.abs((s.distNum != null ? s.distNum : s.distKm || 0) - dist) < 0.05);
    }) || lastPool.find(function (s) { return s && s.name === name; });
    if (found) return found;
    if (shopOrMarket._shop) return shopOrMarket._shop;
    return shopOrMarket;
  }

  function openHoursText(shop) {
    if (shop.openingHours || shop.opening_hours) {
      return String(shop.openingHours || shop.opening_hours);
    }
    if (shop.openLabel) return String(shop.openLabel);
    if (typeof window.getSparlioOpenStatus === "function") {
      var st = window.getSparlioOpenStatus(shop);
      return (st && st.label) || "";
    }
    return "";
  }

  function openShopSheet(shopOrMarket) {
    var shop = resolveFromPool(shopOrMarket);
    if (!shop || !shop.name) return;
    ensureSheet();
    var title = sheetEl.querySelector("#mss-title");
    var body = sheetEl.querySelector("#mss-body");
    if (title) title.textContent = shop.name;

    var tKey = classifyShop(shop);
    var tLab = typeLabel(tKey);
    var dist = shop.dist || (shop.distNum != null ? shop.distNum + " km" :
      (shop.distKm != null ? shop.distKm + " km" : ""));
    var openSt = typeof window.getSparlioOpenStatus === "function"
      ? window.getSparlioOpenStatus(shop)
      : { isOpen: shop.isOpenNow !== false, label: shop.openLabel || "", short: "" };
    var routeUrl = shop.routeUrl || "";
    if (!routeUrl && shop.lat != null && shop.lon != null) {
      routeUrl = "https://www.google.com/maps/dir/?api=1&destination=" +
        encodeURIComponent(shop.lat + "," + shop.lon);
    }

    var stockOk = hasStockData(shop);
    var avail = Array.isArray(shop.availableNames) ? shop.availableNames :
      (Array.isArray(shop.available_names) ? shop.available_names : []);
    var miss = Array.isArray(shop.missingNames) ? shop.missingNames :
      (Array.isArray(shop.missing_names) ? shop.missing_names : []);
    var typical = getTypicalCategories(shop);
    var hours = openHoursText(shop);
    var rating = shop.rating || "";
    var score = shop.score || (shop.scoreNum != null ? shop.scoreNum + " / 100" : "");
    var transport = shop.routeText || shop.walkPill || shop.transitPill || "";
    if (!transport && typeof window.buildSparlioTransportStrip === "function") {
      try {
        var strip = window.buildSparlioTransportStrip(
          shop.distNum != null ? shop.distNum : shop.distKm || 1,
          shop.name
        );
        transport = (strip && strip.text) || "";
      } catch (_) {}
    }

    var html = "";
    html += '<div class="mss-meta">';
    if (tLab && tKey !== "supermarket") {
      html += '<span class="mss-type-label">' + escapeHtml(tLab === "Fachgeschäft" ? (en() ? "Specialty" : "Fachgeschäft") : tLab) + "</span>";
    } else if (tLab) {
      html += '<span class="mss-type-label">' + escapeHtml(tLab) + "</span>";
    }
    if (dist) html += "<span>" + escapeHtml(dist) + "</span>";
    if (openSt && openSt.isOpen) {
      html += "<span>" + escapeHtml(openSt.short || openSt.label || (en() ? "Open" : "Geöffnet")) + "</span>";
    } else {
      html += '<span class="mss-closed-muted">' +
        escapeHtml((openSt && (openSt.short || openSt.label)) || (en() ? "Closed" : "Geschlossen")) +
        "</span>";
    }
    if (routeUrl) {
      html += '<a class="mss-route" href="' + escapeAttr(routeUrl) +
        '" target="_blank" rel="noopener noreferrer">Route ↗</a>';
    }
    html += "</div>";

    if (hours) {
      html += '<p class="mss-hours">' +
        (en() ? "Hours: " : "Öffnungszeiten: ") + escapeHtml(hours) + "</p>";
    }

    if (rating || score || transport) {
      html += '<div class="mss-section"><h3>' +
        (en() ? "Details" : "Details") + "</h3><div class=\"mss-stats\">";
      if (rating) html += "<span>★ " + escapeHtml(String(rating)) + "</span>";
      if (score) html += "<span>" + (en() ? "Score " : "Score ") + escapeHtml(String(score)) + "</span>";
      if (transport) html += "<span>" + escapeHtml(transport) + "</span>";
      if (shop.walkPill) html += "<span>" + escapeHtml(shop.walkPill) + "</span>";
      if (shop.transitPill) html += "<span>" + escapeHtml(shop.transitPill) + "</span>";
      html += "</div></div>";
    }

    if (!stockOk) {
      var presume = PRESUME_BY_TYPE[tKey] || PRESUME_BY_TYPE.specialty;
      html += '<div class="mss-section"><h3>' +
        (en() ? "Likely has" : "Hat vermutlich") + "</h3>";
      html += '<p class="mss-presume">' +
        (en() ? "Likely has: " : "Hat vermutlich: ") + escapeHtml(presume) +
        "</p></div>";
    } else {
      html += '<div class="mss-section"><h3>' +
        (en() ? "Has from your list" : "Hat von deiner Liste") + "</h3>";
      if (avail.length) {
        html += avail.map(function (n) {
          return '<div class="mss-item"><span class="mss-dot mss-dot-ok"></span>' +
            escapeHtml(n) + "</div>";
        }).join("");
      } else {
        html += '<p class="mss-empty">' +
          (en() ? "No matching items (or empty list)." : "Keine passenden Artikel (oder leere Liste).") +
          "</p>";
      }
      html += "</div>";

      html += '<div class="mss-section"><h3>' +
        (en() ? "Doesn't have" : "Hat nicht") + "</h3>";
      if (miss.length) {
        html += miss.map(function (n) {
          var alt = findNextBestForItem(n, shop, lastPool);
          var row = '<div class="mss-item" style="flex-direction:column;gap:0.15rem">' +
            '<div style="display:flex;gap:0.45rem;align-items:flex-start">' +
            '<span class="mss-dot mss-dot-miss"></span><span>' + escapeHtml(n) + "</span></div>";
          if (alt && alt.name) {
            var altDist = alt.dist || (alt.distNum != null ? alt.distNum + " km" :
              (alt.distKm != null ? alt.distKm + " km" : ""));
            row += '<button type="button" class="mss-miss-alt" data-mss-open-alt="' +
              escapeAttr(alt.name) + '" data-mss-alt-dist="' +
              escapeAttr(String(alt.distNum != null ? alt.distNum : alt.distKm || "")) + '">' +
              (en() ? "Next best: " : "Nächstbester: ") + escapeHtml(alt.name) +
              (altDist ? " · " + escapeHtml(altDist) : "") +
              "</button>";
          }
          row += "</div>";
          return row;
        }).join("");
      } else {
        html += '<p class="mss-empty">' +
          (en() ? "Nothing missing for this list." : "Für diese Liste fehlt nichts.") +
          "</p>";
      }
      html += "</div>";
    }

    if (typical.length >= 2) {
      html += '<div class="mss-section"><h3>' +
        (en() ? "Typical for this market" : "Typisch für diesen Markt") + "</h3>";
      html += '<div class="mss-typical">' +
        typical.slice(0, 4).map(function (c) {
          return "<span>" + escapeHtml(c) + "</span>";
        }).join("") +
        "</div></div>";
    }

    html += '<div class="mss-actions">';
    html += '<div class="mss-actions-row">';
    html += '<button type="button" class="mss-btn-primary" id="mss-choose">' +
      (en() ? "Choose market" : "Markt wählen") + "</button>";
    html += '<button type="button" class="mss-btn-secondary" id="mss-to-liste">' +
      (en() ? "List & Order" : "Liste & Bestellen") + "</button>";
    html += "</div>";
    if (prevMarketSnapshot && prevMarketSnapshot.name && prevMarketSnapshot.name !== shop.name) {
      html += '<button type="button" class="mss-btn-back" id="mss-restore">' +
        (en() ? "Back to " : "Zurück zu ") + escapeHtml(prevMarketSnapshot.name) +
        "</button>";
    }
    html += "</div>";

    html += '<p class="mss-note">' +
      (en()
        ? "Availability estimated, as of " + formatAvailTime()
        : "Verfügbarkeit geschätzt, Stand " + formatAvailTime()) +
      "</p>";

    body.innerHTML = html;

    var chooseBtn = body.querySelector("#mss-choose");
    if (chooseBtn) {
      chooseBtn.addEventListener("click", function () { chooseThisMarket(shop); });
    }
    var toListeBtn = body.querySelector("#mss-to-liste");
    if (toListeBtn) {
      toListeBtn.addEventListener("click", function () {
        // Select this market, then go Liste to review/confirm before ordering
        chooseThisMarket(shop);
        if (typeof window.switchTab === "function") window.switchTab("liste");
      });
    }
    var restoreBtn = body.querySelector("#mss-restore");
    if (restoreBtn) {
      restoreBtn.addEventListener("click", function () { restorePreviousMarket(); });
    }
    body.querySelectorAll("[data-mss-open-alt]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var nm = btn.getAttribute("data-mss-open-alt");
        var dd = parseFloat(btn.getAttribute("data-mss-alt-dist") || "");
        var alt = lastPool.find(function (s) {
          return s && s.name === nm &&
            (isNaN(dd) || Math.abs((s.distNum != null ? s.distNum : s.distKm || 0) - dd) < 0.05);
        }) || lastPool.find(function (s) { return s && s.name === nm; });
        if (alt) openShopSheet(alt);
      });
    });

    sheetEl.hidden = false;
    sheetEl.setAttribute("aria-hidden", "false");
    requestAnimationFrame(function () { sheetEl.classList.add("is-open"); });
  }

  function snapshotCurrentMarket() {
    var m = typeof window.getSelectedMarket === "function" ? window.getSelectedMarket() : null;
    if (!m) return null;
    return { name: m.name || m.displayName || m.shopName || "", market: m };
  }

  function chooseThisMarket(shop) {
    var current = snapshotCurrentMarket();
    if (current && current.name && current.name !== shop.name) {
      prevMarketSnapshot = current;
    }
    if (typeof window.chooseMarket === "function") {
      var markets = typeof window.getMarkets === "function" ? window.getMarkets() : [];
      var m = markets.find(function (x) {
        return x && (x.name === shop.name || x.displayName === shop.name);
      });
      if (!m && typeof window.shopToMarket === "function") {
        m = window.shopToMarket(shop, 0);
      }
      if (!m) {
        m = {
          id: "mss-" + String(shop.name || "").toLowerCase().replace(/\s+/g, "-"),
          name: shop.name,
          displayName: shop.name,
          shopName: shop.name,
          chain: shop.chain || "",
          factor: shop.factor || 1,
          score: shop.score || "0 / 100",
          scoreNum: shop.scoreNum || 0,
          availableNames: shop.availableNames || [],
          missingNames: shop.missingNames || [],
          distKm: shop.distNum != null ? shop.distNum : shop.distKm,
          distLabel: shop.dist || "",
          routeUrl: shop.routeUrl || "",
          lat: shop.lat,
          lon: shop.lon,
          keywords: shop.keywords || [],
          categories: shop.categories || []
        };
      }
      m._shop = shop;
      window.chooseMarket(m);
    }
    closeSheet();
  }

  function restorePreviousMarket() {
    if (!prevMarketSnapshot || !prevMarketSnapshot.market) return;
    var target = prevMarketSnapshot.market;
    prevMarketSnapshot = snapshotCurrentMarket();
    if (typeof window.chooseMarket === "function") window.chooseMarket(target);
    closeSheet();
  }

  window.SparlioMarketShop = {
    classify: classifyShop,
    typeLabel: typeLabel,
    isSpecialty: isSpecialtyShop,
    getTypicalCategories: getTypicalCategories,
    hasStockData: hasStockData,
    open: openShopSheet,
    close: closeSheet,
    setPool: function (shops) { lastPool = Array.isArray(shops) ? shops.slice() : []; },
    getPool: function () { return lastPool.slice(); },
    formatAvailTime: formatAvailTime,
    presumeLabel: function (shop) {
      var k = classifyShop(shop);
      return PRESUME_BY_TYPE[k] || PRESUME_BY_TYPE.specialty;
    }
  };
})();
