/**
 * sparlio. Hilfe & Kontakt — multi-language UI (modular)
 * Persists sparlio_help_lang; exposes window.SparlioHelpI18n
 * Languages: de, en, ne, ar (RTL), tr, id, ku, zh, ja, vi
 */
(function () {
  const STORAGE_KEY = "sparlio_help_lang";
  const APP_KEY = "sparlio_app_lang";
  const DEFAULT_LANG = "de";

  const LANGS = [
    { code: "ne", label: "Nepali", native: "नेपाली", dir: "ltr", aiName: "Nepali" },
    { code: "vi", label: "Vietnamese", native: "Tiếng Việt", dir: "ltr", aiName: "Vietnamese" },
    { code: "ja", label: "Japanese", native: "日本語", dir: "ltr", aiName: "Japanese" },
    { code: "zh", label: "Chinese", native: "中文", dir: "ltr", aiName: "Chinese" },
    { code: "tr", label: "Turkish", native: "Türkçe", dir: "ltr", aiName: "Turkish" },
    { code: "ar", label: "Arabic", native: "العربية", dir: "rtl", aiName: "Arabic" },
    { code: "id", label: "Indonesian", native: "Bahasa Indonesia", dir: "ltr", aiName: "Indonesian" },
    { code: "ku", label: "Kurdish", native: "Kurdî", dir: "ltr", aiName: "Kurdish" },
    { code: "de", label: "Deutsch", native: "Deutsch", dir: "ltr", aiName: "German" },
    { code: "en", label: "English", native: "English", dir: "ltr", aiName: "English" },
  ];

  const T = {
    de: {
      "doc.title": "sparlio. – Hilfe & Kontakt",
      "nav.home": "Home",
      "nav.about": "About",
      "nav.help": "Hilfe",
      "nav.login": "👤 Login",
      "top.font": "Schriftgröße umschalten",
      "top.back": "← Zurück",
      "top.home": "← Startseite",
      "top.start": "Zur Startseite",
      "hero.badge": "Hilfe · Support · Konto",
      "hero.title": "Hilfe & Kontakt",
      "hero.sub": "Support, FAQ, Bewertung und Datenschutz — klar, sicher und in deiner Sprache.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): Der Assistent versteht und antwortet in jeder Sprache, die du tippst.",
      "sec.contact": "1. Kontakt & Support",
      "contact.intro": "Schreib uns — wir leiten deine Anfrage per E-Mail weiter und senden dir eine Empfangsbestätigung.",
      "contact.name": "Name",
      "contact.namePh": "Dein Name",
      "contact.email": "E-Mail",
      "contact.emailPh": "name@email.com",
      "contact.category": "Anliegen / Kategorie",
      "cat.general": "Allgemein",
      "cat.lists": "Listen & Sync",
      "cat.markets": "Märkte & Preise",
      "cat.recipes": "Rezepte",
      "cat.payment": "Zahlung / Bestellen",
      "cat.account": "Konto & Datenschutz",
      "cat.tech": "Technisches Problem",
      "contact.message": "Nachricht",
      "contact.messagePh": "Wie können wir helfen?",
      "contact.submit": "Nachricht senden",
      "contact.ok": "Gesendet! Ticket {id} — Bestätigung per E-Mail ist unterwegs.",
      "contact.fail": "Senden fehlgeschlagen",
      "inquiry.openTitle": "Offene Anfrage",
      "inquiry.chatReady": "Chat ist bereit — oben öffnen.",
      "sec.ai": "2. Sparlio AI Hilfsdienst",
      "ai.intro": "Lebendiger Chat — antwortet automatisch in der Sprache, in der du schreibst.",
      "ai.ph": "Frag z. B.: Wie synchronisieren sich Listen?",
      "ai.send": "Senden",
      "ai.greeting": "Hallo! Ich bin der Sparlio AI Hilfsdienst. Frag mich gern auf Deutsch, English oder in einer anderen Sprache — z. B. zu Listen, Märkten, Smart-Basket, Checkout oder Konto.",
      "ai.fail": "Assistent nicht erreichbar",
      "sec.faq": "3. Häufigste Fragen (FAQ)",
      "faq.q1": "Wie funktioniert der Marktpreis-Vergleich?",
      "faq.a1": "Hake Artikel in deiner Liste an und starte den Vergleich unter Start oder Märkte. Sparlio zeigt Filialen mit Gesamtpreis, Bestandsampel und ÖPNV-Dauer — so findest du den passenden Markt in deiner Nähe.",
      "faq.q2": "Wie synchronisieren sich Listen über Geräte?",
      "faq.a2": "Ohne Login bleiben Listen im Browser. Nach dem Anmelden werden sie unter deiner user_id in Supabase gespeichert. Gast-Listen werden beim Login/Registrieren automatisch mit deinem Konto zusammengeführt.",
      "faq.q3": "Wie sicher ist die Zahlung?",
      "faq.a3": "Unter Bestellen nutzt du den Checkout (Karte, Google Pay, Klarna, SEPA/PayPal) plus E-Mail-Sicherheitscode. Sparlio speichert keine Rohdaten von Karte oder IBAN — nur sichere Metadaten und Bestellstatus.",
      "faq.q4": "Was passiert mit meinen Konto-Daten?",
      "faq.a4": "Aktive Konten halten Listen, Bestellungen und Standort strikt getrennt je user_id. Du kannst dein Konto hier unter „Konto löschen“ unwiderruflich entfernen; eine spätere Registrierung mit derselben E-Mail startet leer.",
      "faq.q5": "Wie funktionieren Rezepte & Portionen?",
      "faq.a5": "Im Rezept-Bereich bekommst du KI-Ideen, passt Portionen an und übernimmst Zutaten in deine Liste — inkl. Ersatzvorschlägen passend zu Märkten.",
      "sec.delete": "4. Konto löschen & Datenverwaltung",
      "delete.intro": "Mit aktivem Konto bleiben deine persönlichen Listen, gespeicherten Rezepte und Bestellungen sicher isoliert unter deiner user_id in Supabase — geräteübergreifend.",
      "delete.guest": "Bitte melde dich zuerst unter Konto an, um die Löschung auszuführen.",
      "delete.signedIn": "Angemeldet als",
      "delete.start": "Konto endgültig löschen",
      "delete.feedbackTitle": "Optionales Feedback",
      "delete.feedbackIntro": "Warum möchtest du gehen & was können wir verbessern?",
      "delete.reason": "Grund",
      "delete.reasonPh": "z. B. zu wenig Märkte in meiner Region…",
      "delete.improve": "Verbesserungsvorschlag",
      "delete.improvePh": "Was sollten wir besser machen?",
      "delete.continue": "Weiter zur Bestätigung",
      "delete.skip": "Überspringen",
      "delete.sureTitle": "Bist du sicher?",
      "delete.sureBody": "Alle deine gespeicherten Listen, Rezepte und Kontodaten werden unwiderruflich gelöscht. Tippe zur Bestätigung LÖSCHEN.",
      "delete.confirmLabel": "Bestätigungstext",
      "delete.confirmPh": "LÖSCHEN",
      "delete.confirmCheck": "Ich verstehe, dass diese Aktion nicht rückgängig gemacht werden kann.",
      "delete.final": "Endgültig löschen",
      "delete.needCheck": "Bitte die Checkbox zur Bestätigung setzen.",
      "delete.fail": "Löschung fehlgeschlagen",
      "delete.done": "Konto gelöscht.",
      "delete.doneMsg": "Dein Konto wurde gelöscht. Du wurdest abgemeldet.",
      "delete.home": "Zur Startseite",
      "sec.rating": "5. App bewerten",
      "rating.intro": "Wie gefällt dir sparlio.? Deine Sterne und Hinweise helfen uns, besser zu werden.",
      "rating.aria": "Sternebewertung",
      "rating.star1": "1 Stern",
      "rating.starN": "{n} Sterne",
      "rating.comment": "Verbesserungsvorschlag (optional)",
      "rating.commentPh": "Was können wir verbessern?",
      "rating.submit": "Bewertung senden",
      "rating.needStars": "Bitte 1–5 Sterne wählen.",
      "rating.ok": "Danke für dein Feedback!",
      "rating.fail": "Bewertung fehlgeschlagen",
      "legal.about": "About / Kurz erklärt",
      "legal.impressum": "Impressum",
      "legal.privacy": "Datenschutz",
      "legal.terms": "Nutzungsbedingungen / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "UI bleibt wie gewählt — der KI-Chat antwortet in jeder Sprache, die du tippst.",
      "err.generic": "Fehler",
    },
    en: {
      "doc.title": "sparlio. – Help & Contact",
      "nav.home": "Home",
      "nav.about": "About",
      "nav.help": "Help",
      "nav.login": "👤 Log in",
      "top.font": "Toggle font size",
      "top.back": "← Back",
      "top.home": "← Home",
      "top.start": "Go to Start",
      "hero.badge": "Help · Support · Account",
      "hero.title": "Help & Contact",
      "hero.sub": "Support, FAQ, ratings and privacy — clear, safe, and in your language.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): The assistant understands and replies in any language you type.",
      "sec.contact": "1. Contact & Support",
      "contact.intro": "Write to us — we forward your request by email and send a confirmation.",
      "contact.name": "Name",
      "contact.namePh": "Your name",
      "contact.email": "Email",
      "contact.emailPh": "name@email.com",
      "contact.category": "Topic / Category",
      "cat.general": "General",
      "cat.lists": "Lists & Sync",
      "cat.markets": "Markets & Prices",
      "cat.recipes": "Recipes",
      "cat.payment": "Payment / Orders",
      "cat.account": "Account & Privacy",
      "cat.tech": "Technical issue",
      "contact.message": "Message",
      "contact.messagePh": "How can we help?",
      "contact.submit": "Send message",
      "contact.ok": "Sent! Ticket {id} — email confirmation is on the way.",
      "contact.fail": "Could not send",
      "inquiry.openTitle": "Open inquiry",
      "inquiry.chatReady": "Chat is ready — open it above.",
      "sec.ai": "2. Sparlio AI Hilfsdienst",
      "ai.intro": "Live chat — replies automatically in the language you write in.",
      "ai.ph": "Ask e.g.: How do lists sync?",
      "ai.send": "Send",
      "ai.greeting": "Hi! I'm Sparlio AI Hilfsdienst. Ask in German, English, or any other language — about lists, markets, smart basket, checkout, or your account.",
      "ai.fail": "Assistant unavailable",
      "sec.faq": "3. Frequently asked questions (FAQ)",
      "faq.q1": "How does market price comparison work?",
      "faq.a1": "Check items on your list and start comparison under Start or Markets. Sparlio shows stores with total price, stock lights, and transit time — so you find the right market nearby.",
      "faq.q2": "How do lists sync across devices?",
      "faq.a2": "Without login, lists stay in the browser. After sign-in they are stored under your user_id in Supabase. Guest lists merge into your account on login/register.",
      "faq.q3": "How safe is payment?",
      "faq.a3": "Under Bestellen you use checkout (card, Google Pay, Klarna, SEPA/PayPal) plus an email security code. Sparlio never stores raw card or IBAN data — only safe metadata and order status.",
      "faq.q4": "What happens to my account data?",
      "faq.a4": "Active accounts keep lists, orders, and location strictly isolated per user_id. You can permanently delete your account here under “Delete account”; a later signup with the same email starts empty.",
      "faq.q5": "How do recipes & portions work?",
      "faq.a5": "In Recipes you get AI ideas, adjust portions, and add ingredients to your list — including store-aware substitutes.",
      "sec.delete": "4. Delete account & data management",
      "delete.intro": "With an active account, your personal lists, saved recipes, and orders stay safely isolated under your user_id in Supabase — across devices.",
      "delete.guest": "Please sign in under Account first to run deletion.",
      "delete.signedIn": "Signed in as",
      "delete.start": "Permanently delete account",
      "delete.feedbackTitle": "Optional feedback",
      "delete.feedbackIntro": "Why are you leaving & what can we improve?",
      "delete.reason": "Reason",
      "delete.reasonPh": "e.g. too few markets in my area…",
      "delete.improve": "Improvement idea",
      "delete.improvePh": "What should we do better?",
      "delete.continue": "Continue to confirmation",
      "delete.skip": "Skip",
      "delete.sureTitle": "Are you sure?",
      "delete.sureBody": "All your saved lists, recipes, and account data will be permanently deleted. Type DELETE to confirm.",
      "delete.confirmLabel": "Confirmation text",
      "delete.confirmPh": "DELETE",
      "delete.confirmCheck": "I understand this action cannot be undone.",
      "delete.final": "Delete permanently",
      "delete.needCheck": "Please tick the confirmation checkbox.",
      "delete.fail": "Deletion failed",
      "delete.done": "Account deleted.",
      "delete.doneMsg": "Your account was deleted. You have been signed out.",
      "delete.home": "Go to home",
      "sec.rating": "5. Rate the app",
      "rating.intro": "How do you like sparlio.? Your stars and notes help us improve.",
      "rating.aria": "Star rating",
      "rating.star1": "1 star",
      "rating.starN": "{n} stars",
      "rating.comment": "Improvement suggestion (optional)",
      "rating.commentPh": "What can we improve?",
      "rating.submit": "Send rating",
      "rating.needStars": "Please choose 1–5 stars.",
      "rating.ok": "Thanks for your feedback!",
      "rating.fail": "Rating failed",
      "legal.about": "About / Short explainer",
      "legal.impressum": "Legal notice (Impressum)",
      "legal.privacy": "Privacy (Datenschutz)",
      "legal.terms": "Terms / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "UI stays as selected — AI chat replies in any language you type.",
      "err.generic": "Error",
    },
    ne: {
      "doc.title": "sparlio. – सहयोग र सम्पर्क",
      "top.font": "फन्ट आकार परिवर्तन",
      "top.back": "← पछाडि",
      "top.home": "← गृहपृष्ठ",
      "top.start": "गृहपृष्ठमा जानुहोस्",
      "hero.badge": "सहयोग · सपोर्ट · खाता",
      "hero.title": "सहयोग र सम्पर्क",
      "hero.sub": "सपोर्ट, FAQ, मूल्याङ्कन र गोपनीयता — स्पष्ट, सुरक्षित र तपाईंको भाषामा।",
      "hero.aiNote": "Andere Sprache / Any Language (AI): सहायकले तपाईंले टाइप गर्ने कुनै पनि भाषा बुझ्छ र जवाफ दिन्छ।",
      "sec.contact": "1. सम्पर्क र सपोर्ट",
      "contact.intro": "हामीलाई लेख्नुहोस् — हामी तपाईंको अनुरोध इमेलमार्फत पठाउँछौं र पुष्टि पठाउँछौं।",
      "contact.name": "नाम",
      "contact.namePh": "तपाईंको नाम",
      "contact.email": "इमेल",
      "contact.emailPh": "name@email.com",
      "contact.category": "विषय / श्रेणी",
      "cat.general": "सामान्य",
      "cat.lists": "सूची र सिङ्क",
      "cat.markets": "बजार र मूल्य",
      "cat.recipes": "रेसिपी",
      "cat.payment": "भुक्तानी / अर्डर",
      "cat.account": "खाता र गोपनीयता",
      "cat.tech": "प्राविधिक समस्या",
      "contact.message": "सन्देश",
      "contact.messagePh": "हामी कसरी सहयोग गर्न सक्छौं?",
      "contact.submit": "सन्देश पठाउनुहोस्",
      "contact.ok": "पठाइयो! टिकट {id} — इमेल पुष्टि आउँदैछ।",
      "contact.fail": "पठाउन सकिएन",
      "sec.ai": "2. Sparlio AI सहयोग सहायक",
      "ai.intro": "लाइभ च्याट — तपाईंले लेख्ने भाषामा स्वतः जवाफ दिन्छ।",
      "ai.ph": "उदा.: सूची कसरी सिङ्क हुन्छ?",
      "ai.send": "पठाउनुहोस्",
      "ai.greeting": "नमस्ते! म sparlio. सहयोग सहायक हुँ। नेपाली वा कुनै पनि भाषामा सोध्नुहोस् — सूची, बजार, रेसिपी वा भुक्तानीबारे।",
      "ai.fail": "सहायक उपलब्ध छैन",
      "sec.faq": "3. बारम्बार सोधिने प्रश्नहरू (FAQ)",
      "faq.q1": "बजार मूल्य तुलना कसरी काम गर्छ?",
      "faq.a1": "सूचीमा वस्तुहरू चिन्ह लगाएर सुरु वा बजारबाट तुलना सुरु गर्नुहोस्। Sparlioले कुल मूल्य, स्टक र यात्रा समय देखाउँछ।",
      "faq.q2": "सूचीहरू उपकरणहरूमा कसरी सिङ्क हुन्छन्?",
      "faq.a2": "लगइन बिना सूची ब्राउजरमा रहन्छ। लगइनपछि Supabase मा तपाईंको user_id अन्तर्गत बचत हुन्छ। अतिथि सूची लगइन/दर्तामा मर्ज हुन्छ।",
      "faq.q3": "भुक्तानी कति सुरक्षित छ?",
      "faq.a3": "अर्डरमा चेकआउट (कार्ड, Google Pay, Klarna, SEPA/PayPal) र इमेल कोड प्रयोग हुन्छ। कच्चा कार्ड/IBAN डेटा राखिँदैन।",
      "faq.q4": "मेरो खाता डेटामा के हुन्छ?",
      "faq.a4": "सक्रिय खाताले सूची, अर्डर र स्थान user_id बाट अलग राख्छ। यहाँ खाता स्थायी मेट्न सकिन्छ; उही इमेलले पछि खाली सुरु हुन्छ।",
      "faq.q5": "रेसिपी र भाग कसरी काम गर्छ?",
      "faq.a5": "रेसिपीमा AI विचार, भाग मिलाउने र सामग्री सूचीमा थप्ने — बजारअनुसार विकल्पसहित।",
      "sec.delete": "4. खाता मेटाउनुहोस् र डेटा व्यवस्थापन",
      "delete.intro": "सक्रिय खातासँग तपाईंका सूची, रेसिपी र अर्डर Supabase मा user_id अन्तर्गत सुरक्षित अलग रहन्छन्।",
      "delete.guest": "मेटाउन पहिले खातामा साइन इन गर्नुहोस्।",
      "delete.signedIn": "साइन इन:",
      "delete.start": "खाता स्थायी रूपमा मेटाउनुहोस्",
      "delete.feedbackTitle": "वैकल्पिक प्रतिक्रिया",
      "delete.feedbackIntro": "किन जाँदै हुनुहुन्छ र के सुधार्ने?",
      "delete.reason": "कारण",
      "delete.reasonPh": "उदा. मेरो क्षेत्रमा थोरै बजार…",
      "delete.improve": "सुधार सुझाव",
      "delete.improvePh": "हामीले के राम्रो गर्नुपर्छ?",
      "delete.continue": "पुष्टितिर जारी राख्नुहोस्",
      "delete.skip": "छोड्नुहोस्",
      "delete.sureTitle": "निश्चित हुनुहुन्छ?",
      "delete.sureBody": "सबै सूची, रेसिपी र खाता डेटा स्थायी मेटिन्छ। पुष्टिका लागि मेटाउनुहोस् लेख्नुहोस्।",
      "delete.confirmLabel": "पुष्टि पाठ",
      "delete.confirmPh": "मेटाउनुहोस्",
      "delete.confirmCheck": "यो कार्य उल्ट्याउन नसकिने कुरा मैले बुझेको छु।",
      "delete.final": "स्थायी मेटाउनुहोस्",
      "delete.needCheck": "कृपया पुष्टि चेकबक्स छान्नुहोस्।",
      "delete.fail": "मेटाउन असफल",
      "delete.done": "खाता मेटियो।",
      "delete.doneMsg": "तपाईंको खाता मेटियो। तपाईं साइन आउट हुनुभयो।",
      "delete.home": "गृहपृष्ठमा जानुहोस्",
      "sec.rating": "5. एप मूल्याङ्कन गर्नुहोस्",
      "rating.intro": "sparlio. कस्तो लाग्यो? तपाईंका ताराहरूले हामीलाई सुधार्न मद्दत गर्छन्।",
      "rating.aria": "तारा मूल्याङ्कन",
      "rating.star1": "१ तारा",
      "rating.starN": "{n} तारा",
      "rating.comment": "सुधार सुझाव (वैकल्पिक)",
      "rating.commentPh": "के सुधार्न सकिन्छ?",
      "rating.submit": "मूल्याङ्कन पठाउनुहोस्",
      "rating.needStars": "कृपया १–५ तारा छान्नुहोस्।",
      "rating.ok": "प्रतिक्रियाका लागि धन्यवाद!",
      "rating.fail": "मूल्याङ्कन असफल",
      "legal.about": "बारेमा",
      "legal.impressum": "कानुनी सूचना (Impressum)",
      "legal.privacy": "गोपनीयता (Datenschutz)",
      "legal.terms": "सर्तहरू / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "UI चयनित रहन्छ — AI च्याट तपाईंले टाइप गर्ने भाषामा जवाफ दिन्छ।",
      "err.generic": "त्रुटि",
    },
    ar: {
      "doc.title": "sparlio. – المساعدة والتواصل",
      "top.font": "تغيير حجم الخط",
      "top.back": "→ رجوع",
      "top.home": "→ الصفحة الرئيسية",
      "top.start": "إلى الصفحة الرئيسية",
      "hero.badge": "مساعدة · دعم · حساب",
      "hero.title": "المساعدة والتواصل",
      "hero.sub": "الدعم والأسئلة والتقييم والخصوصية — بوضوح وأمان وبلغتك.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): المساعد يفهم ويرد بأي لغة تكتب بها.",
      "sec.contact": "1. التواصل والدعم",
      "contact.intro": "اكتب لنا — نمرّر طلبك عبر البريد ونرسل تأكيد الاستلام.",
      "contact.name": "الاسم",
      "contact.namePh": "اسمك",
      "contact.email": "البريد الإلكتروني",
      "contact.emailPh": "name@email.com",
      "contact.category": "الموضوع / الفئة",
      "cat.general": "عام",
      "cat.lists": "القوائم والمزامنة",
      "cat.markets": "الأسواق والأسعار",
      "cat.recipes": "الوصفات",
      "cat.payment": "الدفع / الطلب",
      "cat.account": "الحساب والخصوصية",
      "cat.tech": "مشكلة تقنية",
      "contact.message": "الرسالة",
      "contact.messagePh": "كيف يمكننا المساعدة؟",
      "contact.submit": "إرسال الرسالة",
      "contact.ok": "تم الإرسال! التذكرة {id} — تأكيد البريد في الطريق.",
      "contact.fail": "فشل الإرسال",
      "sec.ai": "2. مساعد sparlio. الذكي",
      "ai.intro": "دردشة مباشرة — ترد تلقائيًا بلغة كتابتك.",
      "ai.ph": "مثال: كيف تتم مزامنة القوائم؟",
      "ai.send": "إرسال",
      "ai.greeting": "مرحبًا! أنا مساعد sparlio. اسأل بالعربية أو أي لغة — عن القوائم والأسواق والوصفات أو الدفع.",
      "ai.fail": "المساعد غير متاح",
      "sec.faq": "3. الأسئلة الشائعة",
      "faq.q1": "كيف تعمل مقارنة أسعار الأسواق؟",
      "faq.a1": "حدد عناصر قائمتك وابدأ المقارنة من البداية أو الأسواق. يعرض Sparlio الفروع بالسعر الإجمالي ومؤشر المخزون ووقت المواصلات.",
      "faq.q2": "كيف تتزامن القوائم بين الأجهزة؟",
      "faq.a2": "بدون تسجيل تبقى القوائم في المتصفح. بعد تسجيل الدخول تُحفظ تحت user_id في Supabase. قوائم الضيف تُدمج عند الدخول/التسجيل.",
      "faq.q3": "ما مدى أمان الدفع؟",
      "faq.a3": "في الطلب تستخدم الدفع (بطاقة، Google Pay، Klarna، SEPA/PayPal) مع رمز بريد. لا نخزّن بيانات البطاقة أو IBAN الخام.",
      "faq.q4": "ماذا يحدث لبيانات حسابي؟",
      "faq.a4": "الحسابات النشطة تفصل القوائم والطلبات والموقع حسب user_id. يمكنك حذف الحساب نهائيًا هنا؛ التسجيل لاحقًا بنفس البريد يبدأ فارغًا.",
      "faq.q5": "كيف تعمل الوصفات والحصص؟",
      "faq.a5": "في الوصفات تحصل على أفكار بالذكاء الاصطناعي وتضبط الحصص وتضيف المكونات للقائمة مع بدائل مناسبة للأسواق.",
      "sec.delete": "4. حذف الحساب وإدارة البيانات",
      "delete.intro": "مع حساب نشط تبقى قوائمك ووصفاتك وطلباتك معزولة بأمان تحت user_id في Supabase عبر الأجهزة.",
      "delete.guest": "يرجى تسجيل الدخول من الحساب أولاً لتنفيذ الحذف.",
      "delete.signedIn": "مسجّل الدخول باسم",
      "delete.start": "حذف الحساب نهائيًا",
      "delete.feedbackTitle": "ملاحظات اختيارية",
      "delete.feedbackIntro": "لماذا تغادر وماذا يمكننا تحسينه؟",
      "delete.reason": "السبب",
      "delete.reasonPh": "مثلاً: أسواق قليلة في منطقتي…",
      "delete.improve": "اقتراح تحسين",
      "delete.improvePh": "ماذا يجب أن نحسّن؟",
      "delete.continue": "متابعة إلى التأكيد",
      "delete.skip": "تخطي",
      "delete.sureTitle": "هل أنت متأكد؟",
      "delete.sureBody": "ستُحذف كل القوائم والوصفات وبيانات الحساب نهائيًا. اكتب حذف للتأكيد.",
      "delete.confirmLabel": "نص التأكيد",
      "delete.confirmPh": "حذف",
      "delete.confirmCheck": "أفهم أن هذا الإجراء لا يمكن التراجع عنه.",
      "delete.final": "حذف نهائي",
      "delete.needCheck": "يرجى تحديد خانة التأكيد.",
      "delete.fail": "فشل الحذف",
      "delete.done": "تم حذف الحساب.",
      "delete.doneMsg": "تم حذف حسابك. تم تسجيل خروجك.",
      "delete.home": "إلى الصفحة الرئيسية",
      "sec.rating": "5. تقييم التطبيق",
      "rating.intro": "ما رأيك في sparlio.؟ نجومك وملاحظاتك تساعدنا على التحسين.",
      "rating.aria": "تقييم بالنجوم",
      "rating.star1": "نجمة واحدة",
      "rating.starN": "{n} نجوم",
      "rating.comment": "اقتراح تحسين (اختياري)",
      "rating.commentPh": "ماذا يمكننا تحسينه؟",
      "rating.submit": "إرسال التقييم",
      "rating.needStars": "يرجى اختيار 1–5 نجوم.",
      "rating.ok": "شكرًا على ملاحظاتك!",
      "rating.fail": "فشل التقييم",
      "legal.about": "حول",
      "legal.impressum": "البيانات القانونية (Impressum)",
      "legal.privacy": "الخصوصية (Datenschutz)",
      "legal.terms": "الشروط / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "تبقى الواجهة كما اخترت — دردشة الذكاء الاصطناعي ترد بأي لغة تكتب بها.",
      "err.generic": "خطأ",
    },
    tr: {
      "doc.title": "sparlio. – Yardım & İletişim",
      "top.font": "Yazı boyutunu değiştir",
      "top.back": "← Geri",
      "top.home": "← Ana sayfa",
      "top.start": "Ana sayfaya",
      "hero.badge": "Yardım · Destek · Hesap",
      "hero.title": "Yardım & İletişim",
      "hero.sub": "Destek, SSS, değerlendirme ve gizlilik — net, güvenli ve dilinizde.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): Asistan, yazdığınız her dili anlar ve o dilde yanıtlar.",
      "sec.contact": "1. İletişim & Destek",
      "contact.intro": "Bize yazın — talebinizi e-posta ile iletir ve onay göndeririz.",
      "contact.name": "Ad",
      "contact.namePh": "Adınız",
      "contact.email": "E-posta",
      "contact.emailPh": "name@email.com",
      "contact.category": "Konu / Kategori",
      "cat.general": "Genel",
      "cat.lists": "Listeler & Senkron",
      "cat.markets": "Marketler & Fiyatlar",
      "cat.recipes": "Tarifler",
      "cat.payment": "Ödeme / Sipariş",
      "cat.account": "Hesap & Gizlilik",
      "cat.tech": "Teknik sorun",
      "contact.message": "Mesaj",
      "contact.messagePh": "Nasıl yardımcı olabiliriz?",
      "contact.submit": "Mesaj gönder",
      "contact.ok": "Gönderildi! Bilet {id} — e-posta onayı yolda.",
      "contact.fail": "Gönderilemedi",
      "sec.ai": "2. Sparlio AI Yardım Asistanı",
      "ai.intro": "Canlı sohbet — yazdığınız dilde otomatik yanıt verir.",
      "ai.ph": "Örn.: Listeler nasıl senkronize olur?",
      "ai.send": "Gönder",
      "ai.greeting": "Merhaba! Ben sparlio. yardım asistanıyım. Almanca, İngilizce veya başka bir dilde sorun — listeler, marketler, tarifler veya ödeme hakkında.",
      "ai.fail": "Asistan kullanılamıyor",
      "sec.faq": "3. Sık sorulan sorular (SSS)",
      "faq.q1": "Market fiyat karşılaştırması nasıl çalışır?",
      "faq.a1": "Listedeki ürünleri işaretleyip Başlangıç veya Marketler’den karşılaştırmayı başlatın. Sparlio toplam fiyat, stok ışıkları ve toplu taşıma süresi gösterir.",
      "faq.q2": "Listeler cihazlar arasında nasıl senkronize olur?",
      "faq.a2": "Giriş yoksa listeler tarayıcıda kalır. Girişten sonra Supabase’te user_id altında saklanır. Misafir listeleri giriş/kayıtta hesaba birleşir.",
      "faq.q3": "Ödeme ne kadar güvenli?",
      "faq.a3": "Sipariş’te ödeme (kart, Google Pay, Klarna, SEPA/PayPal) ve e-posta güvenlik kodu kullanılır. Ham kart/IBAN saklanmaz.",
      "faq.q4": "Hesap verilerime ne olur?",
      "faq.a4": "Aktif hesaplar listeleri, siparişleri ve konumu user_id ile ayırır. Buradan hesabı kalıcı silebilirsiniz; aynı e-posta ile yeni kayıt boş başlar.",
      "faq.q5": "Tarifler ve porsiyonlar nasıl çalışır?",
      "faq.a5": "Tariflerde yapay zekâ fikirleri, porsiyon ayarı ve malzemeleri listeye ekleme — market uyumlu alternatiflerle.",
      "sec.delete": "4. Hesabı sil & veri yönetimi",
      "delete.intro": "Aktif hesapta kişisel listeler, tarifler ve siparişler Supabase’te user_id altında cihazlar arası izole kalır.",
      "delete.guest": "Silme için önce Hesap’tan giriş yapın.",
      "delete.signedIn": "Giriş yapan",
      "delete.start": "Hesabı kalıcı sil",
      "delete.feedbackTitle": "İsteğe bağlı geri bildirim",
      "delete.feedbackIntro": "Neden gidiyorsunuz ve neyi iyileştirebiliriz?",
      "delete.reason": "Neden",
      "delete.reasonPh": "örn. bölgemde az market…",
      "delete.improve": "İyileştirme önerisi",
      "delete.improvePh": "Ne daha iyi olmalı?",
      "delete.continue": "Onaya devam",
      "delete.skip": "Atla",
      "delete.sureTitle": "Emin misiniz?",
      "delete.sureBody": "Tüm listeler, tarifler ve hesap verileri kalıcı silinir. Onay için SİL yazın.",
      "delete.confirmLabel": "Onay metni",
      "delete.confirmPh": "SİL",
      "delete.confirmCheck": "Bu işlemin geri alınamayacağını anlıyorum.",
      "delete.final": "Kalıcı sil",
      "delete.needCheck": "Lütfen onay kutusunu işaretleyin.",
      "delete.fail": "Silme başarısız",
      "delete.done": "Hesap silindi.",
      "delete.doneMsg": "Hesabınız silindi. Oturum kapatıldı.",
      "delete.home": "Ana sayfaya",
      "sec.rating": "5. Uygulamayı değerlendir",
      "rating.intro": "sparlio. nasıl? Yıldızlarınız gelişmemize yardımcı olur.",
      "rating.aria": "Yıldız değerlendirmesi",
      "rating.star1": "1 yıldız",
      "rating.starN": "{n} yıldız",
      "rating.comment": "İyileştirme önerisi (isteğe bağlı)",
      "rating.commentPh": "Neyi iyileştirebiliriz?",
      "rating.submit": "Değerlendirme gönder",
      "rating.needStars": "Lütfen 1–5 yıldız seçin.",
      "rating.ok": "Geri bildiriminiz için teşekkürler!",
      "rating.fail": "Değerlendirme başarısız",
      "legal.about": "Hakkında",
      "legal.impressum": "Künye (Impressum)",
      "legal.privacy": "Gizlilik (Datenschutz)",
      "legal.terms": "Şartlar / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "Arayüz seçili kalır — yapay zekâ sohbeti yazdığınız dilde yanıtlar.",
      "err.generic": "Hata",
    },
    id: {
      "doc.title": "sparlio. – Bantuan & Kontak",
      "top.font": "Ubah ukuran font",
      "top.back": "← Kembali",
      "top.home": "← Beranda",
      "top.start": "Ke beranda",
      "hero.badge": "Bantuan · Dukungan · Akun",
      "hero.title": "Bantuan & Kontak",
      "hero.sub": "Dukungan, FAQ, penilaian, dan privasi — jelas, aman, dan dalam bahasa Anda.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): Asisten memahami dan membalas dalam bahasa apa pun yang Anda ketik.",
      "sec.contact": "1. Kontak & Dukungan",
      "contact.intro": "Tulis kepada kami — kami meneruskan permintaan Anda lewat email dan mengirim konfirmasi.",
      "contact.name": "Nama",
      "contact.namePh": "Nama Anda",
      "contact.email": "Email",
      "contact.emailPh": "name@email.com",
      "contact.category": "Topik / Kategori",
      "cat.general": "Umum",
      "cat.lists": "Daftar & Sync",
      "cat.markets": "Pasar & Harga",
      "cat.recipes": "Resep",
      "cat.payment": "Pembayaran / Pesanan",
      "cat.account": "Akun & Privasi",
      "cat.tech": "Masalah teknis",
      "contact.message": "Pesan",
      "contact.messagePh": "Bagaimana kami bisa membantu?",
      "contact.submit": "Kirim pesan",
      "contact.ok": "Terkirim! Tiket {id} — konfirmasi email sedang dikirim.",
      "contact.fail": "Gagal mengirim",
      "sec.ai": "2. Asisten Bantuan AI Sparlio",
      "ai.intro": "Obrolan langsung — membalas otomatis dalam bahasa yang Anda tulis.",
      "ai.ph": "Mis.: Bagaimana daftar disinkronkan?",
      "ai.send": "Kirim",
      "ai.greeting": "Halo! Saya asisten bantuan sparlio. Tanya dalam Bahasa Indonesia atau bahasa lain — daftar, pasar, resep, atau pembayaran.",
      "ai.fail": "Asisten tidak tersedia",
      "sec.faq": "3. Pertanyaan yang sering diajukan (FAQ)",
      "faq.q1": "Bagaimana perbandingan harga pasar bekerja?",
      "faq.a1": "Centang item di daftar Anda dan mulai perbandingan di Mulai atau Pasar. Sparlio menampilkan toko dengan total harga, stok, dan waktu transit.",
      "faq.q2": "Bagaimana daftar disinkronkan antar perangkat?",
      "faq.a2": "Tanpa login, daftar tetap di browser. Setelah masuk disimpan di bawah user_id Anda di Supabase. Daftar tamu digabung saat login/daftar.",
      "faq.q3": "Seberapa aman pembayaran?",
      "faq.a3": "Di Pesan Anda memakai checkout (kartu, Google Pay, Klarna, SEPA/PayPal) plus kode email. Data mentah kartu/IBAN tidak disimpan.",
      "faq.q4": "Apa yang terjadi pada data akun saya?",
      "faq.a4": "Akun aktif memisahkan daftar, pesanan, dan lokasi per user_id. Anda dapat menghapus akun secara permanen di sini; pendaftaran nanti dengan email yang sama dimulai kosong.",
      "faq.q5": "Bagaimana resep & porsi bekerja?",
      "faq.a5": "Di Resep Anda mendapat ide AI, mengatur porsi, dan menambah bahan ke daftar — termasuk pengganti sesuai toko.",
      "sec.delete": "4. Hapus akun & pengelolaan data",
      "delete.intro": "Dengan akun aktif, daftar, resep, dan pesanan Anda tetap terisolasi aman di bawah user_id di Supabase — lintas perangkat.",
      "delete.guest": "Silakan masuk di Akun terlebih dahulu untuk menghapus.",
      "delete.signedIn": "Masuk sebagai",
      "delete.start": "Hapus akun secara permanen",
      "delete.feedbackTitle": "Umpan balik opsional",
      "delete.feedbackIntro": "Mengapa Anda pergi & apa yang bisa kami perbaiki?",
      "delete.reason": "Alasan",
      "delete.reasonPh": "mis. terlalu sedikit pasar di daerah saya…",
      "delete.improve": "Saran perbaikan",
      "delete.improvePh": "Apa yang harus kami tingkatkan?",
      "delete.continue": "Lanjut ke konfirmasi",
      "delete.skip": "Lewati",
      "delete.sureTitle": "Apakah Anda yakin?",
      "delete.sureBody": "Semua daftar, resep, dan data akun akan dihapus permanen. Ketik HAPUS untuk mengonfirmasi.",
      "delete.confirmLabel": "Teks konfirmasi",
      "delete.confirmPh": "HAPUS",
      "delete.confirmCheck": "Saya memahami bahwa tindakan ini tidak dapat dibatalkan.",
      "delete.final": "Hapus secara permanen",
      "delete.needCheck": "Centang kotak konfirmasi.",
      "delete.fail": "Penghapusan gagal",
      "delete.done": "Akun dihapus.",
      "delete.doneMsg": "Akun Anda telah dihapus. Anda telah keluar.",
      "delete.home": "Ke beranda",
      "sec.rating": "5. Nilai aplikasi",
      "rating.intro": "Bagaimana pendapat Anda tentang sparlio.? Bintang Anda membantu kami berkembang.",
      "rating.aria": "Penilaian bintang",
      "rating.star1": "1 bintang",
      "rating.starN": "{n} bintang",
      "rating.comment": "Saran perbaikan (opsional)",
      "rating.commentPh": "Apa yang bisa kami perbaiki?",
      "rating.submit": "Kirim penilaian",
      "rating.needStars": "Pilih 1–5 bintang.",
      "rating.ok": "Terima kasih atas masukan Anda!",
      "rating.fail": "Penilaian gagal",
      "legal.about": "Tentang",
      "legal.impressum": "Pemberitahuan hukum (Impressum)",
      "legal.privacy": "Privasi (Datenschutz)",
      "legal.terms": "Syarat / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "UI tetap dipilih — chat AI membalas dalam bahasa apa pun yang Anda ketik.",
      "err.generic": "Kesalahan",
    },
    ku: {
      "doc.title": "sparlio. – Alîkarî û Têkilî",
      "top.font": "Mezinahiya nivîsê biguherîne",
      "top.back": "← Paşve",
      "top.home": "← Destpêk",
      "top.start": "Here destpêkê",
      "hero.badge": "Alîkarî · Piştgirî · Hesab",
      "hero.title": "Alîkarî û Têkilî",
      "hero.sub": "Piştgirî, FAQ, nirxandin û nepenî — zelal, ewle û bi zimanê te.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): Alîkar her zimanê ku tu dinivîsî fam dike û bersiv dide.",
      "sec.contact": "1. Têkilî û Piştgirî",
      "contact.intro": "Ji me re binivîse — em daxwaza te bi e-nameyê dişînin û pejirandinê dişînin.",
      "contact.name": "Nav",
      "contact.namePh": "Navê te",
      "contact.email": "E-name",
      "contact.emailPh": "name@email.com",
      "contact.category": "Mijar / Kategorî",
      "cat.general": "Giştî",
      "cat.lists": "Lîste & Sync",
      "cat.markets": "Bazar & Biha",
      "cat.recipes": "Retse",
      "cat.payment": "Dayîn / Ferman",
      "cat.account": "Hesab & Nepenî",
      "cat.tech": "Pirsgirêka teknîkî",
      "contact.message": "Peyam",
      "contact.messagePh": "Em çawa dikarin alîkarî bikin?",
      "contact.submit": "Peyamê bişîne",
      "contact.ok": "Hate şandin! Bilêt {id} — pejirandina e-nameyê di rê de ye.",
      "contact.fail": "Şandin bi ser neket",
      "sec.ai": "2. Alîkarê AI yê Sparlio",
      "ai.intro": "Sohbeta zindî — bi zimanê ku tu dinivîsî bixweber bersiv dide.",
      "ai.ph": "Mînak: Lîste çawa sync dibin?",
      "ai.send": "Bişîne",
      "ai.greeting": "Silav! Ez alîkarê sparlio. me. Bi Kurdî an zimanekî din bipirse — lîste, bazar, retse an dayîn.",
      "ai.fail": "Alîkar ne amade ye",
      "sec.faq": "3. Pirsên gelemperî (FAQ)",
      "faq.q1": "Berhevdana bihayên bazarê çawa dixebite?",
      "faq.a1": "Tiștên lîsteya xwe nîşan bike û berhevdanê ji Destpêk an Bazarê bide destpêkirin. Sparlio biha, stok û dema veguhastinê nîşan dide.",
      "faq.q2": "Lîste di navbera amûran de çawa sync dibin?",
      "faq.a2": "Bê têketin lîste di gerokê de dimînin. Piştî têketinê di bin user_id de li Supabase têne tomarkirin. Lîsteyên mêvan di têketin/tomarê de digihêjin hesabê.",
      "faq.q3": "Dayîn çiqas ewle ye?",
      "faq.a3": "Di Fermanê de checkout (kart, Google Pay, Klarna, SEPA/PayPal) û koda e-nameyê tê bikaranîn. Daneyên xav ên kart/IBAN nayên tomarkirin.",
      "faq.q4": "Bi daneyên hesabê min çi dibe?",
      "faq.a4": "Hesabên çalak lîste, ferman û cihê bi user_id veqetandî digirin. Tu dikarî hesabê li vir bi temamî jê bibî; tomarîna paşê bi heman e-nameyê vala dest pê dike.",
      "faq.q5": "Retse û beş çawa dixebitin?",
      "faq.a5": "Di Retsê de fikrên AI, eyarkirina beş û zêdekirina malzemeyan bo lîstê — bi vebijarkên bazarê re.",
      "sec.delete": "4. Hesabê jê bibe û rêveberiya daneyan",
      "delete.intro": "Bi hesabê çalak, lîste, retse û fermanên te di bin user_id de li Supabase bi ewle veqetandî dimînin.",
      "delete.guest": "Ji bo jêbirinê pêşî di Hesabê de têkeve.",
      "delete.signedIn": "Têketî wek",
      "delete.start": "Hesabê bi temamî jê bibe",
      "delete.feedbackTitle": "Bersivdana bijarte",
      "delete.feedbackIntro": "Çima diçî û em dikarin çi baştir bikin?",
      "delete.reason": "Sedem",
      "delete.reasonPh": "mînak: di herêma min de kêm bazar…",
      "delete.improve": "Pêşniyara başkirinê",
      "delete.improvePh": "Em divê çi baştir bikin?",
      "delete.continue": "Berdewam bo pejirandinê",
      "delete.skip": "Derbas bike",
      "delete.sureTitle": "Tu bawer î?",
      "delete.sureBody": "Hemû lîste, retse û daneyên hesabê dê bi temamî bên jêbirin. Bo pejirandinê JÊBIBE binivîse.",
      "delete.confirmLabel": "Nivîsa pejirandinê",
      "delete.confirmPh": "JÊBIBE",
      "delete.confirmCheck": "Ez dizanim ku ev çalakî nayê vegerandin.",
      "delete.final": "Bi temamî jê bibe",
      "delete.needCheck": "Ji kerema xwe qutiya pejirandinê nîşan bike.",
      "delete.fail": "Jêbirin bi ser neket",
      "delete.done": "Hesab hate jêbirin.",
      "delete.doneMsg": "Hesabê te hate jêbirin. Tu derketî.",
      "delete.home": "Here destpêkê",
      "sec.rating": "5. Sepanê binirxîne",
      "rating.intro": "sparlio. çawa ye? Stêrkên te alîkarî dikin em baştir bibin.",
      "rating.aria": "Nirxandina stêrkan",
      "rating.star1": "1 stêrk",
      "rating.starN": "{n} stêrk",
      "rating.comment": "Pêşniyar (bijarte)",
      "rating.commentPh": "Em dikarin çi baştir bikin?",
      "rating.submit": "Nirxandinê bişîne",
      "rating.needStars": "Ji kerema xwe 1–5 stêrkan hilbijêre.",
      "rating.ok": "Spas ji bo bersivdanê!",
      "rating.fail": "Nirxandin bi ser neket",
      "legal.about": "Derbarê",
      "legal.impressum": "Agahdariya qanûnî (Impressum)",
      "legal.privacy": "Nepenî (Datenschutz)",
      "legal.terms": "Merc / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "UI wek hilbijartî dimîne — sohbeta AI bi her zimanê ku tu dinivîsî bersiv dide.",
      "err.generic": "Çewtî",
    },
    zh: {
      "doc.title": "sparlio. – 帮助与联系",
      "top.font": "切换字体大小",
      "top.back": "← 返回",
      "top.home": "← 首页",
      "top.start": "前往首页",
      "hero.badge": "帮助 · 支持 · 账户",
      "hero.title": "帮助与联系",
      "hero.sub": "支持、常见问题、评分与隐私 — 清晰、安全，并以您的语言呈现。",
      "hero.aiNote": "Andere Sprache / Any Language (AI)：助手能理解并以您输入的任何语言回复。",
      "sec.contact": "1. 联系与支持",
      "contact.intro": "给我们留言 — 我们会通过电子邮件转发您的请求并发送确认。",
      "contact.name": "姓名",
      "contact.namePh": "您的姓名",
      "contact.email": "电子邮箱",
      "contact.emailPh": "name@email.com",
      "contact.category": "主题 / 类别",
      "cat.general": "一般",
      "cat.lists": "清单与同步",
      "cat.markets": "市场与价格",
      "cat.recipes": "食谱",
      "cat.payment": "支付 / 订单",
      "cat.account": "账户与隐私",
      "cat.tech": "技术问题",
      "contact.message": "留言",
      "contact.messagePh": "我们能如何帮助您？",
      "contact.submit": "发送留言",
      "contact.ok": "已发送！工单 {id} — 确认邮件正在发送。",
      "contact.fail": "发送失败",
      "sec.ai": "2. Sparlio AI 帮助助手",
      "ai.intro": "实时聊天 — 自动以您书写的语言回复。",
      "ai.ph": "例如：清单如何同步？",
      "ai.send": "发送",
      "ai.greeting": "您好！我是 sparlio. 帮助助手。可用中文或任何语言提问 — 关于清单、市场、食谱或支付。",
      "ai.fail": "助手不可用",
      "sec.faq": "3. 常见问题 (FAQ)",
      "faq.q1": "市场价格比较如何运作？",
      "faq.a1": "勾选清单中的商品，从首页或市场开始比较。Sparlio 显示门店总价、库存指示灯和出行时间。",
      "faq.q2": "清单如何在设备间同步？",
      "faq.a2": "未登录时清单保存在浏览器中。登录后存储在 Supabase 的 user_id 下。访客清单会在登录/注册时合并到账户。",
      "faq.q3": "支付有多安全？",
      "faq.a3": "在订购中使用结账（银行卡、Google Pay、Klarna、SEPA/PayPal）及电子邮件验证码。不存储原始卡号/IBAN。",
      "faq.q4": "我的账户数据会怎样？",
      "faq.a4": "活跃账户按 user_id 严格隔离清单、订单和位置。您可在此永久删除账户；之后用同一邮箱注册将从空白开始。",
      "faq.q5": "食谱和份量如何运作？",
      "faq.a5": "在食谱中获取 AI 创意、调整份量并将食材加入清单 — 含适合门店的替代建议。",
      "sec.delete": "4. 删除账户与数据管理",
      "delete.intro": "使用活跃账户时，您的个人清单、已存食谱和订单在 Supabase 中按 user_id 安全隔离 — 跨设备可用。",
      "delete.guest": "请先在账户中登录以执行删除。",
      "delete.signedIn": "已登录为",
      "delete.start": "永久删除账户",
      "delete.feedbackTitle": "可选反馈",
      "delete.feedbackIntro": "您为何离开，我们能如何改进？",
      "delete.reason": "原因",
      "delete.reasonPh": "例如：我所在地区市场太少…",
      "delete.improve": "改进建议",
      "delete.improvePh": "我们应如何做得更好？",
      "delete.continue": "继续确认",
      "delete.skip": "跳过",
      "delete.sureTitle": "您确定吗？",
      "delete.sureBody": "您所有已存清单、食谱和账户数据将被永久删除。请输入 删除 以确认。",
      "delete.confirmLabel": "确认文本",
      "delete.confirmPh": "删除",
      "delete.confirmCheck": "我理解此操作无法撤销。",
      "delete.final": "永久删除",
      "delete.needCheck": "请勾选确认复选框。",
      "delete.fail": "删除失败",
      "delete.done": "账户已删除。",
      "delete.doneMsg": "您的账户已删除。您已退出登录。",
      "delete.home": "前往首页",
      "sec.rating": "5. 评价应用",
      "rating.intro": "您觉得 sparlio. 怎么样？您的星级评价帮助我们改进。",
      "rating.aria": "星级评价",
      "rating.star1": "1 星",
      "rating.starN": "{n} 星",
      "rating.comment": "改进建议（可选）",
      "rating.commentPh": "我们可以改进什么？",
      "rating.submit": "发送评价",
      "rating.needStars": "请选择 1–5 星。",
      "rating.ok": "感谢您的反馈！",
      "rating.fail": "评价失败",
      "legal.about": "关于",
      "legal.impressum": "法律信息 (Impressum)",
      "legal.privacy": "隐私 (Datenschutz)",
      "legal.terms": "条款 / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "界面保持所选语言 — AI 聊天以您输入的任何语言回复。",
      "err.generic": "错误",
    },
    ja: {
      "doc.title": "sparlio. – ヘルプとお問い合わせ",
      "top.font": "文字サイズを切り替え",
      "top.back": "← 戻る",
      "top.home": "← ホーム",
      "top.start": "ホームへ",
      "hero.badge": "ヘルプ · サポート · アカウント",
      "hero.title": "ヘルプとお問い合わせ",
      "hero.sub": "サポート、FAQ、評価、プライバシー — 分かりやすく安全に、あなたの言語で。",
      "hero.aiNote": "Andere Sprache / Any Language (AI)：アシスタントは入力した言語を理解し、その言語で返信します。",
      "sec.contact": "1. お問い合わせとサポート",
      "contact.intro": "ご連絡ください — メールで転送し、受付確認をお送りします。",
      "contact.name": "お名前",
      "contact.namePh": "お名前",
      "contact.email": "メール",
      "contact.emailPh": "name@email.com",
      "contact.category": "件名 / カテゴリ",
      "cat.general": "一般",
      "cat.lists": "リストと同期",
      "cat.markets": "店舗と価格",
      "cat.recipes": "レシピ",
      "cat.payment": "支払い / 注文",
      "cat.account": "アカウントとプライバシー",
      "cat.tech": "技術的な問題",
      "contact.message": "メッセージ",
      "contact.messagePh": "どのようにお手伝いできますか？",
      "contact.submit": "メッセージを送信",
      "contact.ok": "送信しました！チケット {id} — 確認メールを送信中です。",
      "contact.fail": "送信に失敗しました",
      "sec.ai": "2. Sparlio AI ヘルプアシスタント",
      "ai.intro": "ライブチャット — 入力した言語で自動返信します。",
      "ai.ph": "例：リストはどう同期されますか？",
      "ai.send": "送信",
      "ai.greeting": "こんにちは！sparlio. ヘルプアシスタントです。日本語や他の言語で、リスト・店舗・レシピ・支払いについてお聞きください。",
      "ai.fail": "アシスタントを利用できません",
      "sec.faq": "3. よくある質問 (FAQ)",
      "faq.q1": "店舗の価格比較はどう動きますか？",
      "faq.a1": "リストの商品にチェックを入れ、スタートまたは店舗から比較を開始します。Sparlio は合計価格、在庫ランプ、移動時間を表示します。",
      "faq.q2": "リストは端末間でどう同期されますか？",
      "faq.a2": "ログインなしではブラウザに残ります。ログイン後は Supabase の user_id 下に保存されます。ゲストリストはログイン/登録時にアカウントへ統合されます。",
      "faq.q3": "支払いはどのくらい安全ですか？",
      "faq.a3": "注文ではチェックアウト（カード、Google Pay、Klarna、SEPA/PayPal）とメール認証コードを使います。カード/IBAN の生データは保存しません。",
      "faq.q4": "アカウントデータはどうなりますか？",
      "faq.a4": "有効なアカウントはリスト・注文・位置を user_id ごとに厳密に分離します。ここでアカウントを完全削除できます。同じメールでの再登録は空から始まります。",
      "faq.q5": "レシピと分量はどう動きますか？",
      "faq.a5": "レシピでは AI の提案、分量調整、材料のリスト追加 — 店舗向け代替案付き — ができます。",
      "sec.delete": "4. アカウント削除とデータ管理",
      "delete.intro": "有効なアカウントでは、個人リスト・保存レシピ・注文が Supabase の user_id 下で安全に分離され、端末をまたいで利用できます。",
      "delete.guest": "削除するには先にアカウントでログインしてください。",
      "delete.signedIn": "ログイン中：",
      "delete.start": "アカウントを完全に削除",
      "delete.feedbackTitle": "任意のフィードバック",
      "delete.feedbackIntro": "退会理由と改善点を教えてください。",
      "delete.reason": "理由",
      "delete.reasonPh": "例：地域の店舗が少ない…",
      "delete.improve": "改善提案",
      "delete.improvePh": "何を改善すべきですか？",
      "delete.continue": "確認へ進む",
      "delete.skip": "スキップ",
      "delete.sureTitle": "よろしいですか？",
      "delete.sureBody": "保存済みのリスト・レシピ・アカウントデータは完全に削除されます。確認のため 削除 と入力してください。",
      "delete.confirmLabel": "確認テキスト",
      "delete.confirmPh": "削除",
      "delete.confirmCheck": "この操作は元に戻せないことを理解しています。",
      "delete.final": "完全に削除",
      "delete.needCheck": "確認チェックボックスにチェックを入れてください。",
      "delete.fail": "削除に失敗しました",
      "delete.done": "アカウントを削除しました。",
      "delete.doneMsg": "アカウントが削除され、ログアウトしました。",
      "delete.home": "ホームへ",
      "sec.rating": "5. アプリを評価",
      "rating.intro": "sparlio. はいかがですか？星評価が改善に役立ちます。",
      "rating.aria": "星評価",
      "rating.star1": "1 つ星",
      "rating.starN": "{n} つ星",
      "rating.comment": "改善提案（任意）",
      "rating.commentPh": "何を改善できますか？",
      "rating.submit": "評価を送信",
      "rating.needStars": "1〜5 つ星を選んでください。",
      "rating.ok": "フィードバックありがとうございます！",
      "rating.fail": "評価に失敗しました",
      "legal.about": "について",
      "legal.impressum": "法的情報 (Impressum)",
      "legal.privacy": "プライバシー (Datenschutz)",
      "legal.terms": "利用規約 / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "UI は選択のまま — AI チャットは入力した言語で返信します。",
      "err.generic": "エラー",
    },
    vi: {
      "doc.title": "sparlio. – Trợ giúp & Liên hệ",
      "top.font": "Đổi cỡ chữ",
      "top.back": "← Quay lại",
      "top.home": "← Trang chủ",
      "top.start": "Về trang chủ",
      "hero.badge": "Trợ giúp · Hỗ trợ · Tài khoản",
      "hero.title": "Trợ giúp & Liên hệ",
      "hero.sub": "Hỗ trợ, FAQ, đánh giá và quyền riêng tư — rõ ràng, an toàn và bằng ngôn ngữ của bạn.",
      "hero.aiNote": "Andere Sprache / Any Language (AI): Trợ lý hiểu và trả lời bằng bất kỳ ngôn ngữ nào bạn nhập.",
      "sec.contact": "1. Liên hệ & Hỗ trợ",
      "contact.intro": "Viết cho chúng tôi — chúng tôi chuyển yêu cầu qua email và gửi xác nhận.",
      "contact.name": "Tên",
      "contact.namePh": "Tên của bạn",
      "contact.email": "Email",
      "contact.emailPh": "name@email.com",
      "contact.category": "Chủ đề / Danh mục",
      "cat.general": "Chung",
      "cat.lists": "Danh sách & Đồng bộ",
      "cat.markets": "Cửa hàng & Giá",
      "cat.recipes": "Công thức",
      "cat.payment": "Thanh toán / Đơn hàng",
      "cat.account": "Tài khoản & Quyền riêng tư",
      "cat.tech": "Sự cố kỹ thuật",
      "contact.message": "Tin nhắn",
      "contact.messagePh": "Chúng tôi có thể giúp gì?",
      "contact.submit": "Gửi tin nhắn",
      "contact.ok": "Đã gửi! Vé {id} — email xác nhận đang gửi.",
      "contact.fail": "Gửi thất bại",
      "sec.ai": "2. Trợ lý AI Sparlio",
      "ai.intro": "Trò chuyện trực tiếp — tự động trả lời bằng ngôn ngữ bạn viết.",
      "ai.ph": "Ví dụ: Danh sách đồng bộ thế nào?",
      "ai.send": "Gửi",
      "ai.greeting": "Xin chào! Tôi là trợ lý sparlio. Hãy hỏi bằng tiếng Việt hoặc ngôn ngữ khác — về danh sách, cửa hàng, công thức hoặc thanh toán.",
      "ai.fail": "Trợ lý không khả dụng",
      "sec.faq": "3. Câu hỏi thường gặp (FAQ)",
      "faq.q1": "So sánh giá cửa hàng hoạt động thế nào?",
      "faq.a1": "Đánh dấu mặt hàng trong danh sách và bắt đầu so sánh từ Bắt đầu hoặc Cửa hàng. Sparlio hiện tổng giá, đèn tồn kho và thời gian đi lại.",
      "faq.q2": "Danh sách đồng bộ giữa thiết bị thế nào?",
      "faq.a2": "Không đăng nhập thì danh sách ở trình duyệt. Sau đăng nhập lưu dưới user_id trên Supabase. Danh sách khách gộp vào tài khoản khi đăng nhập/đăng ký.",
      "faq.q3": "Thanh toán an toàn đến mức nào?",
      "faq.a3": "Ở Đặt hàng bạn dùng checkout (thẻ, Google Pay, Klarna, SEPA/PayPal) và mã email. Không lưu dữ liệu thô của thẻ/IBAN.",
      "faq.q4": "Dữ liệu tài khoản của tôi ra sao?",
      "faq.a4": "Tài khoản hoạt động tách danh sách, đơn hàng và vị trí theo user_id. Bạn có thể xóa vĩnh viễn tại đây; đăng ký sau bằng cùng email bắt đầu trống.",
      "faq.q5": "Công thức & khẩu phần hoạt động thế nào?",
      "faq.a5": "Trong Công thức bạn nhận ý tưởng AI, chỉnh khẩu phần và thêm nguyên liệu vào danh sách — kèm thay thế phù hợp cửa hàng.",
      "sec.delete": "4. Xóa tài khoản & quản lý dữ liệu",
      "delete.intro": "Với tài khoản đang hoạt động, danh sách, công thức và đơn hàng được cô lập an toàn dưới user_id trên Supabase — trên mọi thiết bị.",
      "delete.guest": "Vui lòng đăng nhập ở Tài khoản trước để xóa.",
      "delete.signedIn": "Đăng nhập với",
      "delete.start": "Xóa tài khoản vĩnh viễn",
      "delete.feedbackTitle": "Phản hồi tùy chọn",
      "delete.feedbackIntro": "Vì sao bạn rời đi và chúng tôi có thể cải thiện gì?",
      "delete.reason": "Lý do",
      "delete.reasonPh": "vd. quá ít cửa hàng gần tôi…",
      "delete.improve": "Gợi ý cải thiện",
      "delete.improvePh": "Chúng tôi nên làm gì tốt hơn?",
      "delete.continue": "Tiếp tục xác nhận",
      "delete.skip": "Bỏ qua",
      "delete.sureTitle": "Bạn chắc chứ?",
      "delete.sureBody": "Mọi danh sách, công thức và dữ liệu tài khoản sẽ bị xóa vĩnh viễn. Gõ XÓA để xác nhận.",
      "delete.confirmLabel": "Văn bản xác nhận",
      "delete.confirmPh": "XÓA",
      "delete.confirmCheck": "Tôi hiểu hành động này không thể hoàn tác.",
      "delete.final": "Xóa vĩnh viễn",
      "delete.needCheck": "Vui lòng đánh dấu ô xác nhận.",
      "delete.fail": "Xóa thất bại",
      "delete.done": "Đã xóa tài khoản.",
      "delete.doneMsg": "Tài khoản của bạn đã bị xóa. Bạn đã đăng xuất.",
      "delete.home": "Về trang chủ",
      "sec.rating": "5. Đánh giá ứng dụng",
      "rating.intro": "Bạn thấy sparlio. thế nào? Sao của bạn giúp chúng tôi cải thiện.",
      "rating.aria": "Đánh giá sao",
      "rating.star1": "1 sao",
      "rating.starN": "{n} sao",
      "rating.comment": "Gợi ý cải thiện (tùy chọn)",
      "rating.commentPh": "Chúng tôi có thể cải thiện gì?",
      "rating.submit": "Gửi đánh giá",
      "rating.needStars": "Vui lòng chọn 1–5 sao.",
      "rating.ok": "Cảm ơn phản hồi của bạn!",
      "rating.fail": "Đánh giá thất bại",
      "legal.about": "Giới thiệu",
      "legal.impressum": "Thông tin pháp lý (Impressum)",
      "legal.privacy": "Quyền riêng tư (Datenschutz)",
      "legal.terms": "Điều khoản / AGB",
      "lang.any": "Andere Sprache / Any Language (AI)",
      "lang.anyHint": "Giao diện giữ nguyên lựa chọn — chat AI trả lời bằng mọi ngôn ngữ bạn nhập.",
      "err.generic": "Lỗi",
    },
  };

  let current = DEFAULT_LANG;
  const listeners = [];

  function normalize(code) {
    const c = String(code || "").toLowerCase().slice(0, 2);
    return LANGS.some((l) => l.code === c) ? c : DEFAULT_LANG;
  }

  function getLang() {
    return current;
  }

  function getLangMeta(code) {
    return LANGS.find((l) => l.code === (code || current)) || LANGS[0];
  }

  function getAiName(code) {
    const meta = getLangMeta(code || current);
    return meta.aiName || meta.label || "German";
  }

  function t(key, vars) {
    const pack = T[current] || T[DEFAULT_LANG];
    let s = pack && pack[key];
    if (s == null && window.SparlioI18n && typeof window.SparlioI18n.t === "function") {
      const sp = window.SparlioI18n.t(key);
      if (sp && sp !== key) s = sp;
    }
    if (s == null) s = (T[DEFAULT_LANG] && T[DEFAULT_LANG][key]) || key;
    if (vars && typeof vars === "object") {
      Object.keys(vars).forEach((k) => {
        s = s.replace(new RegExp("\\{" + k + "\\}", "g"), String(vars[k]));
      });
    }
    return s;
  }

  function applyDom() {
    const meta = getLangMeta(current);
    document.documentElement.lang = current;
    document.documentElement.dir = meta.dir === "rtl" ? "rtl" : "ltr";
    const root = document.querySelector(".hc-container");
    if (root) {
      root.setAttribute("dir", meta.dir === "rtl" ? "rtl" : "ltr");
      root.classList.toggle("hc-rtl", meta.dir === "rtl");
    }

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (!key) return;
      const text = t(key);
      if (el.tagName === "TITLE") {
        document.title = text;
      } else {
        el.textContent = text;
      }
    });

    document.querySelectorAll("[data-i18n-html]").forEach((el) => {
      const key = el.getAttribute("data-i18n-html");
      if (key) el.innerHTML = t(key);
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key) el.setAttribute("placeholder", t(key));
    });

    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      const key = el.getAttribute("data-i18n-aria");
      if (!key) return;
      let label = t(key);
      const n = el.getAttribute("data-star");
      if (key === "rating.starN" && n) label = t("rating.starN", { n: n });
      if (key === "rating.star1") label = t("rating.star1");
      el.setAttribute("aria-label", label);
    });

    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      const key = el.getAttribute("data-i18n-title");
      if (key) el.setAttribute("title", t(key));
    });

    const titleEl = document.querySelector("title");
    if (titleEl) titleEl.textContent = t("doc.title");
    else document.title = t("doc.title");

    document.querySelectorAll(".hc-lang-option[data-lang]").forEach((opt) => {
      opt.setAttribute(
        "aria-selected",
        String(opt.getAttribute("data-lang") === current)
      );
    });

    updateSwitcherButton();
  }

  function updateSwitcherButton() {
    const btn = document.getElementById("hc-lang-btn");
    if (!btn) return;
    const meta = getLangMeta(current);
    btn.textContent = "🌐 " + meta.native + " ▾";
    btn.setAttribute("aria-expanded", "false");
  }

  function setLang(code, opts) {
    const next = normalize(code);
    const silent = opts && opts.silent;
    current = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
      localStorage.setItem(APP_KEY, next);
    } catch (_) {}
    applyDom();
    if (!silent) {
      listeners.forEach((fn) => {
        try {
          fn(next);
        } catch (_) {}
      });
      if (window.SparlioI18n && typeof window.SparlioI18n.commit === "function") {
        try {
          if (window.SparlioI18n.getLang() !== next) {
            window.SparlioI18n.commit(next, { silent: true, skipBridge: true });
          }
        } catch (_) {}
      }
    }
  }

  function onChange(fn) {
    if (typeof fn === "function") listeners.push(fn);
  }

  function closeMenu() {
    const menu = document.getElementById("hc-lang-menu");
    const btn = document.getElementById("hc-lang-btn");
    if (menu) menu.hidden = true;
    if (btn) btn.setAttribute("aria-expanded", "false");
  }

  function openMenu() {
    const menu = document.getElementById("hc-lang-menu");
    const btn = document.getElementById("hc-lang-btn");
    if (menu) menu.hidden = false;
    if (btn) btn.setAttribute("aria-expanded", "true");
  }

  function buildSwitcher() {
    // Global SparlioI18n header picker owns language selection app-wide
    if (window.SparlioI18n) return;
    const wrap = document.getElementById("hc-lang-switcher");
    if (!wrap || wrap.__built) return;
    wrap.__built = true;
    wrap.innerHTML =
      '<button type="button" id="hc-lang-btn" class="hc-lang-btn" aria-haspopup="listbox" aria-expanded="false">🌐 Deutsch ▾</button>' +
      '<div id="hc-lang-menu" class="hc-lang-menu" role="listbox" hidden></div>';

    const menu = document.getElementById("hc-lang-menu");
    LANGS.forEach((l) => {
      const opt = document.createElement("button");
      opt.type = "button";
      opt.className = "hc-lang-option";
      opt.setAttribute("role", "option");
      opt.setAttribute("data-lang", l.code);
      opt.textContent = l.native;
      if (l.code === current) opt.setAttribute("aria-selected", "true");
      opt.addEventListener("click", () => {
        setLang(l.code);
        closeMenu();
      });
      menu.appendChild(opt);
    });

    const any = document.createElement("div");
    any.className = "hc-lang-any";
    any.innerHTML =
      '<strong data-i18n="lang.any"></strong><span data-i18n="lang.anyHint"></span>';
    menu.appendChild(any);

    const btn = document.getElementById("hc-lang-btn");
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (menu.hidden) openMenu();
      else closeMenu();
    });
    document.addEventListener("click", (e) => {
      if (!wrap.contains(e.target)) closeMenu();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeMenu();
    });
  }

  function boot() {
    try {
      current = normalize(
        localStorage.getItem(APP_KEY) ||
          localStorage.getItem(STORAGE_KEY) ||
          DEFAULT_LANG
      );
    } catch (_) {
      current = DEFAULT_LANG;
    }
    buildSwitcher();
    applyDom();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  window.SparlioHelpI18n = {
    LANGS,
    STORAGE_KEY,
    getLang,
    getAiName,
    setLang,
    t,
    onChange,
    apply: applyDom,
  };
})();
