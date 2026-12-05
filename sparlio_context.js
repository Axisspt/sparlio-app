/* sparlio_context.js - search packs, no price field, Fehlt pill, Reset, nearby shops & compare sync */
(function () {
  "use strict";
  if (window.__sparlioContextLoaded) return;
  window.__sparlioContextLoaded = true;

  var ADDR_KEY = "sparlio_structured_address_v1";
  var PACKS_KEY = "sparlio_packs_v1";
  var BERLIN = { lat: 52.52, lon: 13.405 };
  var EUR = "\u20AC";
  var DARK = "#163020";
  var LIME = "#b8f34d";

  function isEN() { try { return typeof lang !== "undefined" && lang === "en"; } catch (e) { return false; } }
  function t(de, en) { return isEN() ? en : de; }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function escRe(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
  function readJSON(k, d) { try { var v = JSON.parse(localStorage.getItem(k) || "null"); return v == null ? d : v; } catch (e) { return d; } }
  function writeJSON(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function getState() { try { return typeof state !== "undefined" ? state : null; } catch (e) { return null; } }
  function activeList() {
    var s = getState();
    try { return s && s.lists && s.lists[s.activeId] ? s.lists[s.activeId] : null; } catch (e) { return null; }
  }
  function nm(i) { return String((i && (i.name || i.title || i.text)) || "").trim(); }
  function tickedNames() {
    var l = activeList();
    if (!l || !l.items) return [];
    var seen = {}, out = [];
    l.items.forEach(function (i) {
      var n = nm(i);
      if (i && i.checked && n && !seen[n.toLowerCase()]) { seen[n.toLowerCase()] = 1; out.push(n); }
    });
    return out;
  }
  function rerender() {
    try { if (typeof saveState === "function") saveState(); } catch (e) {}
    try {
      if (typeof window.renderAll === "function") window.renderAll();
    } catch (e) { console.error("[sparlio_context] renderAll failed", e); }
  }
  function hav(lat1, lon1, lat2, lon2) {
    var R = 6371, rad = Math.PI / 180;
    var dLat = (lat2 - lat1) * rad, dLon = (lon2 - lon1) * rad;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }
  function strip(el) {
    var all = [el].concat([].slice.call(el.querySelectorAll("*")));
    all.forEach(function (n) {
      ["onclick", "id", "aria-pressed", "name"].forEach(function (a) { n.removeAttribute(a); });
      [].slice.call(n.attributes).forEach(function (at) {
        if (at.name.indexOf("data-") === 0) n.removeAttribute(at.name);
      });
    });
  }
  function setPillText(el, label) {
    var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), n, done = false, nodes = [];
    while ((n = walker.nextNode())) { if (/\S/.test(n.nodeValue)) nodes.push(n); }
    nodes.forEach(function (node) {
      if (!done && /\d+\)/.test(node.nodeValue)) {
        var emoji = /^\s*[^\w\s(]/.test(node.nodeValue);
        node.nodeValue = (emoji ? "\uD83D\uDD34 " : "") + label;
        done = true;
      } else if (!/[A-Za-z]/.test(node.nodeValue)) {
        node.nodeValue = "\uD83D\uDD34";
      } else if (!done) {
        node.nodeValue = label; done = true;
      } else {
        node.nodeValue = "";
      }
    });
    if (!done) el.textContent = label;
  }
  function visiblyHide(el) { if (el && el.style.display !== "none") el.style.display = "none"; }

  function getLoc() {
    var a = readJSON(ADDR_KEY, null);
    return a && typeof a.lat === "number" && typeof a.lon === "number" ? a : null;
  }
  function inBerlin(loc) { return !!(loc && typeof loc.lat === "number" && hav(loc.lat, loc.lon, BERLIN.lat, BERLIN.lon) < 40); }
  function applyLoc(loc) {
    if (!loc || typeof loc.lat !== "number" || typeof loc.lon !== "number") return;
    var merged = Object.assign({}, readJSON(ADDR_KEY, {}), loc);
    writeJSON(ADDR_KEY, merged);
    writeJSON("sparlio_global_loc", { lat: merged.lat, lon: merged.lon, label: merged.city || merged.label, countryCode: merged.countryCode || "" });
    try {
      var s = getState();
      if (s) s.location = Object.assign({}, s.location || {}, { name: merged.label, label: merged.label, city: merged.city, lat: merged.lat, lon: merged.lon, countryCode: merged.countryCode || "" });
    } catch (e) {}
    var pill = document.getElementById("sp-header-location-btn");
    if (pill) pill.textContent = "\uD83D\uDCCD " + (merged.label || merged.street || "");
  }

  /* 1) remove € price input */
  function hidePriceField() {
    var ins = document.querySelectorAll("input");
    for (var i = 0; i < ins.length; i++) {
      var inp = ins[i];
      if (inp.__spPrice) continue;
      var ph = (inp.getAttribute("placeholder") || "").trim();
      if (ph.indexOf(EUR) !== -1 && ph.length <= 4) {
        inp.__spPrice = true;
        var target = inp, p = inp.parentElement;
        if (p && p.children.length === 1 && p.tagName !== "FORM") target = p;
        visiblyHide(target);
      }
    }
  }

  /* 2) search packs */
  function loadPacks() { var p = readJSON(PACKS_KEY, []); return Array.isArray(p) ? p : []; }
  function savePacks(p) { writeJSON(PACKS_KEY, p.slice(0, 30)); }
  function packTitle(names) {
    var a = names.slice(0, 3).join(", ");
    return names.length > 3 ? a + " +" + (names.length - 3) : a;
  }
  function snapshotPack() {
    var names = tickedNames();
    if (!names.length) return;
    var packs = loadPacks();
    var key = names.slice().sort().join("|").toLowerCase();
    if (packs.length && packs[0].key === key) return;
    var loc = getLoc();
    packs.unshift({
      id: Date.now() + Math.floor(Math.random() * 1000), ts: Date.now(), key: key, names: names,
      loc: loc ? { label: loc.label, street: loc.street, zip: loc.zip, city: loc.city, country: loc.country, countryCode: loc.countryCode, lat: loc.lat, lon: loc.lon } : null
    });
    savePacks(packs);
  }
  function untickAll() {
    var l = activeList();
    if (!l || !l.items) return;
    l.items.forEach(function (i) { if (i) i.checked = false; });
  }
  function ensureTicked(tokens) {
    var l = activeList();
    if (!l || !l.items) return;
    var changed = false;
    l.items.forEach(function (i) {
      var n = nm(i).toLowerCase();
      if (!n || i.checked) return;
      var re = new RegExp("(^|\\s)" + escRe(n) + "(\\s|$)");
      for (var k = 0; k < tokens.length; k++) {
        if (n === tokens[k] || re.test(tokens[k])) { i.checked = true; changed = true; break; }
      }
    });
    if (changed) rerender();
  }
  function findSearch() {
    var tas = document.querySelectorAll("textarea");
    for (var i = 0; i < tas.length; i++) {
      var node = tas[i];
      for (var up = 0; up < 6 && node; up++, node = node.parentElement) {
        var btns = node.querySelectorAll("button");
        for (var b = 0; b < btns.length; b++) {
          if (btns[b].closest("#sp-location-modal") || btns[b].closest("[data-sp-ctx]")) continue;
          if (/^(search|suchen|suche)$/i.test((btns[b].textContent || "").trim())) return { ta: tas[i], btn: btns[b] };
        }
      }
    }
    return null;
  }
  function hookSearch() {
    var f = findSearch();
    if (!f || f.btn.__spHook) return;
    f.btn.__spHook = true;
    f.btn.addEventListener("click", function () {
      var raw = (f.ta.value || "").trim();
      if (!raw) return;
      snapshotPack();
      untickAll();
      var tokens = raw.split(/[\n,;]+/).map(function (x) { return x.trim().toLowerCase(); }).filter(Boolean);
      setTimeout(function () { ensureTicked(tokens); }, 900);
    }, true);
  }
  function makeItem(name) {
    var l = activeList(), tpl = l && l.items && l.items[0] ? l.items[0] : null;
    var it = { name: name, checked: true };
    if (tpl) {
      if ("price" in tpl) it.price = 0;
      if ("qty" in tpl) it.qty = 1;
      if ("quantity" in tpl) it.quantity = 1;
    }
    return it;
  }
  function usePacks(ids) {
    var packs = loadPacks().filter(function (p) { return ids.indexOf(p.id) !== -1; });
    var l = activeList();
    if (!packs.length || !l || !l.items) return;
    snapshotPack();
    var want = {};
    packs.forEach(function (p) { p.names.forEach(function (n) { want[n.toLowerCase()] = n; }); });
    l.items.forEach(function (i) {
      var k = nm(i).toLowerCase();
      i.checked = !!want[k];
      if (i.checked) delete want[k];
    });
    Object.keys(want).forEach(function (k) { l.items.push(makeItem(want[k])); });
    if (packs[0].loc) applyLoc(packs[0].loc);
    rerender();
  }
  var packsOpen = false;
  function fmtTime(ts) {
    try { return new Date(ts).toLocaleString(isEN() ? "en-GB" : "de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }); }
    catch (e) { return ""; }
  }
  function ensurePacksUI() {
    var f = findSearch();
    var host = document.querySelector('[data-sp-ctx="packs"]');
    var packs = loadPacks();
    if (!f || !packs.length) { if (host) host.remove(); return; }
    var sig = packs.map(function (p) { return p.id; }).join(",") + "|" + (isEN() ? 1 : 0);
    if (host && host.__sig === sig && host.previousElementSibling === f.btn) return;
    if (host) host.remove();
    host = document.createElement("div");
    host.setAttribute("data-sp-ctx", "packs");
    host.__sig = sig;
    host.style.cssText = "margin-top:12px;border:1px solid #e2e8f0;border-radius:16px;padding:6px 14px;background:#f8fafc;";
    var rows = packs.map(function (p) {
      return '<div style="display:flex;align-items:center;gap:10px;padding:9px 0;border-top:1px solid #e2e8f0;">' +
        '<input type="checkbox" data-pick="' + p.id + '" style="width:18px;height:18px;accent-color:#059669;flex:none;">' +
        '<div style="flex:1;min-width:0;"><div style="font-weight:700;font-size:13px;color:#0f172a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + esc(packTitle(p.names)) + '</div>' +
        '<div style="font-size:11px;color:#64748b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + esc(fmtTime(p.ts)) + (p.loc && p.loc.label ? " \u00B7 \uD83D\uDCCD " + esc(p.loc.label) : "") + '</div></div>' +
        '<button type="button" data-use="' + p.id + '" style="flex:none;background:' + LIME + ';color:' + DARK + ';font-weight:800;font-size:12px;border-radius:999px;padding:6px 12px;border:0;cursor:pointer;">' + t("Verwenden", "Use") + '</button></div>';
    }).join("");
    host.innerHTML = '<details' + (packsOpen ? " open" : "") + '><summary style="cursor:pointer;font-weight:800;font-size:13px;color:' + DARK + ';padding:10px 0;">\uD83D\uDD58 ' +
      t("Fr\u00FChere Suchen", "Earlier searches") + " (" + packs.length + ")</summary>" + rows +
      '<div style="display:flex;gap:8px;flex-wrap:wrap;padding:10px 0 6px;border-top:1px solid #e2e8f0;">' +
      '<button type="button" data-use-selected style="background:' + DARK + ';color:#fff;font-weight:700;font-size:12px;border-radius:999px;padding:7px 14px;border:0;cursor:pointer;">' + t("Ausgew\u00E4hlte zusammen verwenden", "Use selected together") + '</button>' +
      '<button type="button" data-clear style="background:#fff1f2;color:#be123c;font-weight:700;font-size:12px;border-radius:999px;padding:7px 14px;border:1px solid #fecdd3;cursor:pointer;">' + t("Verlauf l\u00F6schen", "Clear history") + '</button></div></details>';
    f.btn.insertAdjacentElement("afterend", host);
    var det = host.querySelector("details");
    det.addEventListener("toggle", function () { packsOpen = det.open; });
    host.addEventListener("click", function (e) {
      var u = e.target.closest("[data-use]");
      if (u) { e.preventDefault(); usePacks([Number(u.getAttribute("data-use"))]); return; }
      if (e.target.closest("[data-use-selected]")) {
        e.preventDefault();
        var ids = [].slice.call(host.querySelectorAll("input[data-pick]:checked")).map(function (c) { return Number(c.getAttribute("data-pick")); });
        if (ids.length) usePacks(ids);
        return;
      }
      if (e.target.closest("[data-clear]")) { e.preventDefault(); savePacks([]); packsOpen = false; schedule(); }
    });
  }

  /* 3) market card helpers + + Vergleich routing */
  function findAltBtn() {
    var bs = document.querySelectorAll("button");
    for (var i = 0; i < bs.length; i++) {
      if (bs[i].closest("[data-sp-ctx]")) continue;
      if (/Alternative\s+(M\u00E4rkte|stores|markets)/i.test(bs[i].textContent || "")) return bs[i];
    }
    return null;
  }
  function findOrigCard() {
    var b = findAltBtn();
    if (!b || !b.parentElement) return null;
    var card = b.parentElement, tx = card.textContent || "";
    if (/Lieferung|delivery/i.test(tx) && tx.length < 700) return card;
    return null;
  }
  function findPill(re) {
    var els = document.querySelectorAll("button, span, div, a");
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (el.closest("[data-sp-ctx]")) continue;
      var tx = (el.textContent || "").trim();
      if (tx.length > 26 || !re.test(tx)) continue;
      var par = el.parentElement, pt = par ? (par.textContent || "").trim() : "";
      if (par && pt.length <= 26 && re.test(pt)) continue;
      return el;
    }
    return null;
  }
  function findHeading(re) {
    var hs = document.querySelectorAll("h1, h2, h3, h4");
    for (var i = 0; i < hs.length; i++) if (re.test((hs[i].textContent || "").trim())) return hs[i];
    var all = document.querySelectorAll("div, span, p");
    for (var j = 0; j < all.length; j++) {
      if (all[j].children.length === 0 && re.test((all[j].textContent || "").trim())) return all[j];
    }
    return null;
  }

  function hookCompareButtons() {
    var bs = document.querySelectorAll("button");
    for (var i = 0; i < bs.length; i++) {
      var b = bs[i];
      if (b.__spCmp) continue;
      var tx = (b.textContent || "").trim();
      if (/^\+\s*Vergleich$/i.test(tx)) {
        b.__spCmp = true;
        b.addEventListener("click", function () {
          setTimeout(function () {
            near.expanded = false;
            rerender();
            schedule();
            var topCard = findOrigCard() || document.querySelector('[data-sp-ctx="nearby"]');
            if (topCard) topCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
          }, 80);
        });
      }
    }
  }

  /* 4) nearby shops outside Berlin */
  var near = { key: "", status: "idle", shops: [], expanded: false };
  function hashStr(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 100003; return h; }
  function availableAt(item, shop) { return hashStr(item.toLowerCase() + "|" + shop.key) % 10 < 8; }
  function agency(loc) {
    var cc = (loc.countryCode || "").toLowerCase(), s = ((loc.label || "") + " " + (loc.city || "")).toLowerCase();
    if (/chicago/.test(s)) return "CTA / Metra";
    var m = { de: "BVG / DB", us: "Local Transit", fr: "RATP / SNCF", it: "ATM / Trenitalia", no: "Ruter / Vy", "in": "Metro / Local Rail", np: "Sajha / Local Bus", gb: "TfL / National Rail", at: "Wiener Linien / \u00D6BB", ch: "SBB / VBZ", es: "Metro / Renfe", nl: "GVB / NS" };
    return m[cc] || t("\u00D6PNV", "Public transit");
  }
  function travel(shop, loc, remote) {
    var base = "https://www.google.com/maps/dir/?api=1&origin=" + loc.lat + "," + loc.lon + "&destination=" + shop.lat + "," + shop.lon + "&travelmode=";
    var d = shop.dist;
    if (d <= 1) return { icon: "\uD83D\uDEB6", text: "~" + Math.max(2, Math.round(d * 12)) + " " + t("Min. zu Fu\u00DF", "min walk"), url: base + "walking" };
    if (remote) return { icon: "\uD83D\uDE99", text: "~" + Math.max(4, Math.round(d * 2.5 + 3)) + " " + t("Min. Fahrt", "min drive"), url: base + "driving" };
    return { icon: "\uD83D\uDE86", text: "\u2248" + Math.max(8, Math.round(d * 4 + 6)) + " " + t("Min.", "min") + " \u00B7 " + agency(loc), url: base + "transit" };
  }
  function overpass(url, q, ms) {
    var ctl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctl) ctl.abort(); }, ms);
    return fetch(url, { method: "POST", body: "data=" + encodeURIComponent(q), signal: ctl ? ctl.signal : undefined })
      .then(function (r) { clearTimeout(timer); if (!r.ok) throw new Error("http " + r.status); return r.json(); });
  }
  function queryShops(loc, meters) {
    var sel = 'supermarket|convenience|greengrocer|general|grocery|organic|butcher';
    var q = '[out:json][timeout:12];(node["shop"~"' + sel + '"](around:' + meters + "," + loc.lat + "," + loc.lon + ');way["shop"~"' + sel + '"](around:' + meters + "," + loc.lat + "," + loc.lon + "););out center 80;";
    return overpass("https://overpass-api.de/api/interpreter", q, 14000)
      .catch(function () { return overpass("https://overpass.kumi.systems/api/interpreter", q, 14000); })
      .then(function (d) {
        var best = {};
        (d.elements || []).forEach(function (e) {
          var tg = e.tags || {};
          if (!tg.name) return;
          var la = e.lat != null ? e.lat : (e.center && e.center.lat), lo = e.lon != null ? e.lon : (e.center && e.center.lon);
          if (la == null || lo == null) return;
          var key = tg.name.toLowerCase(), dist = hav(loc.lat, loc.lon, la, lo);
          if (!best[key] || best[key].dist > dist) best[key] = { key: key, name: tg.name, lat: la, lon: lo, dist: dist, type: tg.shop || "shop" };
        });
        return Object.keys(best).map(function (k) { return best[k]; }).sort(function (a, b) { return a.dist - b.dist; });
      });
  }
  function loadNearby(loc, key) {
    near.key = key; near.status = "loading"; near.shops = [];
    queryShops(loc, 6000)
      .then(function (r) { return r.length >= 3 ? r : queryShops(loc, 20000); })
      .then(function (r) { if (near.key !== key) return; near.shops = r; near.status = "ready"; schedule(); })
      .catch(function () { if (near.key !== key) return; near.status = "error"; schedule(); });
  }
  function statFor(shop, items) {
    var miss = items.filter(function (n) { return !availableAt(n, shop); });
    return { avail: items.length - miss.length, miss: miss };
  }
  function renderNearby(orig) {
    var host = document.querySelector('[data-sp-ctx="nearby"]');
    var loc = getLoc();
    if (!loc || inBerlin(loc) || !orig) {
      if (host) host.remove();
      window.__spMissing = null;
      return;
    }
    visiblyHide(orig);
    var key = loc.lat.toFixed(3) + "," + loc.lon.toFixed(3);
    if (near.key !== key) loadNearby(loc, key);
    var items = tickedNames();
    var sig = [key, near.status, near.shops.length, items.join("|"), near.expanded ? 1 : 0, isEN() ? 1 : 0].join("#");
    if (host && host.__sig === sig && host.nextElementSibling === orig) return;
    if (host) host.remove();
    host = document.createElement("div");
    host.setAttribute("data-sp-ctx", "nearby");
    host.__sig = sig;
    host.style.cssText = "background:" + DARK + ";color:#fff;border-radius:24px;padding:20px;";
    var where = esc(loc.city || loc.label || "");
    var html;
    if (near.status === "loading" || near.status === "idle") {
      html = '<div style="font-weight:700;font-size:14px;">\uD83D\uDD0D ' + t("Suche Gesch\u00E4fte rund um ", "Looking for shops around ") + where + "\u2026</div>";
      window.__spMissing = null;
    } else if (!near.shops.length) {
      html = '<div style="font-weight:800;font-size:14px;">' + t("Keine Gesch\u00E4fte in der N\u00E4he gefunden", "No shops found nearby") + '</div>' +
        '<a href="https://www.google.com/maps/search/supermarket/@' + loc.lat + "," + loc.lon + ',14z" target="_blank" rel="noopener" style="display:inline-block;margin-top:10px;color:' + LIME + ';font-weight:800;text-decoration:underline;">' + t("In Google Maps suchen", "Search in Google Maps") + " \u2197</a>";
      window.__spMissing = null;
    } else {
      var remote = near.shops[0].dist > 4;
      var best = near.shops[0], st = statFor(best, items), tr = travel(best, loc, remote);
      var score = Math.max(55, Math.min(99, Math.round(100 - best.dist * 3 - st.miss.length * 7)));
      window.__spMissing = { count: st.miss.length, names: st.miss, store: best.name };
      var chips = st.miss.map(function (n) { return '<span style="background:#fff1f2;color:#be123c;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;">\u2715 ' + esc(n) + "</span>"; }).join(" ");
      html = '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">' +
        '<div style="font-weight:800;font-size:14px;">' + esc(best.name) + " \u00B7 " + where + " (" + best.dist.toFixed(1) + " km)</div>" +
        '<span style="background:' + LIME + ";color:" + DARK + ';border-radius:999px;padding:4px 10px;font-weight:800;font-size:13px;white-space:nowrap;">' + score + " / 100</span></div>" +
        '<div style="margin-top:12px;background:rgba(255,255,255,.08);border-radius:14px;padding:10px 12px;display:flex;justify-content:space-between;gap:8px;font-size:13px;color:#d9f99d;"><span>' + tr.icon + " " + esc(tr.text) + '</span><a href="' + esc(tr.url) + '" target="_blank" rel="noopener" style="color:' + LIME + ';font-weight:800;text-decoration:underline;white-space:nowrap;">Route \u2197</a></div>' +
        '<div style="font-size:44px;font-weight:900;margin:14px 0 4px;">' + (items.length ? st.avail + " / " + items.length : "\u2013") + "</div>" +
        (chips ? '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px;">' + chips + "</div>" : "") +
        '<div style="font-size:11px;color:#a7c4a0;margin-top:4px;">' + t("Entfernung/Zeit gesch\u00E4tzt \u00B7 Best\u00E4nde simuliert (Prototyp)", "Distance/time estimated \u00B7 stock simulated (prototype)") + "</div>" +
        '<button type="button" data-near-alt style="width:100%;margin-top:14px;background:' + LIME + ";color:" + DARK + ';font-weight:800;border-radius:16px;padding:14px;border:0;cursor:pointer;font-size:15px;">' + t("Alternative M\u00E4rkte", "Alternative stores") + (near.expanded ? " \u2191" : " \u2192") + "</button>";
      if (near.expanded) {
        html += '<div style="margin-top:12px;display:flex;flex-direction:column;gap:8px;">' + near.shops.slice(1, 7).map(function (s) {
          var a = statFor(s, items), x = travel(s, loc, remote);
          return '<div style="background:rgba(255,255,255,.08);border-radius:14px;padding:10px 12px;font-size:13px;">' +
            '<div style="display:flex;justify-content:space-between;gap:8px;"><strong>' + esc(s.name) + " (" + s.dist.toFixed(1) + " km)</strong><span>" + (items.length ? a.avail + " / " + items.length : "") + "</span></div>" +
            '<div style="display:flex;justify-content:space-between;gap:8px;margin-top:4px;color:#d9f99d;"><span>' + x.icon + " " + esc(x.text) + '</span><a href="' + esc(x.url) + '" target="_blank" rel="noopener" style="color:' + LIME + ';font-weight:800;text-decoration:underline;">Route \u2197</a></div>' +
            (a.miss.length ? '<div style="margin-top:4px;color:#fda4af;font-size:12px;">\u2715 ' + esc(a.miss.join(", ")) + "</div>" : "") + "</div>";
        }).join("") + "</div>";
      }
    }
    host.innerHTML = html;
    orig.parentElement.insertBefore(host, orig);
    host.addEventListener("click", function (e) {
      if (e.target.closest("[data-near-alt]")) { near.expanded = !near.expanded; schedule(); }
    });
  }

  /* 5) "Fehlt" pill */
  var fehltOpen = false;
  function missingInfo(orig) {
    if (window.__spMissing) return window.__spMissing;
    if (!orig) return null;
    var re = /(\d+)\s*\/\s*(\d+)/g, m, tx = orig.textContent || "";
    while ((m = re.exec(tx))) {
      if (Number(m[2]) !== 100) return { count: Math.max(0, Number(m[2]) - Number(m[1])), names: null };
    }
    return null;
  }
  function ensureFehlt(orig) {
    var ang = findPill(/(Angebot|Offers?|Deals?)\s*\(\d+\)/i);
    var old = document.querySelector('[data-sp-ctx="fehlt"]');
    var mi = missingInfo(orig);
    if (!ang || !mi) { if (old) old.remove(); return; }
    var label = (isEN() ? "Missing" : "Fehlt") + " (" + mi.count + ")";
    if (old && old.parentElement === ang.parentElement) {
      if ((old.textContent || "").indexOf(label) === -1) setPillText(old, label);
      return;
    }
    if (old) old.remove();
    var clone = ang.cloneNode(true);
    strip(clone);
    clone.setAttribute("data-sp-ctx", "fehlt");
    clone.style.background = "#fff1f2";
    clone.style.color = "#be123c";
    [].slice.call(clone.querySelectorAll("*")).forEach(function (n) {
      if (!(n.textContent || "").trim() && n.children.length === 0) n.style.background = "#f43f5e";
    });
    setPillText(clone, label);
    clone.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); fehltOpen = !fehltOpen; schedule(); }, true);
    ang.insertAdjacentElement("afterend", clone);
  }
  function renderFehltNote(orig) {
    var pill = document.querySelector('[data-sp-ctx="fehlt"]');
    var note = document.querySelector('[data-sp-ctx="fehlt-note"]');
    if (!pill || !fehltOpen) { if (note) note.remove(); return; }
    var mi = missingInfo(orig);
    if (!mi) { if (note) note.remove(); return; }
    var inner;
    if (mi.count === 0) inner = t("Nichts fehlt \u2013 alle Artikel sind verf\u00FCgbar.", "Nothing missing \u2013 all items are available.");
    else if (mi.names && mi.names.length) inner = "<strong>" + t("Fehlt bei ", "Missing at ") + esc(mi.store || "") + ":</strong> " + esc(mi.names.join(", "));
    else inner = "<strong>" + mi.count + "</strong> " + t("Artikel fehlen bei diesem Markt. Schau in die Alternativen:", "item(s) missing at this store. Check the alternatives:") + ' <button type="button" data-fehlt-go style="background:' + LIME + ";color:" + DARK + ';font-weight:800;border-radius:999px;padding:5px 12px;border:0;cursor:pointer;font-size:12px;">' + t("Alternative M\u00E4rkte", "Alternative stores") + " \u2192</button>";
    var sig = inner;
    if (note && note.__sig === sig) return;
    if (note) note.remove();
    note = document.createElement("div");
    note.setAttribute("data-sp-ctx", "fehlt-note");
    note.__sig = sig;
    note.style.cssText = "margin-top:10px;background:#fff1f2;border:1px solid #fecdd3;color:#9f1239;border-radius:14px;padding:10px 12px;font-size:13px;";
    note.innerHTML = inner;
    pill.parentElement.insertAdjacentElement("afterend", note);
    note.addEventListener("click", function (e) {
      if (!e.target.closest("[data-fehlt-go]")) return;
      var b = findAltBtn();
      if (b) b.click();
    });
  }

  /* 6) Reset button */
  function resetMarket() {
    try { localStorage.removeItem("sparlio_included_shops"); localStorage.removeItem("sparlio_radius_km"); } catch (e) {}
    near.expanded = false;
    fehltOpen = false;
    var c = document.getElementById("custom-included-market-cards");
    if (c) c.innerHTML = "";
    var alle = findPill(/(Alle|All)\s*\(\d+\)/i);
    if (alle) alle.click();
    rerender();
    schedule();
  }
  function ensureReset() {
    var h = findHeading(/^(Was hat welcher Markt\??|Which store has what\??)$/i);
    if (!h || !h.parentElement) return;
    if (h.parentElement.getAttribute("data-sp-ctx") === "headrow") return;
    var tpl = null, bs = document.querySelectorAll("button");
    for (var i = 0; i < bs.length; i++) {
      if (bs[i].closest("[data-sp-ctx]")) continue;
      if (/^\W*Reset$/i.test((bs[i].textContent || "").trim())) { tpl = bs[i]; break; }
    }
    var row = document.createElement("div");
    row.setAttribute("data-sp-ctx", "headrow");
    row.style.cssText = "display:flex;justify-content:space-between;align-items:flex-start;gap:12px;";
    h.parentNode.insertBefore(row, h);
    row.appendChild(h);
    var btn;
    if (tpl) {
      btn = tpl.cloneNode(true);
      strip(btn);
      var w = document.createTreeWalker(btn, NodeFilter.SHOW_TEXT, null), n, done = false;
      while ((n = w.nextNode())) {
        if (/Reset/i.test(n.nodeValue)) { done = true; }
      }
      if (!done) btn.textContent = "\u21BA Reset";
    } else {
      btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "\u21BA Reset";
      btn.style.cssText = "background:#f1f5f9;color:#0f172a;font-weight:700;font-size:13px;border-radius:999px;padding:8px 14px;border:0;cursor:pointer;white-space:nowrap;";
    }
    btn.setAttribute("data-sp-reset", "1");
    btn.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); resetMarket(); }, true);
    row.appendChild(btn);
  }

  var timer = null;
  function tick() {
    try {
      hidePriceField();
      hookSearch();
      ensurePacksUI();
      hookCompareButtons();
      var orig = findOrigCard();
      renderNearby(orig);
      ensureFehlt(orig);
      renderFehltNote(orig);
      ensureReset();
    } catch (e) { console.error("[sparlio_context]", e); }
  }
  function schedule() { clearTimeout(timer); timer = setTimeout(tick, 120); }
  window.__sparlioContextTick = tick;

  var mo = new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) {
      var tg = muts[i].target;
      if (tg && tg.nodeType === 3) tg = tg.parentElement;
      if (tg && tg.closest && tg.closest("[data-sp-ctx]")) continue;
      schedule();
      return;
    }
  });
  function start() {
    mo.observe(document.body, { childList: true, subtree: true, characterData: true });
    tick();
    setInterval(tick, 2000);
  }
  if (document.body) start(); else window.addEventListener("DOMContentLoaded", start);
})();
