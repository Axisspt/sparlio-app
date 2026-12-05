/**
 * Sparlio payment method interactions for the order page.
 * UI-only simulation with lightweight client validation/state collection.
 */
(function () {
  const ENABLE_CHRISTMAS_PROMO = true;
  const DEMO_COUPONS = ["SPARLIO2026", "XMASFREE", "SPARLIOGIFT"];
  const PROMO_I18N = {
    en: {
      accepted: "Coupon accepted",
      selectApply: "Select a coupon and apply.",
      pending: "No coupon applied yet.",
      continue: "Continue",
      gift: "Congratulations! Everything is free. A Christmas gift from your dearest beloved friends from the Sparlio group 🎁",
    },
    de: {
      accepted: "Gutschein akzeptiert",
      selectApply: "Gutschein auswählen und anwenden.",
      pending: "Noch kein Gutschein angewendet.",
      continue: "Weiter",
      gift: "Glückwunsch! Alles ist kostenlos. Ein Weihnachtsgeschenk von deinen liebsten Freunden aus der Sparlio-Gruppe 🎁",
    },
    ne: {
      accepted: "कुपन स्वीकृत",
      selectApply: "कुपन छान्नुहोस् र लागू गर्नुहोस्।",
      pending: "अहिलेसम्म कुनै कुपन लागू गरिएको छैन।",
      continue: "जारी राख्नुहोस्",
      gift: "बधाई छ! सबै निःशुल्क छ। Sparlio समूहका तपाईंका प्रिय मित्रहरूबाट क्रिसमस उपहार 🎁",
    },
    vi: {
      accepted: "Mã giảm giá đã được chấp nhận",
      selectApply: "Chọn mã và áp dụng.",
      pending: "Chưa có mã nào được áp dụng.",
      continue: "Tiếp tục",
      gift: "Chúc mừng! Mọi thứ đều miễn phí. Món quà Giáng sinh từ những người bạn thân yêu nhất của bạn trong nhóm Sparlio 🎁",
    },
    ja: {
      accepted: "クーポンが適用されました",
      selectApply: "クーポンを選んで適用してください。",
      pending: "まだクーポンは適用されていません。",
      continue: "続ける",
      gift: "おめでとうございます！すべて無料です。Sparlioグループの大切な友人たちからのクリスマスプレゼントです 🎁",
    },
    zh: {
      accepted: "优惠券已生效",
      selectApply: "请选择优惠券并应用。",
      pending: "尚未应用优惠券。",
      continue: "继续",
      gift: "恭喜！全部免费。这是来自 Sparlio 团队挚友们送给你的圣诞礼物 🎁",
    },
    tr: {
      accepted: "Kupon kabul edildi",
      selectApply: "Bir kupon seçip uygula.",
      pending: "Henüz kupon uygulanmadı.",
      continue: "Devam",
      gift: "Tebrikler! Her şey ücretsiz. Sparlio grubundaki en sevgili dostlarından bir Noel hediyesi 🎁",
    },
    ar: {
      accepted: "تم قبول القسيمة",
      selectApply: "اختر القسيمة ثم طبّقها.",
      pending: "لم يتم تطبيق أي قسيمة بعد.",
      continue: "متابعة",
      gift: "تهانينا! كل شيء مجاني. هدية عيد الميلاد من أعز أصدقائك من مجموعة Sparlio 🎁",
    },
    id: {
      accepted: "Kupon diterima",
      selectApply: "Pilih kupon lalu terapkan.",
      pending: "Belum ada kupon yang diterapkan.",
      continue: "Lanjutkan",
      gift: "Selamat! Semuanya gratis. Hadiah Natal dari teman-teman tersayangmu di grup Sparlio 🎁",
    },
    ku: {
      accepted: "Kupon hate pejirandin",
      selectApply: "Kuponê hilbijêre û bisepîne.",
      pending: "Hêj kupon nehatiye sepandin.",
      continue: "Berdewam bike",
      gift: "Pîroz be! Hemû tişt belaş in. Diyariya Noelê ji hevalên te yên hêja yên koma Sparlio 🎁",
    },
  };
  const SAVE_METHOD_KEY = "sparlio_save_payment_method_v1";
  const state = {
    method: "card",
    saveForFuture: false,
    data: {
      card: { holder: "", number: "", expiry: "", cvc: "" },
      sepa: { holder: "", iban: "" },
      klarna: { email: "" },
      paypal: { email: "" },
      gpay: { approved: false },
      apay: { approved: false },
      coupon: { selected: DEMO_COUPONS[0], applied: false, code: "" },
    },
  };

  function q(id) {
    return document.getElementById(id);
  }

  function appLang() {
    return String(localStorage.getItem("sparlio_app_lang") || "de").toLowerCase().slice(0, 2);
  }

  function promoText() {
    return PROMO_I18N[appLang()] || PROMO_I18N.en;
  }

  function cardFormatNumber(raw) {
    const digits = String(raw || "").replace(/\D/g, "").slice(0, 19);
    return digits.replace(/(.{4})/g, "$1 ").trim();
  }

  function cardFormatExpiry(raw) {
    const digits = String(raw || "").replace(/\D/g, "").slice(0, 4);
    if (digits.length <= 2) return digits;
    return digits.slice(0, 2) + "/" + digits.slice(2);
  }

  function sepaFormatIban(raw) {
    const clean = String(raw || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase().slice(0, 34);
    return clean.replace(/(.{4})/g, "$1 ").trim();
  }

  function cardNumberValid(val) {
    const digits = String(val || "").replace(/\D/g, "");
    const len = digits.length;
    if (len < 13 || len > 19) return false;
    // Luhn checksum
    let sum = 0;
    let doubleIt = false;
    for (let i = digits.length - 1; i >= 0; i--) {
      let n = Number(digits.charAt(i));
      if (doubleIt) {
        n *= 2;
        if (n > 9) n -= 9;
      }
      sum += n;
      doubleIt = !doubleIt;
    }
    return sum % 10 === 0;
  }

  function expiryValid(val) {
    const m = String(val || "").match(/^(\d{2})\/(\d{2})$/);
    if (!m) return false;
    const mm = Number(m[1]);
    if (mm < 1 || mm > 12) return false;
    const yy = Number(m[2]);
    const now = new Date();
    const currentYY = now.getFullYear() % 100;
    const currentMM = now.getMonth() + 1;
    if (yy < currentYY) return false;
    if (yy === currentYY && mm < currentMM) return false;
    return true;
  }

  function cvcValid(val) {
    return /^\d{3,4}$/.test(String(val || ""));
  }

  function ibanValid(val) {
    const compact = String(val || "").replace(/\s+/g, "");
    return /^[A-Z]{2}[A-Z0-9]{13,32}$/.test(compact);
  }

  function safeEmail(text) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(text || "").trim());
  }

  function cardPanel() {
    return (
      '<div class="space-y-2">' +
      '<div class="text-xs text-slate-600">Kreditkarte eingeben (Simulation, keine Speicherung bei Sparlio).</div>' +
      '<input id="pm-card-holder" type="text" placeholder="Karteninhaber Name" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      '<input id="pm-card-number" type="text" inputmode="numeric" placeholder="1234 5678 9012 3456" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      '<div class="grid grid-cols-2 gap-2">' +
      '<input id="pm-card-expiry" type="text" inputmode="numeric" placeholder="MM/YY" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      '<input id="pm-card-cvc" type="text" inputmode="numeric" placeholder="CVC / CVV" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      "</div>" +
      '<div id="pm-card-msg" class="text-[11px] text-slate-500"></div>' +
      "</div>"
    );
  }

  function sepaPanel() {
    return (
      '<div class="space-y-2">' +
      '<div class="text-xs text-slate-600">SEPA Lastschrift (Simulation, nur für Checkout-Kontext).</div>' +
      '<input id="pm-sepa-holder" type="text" placeholder="Kontoinhaber" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      '<input id="pm-sepa-iban" type="text" placeholder="DE12 3456 7890 1234 5678 90" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      '<div id="pm-sepa-msg" class="text-[11px] text-slate-500"></div>' +
      "</div>"
    );
  }

  function authPanel(kind, title, cta) {
    return (
      '<div class="space-y-2">' +
      '<div class="text-xs text-slate-600">' + title + "</div>" +
      '<input id="pm-' + kind + '-email" type="email" placeholder="E-Mail-Adresse" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' +
      '<button type="button" id="pm-' + kind + '-cta" class="w-full py-2.5 rounded-xl bg-[#163020] text-white font-extrabold text-xs">' + cta + "</button>" +
      '<div id="pm-' + kind + '-msg" class="text-[11px] text-slate-500"></div>' +
      "</div>"
    );
  }

  function quickPanel(kind, label) {
    return (
      '<div class="space-y-2">' +
      '<div class="text-xs text-slate-600">' + label + " Schnell-Checkout (Simulation).</div>" +
      '<button type="button" id="pm-' + kind + '-approve" class="w-full py-2.5 rounded-xl bg-[#163020] text-white font-extrabold text-xs">Autorisieren</button>' +
      '<div id="pm-' + kind + '-msg" class="text-[11px] text-slate-500"></div>' +
      "</div>"
    );
  }

  function couponPanel() {
    const opts = DEMO_COUPONS.map(function (c) {
      return '<option value="' + c + '"' + (state.data.coupon.selected === c ? " selected" : "") + ">" + c + "</option>";
    }).join("");
    const ok = !!state.data.coupon.applied;
    const t = promoText();
    return (
      '<div class="space-y-2">' +
      '<div class="text-xs text-slate-600">Coupon / Gutschein auswählen und anwenden.</div>' +
      '<select id="pm-coupon-select" class="w-full border border-slate-200 rounded-lg px-3 py-2 text-xs bg-white">' + opts + "</select>" +
      '<button type="button" id="pm-coupon-apply" class="w-full py-2.5 rounded-xl bg-[#163020] text-white font-extrabold text-xs">Apply Coupon</button>' +
      '<div id="pm-coupon-msg" class="text-[11px] ' + (ok ? "text-emerald-700" : "text-slate-500") + '">' +
      (ok ? t.accepted : t.pending) +
      "</div>" +
      "</div>"
    );
  }

  function bindCard() {
    const holder = q("pm-card-holder");
    const num = q("pm-card-number");
    const exp = q("pm-card-expiry");
    const cvc = q("pm-card-cvc");
    const msg = q("pm-card-msg");
    if (!holder || !num || !exp || !cvc || !msg) return;

    holder.value = state.data.card.holder;
    num.value = state.data.card.number;
    exp.value = state.data.card.expiry;
    cvc.value = state.data.card.cvc;

    const update = function () {
      state.data.card.holder = holder.value.trim();
      state.data.card.number = cardFormatNumber(num.value);
      state.data.card.expiry = cardFormatExpiry(exp.value);
      state.data.card.cvc = String(cvc.value || "").replace(/\D/g, "").slice(0, 4);
      num.value = state.data.card.number;
      exp.value = state.data.card.expiry;
      cvc.value = state.data.card.cvc;
      let err = "";
      if (state.data.card.holder.length < 2) err = "Name des Karteninhabers fehlt.";
      else if (!cardNumberValid(state.data.card.number)) err = "Kartennummer ist ungueltig (Luhn-Pruefung).";
      else if (!expiryValid(state.data.card.expiry)) err = "Ablaufdatum ist ungueltig oder abgelaufen (MM/YY).";
      else if (!cvcValid(state.data.card.cvc)) err = "CVC/CVV muss 3 oder 4 Ziffern haben.";
      msg.textContent = err || "Kartendaten sehen gut aus.";
      msg.className = "text-[11px] " + (err ? "text-red-600" : "text-emerald-700");
    };

    holder.addEventListener("input", update);
    num.addEventListener("input", update);
    exp.addEventListener("input", update);
    cvc.addEventListener("input", update);
    update();
  }

  function bindSepa() {
    const holder = q("pm-sepa-holder");
    const iban = q("pm-sepa-iban");
    const msg = q("pm-sepa-msg");
    if (!holder || !iban || !msg) return;
    holder.value = state.data.sepa.holder;
    iban.value = state.data.sepa.iban;
    const update = function () {
      state.data.sepa.holder = holder.value.trim();
      state.data.sepa.iban = sepaFormatIban(iban.value);
      iban.value = state.data.sepa.iban;
      let err = "";
      if (state.data.sepa.holder.length < 2) err = "Kontoinhaber fehlt.";
      else if (!ibanValid(state.data.sepa.iban)) err = "IBAN-Format ist ungueltig.";
      msg.textContent = err || "SEPA-Daten sehen gueltig aus.";
      msg.className = "text-[11px] " + (err ? "text-red-600" : "text-emerald-700");
    };
    holder.addEventListener("input", update);
    iban.addEventListener("input", update);
    update();
  }

  function bindAuth(kind) {
    const email = q("pm-" + kind + "-email");
    const cta = q("pm-" + kind + "-cta");
    const msg = q("pm-" + kind + "-msg");
    if (!email || !cta || !msg) return;
    email.value = state.data[kind].email;
    const update = function () {
      state.data[kind].email = email.value.trim();
      const ok = safeEmail(state.data[kind].email);
      msg.textContent = ok ? "E-Mail bereit fuer Autorisierung." : "Bitte eine gueltige E-Mail eingeben.";
      msg.className = "text-[11px] " + (ok ? "text-emerald-700" : "text-red-600");
    };
    email.addEventListener("input", update);
    cta.addEventListener("click", function () {
      if (!safeEmail(state.data[kind].email)) {
        msg.textContent = "Bitte zuerst gueltige E-Mail eingeben.";
        return;
      }
      msg.textContent = "Weiterleitung zum Zahlungsanbieter...";
      redirectToProvider(kind);
    });
    update();
  }

  function bindQuick(kind) {
    const btn = q("pm-" + kind + "-approve");
    const msg = q("pm-" + kind + "-msg");
    if (!btn || !msg) return;
    msg.textContent = state.data[kind].approved ? "Autorisierung vorgemerkt." : "Noch nicht autorisiert.";
    btn.addEventListener("click", function () {
      state.data[kind].approved = true;
      msg.textContent = "Weiterleitung zum Zahlungsanbieter...";
      redirectToProvider(kind);
    });
  }

  function bindCoupon() {
    const sel = q("pm-coupon-select");
    const apply = q("pm-coupon-apply");
    const msg = q("pm-coupon-msg");
    if (!sel || !apply || !msg) return;
    sel.value = state.data.coupon.selected || DEMO_COUPONS[0];
    sel.addEventListener("change", function () {
      state.data.coupon.selected = sel.value;
      state.data.coupon.applied = false;
      state.data.coupon.code = "";
      const t = promoText();
      msg.textContent = t.selectApply;
      msg.className = "text-[11px] text-slate-500";
      if (typeof window.renderAll === "function") window.renderAll();
    });
    apply.addEventListener("click", function () {
      const code = sel.value;
      const valid = DEMO_COUPONS.includes(code);
      if (!valid) {
        msg.textContent = "Coupon ungültig.";
        msg.className = "text-[11px] text-red-600";
        return;
      }
      state.data.coupon.selected = code;
      state.data.coupon.code = code;
      state.data.coupon.applied = true;
      const t = promoText();
      msg.textContent = t.accepted;
      msg.className = "text-[11px] text-emerald-700";
      if (typeof window.renderAll === "function") window.renderAll();
      openFestiveOverlay();
    });
  }

  function parseTotalAmount() {
    const totalEl = q("order-grand-total");
    const txt = totalEl ? String(totalEl.textContent || "") : "0";
    const normalized = txt.replace(/[^\d,.-]/g, "").replace(",", ".");
    const amount = Number(normalized);
    return Number.isFinite(amount) ? amount : 0;
  }

  function makeOrderId() {
    const stamp = Date.now().toString(36).toUpperCase();
    const rnd = Math.random().toString(36).slice(2, 6).toUpperCase();
    return "SP-" + stamp + "-" + rnd;
  }

  function redirectToProvider(provider) {
    const amount = parseTotalAmount();
    const currency = "eur";
    const orderId = makeOrderId();
    const base = window.location.origin + window.location.pathname;
    const successUrl = new URL(base);
    successUrl.searchParams.set("payment", "success");
    successUrl.searchParams.set("order_id", orderId);
    successUrl.searchParams.set("total", String(amount.toFixed(2)));
    successUrl.searchParams.set("provider", provider);
    const cancelUrl = new URL(base);
    cancelUrl.searchParams.set("payment", "cancel");
    cancelUrl.searchParams.set("order_id", orderId);
    cancelUrl.searchParams.set("total", String(amount.toFixed(2)));
    cancelUrl.searchParams.set("provider", provider);

    const gateway = new URL(window.location.origin + "/static/payment-gateway-sim.html");
    gateway.searchParams.set("provider", provider);
    gateway.searchParams.set("amount", String(amount.toFixed(2)));
    gateway.searchParams.set("currency", currency);
    gateway.searchParams.set("order_id", orderId);
    gateway.searchParams.set("return_success", successUrl.toString());
    gateway.searchParams.set("return_cancel", cancelUrl.toString());

    window.location.href = gateway.toString();
  }

  function renderPanel() {
    const root = q("payment-method-panel");
    if (!root) return;
    if (state.method === "card") root.innerHTML = cardPanel();
    else if (state.method === "sepa") root.innerHTML = sepaPanel();
    else if (state.method === "klarna") root.innerHTML = authPanel("klarna", "Klarna Login / Pay-later Autorisierung.", "Mit Klarna fortfahren");
    else if (state.method === "paypal") root.innerHTML = authPanel("paypal", "PayPal Login / Autorisierung.", "Mit PayPal fortfahren");
    else if (state.method === "gpay") root.innerHTML = quickPanel("gpay", "Google Pay");
    else if (state.method === "apay") root.innerHTML = quickPanel("apay", "Apple Pay");
    else root.innerHTML = couponPanel();

    if (state.method === "card") bindCard();
    else if (state.method === "sepa") bindSepa();
    else if (state.method === "klarna" || state.method === "paypal") bindAuth(state.method);
    else if (state.method === "coupon") bindCoupon();
    else bindQuick(state.method);
  }

  function setMethod(method) {
    state.method = method || "card";
    renderPanel();
  }

  function getCheckoutContact() {
    if (state.method === "sepa") return state.data.sepa.holder || "";
    if (state.method === "klarna") return state.data.klarna.email || "";
    if (state.method === "paypal") return state.data.paypal.email || "";
    return "";
  }

  function getTotalOverride() {
    return state.method === "coupon" && state.data.coupon.applied ? 0 : null;
  }

  function getState() {
    return {
      method: state.method,
      saveForFuture: !!state.saveForFuture,
      data: JSON.parse(JSON.stringify(state.data)),
    };
  }

  function getPaymentPayload() {
    const method = state.method;
    if (method === "card") {
      return {
        method: "card",
        save_for_future: !!state.saveForFuture,
        cardholder_name: state.data.card.holder || "",
        card_number: String(state.data.card.number || "").replace(/\s+/g, ""),
        expiry: state.data.card.expiry || "",
        cvc: state.data.card.cvc || "",
      };
    }
    if (method === "sepa") {
      return {
        method: "sepa",
        save_for_future: !!state.saveForFuture,
        account_holder: state.data.sepa.holder || "",
        iban: String(state.data.sepa.iban || "").replace(/\s+/g, ""),
      };
    }
    if (method === "klarna") {
      return {
        method: "klarna",
        save_for_future: !!state.saveForFuture,
        authorization_email: state.data.klarna.email || "",
      };
    }
    if (method === "paypal") {
      return {
        method: "paypal",
        save_for_future: !!state.saveForFuture,
        authorization_email: state.data.paypal.email || "",
      };
    }
    if (method === "gpay") {
      return {
        method: "gpay",
        save_for_future: !!state.saveForFuture,
        approved: !!state.data.gpay.approved,
      };
    }
    if (method === "coupon") {
      return {
        method: "coupon",
        save_for_future: !!state.saveForFuture,
        coupon_code: state.data.coupon.code || state.data.coupon.selected || "",
        free_total: !!state.data.coupon.applied,
      };
    }
    return {
      method: "apay",
      save_for_future: !!state.saveForFuture,
      approved: !!state.data.apay.approved,
    };
  }

  function bindSavePreference() {
    const box = q("pay-save-method");
    if (!box) return;
    box.checked = !!state.saveForFuture;
    if (!box.__spBound) {
      box.__spBound = true;
      box.addEventListener("change", function () {
        state.saveForFuture = !!box.checked;
        try {
          localStorage.setItem(SAVE_METHOD_KEY, state.saveForFuture ? "1" : "0");
        } catch (_) {}
      });
    }
  }

  function validateActiveMethod() {
    if (state.method === "card") {
      return (
        state.data.card.holder.length >= 2 &&
        cardNumberValid(state.data.card.number) &&
        expiryValid(state.data.card.expiry) &&
        cvcValid(state.data.card.cvc)
      );
    }
    if (state.method === "sepa") {
      return state.data.sepa.holder.length >= 2 && ibanValid(state.data.sepa.iban);
    }
    if (state.method === "klarna") return safeEmail(state.data.klarna.email);
    if (state.method === "paypal") return safeEmail(state.data.paypal.email);
    if (state.method === "gpay") return !!state.data.gpay.approved;
    if (state.method === "apay") return !!state.data.apay.approved;
    if (state.method === "coupon") return !!state.data.coupon.applied;
    return true;
  }

  function isCouponApplied() {
    return state.method === "coupon" && !!state.data.coupon.applied;
  }

  function getCouponCode() {
    return state.data.coupon.code || state.data.coupon.selected || "";
  }

  function openFestiveOverlay() {
    if (!ENABLE_CHRISTMAS_PROMO) return;
    let root = q("sp-festive-overlay");
    if (!root) {
      root = document.createElement("div");
      root.id = "sp-festive-overlay";
      root.style.position = "fixed";
      root.style.inset = "0";
      root.style.zIndex = "130000";
      root.style.display = "none";
      root.innerHTML =
        '<div style="position:absolute;inset:0;background:rgba(10,20,16,0.55)"></div>' +
        '<div id="sp-festive-snow" style="position:absolute;inset:0;overflow:hidden;pointer-events:none"></div>' +
        '<div id="sp-festive-confetti" style="position:absolute;inset:0;overflow:hidden;pointer-events:none"></div>' +
        '<div style="position:relative;max-width:520px;margin:10vh auto;background:#fff;border:1px solid #e2e8f0;border-radius:20px;padding:18px;text-align:center">' +
        '<div style="font-size:30px;line-height:1">🎄🎁✨</div>' +
        '<div id="sp-festive-msg" style="margin-top:8px;font-weight:800;color:#163020"></div>' +
        '<div style="margin-top:14px"><button id="sp-festive-continue" type="button" class="w-full py-2.5 rounded-xl bg-[#163020] text-white font-extrabold text-xs">Continue</button></div>' +
        "</div>";
      document.body.appendChild(root);
    }
    const lang = (localStorage.getItem("sparlio_app_lang") || "de").slice(0, 2);
    const t = promoText();
    const msg = q("sp-festive-msg");
    const btn = q("sp-festive-continue");
    const card = root.querySelector("div[style*='max-width:520px']");
    if (msg) {
      msg.textContent = t.gift;
    }
    if (btn) {
      btn.textContent = t.continue;
      btn.onclick = function () {
        root.style.display = "none";
        if (typeof window.sparlioProceedCouponConfirmation === "function") {
          window.sparlioProceedCouponConfirmation(getCouponCode());
        }
      };
    }
    if (card) card.dir = lang === "ar" ? "rtl" : "ltr";
    root.style.display = "block";
    spawnFestiveParticles();
  }

  function spawnFestiveParticles() {
    const snow = q("sp-festive-snow");
    const conf = q("sp-festive-confetti");
    if (!snow || !conf) return;
    snow.innerHTML = "";
    conf.innerHTML = "";
    for (let i = 0; i < 36; i++) {
      const flake = document.createElement("div");
      flake.style.position = "absolute";
      flake.style.top = "-10px";
      flake.style.left = Math.round(Math.random() * 100) + "%";
      flake.style.width = flake.style.height = (3 + Math.random() * 5) + "px";
      flake.style.borderRadius = "999px";
      flake.style.background = "#fff";
      flake.style.opacity = String(0.5 + Math.random() * 0.5);
      flake.style.animation = "spSnow " + (4 + Math.random() * 5) + "s linear infinite";
      flake.style.animationDelay = (Math.random() * 2) + "s";
      snow.appendChild(flake);
    }
    for (let i = 0; i < 54; i++) {
      const c = document.createElement("div");
      c.style.position = "absolute";
      c.style.top = "-12px";
      c.style.left = Math.round(Math.random() * 100) + "%";
      c.style.width = (4 + Math.random() * 5) + "px";
      c.style.height = (8 + Math.random() * 8) + "px";
      c.style.background = ["#bef264", "#facc15", "#22c55e", "#ef4444", "#3b82f6"][i % 5];
      c.style.transform = "rotate(" + Math.round(Math.random() * 180) + "deg)";
      c.style.animation = "spConfetti " + (2.5 + Math.random() * 2.8) + "s linear infinite";
      c.style.animationDelay = (Math.random() * 1.5) + "s";
      conf.appendChild(c);
    }
    if (!q("sp-festive-anim-style")) {
      const s = document.createElement("style");
      s.id = "sp-festive-anim-style";
      s.textContent =
        "@keyframes spSnow{0%{transform:translateY(0)}100%{transform:translateY(110vh)}}"+
        "@keyframes spConfetti{0%{transform:translateY(0) rotate(0deg)}100%{transform:translateY(110vh) rotate(540deg)}}";
      document.head.appendChild(s);
    }
  }

  function initFromDom() {
    try {
      state.saveForFuture = localStorage.getItem(SAVE_METHOD_KEY) === "1";
    } catch (_) {
      state.saveForFuture = false;
    }
    bindSavePreference();
    const couponBtn = q("pay-coupon");
    if (couponBtn && !ENABLE_CHRISTMAS_PROMO) couponBtn.remove();
    const methods = ENABLE_CHRISTMAS_PROMO
      ? ["card", "sepa", "klarna", "paypal", "gpay", "apay", "coupon"]
      : ["card", "sepa", "klarna", "paypal", "gpay", "apay"];
    const active = methods.find(function (m) {
      const el = q("pay-" + m);
      return el && String(el.className || "").indexOf("border-2") >= 0;
    });
    setMethod(active || state.method);
  }

  window.SparlioPaymentHandler = {
    setMethod: setMethod,
    getCheckoutContact: getCheckoutContact,
    getState: getState,
    getPaymentPayload: getPaymentPayload,
    validateActiveMethod: validateActiveMethod,
    getTotalOverride: getTotalOverride,
    isCouponApplied: isCouponApplied,
    getCouponCode: getCouponCode,
    init: initFromDom,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initFromDom);
  } else {
    initFromDom();
  }
})();
