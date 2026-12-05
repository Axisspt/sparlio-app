/**
 * Sparlio Pricing Provider — realistic German chain pricing, Angebote & stock.
 * Public API: window.SparlioPricingProvider and window.SparlioPricing (alias).
 * Swap internals later for Apify / Open Prices without UI changes.
 */
(function (global) {
  "use strict";

  var CHAIN = {
    aldi: { key: "aldi", label: "Aldi", factor: 0.86, offerRate: 0.26, stockBias: 0.12 },
    lidl: { key: "lidl", label: "Lidl", factor: 0.89, offerRate: 0.28, stockBias: 0.1 },
    penny: { key: "penny", label: "Penny", factor: 0.9, offerRate: 0.22, stockBias: 0.08 },
    netto: { key: "netto", label: "Netto", factor: 0.9, offerRate: 0.2, stockBias: 0.08 },
    norma: { key: "norma", label: "Norma", factor: 0.87, offerRate: 0.18, stockBias: 0.06 },
    rewe: { key: "rewe", label: "REWE", factor: 1.0, offerRate: 0.24, stockBias: 0.0 },
    edeka: { key: "edeka", label: "EDEKA", factor: 1.07, offerRate: 0.19, stockBias: -0.04 },
    kaufland: { key: "kaufland", label: "Kaufland", factor: 0.95, offerRate: 0.23, stockBias: 0.04 },
    default: { key: "default", label: "Markt", factor: 1.03, offerRate: 0.12, stockBias: -0.06 },
  };

  /** Typical German retail shelf prices (EUR). */
  var BASE = {
    milch: 1.19, vollmilch: 1.29, hafermilch: 1.49, eier: 2.49, butter: 2.29, kase: 1.79, käse: 1.79,
    joghurt: 0.89, brot: 1.59, brotchen: 0.35, brötchen: 0.35, apfel: 2.49, aepfel: 2.49, bananen: 1.29,
    tomaten: 2.19, gurken: 0.99, kartoffeln: 2.49, zwiebeln: 1.19, paprika: 1.99, salat: 1.29, spinat: 1.49,
    spaghetti: 0.79, nudeln: 0.89, reis: 1.99, mehl: 0.89, zucker: 1.09, ol: 2.99, olivenol: 4.99,
    kaffee: 4.49, tee: 1.79, wasser: 0.29, saft: 1.49, schokolade: 1.19, pizza: 2.49,
    hahnchen: 5.99, hähnchen: 5.99, hackfleisch: 4.49, wurst: 2.29, schinken: 2.79, lachs: 6.99,
    shampoo: 2.49, toilettenpapier: 3.49, spulmittel: 1.29, pasta: 0.99, sahne: 0.89,
    knoblauch: 0.69, ingwer: 1.29, avocado: 1.49, hummus: 1.99, tofu: 2.29,
    naan: 1.79, rocket: 1.49, rucola: 1.49, cream: 0.99, dip: 1.59, beetroot: 1.39,
    onion: 1.19, tomato: 2.19, garlic: 0.69, coriander: 1.29, chilli: 1.99, lamb: 7.99,
    garam: 2.49, pita: 1.69, minced: 4.49, steak: 6.99, cooked: 1.39, soured: 0.99,
    chive: 1.59, bread: 1.59, butter: 2.29,
  };

  var SUBSTITUTES = {
    milch: ["Hafermilch", "H-Milch 3,5%"],
    vollmilch: ["Frischmilch", "Hafermilch"],
    butter: ["Margarine", "Butterschmalz"],
    eier: ["Bio-Eier 6er", "Freiland-Eier"],
    kase: ["Gouda Scheiben", "Emmentaler"],
    käse: ["Gouda Scheiben", "Emmentaler"],
    spaghetti: ["Penne", "Vollkorn-Spaghetti"],
    tomaten: ["Passierte Tomaten", "Kirschtomaten"],
    apfel: ["Birnen", "Bananen"],
    bananen: ["Äpfel", "Trauben"],
    brot: ["Toastbrot", "Brötchen"],
    hahnchen: ["Putenbrust", "Hähnchenfilet"],
    hähnchen: ["Putenbrust", "Hähnchenfilet"],
    hackfleisch: ["Hackfleisch gemischt", "Pflanzenhack"],
    pizza: ["Tiefkühlpizza Salami", "Flammkuchen"],
    sahne: ["Schmand", "Crème Fraîche"],
    "soured cream": ["Schmand", "Crème Fraîche"],
    rocket: ["Rucola", "Feldsalat"],
    rucola: ["Feldsalat", "Spinat"],
    "naan bread": ["Pita Bread", "Fladenbrot"],
    "chive dip": ["Kräuterquark", "Joghurt-Dip"],
    "cooked beetroot": ["Rote Bete Glas", "Rote Bete frisch"],
    lamb: ["Lammhack", "Rinderhack"],
    default: ["Hausmarke Alternative", "Ähnliches Produkt"],
  };

  function hashStr(s) {
    var h = 0;
    var str = String(s || "");
    for (var i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) % 1000003;
    return h;
  }

  function round2(n) {
    return Math.round(Number(n) * 100) / 100;
  }

  function detectChain(market) {
    var blob = String(
      (market && (market.chain || market.shopName || market.name || market.label)) || ""
    ).toLowerCase();
    if (/aldi/.test(blob)) return CHAIN.aldi;
    if (/lidl/.test(blob)) return CHAIN.lidl;
    if (/penny/.test(blob)) return CHAIN.penny;
    if (/netto/.test(blob)) return CHAIN.netto;
    if (/norma/.test(blob)) return CHAIN.norma;
    if (/rewe/.test(blob)) return CHAIN.rewe;
    if (/edeka/.test(blob)) return CHAIN.edeka;
    if (/kaufland/.test(blob)) return CHAIN.kaufland;
    return CHAIN.default;
  }

  function normalizeKey(name) {
    return String(name || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/ä/g, "a")
      .replace(/ö/g, "o")
      .replace(/ü/g, "u")
      .replace(/ß/g, "ss")
      .replace(/[^a-z0-9\s]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function basePriceFor(name) {
    var key = normalizeKey(name);
    if (!key) return 1.49;
    var tokens = Object.keys(BASE);
    for (var i = 0; i < tokens.length; i++) {
      var token = tokens[i];
      if (key.indexOf(token) !== -1 || token.indexOf(key.split(" ")[0]) !== -1) return BASE[token];
    }
    var h = hashStr(key);
    return round2(0.79 + (h % 570) / 100);
  }

  function substitutesFor(name) {
    var key = normalizeKey(name);
    var tokens = Object.keys(SUBSTITUTES);
    for (var i = 0; i < tokens.length; i++) {
      var token = tokens[i];
      if (token === "default") continue;
      if (key.indexOf(token) !== -1 || token.indexOf(key.split(" ")[0]) !== -1) {
        return SUBSTITUTES[token].slice();
      }
    }
    return SUBSTITUTES.default.slice();
  }

  function stockStatusFromHash(h, chain, base) {
    // Map to available / low / none with chain stock bias (discounters stock staples better).
    var roll = (h % 1000) / 1000;
    var noneCut = 0.18 - (chain.stockBias || 0);
    var lowCut = 0.38 - (chain.stockBias || 0) * 0.5;
    if (base < 3 && /aldi|lidl|penny|netto/.test(chain.key)) {
      noneCut -= 0.04;
    }
    if (roll < Math.max(0.06, noneCut)) return "none";
    if (roll < Math.max(0.2, lowCut)) return "low";
    return "available";
  }

  function getQuote(itemName, market, idx, opts) {
    opts = opts || {};
    var chain = detectChain(market);
    var marketId = (market && (market.id || market.shopName || market.name)) || "m0";
    var seed = [normalizeKey(itemName), chain.key, String(marketId), Number(idx) || 0].join("|");
    var h = hashStr(seed);
    var base = basePriceFor(itemName);

    var storeJitter = 1 + (((h % 17) - 8) / 100);
    var chainJitter = 1 + (((hashStr(chain.key + normalizeKey(itemName)) % 11) - 5) / 100);
    var listPrice = round2(base * chain.factor * storeJitter * chainJitter);
    if (listPrice < 0.29) listPrice = 0.29;

    var offerRoll = (h % 100) / 100;
    var onOffer = offerRoll < chain.offerRate;
    var discountPct = onOffer ? 10 + (h % 16) : 0;
    var offerPrice = onOffer ? round2(listPrice * (1 - discountPct / 100)) : listPrice;
    var unitPrice = offerPrice;

    var status = opts.forceAvailable ? "available" : stockStatusFromHash(h, chain, base);
    var labels = {
      available: { de: "Verfügbar", en: "Available", code: "in_stock" },
      low: { de: "Wenig", en: "Low", code: "low_stock" },
      none: { de: "Nicht vorhanden", en: "Not available", code: "missing" },
    };

    var alternative = null;
    if (status === "none" && !opts.skipAlt) {
      var alts = substitutesFor(itemName);
      var altName = alts[h % alts.length];
      var altQuote = getQuote(altName, market, (idx || 0) + 17, { forceAvailable: true, skipAlt: true });
      alternative = {
        name: altName,
        unitPrice: altQuote.unitPrice,
        listPrice: altQuote.listPrice,
        onOffer: altQuote.onOffer,
        discountPct: altQuote.discountPct,
        savings: round2(listPrice - altQuote.unitPrice),
        status: "available",
      };
    }

    return {
      chain: chain.key,
      chainLabel: chain.label,
      unitPrice: unitPrice,
      listPrice: listPrice,
      offerPrice: offerPrice,
      discountPct: discountPct,
      onOffer: onOffer,
      badge: onOffer ? "Angebot" : null,
      status: status,
      stockCode: labels[status].code,
      labelDe: labels[status].de,
      labelEn: labels[status].en,
      estimated: true,
      alternative: alternative,
      factor: chain.factor,
    };
  }

  function chainFactor(market) {
    return detectChain(market).factor;
  }

  function enrichItems(items, market) {
    return (items || [])
      .map(function (it, idx) {
        if (!it) return null;
        var q = getQuote(it.name, market, idx);
        var qty = Math.max(1, Number(it.qty) || 1);
        var useAlt = it.acceptedAlt && it.substitute && it.substitute.name;
        var displayName = useAlt ? it.substitute.name : it.name;
        var activeQuote = useAlt ? getQuote(it.substitute.name, market, idx + 31, { forceAvailable: true, skipAlt: true }) : q;
        var status = useAlt ? "available" : activeQuote.status;
        var unit = activeQuote.unitPrice;
        return Object.assign({}, it, {
          idx: idx,
          displayName: displayName,
          storePrice: unit,
          listPrice: activeQuote.listPrice,
          lineTotal: round2(unit * qty),
          onOffer: !!activeQuote.onOffer,
          offerBadge: activeQuote.badge,
          discountPct: activeQuote.discountPct || 0,
          availability: status,
          stockCode: useAlt ? "in_stock" : activeQuote.stockCode,
          availabilityLabelDe: useAlt ? "Verfügbar (Ersatz)" : activeQuote.labelDe,
          availabilityLabelEn: useAlt ? "Available (sub)" : activeQuote.labelEn,
          alternative: useAlt ? null : activeQuote.alternative,
          quote: activeQuote,
          originalQuote: q,
        });
      })
      .filter(Boolean);
  }

  /** Store-specific basket total for comparison cards. */
  function getBasketTotal(items, market, deliveryFee) {
    var enriched = enrichItems(
      (items || []).map(function (it) {
        return Object.assign({}, it, {
          checked: it.checked !== false,
          qty: Math.max(1, Number(it.qty) || 1),
        });
      }),
      market
    );
    var available = enriched.filter(function (r) {
      return r.availability !== "none";
    });
    var subtotal = available.reduce(function (s, r) {
      return s + Number(r.lineTotal || 0);
    }, 0);
    var listSub = available.reduce(function (s, r) {
      return s + Number(r.listPrice || r.storePrice || 0) * Math.max(1, Number(r.qty) || 1);
    }, 0);
    var fee = Number(deliveryFee) || 0;
    return {
      items: available,
      all: enriched,
      subtotal: round2(subtotal),
      listSubtotal: round2(listSub),
      savings: round2(Math.max(0, listSub - subtotal)),
      deliveryFee: fee,
      grandTotal: round2(subtotal + fee),
      availableCount: available.length,
      missingCount: enriched.length - available.length,
      chain: detectChain(market).key,
    };
  }

  var api = {
    getQuote: getQuote,
    chainFactor: chainFactor,
    detectChain: detectChain,
    enrichItems: enrichItems,
    getBasketTotal: getBasketTotal,
    basePriceFor: basePriceFor,
    substitutesFor: substitutesFor,
    CHAINS: CHAIN,
  };

  global.SparlioPricingProvider = api;
  // Back-compat alias used across liste-iso / flow / index.html
  global.SparlioPricing = api;
})(typeof window !== "undefined" ? window : globalThis);
