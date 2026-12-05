/**
 * Sparlio modular checkout flow (demo verification + demo_blocked lock).
 * Does not alter home / list / recipe layout — only opens an overlay.
 */
(function () {
  const DEMO_FINAL =
    "Demo-Modus: Der vollständige Zahlungs- und Verifizierungsablauf wurde erfolgreich durchlaufen. Echte Abbuchungen sind vom App-Inhaber für diese Version deaktiviert.";

  let checkoutId = null;
  let orderId = null;
  let totalAmount = 0;
  let method = "card";
  let gpayConfirmed = false;
  let paypalConfirmed = false;
  let klarnaOption = "pay_now";

  function $(sel, root) {
    return (root || document).querySelector(sel);
  }

  function authHeaders() {
    const headers = { "Content-Type": "application/json" };
    try {
      const u = JSON.parse(localStorage.getItem("sparlio_active_user_v1") || "null");
      if (u && u.token) {
        headers.Authorization = "Bearer " + u.token;
        headers["X-Sparlio-Token"] = u.token;
      }
    } catch (_) {}
    return headers;
  }

  function getContactEmail() {
    try {
      const u = JSON.parse(localStorage.getItem("sparlio_active_user_v1") || "null");
      if (u && u.email) return String(u.email).trim().toLowerCase();
    } catch (_) {}
    const sepa = document.getElementById("sepa-holder");
    if (sepa && sepa.value.trim() && sepa.value.includes("@")) return sepa.value.trim().toLowerCase();
    return "";
  }

  function gatherCart() {
    const deliveryEnabled = !!window.deliveryEnabled;
    const address = (document.getElementById("order-address") || {}).value || "";
    const payload =
      (typeof window.__sparlioGetCheckoutPayload === "function" && window.__sparlioGetCheckoutPayload()) ||
      (window.SparlioFlow && window.SparlioFlow.getState && window.SparlioFlow.getState().checkoutPayload) ||
      null;
    if (payload && Array.isArray(payload.items) && payload.items.length) {
      const items = payload.items.map((it) => ({
        name: it.name,
        price: Number(it.unitPrice) || Number(it.lineTotal) || 1.39,
        quantity: Math.max(1, Number(it.qty) || 1),
      }));
      const market = payload.market || window.selectedStore || {};
      return {
        items,
        market_name: market.shopName || market.name || "",
        user_email: getContactEmail(),
        fulfillment: payload.fulfillment || (deliveryEnabled ? "lieferung" : "abholung"),
        delivery_address: String(address).trim(),
        delivery_fee: Number(payload.deliveryFee != null ? payload.deliveryFee : deliveryEnabled ? 3.9 : 0),
        currency: "eur",
        total: Number(payload.grandTotal) || 0,
        savings_total: Number(payload.savingsTotal) || 0,
      };
    }
    const st = (typeof state !== "undefined" && state) || window.state || null;
    const cur = st && st.activeId && st.lists ? st.lists[st.activeId] : null;
    const checked = cur && Array.isArray(cur.items) ? cur.items.filter((i) => i && i.checked) : [];
    const store = window.selectedStore || {};
    const fee = deliveryEnabled ? 3.9 : 0;
    const items = checked.map((it) => ({
      name: it.name,
      price: Number(it.storePrice != null ? it.storePrice : it.price) || 1.39,
      quantity: Math.max(1, Number(it.qty) || 1),
    }));
    const sub = items.reduce((s, it) => s + it.price * it.quantity, 0);
    return {
      items,
      market_name: store.shopName || store.name || "",
      user_email: getContactEmail(),
      fulfillment: deliveryEnabled ? "lieferung" : "abholung",
      delivery_address: String(address).trim(),
      delivery_fee: fee,
      currency: "eur",
      total: Math.round((sub + fee) * 100) / 100,
    };
  }

  function ensureRoot() {
    let root = document.getElementById("scf-root");
    if (root) return root;
    root = document.createElement("div");
    root.id = "scf-root";
    root.setAttribute("aria-hidden", "true");
    root.innerHTML = `
      <div class="scf-backdrop" data-scf-close="1"></div>
      <div class="scf-sheet" role="dialog" aria-modal="true" aria-labelledby="scf-title">
        <div class="scf-header">
          <div>
            <div class="scf-brand" id="scf-title">sparlio.<span> pay</span></div>
            <div class="scf-sub">Sichere Zahlung · Keine Kartendaten werden gespeichert</div>
          </div>
          <button type="button" class="scf-close" data-scf-close="1" aria-label="Schließen">×</button>
        </div>
        <div class="scf-steps">
          <div class="scf-step-dot is-on" data-step="1"></div>
          <div class="scf-step-dot" data-step="2"></div>
          <div class="scf-step-dot" data-step="3"></div>
        </div>
        <div class="scf-summary">
          <div class="scf-summary-row"><span id="scf-market">Markt</span><span id="scf-fulfill">Abholung</span></div>
          <div class="scf-summary-total"><span>Summe</span><span id="scf-total">0,00 €</span></div>
        </div>
        <div id="scf-alert" class="scf-alert"></div>

        <div class="scf-screen is-active" data-screen="pay">
          <div class="scf-methods">
            <button type="button" class="scf-method is-active" data-method="card"><span class="scf-ico">💳</span>Karte</button>
            <button type="button" class="scf-method" data-method="google_pay"><span class="scf-ico">G</span>Google&nbsp;Pay</button>
            <button type="button" class="scf-method" data-method="klarna"><span class="scf-ico">K</span>Klarna</button>
            <button type="button" class="scf-method" data-method="sepa"><span class="scf-ico">🏦</span>SEPA / PayPal</button>
          </div>

          <div class="scf-panel is-active" data-panel="card">
            <p class="scf-hint">Visa / Mastercard — Eingabe nur zur Simulation, wird nicht gespeichert.</p>
            <label class="scf-label">Karteninhaber</label>
            <input class="scf-field" id="scf-card-name" autocomplete="cc-name" placeholder="Name auf der Karte" />
            <label class="scf-label">Kartennummer</label>
            <input class="scf-field" id="scf-card-number" inputmode="numeric" autocomplete="cc-number" placeholder="ACCT-000015" maxlength="19" />
            <div class="scf-row">
              <div>
                <label class="scf-label">Ablauf</label>
                <input class="scf-field" id="scf-card-exp" inputmode="numeric" autocomplete="cc-exp" placeholder="MM/YY" maxlength="5" />
              </div>
              <div>
                <label class="scf-label">CVC</label>
                <input class="scf-field" id="scf-card-cvc" inputmode="numeric" autocomplete="cc-csc" placeholder="123" maxlength="4" />
              </div>
            </div>
          </div>

          <div class="scf-panel" data-panel="google_pay">
            <div class="scf-wallet" id="scf-gpay-box">
              <div style="font-size:1.4rem;font-weight:900;letter-spacing:-0.03em">G Pay</div>
              <p class="scf-hint" style="color:#cbd5e1;margin-top:8px">Bestätige die Freigabe auf deinem Gerät / Google-Konto.</p>
              <button type="button" id="scf-gpay-confirm">Mit Google Pay bestätigen</button>
            </div>
          </div>

          <div class="scf-panel" data-panel="klarna">
            <p class="scf-hint">Klarna-Autorisierung — wähle deine Zahlungsart.</p>
            <div class="scf-chips">
              <button type="button" class="scf-chip is-active" data-klarna="pay_now">Jetzt bezahlen</button>
              <button type="button" class="scf-chip" data-klarna="pay_later">In 30 Tagen zahlen</button>
            </div>
            <label class="scf-label">E-Mail für Klarna</label>
            <input class="scf-field" id="scf-klarna-email" type="email" placeholder="name@email.com" />
          </div>

          <div class="scf-panel" data-panel="sepa">
            <p class="scf-hint">SEPA-Lastschrift oder PayPal — IBAN wird nicht gespeichert.</p>
            <label class="scf-label">Kontoinhaber</label>
            <input class="scf-field" id="scf-sepa-holder" placeholder="Vor- und Nachname" />
            <label class="scf-label">IBAN</label>
            <input class="scf-field" id="scf-sepa-iban" placeholder="DE89 ACCT-000034" autocomplete="off" />
            <div class="scf-paypal">
              <div style="font-size:0.8rem;font-weight:800;color:#9a3412">Oder mit PayPal autorisieren</div>
              <input class="scf-field" id="scf-paypal-email" type="email" placeholder="PayPal E-Mail" style="margin-top:8px;margin-bottom:0" />
              <button type="button" id="scf-paypal-confirm">PayPal-Konto verbinden</button>
            </div>
          </div>

          <button type="button" class="scf-primary" id="scf-submit-pay">Weiter zur Verifizierung</button>
          <div class="scf-secure">🔒 TLS · 3D Secure / TAN · Keine Rohdaten gespeichert</div>
        </div>

        <div class="scf-screen" data-screen="verify">
          <p class="scf-hint">Wir haben einen 6-stelligen Sicherheitscode an <strong id="scf-masked-email">deine E-Mail</strong> gesendet.</p>
          <label class="scf-label">Sicherheitscode</label>
          <input class="scf-field scf-verify-code" id="scf-otp" inputmode="numeric" maxlength="6" placeholder="••••••" />
          <button type="button" class="scf-primary" id="scf-authorize">Zahlung autorisieren</button>
          <button type="button" class="scf-secondary" id="scf-resend">Code erneut senden</button>
        </div>

        <div class="scf-screen" data-screen="processing">
          <div class="scf-processing">
            <div class="scf-spinner"></div>
            <div style="font-weight:800">Zahlung wird geprüft…</div>
          </div>
        </div>

        <div class="scf-screen" data-screen="final">
          <div class="scf-final">
            <div class="scf-final-icon">✓</div>
            <h3>Ablauf abgeschlossen</h3>
            <p id="scf-final-msg">${DEMO_FINAL}</p>
            <p class="scf-hint" style="margin-top:12px" id="scf-final-order"></p>
            <button type="button" class="scf-primary" data-scf-close="1" style="margin-top:16px">Schließen</button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(root);
    wireEvents(root);
    return root;
  }

  function setAlert(msg, ok) {
    const el = $("#scf-alert");
    if (!el) return;
    if (!msg) {
      el.className = "scf-alert";
      el.textContent = "";
      return;
    }
    el.className = "scf-alert " + (ok ? "is-ok" : "is-err");
    el.textContent = msg;
  }

  function setStep(n) {
    document.querySelectorAll(".scf-step-dot").forEach((d) => {
      d.classList.toggle("is-on", Number(d.getAttribute("data-step")) <= n);
    });
  }

  function showScreen(name) {
    document.querySelectorAll(".scf-screen").forEach((s) => {
      s.classList.toggle("is-active", s.getAttribute("data-screen") === name);
    });
    if (name === "pay") setStep(1);
    if (name === "verify") setStep(2);
    if (name === "processing" || name === "final") setStep(3);
  }

  function setMethod(m) {
    method = m;
    gpayConfirmed = false;
    paypalConfirmed = false;
    document.querySelectorAll(".scf-method").forEach((b) => {
      b.classList.toggle("is-active", b.getAttribute("data-method") === m);
    });
    const panelKey = m === "sepa" ? "sepa" : m;
    document.querySelectorAll(".scf-panel").forEach((p) => {
      p.classList.toggle("is-active", p.getAttribute("data-panel") === panelKey);
    });
    const gbox = $("#scf-gpay-box");
    if (gbox) gbox.classList.remove("is-confirmed");
  }

  function formatCardNumber(v) {
    const digits = String(v || "").replace(/\D/g, "").slice(0, 16);
    return digits.replace(/(\d{4})(?=\d)/g, "$1 ").trim();
  }

  function formatExp(v) {
    const d = String(v || "").replace(/\D/g, "").slice(0, 4);
    if (d.length <= 2) return d;
    return d.slice(0, 2) + "/" + d.slice(2);
  }

  function detectBrand(num) {
    const d = String(num || "").replace(/\D/g, "");
    if (/^4/.test(d)) return "visa";
    if (/^5[1-5]/.test(d) || /^2[2-7]/.test(d)) return "mastercard";
    if (/^3[47]/.test(d)) return "amex";
    return "card";
  }

  function validatePayForm() {
    if (method === "card") {
      const name = ($("#scf-card-name") || {}).value || "";
      const num = (($("#scf-card-number") || {}).value || "").replace(/\D/g, "");
      const exp = (($("#scf-card-exp") || {}).value || "").trim();
      const cvc = (($("#scf-card-cvc") || {}).value || "").replace(/\D/g, "");
      if (name.trim().length < 2) return "Bitte Karteninhaber eingeben.";
      if (num.length < 13) return "Bitte gültige Kartennummer eingeben.";
      if (!/^\d{2}\/\d{2}$/.test(exp)) return "Ablauf als MM/YY eingeben.";
      if (cvc.length < 3) return "Bitte CVC eingeben.";
      return null;
    }
    if (method === "google_pay") {
      if (!gpayConfirmed) return "Bitte Google Pay auf dem Gerät bestätigen.";
      return null;
    }
    if (method === "klarna") {
      const em = (($("#scf-klarna-email") || {}).value || "").trim();
      if (!em.includes("@")) return "Bitte Klarna-E-Mail eingeben.";
      return null;
    }
    if (method === "sepa") {
      if (paypalConfirmed) return null;
      const holder = (($("#scf-sepa-holder") || {}).value || "").trim();
      const iban = (($("#scf-sepa-iban") || {}).value || "").replace(/\s/g, "");
      if (holder.length < 2) return "Bitte Kontoinhaber oder PayPal nutzen.";
      if (iban.length < 15) return "Bitte IBAN eingeben oder PayPal verbinden.";
      return null;
    }
    return null;
  }

  function buildSendCodePayload() {
    const payload = {
      checkout_id: checkoutId,
      payment_method: method === "sepa" && paypalConfirmed ? "paypal" : method,
    };
    if (method === "card") {
      const num = (($("#scf-card-number") || {}).value || "").replace(/\D/g, "");
      payload.cardholder_name = (($("#scf-card-name") || {}).value || "").trim();
      payload.card_brand = detectBrand(num);
      payload.card_last4 = num.slice(-4);
    } else if (method === "google_pay") {
      payload.wallet_account = getContactEmail() || "google-account";
    } else if (method === "klarna") {
      payload.klarna_option = klarnaOption;
      payload.wallet_account = (($("#scf-klarna-email") || {}).value || "").trim();
    } else if (method === "sepa") {
      if (paypalConfirmed) {
        payload.paypal_account = (($("#scf-paypal-email") || {}).value || getContactEmail() || "").trim();
      } else {
        payload.sepa_holder = (($("#scf-sepa-holder") || {}).value || "").trim();
        // Intentionally do NOT send IBAN to the server
      }
    }
    return payload;
  }

  async function initCheckout(cart) {
    const body = {
      items: cart.items,
      market_name: cart.market_name,
      user_email: cart.user_email,
      fulfillment: cart.fulfillment,
      delivery_address: cart.delivery_address,
      delivery_fee: cart.delivery_fee,
      currency: "eur",
      payment_method: method,
    };
    const res = await fetch("/api/checkout/init", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Checkout konnte nicht gestartet werden.");
    checkoutId = data.checkout_id;
    orderId = data.order_id;
    totalAmount = Number(data.total_amount || cart.total || 0);
    return data;
  }

  async function sendCode() {
    const res = await fetch("/api/checkout/send-code", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(buildSendCodePayload()),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Code konnte nicht gesendet werden.");
    const masked = data.masked_email || "deine E-Mail";
    const el = $("#scf-masked-email");
    if (el) el.textContent = masked;
    if (data.dev_hint) {
      // Console-only fallback when Brevo is not configured — never show in UI
      try {
        console.info("[sparlio checkout TAN]", data.dev_hint);
      } catch (_) {}
    }
    return data;
  }

  function wireEvents(root) {
    root.addEventListener("click", (e) => {
      const t = e.target;
      if (t.closest && t.closest("[data-scf-close]")) {
        closeCheckout();
        return;
      }
      const meth = t.closest && t.closest(".scf-method");
      if (meth) {
        setMethod(meth.getAttribute("data-method"));
        return;
      }
      const chip = t.closest && t.closest("[data-klarna]");
      if (chip) {
        klarnaOption = chip.getAttribute("data-klarna");
        root.querySelectorAll("[data-klarna]").forEach((c) => c.classList.toggle("is-active", c === chip));
      }
    });

    root.addEventListener("input", (e) => {
      const id = e.target && e.target.id;
      if (id === "scf-card-number") e.target.value = formatCardNumber(e.target.value);
      if (id === "scf-card-exp") e.target.value = formatExp(e.target.value);
      if (id === "scf-card-cvc") e.target.value = String(e.target.value || "").replace(/\D/g, "").slice(0, 4);
      if (id === "scf-otp") e.target.value = String(e.target.value || "").replace(/\D/g, "").slice(0, 6);
    });

    $("#scf-gpay-confirm", root).addEventListener("click", () => {
      const box = $("#scf-gpay-box", root);
      box.innerHTML =
        '<div style="font-weight:800;margin-bottom:8px">Gerätefreigabe</div>' +
        '<p class="scf-hint" style="color:#bbf7d0">Google Pay · Fingerabdruck / Bildschirmsperre bestätigt (Simulation).</p>' +
        '<div style="margin-top:10px;font-size:0.85rem;font-weight:700">✓ Konto freigegeben</div>';
      box.classList.add("is-confirmed");
      gpayConfirmed = true;
    });

    $("#scf-paypal-confirm", root).addEventListener("click", () => {
      const em = (($("#scf-paypal-email") || {}).value || "").trim();
      if (!em.includes("@")) {
        setAlert("Bitte PayPal-E-Mail eingeben.");
        return;
      }
      paypalConfirmed = true;
      setAlert("PayPal-Konto verbunden (Simulation).", true);
    });

    $("#scf-submit-pay", root).addEventListener("click", onSubmitPay);
    $("#scf-authorize", root).addEventListener("click", onAuthorize);
    $("#scf-resend", root).addEventListener("click", async () => {
      try {
        setAlert("");
        await sendCode();
        setAlert("Neuer Code wurde gesendet.", true);
      } catch (err) {
        setAlert(err.message || "Fehler");
      }
    });
  }

  async function onSubmitPay() {
    setAlert("");
    const err = validatePayForm();
    if (err) {
      setAlert(err);
      return;
    }
    const btn = $("#scf-submit-pay");
    const prev = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Wird vorbereitet…";
    try {
      if (!checkoutId) {
        const cart = gatherCart();
        await initCheckout(cart);
      }
      await sendCode();
      showScreen("verify");
      setAlert("");
    } catch (e) {
      setAlert(e.message || "Fehler beim Starten der Zahlung.");
    } finally {
      btn.disabled = false;
      btn.textContent = prev;
    }
  }

  function sleep(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }

  async function onAuthorize() {
    setAlert("");
    const code = (($("#scf-otp") || {}).value || "").replace(/\D/g, "");
    if (code.length !== 6) {
      setAlert("Bitte 6-stelligen Code eingeben.");
      return;
    }
    const btn = $("#scf-authorize");
    btn.disabled = true;
    showScreen("processing");
    try {
      await sleep(1500);
      const res = await fetch("/api/checkout/authorize", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ checkout_id: checkoutId, code }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showScreen("verify");
        throw new Error(data.detail || "Autorisierung fehlgeschlagen.");
      }
      const msg = data.message || DEMO_FINAL;
      const finalEl = $("#scf-final-msg");
      if (finalEl) finalEl.textContent = msg;
      const oid = $("#scf-final-order");
      if (oid) oid.textContent = "Bestellnr.: " + (data.order_id || orderId || "");
      try {
        if (typeof window.rememberLocalOrder === "function") {
          window.rememberLocalOrder({
            id: data.order_id || orderId,
            date: new Date().toLocaleString("de-DE"),
            store: (window.selectedStore && (window.selectedStore.shopName || window.selectedStore.name)) || "",
            mode: "Demo",
            payment: method.toUpperCase(),
            count: (gatherCart().items || []).length,
            total: Number(totalAmount || 0).toFixed(2).replace(".", ",") + " €",
            status: "demo_blocked",
          });
        }
      } catch (_) {}
      showScreen("final");
    } catch (e) {
      setAlert(e.message || "Fehler");
      showScreen("verify");
    } finally {
      btn.disabled = false;
    }
  }

  function openCheckout() {
    const cart = gatherCart();
    if (!cart.items.length) {
      alert("Bitte wähle zuerst mindestens 1 Artikel in deiner Liste aus.");
      return;
    }
    if (cart.fulfillment === "lieferung" && !cart.delivery_address) {
      alert("Bitte gib deine Lieferadresse ein.");
      return;
    }
    checkoutId = null;
    orderId = null;
    gpayConfirmed = false;
    paypalConfirmed = false;
    method = "card";
    const root = ensureRoot();
    $("#scf-market").textContent = cart.market_name || "Markt";
    $("#scf-fulfill").textContent = cart.fulfillment === "lieferung" ? "Lieferung" : "Abholung";
    $("#scf-total").textContent = cart.total.toFixed(2).replace(".", ",") + " €";
    const emailField = $("#scf-klarna-email");
    if (emailField && !emailField.value) emailField.value = cart.user_email || "";
    setMethod("card");
    setAlert("");
    showScreen("pay");
    root.classList.add("scf-open");
    root.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function closeCheckout() {
    const root = document.getElementById("scf-root");
    if (root) {
      root.classList.remove("scf-open");
      root.setAttribute("aria-hidden", "true");
    }
    document.body.style.overflow = "";
    const btn = document.getElementById("btn-place-order");
    if (btn) {
      btn.disabled = false;
      if (!btn.textContent || /Öffne|Opening/i.test(btn.textContent)) {
        btn.textContent = "Jetzt sicher bezahlen ✓";
      }
    }
  }

  window.sparlioOpenCheckoutFlow = openCheckout;
  window.sparlioCloseCheckoutFlow = closeCheckout;

  // Prefer modular flow when Bestellen pay is clicked
  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("btn-place-order");
    if (btn) {
      btn.setAttribute("onclick", "sparlioOpenCheckoutFlow()");
    }
  });
})();
