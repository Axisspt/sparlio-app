/**
 * Sparlio global app language — sparlio_app_lang
 * Header DE/EN + 🌐 picker, RTL for Arabic, syncs help/AI.
 */
(function () {
  const STORAGE_KEY = "sparlio_app_lang";
  const HELP_KEY = "sparlio_help_lang";
  const LEGACY_KEY = "sparlio_full_lang_v2";
  const DEFAULT_LANG = "de";

  const LANGS = [
    { code: "ne", native: "नेपाली / Nepali", dir: "ltr", aiName: "Nepali" },
    { code: "vi", native: "Tiếng Việt / Vietnamese", dir: "ltr", aiName: "Vietnamese" },
    { code: "ja", native: "日本語 / Japanese", dir: "ltr", aiName: "Japanese" },
    { code: "zh", native: "中文 / Chinese", dir: "ltr", aiName: "Chinese" },
    { code: "tr", native: "Türkçe / Turkish", dir: "ltr", aiName: "Turkish" },
    { code: "ar", native: "العربية / Arabic", dir: "rtl", aiName: "Arabic" },
    { code: "id", native: "Bahasa Indonesia / Indonesian", dir: "ltr", aiName: "Indonesian" },
    { code: "ku", native: "Kurdî / Kurdish", dir: "ltr", aiName: "Kurdish" },
    { code: "de", native: "Deutsch", dir: "ltr", aiName: "German" },
    { code: "en", native: "English", dir: "ltr", aiName: "English" },
  ];

  const UI = {
    de: {
      "nav.home": "Home", "nav.list": "Liste", "nav.about": "About", "nav.help": "Hilfe", "nav.login": "👤 Login",
      "nav.start": "🏠 Start", "nav.liste": "📋 Liste", "nav.maerkte": "🏪 Märkte",
      "nav.bestellen": "🚚 Bestellen", "nav.konto": "👤 Konto",
      "lang.title": "Sprache wählen", "lang.sub": "Wähle deine App-Sprache.",
      "lang.done": "Fertig", "lang.close": "Schließen", "lang.trigger": "Sprache",
      "start.listTitle": "Liste & Suche", "start.paste": "📋 Einfügen", "start.clear": "↺ Leeren",
      "start.photo": "🖼️ Foto scannen", "start.camera": "📷 Kamera", "start.search": "Suchen",
      "start.marketTitle": "Was hat welcher Markt?",
      "start.marketSub": "Sofort sehen, was für deine ausgewählten Artikel im Angebot ist.",
      "start.delivery": "+ Lieferung (3,90 €)", "start.altMarkets": "Alternative Märkte →",
      "start.recipeTitle": "Rezept & Zutaten-Tausch", "start.recipeSearch": "Rezepte suchen",
      "liste.selectAll": "Alle auswählen", "liste.compare": "Märkte vergleichen",
      "liste.order": "Jetzt bestellen", "liste.new": "+ Neu", "liste.delivery": "Lieferung (+3,90 €)",
      "liste.save": "Liste speichern", "liste.share": "Liste teilen", "alt.title": "Alternative Märkte",
      "order.title": "Bestellen & Bezahlen", "order.pay": "Jetzt sicher bezahlen ✓",
      "loc.choose": "📍 Standort wählen",
    },
    en: {
      "nav.home": "Home", "nav.list": "List", "nav.about": "About", "nav.help": "Help", "nav.login": "👤 Log in",
      "nav.start": "🏠 Start", "nav.liste": "📋 List", "nav.maerkte": "🏪 Markets",
      "nav.bestellen": "🚚 Order", "nav.konto": "👤 Account",
      "lang.title": "Choose language", "lang.sub": "Pick your app language.",
      "lang.done": "Done", "lang.close": "Close", "lang.trigger": "Language",
      "start.listTitle": "List & Search", "start.paste": "📋 Paste", "start.clear": "↺ Clear",
      "start.photo": "🖼️ Scan photo", "start.camera": "📷 Camera", "start.search": "Search",
      "start.marketTitle": "What does each market have?",
      "start.marketSub": "Instantly see what’s available for your selected items.",
      "start.delivery": "+ Delivery (€3.90)", "start.altMarkets": "Alternative markets →",
      "start.recipeTitle": "Recipes & ingredient swaps", "start.recipeSearch": "Find recipes",
      "liste.selectAll": "Select all", "liste.compare": "Compare markets",
      "liste.order": "Order now", "liste.new": "+ New", "liste.delivery": "Delivery (+€3.90)",
      "liste.save": "Save list", "liste.share": "Share list", "alt.title": "Alternative markets",
      "order.title": "Order & pay", "order.pay": "Pay securely now ✓",
      "loc.choose": "📍 Choose location",
    },
    ne: {
      "nav.home": "होम", "nav.about": "बारेमा", "nav.help": "सहयोग", "nav.login": "👤 लगइन",
      "nav.start": "🏠 सुरु", "nav.liste": "📋 सूची", "nav.maerkte": "🏪 बजार",
      "nav.bestellen": "🚚 अर्डर", "nav.konto": "👤 खाता",
      "lang.title": "भाषा छान्नुहोस्", "lang.sub": "एपको भाषा छान्नुहोस्।",
      "lang.done": "सकियो", "lang.close": "बन्द", "lang.trigger": "भाषा",
      "start.listTitle": "सूची र खोज", "start.paste": "📋 पेस्ट", "start.clear": "↺ खाली",
      "start.photo": "🖼️ फोटो स्क्यान", "start.camera": "📷 क्यामेरा", "start.search": "खोज",
      "start.marketTitle": "कुन बजारमा के छ?",
      "start.marketSub": "तपाईंका चयनित वस्तुहरूको उपलब्धता तुरुन्त हेर्नुहोस्।",
      "start.delivery": "+ डेलिभरी (३,९० €)", "start.altMarkets": "वैकल्पिक बजार →",
      "start.recipeTitle": "रेसिपी र सामग्री साटासाट", "start.recipeSearch": "रेसिपी खोज",
      "liste.selectAll": "सबै छान्नुहोस्", "liste.compare": "बजार तुलना",
      "liste.order": "अर्डर →", "liste.new": "+ नयाँ", "liste.delivery": "डेलिभरी (+३,९० €)",
      "liste.save": "सूची बचत", "alt.title": "वैकल्पिक बजार",
      "order.title": "अर्डर र भुक्तानी", "order.pay": "सुरक्षित भुक्तानी ✓",
      "loc.choose": "📍 स्थान छान्नुहोस्",
    },
    vi: {
      "nav.home": "Trang chủ", "nav.about": "Giới thiệu", "nav.help": "Trợ giúp", "nav.login": "👤 Đăng nhập",
      "nav.start": "🏠 Bắt đầu", "nav.liste": "📋 Danh sách", "nav.maerkte": "🏪 Cửa hàng",
      "nav.bestellen": "🚚 Đặt hàng", "nav.konto": "👤 Tài khoản",
      "lang.title": "Chọn ngôn ngữ", "lang.sub": "Chọn ngôn ngữ ứng dụng.",
      "lang.done": "Xong", "lang.close": "Đóng", "lang.trigger": "Ngôn ngữ",
      "start.listTitle": "Danh sách & Tìm kiếm", "start.paste": "📋 Dán", "start.clear": "↺ Xóa",
      "start.photo": "🖼️ Quét ảnh", "start.camera": "📷 Máy ảnh", "start.search": "Tìm",
      "start.marketTitle": "Siêu thị nào có gì?",
      "start.marketSub": "Xem ngay mặt hàng đã chọn còn hàng ở đâu.",
      "start.delivery": "+ Giao hàng (3,90 €)", "start.altMarkets": "Siêu thị khác →",
      "start.recipeTitle": "Công thức & đổi nguyên liệu", "start.recipeSearch": "Tìm công thức",
      "liste.selectAll": "Chọn tất cả", "liste.compare": "So sánh cửa hàng",
      "liste.order": "Đặt hàng →", "liste.new": "+ Mới", "liste.delivery": "Giao hàng (+3,90 €)",
      "liste.save": "Lưu danh sách", "alt.title": "Siêu thị thay thế",
      "order.title": "Đặt hàng & thanh toán", "order.pay": "Thanh toán an toàn ✓",
      "loc.choose": "📍 Chọn vị trí",
    },
    ja: {
      "nav.home": "ホーム", "nav.about": "について", "nav.help": "ヘルプ", "nav.login": "👤 ログイン",
      "nav.start": "🏠 スタート", "nav.liste": "📋 リスト", "nav.maerkte": "🏪 店舗",
      "nav.bestellen": "🚚 注文", "nav.konto": "👤 アカウント",
      "lang.title": "言語を選択", "lang.sub": "アプリの言語を選択。",
      "lang.done": "完了", "lang.close": "閉じる", "lang.trigger": "言語",
      "start.listTitle": "リストと検索", "start.paste": "📋 貼り付け", "start.clear": "↺ クリア",
      "start.photo": "🖼️ 写真スキャン", "start.camera": "📷 カメラ", "start.search": "検索",
      "start.marketTitle": "どの店に何がある？",
      "start.marketSub": "選択した商品の在庫をすぐに確認。",
      "start.delivery": "+ 配達（3,90 €）", "start.altMarkets": "別の店舗 →",
      "start.recipeTitle": "レシピと食材の代用", "start.recipeSearch": "レシピを探す",
      "liste.selectAll": "すべて選択", "liste.compare": "店舗を比較",
      "liste.order": "注文 →", "liste.new": "+ 新規", "liste.delivery": "配達（+3,90 €）",
      "liste.save": "リストを保存", "alt.title": "別の店舗",
      "order.title": "注文と支払い", "order.pay": "安全に支払う ✓",
      "loc.choose": "📍 場所を選択",
    },
    zh: {
      "nav.home": "首页", "nav.about": "关于", "nav.help": "帮助", "nav.login": "👤 登录",
      "nav.start": "🏠 开始", "nav.liste": "📋 清单", "nav.maerkte": "🏪 门店",
      "nav.bestellen": "🚚 下单", "nav.konto": "👤 账户",
      "lang.title": "选择语言", "lang.sub": "选择应用语言。",
      "lang.done": "完成", "lang.close": "关闭", "lang.trigger": "语言",
      "start.listTitle": "清单与搜索", "start.paste": "📋 粘贴", "start.clear": "↺ 清空",
      "start.photo": "🖼️ 扫描照片", "start.camera": "📷 相机", "start.search": "搜索",
      "start.marketTitle": "各门店有什么？",
      "start.marketSub": "立即查看所选商品的库存情况。",
      "start.delivery": "+ 配送（3,90 €）", "start.altMarkets": "其他门店 →",
      "start.recipeTitle": "食谱与食材替换", "start.recipeSearch": "查找食谱",
      "liste.selectAll": "全选", "liste.compare": "比较门店",
      "liste.order": "下单 →", "liste.new": "+ 新建", "liste.delivery": "配送（+3,90 €）",
      "liste.save": "保存清单", "alt.title": "其他门店",
      "order.title": "下单与支付", "order.pay": "安全支付 ✓",
      "loc.choose": "📍 选择位置",
    },
    tr: {
      "nav.home": "Ana sayfa", "nav.about": "Hakkında", "nav.help": "Yardım", "nav.login": "👤 Giriş",
      "nav.start": "🏠 Başla", "nav.liste": "📋 Liste", "nav.maerkte": "🏪 Marketler",
      "nav.bestellen": "🚚 Sipariş", "nav.konto": "👤 Hesap",
      "lang.title": "Dil seç", "lang.sub": "Uygulama dilini seç.",
      "lang.done": "Tamam", "lang.close": "Kapat", "lang.trigger": "Dil",
      "start.listTitle": "Liste ve Arama", "start.paste": "📋 Yapıştır", "start.clear": "↺ Temizle",
      "start.photo": "🖼️ Foto tara", "start.camera": "📷 Kamera", "start.search": "Ara",
      "start.marketTitle": "Hangi markette ne var?",
      "start.marketSub": "Seçili ürünlerin stokunu hemen gör.",
      "start.delivery": "+ Teslimat (3,90 €)", "start.altMarkets": "Alternatif marketler →",
      "start.recipeTitle": "Tarif ve malzeme değişimi", "start.recipeSearch": "Tarif ara",
      "liste.selectAll": "Tümünü seç", "liste.compare": "Marketleri karşılaştır",
      "liste.order": "Sipariş →", "liste.new": "+ Yeni", "liste.delivery": "Teslimat (+3,90 €)",
      "liste.save": "Listeyi kaydet", "alt.title": "Alternatif marketler",
      "order.title": "Sipariş ve ödeme", "order.pay": "Güvenle öde ✓",
      "loc.choose": "📍 Konum seç",
    },
    ar: {
      "nav.home": "الرئيسية", "nav.about": "حول", "nav.help": "مساعدة", "nav.login": "👤 دخول",
      "nav.start": "🏠 ابدأ", "nav.liste": "📋 القائمة", "nav.maerkte": "🏪 الأسواق",
      "nav.bestellen": "🚚 الطلب", "nav.konto": "👤 الحساب",
      "lang.title": "اختر اللغة", "lang.sub": "اختر لغة التطبيق.",
      "lang.done": "تم", "lang.close": "إغلاق", "lang.trigger": "اللغة",
      "start.listTitle": "القائمة والبحث", "start.paste": "📋 لصق", "start.clear": "↺ مسح",
      "start.photo": "🖼️ مسح صورة", "start.camera": "📷 كاميرا", "start.search": "بحث",
      "start.marketTitle": "ماذا يتوفر في كل سوق؟",
      "start.marketSub": "شاهد فوراً توفر المنتجات المحددة.",
      "start.delivery": "+ توصيل (3,90 €)", "start.altMarkets": "أسواق بديلة →",
      "start.recipeTitle": "وصفات واستبدال المكونات", "start.recipeSearch": "ابحث عن وصفات",
      "liste.selectAll": "تحديد الكل", "liste.compare": "مقارنة الأسواق",
      "liste.order": "اطلب →", "liste.new": "+ جديد", "liste.delivery": "توصيل (+3,90 €)",
      "liste.save": "حفظ القائمة", "alt.title": "أسواق بديلة",
      "order.title": "الطلب والدفع", "order.pay": "ادفع بأمان ✓",
      "loc.choose": "📍 اختر الموقع",
    },
    id: {
      "nav.home": "Beranda", "nav.about": "Tentang", "nav.help": "Bantuan", "nav.login": "👤 Masuk",
      "nav.start": "🏠 Mulai", "nav.liste": "📋 Daftar", "nav.maerkte": "🏪 Toko",
      "nav.bestellen": "🚚 Pesan", "nav.konto": "👤 Akun",
      "lang.title": "Pilih bahasa", "lang.sub": "Pilih bahasa aplikasi.",
      "lang.done": "Selesai", "lang.close": "Tutup", "lang.trigger": "Bahasa",
      "start.listTitle": "Daftar & Cari", "start.paste": "📋 Tempel", "start.clear": "↺ Kosongkan",
      "start.photo": "🖼️ Pindai foto", "start.camera": "📷 Kamera", "start.search": "Cari",
      "start.marketTitle": "Apa yang ada di tiap toko?",
      "start.marketSub": "Langsung lihat ketersediaan item pilihanmu.",
      "start.delivery": "+ Pengiriman (3,90 €)", "start.altMarkets": "Toko alternatif →",
      "start.recipeTitle": "Resep & pengganti bahan", "start.recipeSearch": "Cari resep",
      "liste.selectAll": "Pilih semua", "liste.compare": "Bandingkan toko",
      "liste.order": "Pesan →", "liste.new": "+ Baru", "liste.delivery": "Pengiriman (+3,90 €)",
      "liste.save": "Simpan daftar", "alt.title": "Toko alternatif",
      "order.title": "Pesan & bayar", "order.pay": "Bayar aman ✓",
      "loc.choose": "📍 Pilih lokasi",
    },
    ku: {
      "nav.home": "Mal", "nav.about": "Derbarê", "nav.help": "Alîkarî", "nav.login": "👤 Têketin",
      "nav.start": "🏠 Destpêk", "nav.liste": "📋 Lîste", "nav.maerkte": "🏪 Bazar",
      "nav.bestellen": "🚚 Ferman", "nav.konto": "👤 Hesab",
      "lang.title": "Ziman hilbijêre", "lang.sub": "Zimanê sepanê hilbijêre.",
      "lang.done": "Temam", "lang.close": "Bigire", "lang.trigger": "Ziman",
      "start.listTitle": "Lîste û Lêgerîn", "start.paste": "📋 Pêvebike", "start.clear": "↺ Vala bike",
      "start.photo": "🖼️ Wêne sken bike", "start.camera": "📷 Kamerayê", "start.search": "Lêgerîn",
      "start.marketTitle": "Di kîjan bazarê de çi heye?",
      "start.marketSub": "Hebûna tiştên hilbijartî zû bibîne.",
      "start.delivery": "+ Teslîmkirin (3,90 €)", "start.altMarkets": "Bazarên din →",
      "start.recipeTitle": "Retse û guhertina malzemeyan", "start.recipeSearch": "Retseyan bibîne",
      "liste.selectAll": "Hemûyan hilbijêre", "liste.compare": "Bazaran berhev bike",
      "liste.order": "Ferman →", "liste.new": "+ Nû", "liste.delivery": "Teslîmkirin (+3,90 €)",
      "liste.save": "Lîsteyê tomar bike", "alt.title": "Bazarên din",
      "order.title": "Ferman û dayîn", "order.pay": "Bi ewlehî bide ✓",
      "loc.choose": "📍 Cih hilbijêre",
    },
  };

  const ID_MAP = {
    "sp-nav-home": "nav.home",
    "sp-nav-about": "nav.about",
    "sp-nav-help": "nav.help",
    "hdr-konto": "nav.login",
    "nav-start": "nav.start",
    "nav-liste": "nav.liste",
    "nav-maerkte": "nav.maerkte",
    "nav-bestellen": "nav.bestellen",
    "nav-konto": "nav.konto",
    "t-listscan-title": "start.listTitle",
    "t-paste-btn": "start.paste",
    "t-reset-list": "start.clear",
    "t-btn-foto": "start.photo",
    "t-btn-kamera": "start.camera",
    "t-btn-search": "start.search",
    "t-market-title": "start.marketTitle",
    "t-market-sub": "start.marketSub",
    "t-deliv-opt": "start.delivery",
    "t-alt-markets": "start.altMarkets",
    "t-recipe-title": "start.recipeTitle",
    "t-recipe-btn": "start.recipeSearch",
    "t-select-all": "liste.selectAll",
    "t-list-alt": "liste.compare",
    "t-list-order": "liste.order",
    "t-new-list": "liste.new",
    "t-list-deliv": "liste.delivery",
    "li-share-list": "liste.share",
    "t-alt-page-title": "alt.title",
    "t-order-title": "order.title",
    "btn-place-order": "order.pay",
    "sp-static-location": "loc.choose",
  };

  let current = DEFAULT_LANG;
  let draft = DEFAULT_LANG;
  const listeners = [];

  function normalize(code) {
    const c = String(code || "").toLowerCase().slice(0, 2);
    return LANGS.some((l) => l.code === c) ? c : DEFAULT_LANG;
  }

  function meta(code) {
    return LANGS.find((l) => l.code === (code || current)) || LANGS[0];
  }

  function getLang() {
    return current;
  }

  function t(key) {
    const pack = UI[current] || UI[DEFAULT_LANG];
    return (pack && pack[key]) || (UI.en && UI.en[key]) || (UI.de && UI.de[key]) || key;
  }

  function tPair(de, en) {
    if (current === "en") return en;
    if (current === "de") return de;
    // Prefer English for other UI locales when only a DE/EN pair is provided
    return en || de;
  }

  function legacyBin() {
    return current === "en" ? "en" : "de";
  }

  function applyRtl() {
    const dir = meta().dir === "rtl" ? "rtl" : "ltr";
    document.documentElement.lang = current;
    document.documentElement.dir = dir;
    document.body.classList.toggle("sp-rtl", dir === "rtl");
    document.querySelectorAll(".hc-container, .sp-site-header, main, #view-start").forEach((el) => {
      if (el) el.setAttribute("dir", dir);
    });
  }

  function applyDom() {
    applyRtl();
    // Use data-sp-i18n only — never touch help-page data-i18n keys
    document.querySelectorAll("[data-sp-i18n]").forEach((el) => {
      const key = el.getAttribute("data-sp-i18n");
      if (key) el.textContent = t(key);
    });
    document.querySelectorAll("[data-sp-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-sp-i18n-placeholder");
      if (key) el.setAttribute("placeholder", t(key));
    });
    document.querySelectorAll("[data-sp-i18n-title]").forEach((el) => {
      const key = el.getAttribute("data-sp-i18n-title");
      if (key) el.setAttribute("title", t(key));
    });
    Object.keys(ID_MAP).forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      const key = ID_MAP[id];
      // Keep personalized login name if already signed in
      if (id === "hdr-konto" && el.dataset.spNamed === "1") return;
      el.textContent = t(key);
    });
    // Always keep header chrome in the selected app language
    document.querySelectorAll(".sp-site-header .sp-nav-link").forEach((a) => {
      const href = (a.getAttribute("href") || "").toLowerCase();
      const i18nKey = a.getAttribute("data-i18n");
      if (i18nKey) {
        a.textContent = t(i18nKey);
        return;
      }
      if (a.id === "sp-nav-home" || href === "/" || href.endsWith("index.html") || href === "" || href.indexOf("tab=start") >= 0) {
        a.textContent = t("nav.home");
      } else if (href.indexOf("tab=liste") >= 0 || href.indexOf("liste") >= 0) a.textContent = t("nav.list");
      else if (href.indexOf("about") >= 0) a.textContent = t("nav.about");
      else if (href.indexOf("help") >= 0) a.textContent = t("nav.help");
    });
    document.querySelectorAll(".sp-header-right .sp-ctrl-login, #hdr-konto").forEach((a) => {
      if (a.dataset && a.dataset.spNamed === "1") return;
      a.textContent = t("nav.login");
    });
    // Location pill only when still the default chooser (not a saved address label)
    const locPill = document.getElementById("sp-header-location-btn") || document.getElementById("sp-static-location");
    if (locPill && /Standort|location|موقع|Choose|wählen/i.test(locPill.textContent || "")) {
      locPill.textContent = t("loc.choose");
    }
    const triggers = document.querySelectorAll(".sp-lang-trigger");
    triggers.forEach((trigger) => {
      const codeEl = trigger.querySelector(".sp-lang-code");
      if (codeEl) codeEl.textContent = current.toUpperCase();
      trigger.setAttribute("aria-label", t("lang.trigger"));
      trigger.title = t("lang.trigger");
    });
    // Quick DE / EN highlight (only exact matches)
    document.querySelectorAll(".sp-ctrl-lang [data-lang]").forEach((btn) => {
      const code = btn.getAttribute("data-lang");
      btn.classList.toggle("is-on", code === current);
    });
    // Sync help page module if present
    if (window.SparlioHelpI18n && typeof window.SparlioHelpI18n.setLang === "function") {
      try {
        window.SparlioHelpI18n.setLang(current, { silent: true });
      } catch (_) {}
    }
  }

  function persist(code) {
    try {
      localStorage.setItem(STORAGE_KEY, code);
      localStorage.setItem(HELP_KEY, code);
      localStorage.setItem(LEGACY_KEY, code === "en" ? "en" : "de");
    } catch (_) {}
  }

  function commit(code, opts) {
    current = normalize(code);
    draft = current;
    persist(current);
    applyDom();
    if (!(opts && opts.silent)) {
      listeners.forEach((fn) => {
        try {
          fn(current);
        } catch (_) {}
      });
      try {
        window.dispatchEvent(new CustomEvent("sparlio:lang", { detail: current }));
      } catch (_) {}
    }
    // Bridge legacy index setLang (binary de/en chrome) without loop
    if (!(opts && opts.skipBridge) && typeof window.__sparlioOnAppLang === "function") {
      try {
        window.__sparlioOnAppLang(current);
      } catch (_) {}
    }
    return current;
  }

  function onChange(fn) {
    if (typeof fn === "function") listeners.push(fn);
  }

  function ensureModal() {
    if (document.getElementById("sp-lang-root")) return;
    const root = document.createElement("div");
    root.id = "sp-lang-root";
    root.setAttribute("aria-hidden", "true");
    root.innerHTML =
      '<div class="sp-lang-backdrop" data-sp-lang-dismiss="1"></div>' +
      '<div class="sp-lang-sheet" role="dialog" aria-modal="true" aria-labelledby="sp-lang-title">' +
      '<div class="sp-lang-sheet-head">' +
      '<div><h2 id="sp-lang-title"></h2><p id="sp-lang-sub"></p></div>' +
      '<button type="button" class="sp-lang-close" id="sp-lang-x" aria-label="Close">✕</button>' +
      "</div>" +
      '<ul class="sp-lang-list" id="sp-lang-list"></ul>' +
      "</div>";
    document.body.appendChild(root);

    root.querySelector("[data-sp-lang-dismiss]").addEventListener("click", closePicker);
    document.getElementById("sp-lang-x").addEventListener("click", closePicker);
  }

  function renderList() {
    const list = document.getElementById("sp-lang-list");
    if (!list) return;
    const extra = LANGS.filter((l) => l.code !== "de" && l.code !== "en");
    list.innerHTML = extra.map((l) => {
      const on = l.code === draft;
      return (
        '<li><button type="button" class="sp-lang-option' +
        (on ? " is-selected" : "") +
        '" data-lang="' +
        l.code +
        '">' +
        '<span class="sp-lang-native">' +
        l.native +
        "</span>" +
        '<span class="sp-lang-check" aria-hidden="true">✓</span>' +
        "</button></li>"
      );
    }).join("");
    list.querySelectorAll("[data-lang]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const code = btn.getAttribute("data-lang");
        commit(code);
        closePicker();
        if (typeof window.renderAll === "function") {
          try {
            window.renderAll();
          } catch (_) {}
          applyDom();
        }
        if (typeof window.sparlioListeIsoRefresh === "function") {
          try {
            window.sparlioListeIsoRefresh();
          } catch (_) {}
        }
        if (typeof window.sparlioHeaderLayoutRefresh === "function") {
          window.sparlioHeaderLayoutRefresh();
        }
      });
    });
    document.getElementById("sp-lang-title").textContent = t("lang.title");
    document.getElementById("sp-lang-sub").textContent = t("lang.sub");
    document.getElementById("sp-lang-x").setAttribute("aria-label", t("lang.close"));
  }

  function openPicker() {
    ensureModal();
    draft = current;
    renderList();
    const root = document.getElementById("sp-lang-root");
    root.classList.add("is-open");
    root.setAttribute("aria-hidden", "false");
  }

  function closePicker() {
    const root = document.getElementById("sp-lang-root");
    if (!root) return;
    root.classList.remove("is-open");
    root.setAttribute("aria-hidden", "true");
  }

  function ensureBinToggle(scope) {
    let group = (scope && scope.querySelector && scope.querySelector(".sp-ctrl-lang")) ||
      document.querySelector(".sp-site-header .sp-ctrl-lang");
    if (!group) {
      group = document.createElement("div");
      group.className = "sp-ctrl-lang";
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", "DE / EN");
      group.innerHTML =
        '<button type="button" data-lang="de" aria-label="Deutsch">DE</button>' +
        '<button type="button" data-lang="en" aria-label="English">EN</button>';
    }
    if (!group.__spBinBound) {
      group.__spBinBound = true;
      group.querySelectorAll("[data-lang]").forEach((btn) => {
        btn.addEventListener("click", () => {
          commit(btn.getAttribute("data-lang"));
          if (typeof window.renderAll === "function") {
            try {
              window.renderAll();
            } catch (_) {}
            applyDom();
          }
        });
      });
    }
    return group;
  }

  function ensureGlobe(scope) {
    let btn =
      (scope && scope.querySelector && scope.querySelector(".sp-lang-trigger")) ||
      document.querySelector(".sp-site-header .sp-lang-trigger");
    if (!btn) {
      btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sp-lang-trigger";
      btn.textContent = "🌐";
    }
    if (!btn.__spLangBound) {
      btn.__spLangBound = true;
      btn.addEventListener("click", openPicker);
    }
    return btn;
  }

  function ensureLangCluster(header) {
    let cluster = header.querySelector(".sp-header-lang-cluster");
    if (!cluster) {
      cluster = document.createElement("div");
      cluster.className = "sp-header-lang-cluster";
    }
    return cluster;
  }

  function mountTriggers() {
    document.querySelectorAll(".sp-site-header").forEach((header) => {
      const right = header.querySelector(".sp-header-right");
      if (!right) return;

      const helpSlot = right.querySelector("#hc-lang-switcher");
      if (helpSlot) helpSlot.remove();

      const login = right.querySelector(
        "#hdr-konto, .sp-ctrl-login, a[href*='konto'], a[href*='view-konto']"
      );
      const cluster = ensureLangCluster(header);
      const group = ensureBinToggle(header);
      const globe = ensureGlobe(header);
      // DE · EN · 🌐 stay with Login on row 1
      cluster.appendChild(group);
      cluster.appendChild(globe);
      if (login) login.insertAdjacentElement("beforebegin", cluster);
      else right.appendChild(cluster);
      if (typeof window.sparlioHeaderLayoutRefresh === "function") {
        window.sparlioHeaderLayoutRefresh();
      }
    });

    const all = document.querySelectorAll(".sp-lang-trigger");
    all.forEach((el, i) => {
      if (i === 0) el.id = "sp-lang-open";
      else el.removeAttribute("id");
    });
  }

  function readInitial() {
    try {
      const a = localStorage.getItem(STORAGE_KEY);
      if (a) return normalize(a);
      const h = localStorage.getItem(HELP_KEY);
      if (h) return normalize(h);
      const leg = localStorage.getItem(LEGACY_KEY);
      if (leg) return normalize(leg);
    } catch (_) {}
    return DEFAULT_LANG;
  }

  function boot() {
    current = readInitial();
    draft = current;
    persist(current);
    mountTriggers();
    applyDom();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  window.addEventListener("load", () => {
    mountTriggers();
    applyDom();
    if (typeof window.sparlioHeaderLayoutRefresh === "function") {
      window.sparlioHeaderLayoutRefresh();
    }
  });

  window.SparlioI18n = {
    STORAGE_KEY,
    LANGS,
    getLang,
    normalize,
    t,
    tPair,
    legacyBin,
    apply: applyDom,
    commit,
    setLang: commit,
    openPicker,
    closePicker,
    onChange,
    meta,
    getAiName: () => meta().aiName,
  };
})();
