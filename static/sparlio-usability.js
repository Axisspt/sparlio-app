/**
 * Usability test opened from the Quick feedback chip.
 * Draft stays in this browser until a successful send.
 */
(function (global) {
  "use strict";

  var DRAFT_KEY = "sparlio_usability_draft_v2";
  var TASK_COUNT = 9;
  var Q_COUNT = 16;
  var COPY = {
    de: {
      button: "Usability-Test",
      title: "Usability-Test",
      lead: "Dauer etwa 12 Minuten. Bestand und Preise sind Schätzungen. Keine echte Zahlung.",
      resumed: "Dein letzter Stand ist wieder da. Du kannst jede Antwort an- oder abwählen.",
      pid: "Name (optional)",
      pidFree: "Oder frei eintragen",
      done: "Alle Schritte abgeschlossen?",
      yes: "Ja",
      partial: "Teilweise",
      no: "Nein",
      minutes: "Benötigte Minuten",
      scale: "1 = stimme überhaupt nicht zu · 5 = stimme voll zu. Nochmal tippen nimmt die Auswahl weg.",
      q1: "Q1 Aufgabenangemessenheit — Ich konnte den Einkauf ohne überflüssige Schritte abschließen.",
      q2: "Q2 Selbstbeschreibungsfähigkeit — „Da“, „Angebot“, „Fehlt“ und die Preise waren klar.",
      q3: "Q3 Erwartungskonformität — Die App hat sich verhalten wie eine Einkaufs-App.",
      q4: "Q4 Lernförderlichkeit — Der Hauptablauf war ohne Anleitung schnell verständlich.",
      q5: "Q5 Steuerbarkeit — Standort, Umkreis und Artikel ließen sich jederzeit ändern.",
      q6: "Q6 Fehlertoleranz — Bei Fehlern wurde ich informiert und konnte weitermachen.",
      q7: "Q7 Individualisierbarkeit — Sprache oder Schriftgröße passte, die App ließ sich an mich anpassen.",
      d1: "Wo hast du gezögert?",
      d2: "Hast du den Verfügbarkeitsanzeigen wie einem Live-Regalbestand vertraut?",
      d2note: "Notiz dazu",
      d3: "Hat die neue Adresse die alten Märkte und die Route ersetzt?",
      d4: "Würdest du auf Basis dieses geschätzten Gesamtpreises bezahlen?",
      d4why: "Kurz warum",
      unsure: "Unsicher",
      notTested: "Nicht getestet",
      submit: "Absenden",
      sending: "Senden…",
      thanks: "Danke. Deine Antworten sind gespeichert.",
      fail: "Speichern fehlgeschlagen. Kopiere die Antworten, damit nichts verloren geht.",
      copyJson: "JSON kopieren",
      copyCsv: "CSV-Zeile kopieren",
      savePdf: "Als PDF speichern",
      download: "Herunterladen",
      close: "Schließen",
      clear: "Neu beginnen",
      need: "Bitte mindestens eine Antwort setzen.",
      copied: "Kopiert"
    },
    en: {
      button: "Usability test",
      title: "Usability test",
      lead: "About 12 minutes. Stock and prices are estimates. Do not make a real payment.",
      resumed: "Your last answers are back. You can tick or untick any of them.",
      pid: "Name (optional)",
      pidFree: "Or type your own",
      done: "Completed all steps?",
      yes: "Yes",
      partial: "Partly",
      no: "No",
      minutes: "Minutes needed",
      scale: "1 = strongly disagree · 5 = strongly agree. Tap again to clear.",
      q1: "Q1 Task suitability — I could finish the shopping plan without unnecessary steps.",
      q2: "Q2 Self-descriptiveness — Da, Angebot, Fehlt, and the prices were clear.",
      q3: "Q3 Conformity with expectations — The app behaved like a shopping app.",
      q4: "Q4 Learnability — The main flow was easy to learn without a manual.",
      q5: "Q5 Controllability — I could change address, radius, and items at any time.",
      q6: "Q6 Error tolerance — When something went wrong I was told, and I could continue.",
      q7: "Q7 Individualization — Language or text size fit, and the app could match me.",
      d1: "Where did you hesitate?",
      d2: "Did you trust the stock lights as live shelf data?",
      d2note: "Note",
      d3: "Did the new address replace the old shops and the route?",
      d4: "Would you pay from this estimated total?",
      d4why: "Short reason",
      unsure: "Unsure",
      notTested: "Not tested",
      submit: "Submit",
      sending: "Sending…",
      thanks: "Thanks. Your answers are saved.",
      fail: "Could not save. Copy the answers so they are not lost.",
      copyJson: "Copy JSON",
      copyCsv: "Copy CSV row",
      savePdf: "Save as PDF",
      download: "Download",
      close: "Close",
      clear: "Start over",
      need: "Please answer at least one question.",
      copied: "Copied"
    },
    ne: {
      button: "प्रयोग परीक्षण",
      title: "प्रयोग परीक्षण",
      lead: "लगभग १२ मिनेट। स्टक र मूल्य अनुमान हुन्। साँचो भुक्तानी नगर्नुहोस्।",
      resumed: "पछिल्लो उत्तर फर्कियो। जुनसुकै विकल्प खोल्न वा हटाउन सकिन्छ।",
      pid: "नाम (ऐच्छिक)",
      pidFree: "वा आफैं लेख्नुहोस्",
      done: "सबै चरण सकिए?",
      yes: "हो",
      partial: "आंशिक",
      no: "होइन",
      minutes: "लागेको मिनेट",
      scale: "१ = पटक्कै असहमत · ५ = पूर्ण सहमत। फेरि थिच्दा हट्छ।",
      q1: "Q1 काम उपयुक्तता — अनावश्यक चरण बिना किनमेल सकियो।",
      q2: "Q2 आफैं स्पष्ट — Da, Angebot, Fehlt र मूल्य बुझियो।",
      q3: "Q3 अपेक्षा अनुसार — एप किनमेल एप जस्तै चल्यो।",
      q4: "Q4 सिक्न सजिलो — मुख्य बाटो छिटो बुझियो।",
      q5: "Q5 नियन्त्रण — ठेगाना, दायरा र सामान जहिले पनि बदलियो।",
      q6: "Q6 गल्ती सहन — गल्तीमा जानकारी आयो र अघि बढ्न मिल्यो।",
      q7: "Q7 आफूअनुसार — भाषा वा अक्षर आकार मिल्यो।",
      d1: "कहाँ अलमलिनुभयो?",
      d2: "स्टक बत्तीलाई लाइभ शेल्फ जस्तै पत्याउनुभयो?",
      d2note: "टिप्पणी",
      d3: "नयाँ ठेगानाले पुराना पसल र बाटो बदल्यो?",
      d4: "यो अनुमानित जम्मामा तिर्नुहुन्थ्यो?",
      d4why: "छोटो कारण",
      unsure: "अनिश्चित",
      notTested: "परीक्षण भएन",
      submit: "पठाउनुहोस्",
      sending: "पठाउँदै…",
      thanks: "धन्यवाद। उत्तर सुरक्षित भयो।",
      fail: "सुरक्षित भएन। उत्तर कपी गर्नुहोस्।",
      copyJson: "JSON कपी",
      copyCsv: "CSV पङ्क्ति कपी",
      savePdf: "PDF बचत",
      download: "डाउनलोड",
      close: "बन्द",
      clear: "नयाँ सुरु",
      need: "कम्तीमा एउटा उत्तर दिनुहोस्।",
      copied: "कपी भयो"
    },
    vi: {
      button: "Kiểm thử dùng thử",
      title: "Kiểm thử dùng thử",
      lead: "Khoảng 12 phút. Tồn kho và giá là ước tính. Đừng thanh toán thật.",
      resumed: "Câu trả lời dở được mở lại. Bạn có thể chọn hoặc bỏ từng mục.",
      pid: "Tên (không bắt buộc)",
      pidFree: "Hoặc tự ghi",
      done: "Đã xong mọi bước?",
      yes: "Có",
      partial: "Một phần",
      no: "Không",
      minutes: "Số phút đã dùng",
      scale: "1 = hoàn toàn không đồng ý · 5 = hoàn toàn đồng ý. Chạm lại để bỏ.",
      q1: "Q1 Phù hợp nhiệm vụ — Tôi mua sắm xong mà không có bước thừa.",
      q2: "Q2 Tự mô tả — Da, Angebot, Fehlt và giá dễ hiểu.",
      q3: "Q3 Đúng kỳ vọng — Ứng dụng hành xử như một app mua sắm.",
      q4: "Q4 Dễ học — Luồng chính học nhanh, không cần hướng dẫn.",
      q5: "Q5 Điều khiển được — Đổi địa chỉ, bán kính và mặt hàng bất cứ lúc nào.",
      q6: "Q6 Chịu lỗi — Khi sai, tôi được báo và vẫn tiếp tục được.",
      q7: "Q7 Cá nhân hóa — Ngôn ngữ hoặc cỡ chữ phù hợp.",
      d1: "Bạn đã lưỡng lự ở đâu?",
      d2: "Bạn có tin đèn tồn kho như kệ hàng thật?",
      d2note: "Ghi chú",
      d3: "Địa chỉ mới có thay cửa hàng và đường cũ không?",
      d4: "Bạn có trả tiền theo tổng ước tính này không?",
      d4why: "Lý do ngắn",
      unsure: "Không chắc",
      notTested: "Chưa thử",
      submit: "Gửi",
      sending: "Đang gửi…",
      thanks: "Cảm ơn. Câu trả lời đã được lưu.",
      fail: "Không lưu được. Hãy sao chép câu trả lời.",
      copyJson: "Sao chép JSON",
      copyCsv: "Sao chép dòng CSV",
      savePdf: "Lưu PDF",
      download: "Tải xuống",
      close: "Đóng",
      clear: "Làm lại",
      need: "Hãy trả lời ít nhất một câu.",
      copied: "Đã sao chép"
    },
    ja: {
      button: "使用性テスト",
      title: "使用性テスト",
      lead: "約12分です。在庫と価格は目安です。実際の支払いはしないでください。",
      resumed: "前回の回答を再開しました。各項目は付けたり外したりできます。",
      pid: "名前（任意）",
      pidFree: "または自由入力",
      done: "すべての手順を終えましたか？",
      yes: "はい",
      partial: "一部",
      no: "いいえ",
      minutes: "かかった分数",
      scale: "1 = まったく同意しない · 5 = 強く同意する。もう一度押すと外れます。",
      q1: "Q1 作業適合性 — 余計な手順なしで買い物を終えられた。",
      q2: "Q2 自己記述性 — Da、Angebot、Fehlt と価格が分かった。",
      q3: "Q3 期待一致性 — 買い物アプリらしい動きだった。",
      q4: "Q4 学習促進 — 主な流れは説明なしですぐ分かった。",
      q5: "Q5 制御性 — 住所、範囲、商品をいつでも変えられた。",
      q6: "Q6 エラー耐性 — 誤りが分かり、続けられた。",
      q7: "Q7 個別化 — 言語や文字サイズを自分に合わせられた。",
      d1: "どこで迷いましたか？",
      d2: "在庫表示を本物の棚在庫のように信頼しましたか？",
      d2note: "メモ",
      d3: "新しい住所で、前の店と経路は置き換わりましたか？",
      d4: "この概算合計で支払いますか？",
      d4why: "短い理由",
      unsure: "わからない",
      notTested: "未実施",
      submit: "送信",
      sending: "送信中…",
      thanks: "ありがとうございます。回答を保存しました。",
      fail: "保存できませんでした。回答をコピーしてください。",
      copyJson: "JSONをコピー",
      copyCsv: "CSV行をコピー",
      savePdf: "PDFで保存",
      download: "ダウンロード",
      close: "閉じる",
      clear: "最初から",
      need: "少なくとも一つ答えてください。",
      copied: "コピーしました"
    },
    zh: {
      button: "可用性测试",
      title: "可用性测试",
      lead: "大约 12 分钟。库存和价格是估计值。请不要真实付款。",
      resumed: "已恢复上次未提交的答案。每一项都可以重新勾选或取消。",
      pid: "姓名（可选）",
      pidFree: "或自行填写",
      done: "是否完成所有步骤？",
      yes: "是",
      partial: "部分",
      no: "否",
      minutes: "所用分钟",
      scale: "1 = 完全不同意 · 5 = 完全同意。再点一次可取消。",
      q1: "Q1 任务适合性 — 我能完成购物，没有多余步骤。",
      q2: "Q2 自我描述性 — Da、Angebot、Fehlt 和价格清楚。",
      q3: "Q3 符合预期 — 应用表现得像一个购物应用。",
      q4: "Q4 易学性 — 主流程不用说明书也能很快学会。",
      q5: "Q5 可控性 — 我随时能改地址、范围和商品。",
      q6: "Q6 容错性 — 出错时有提示，并且能继续。",
      q7: "Q7 个性化 — 语言或字号合适，应用能配合我。",
      d1: "你在哪里犹豫了？",
      d2: "你是否把库存指示当成真实货架库存？",
      d2note: "备注",
      d3: "新地址是否替换了旧商店和路线？",
      d4: "你会按这个估计总价付款吗？",
      d4why: "简短原因",
      unsure: "不确定",
      notTested: "未测试",
      submit: "提交",
      sending: "发送中…",
      thanks: "谢谢。你的回答已保存。",
      fail: "未能保存。请复制回答，避免丢失。",
      copyJson: "复制 JSON",
      copyCsv: "复制 CSV 行",
      savePdf: "另存为 PDF",
      download: "下载",
      close: "关闭",
      clear: "重新开始",
      need: "请至少回答一项。",
      copied: "已复制"
    },
    tr: {
      button: "Kullanılabilirlik testi",
      title: "Kullanılabilirlik testi",
      lead: "Yaklaşık 12 dakika. Stok ve fiyatlar tahmindir. Gerçek ödeme yapmayın.",
      resumed: "Kaldığınız yer açıldı. Her yanıtı işaretleyebilir veya kaldırabilirsiniz.",
      pid: "Ad (isteğe bağlı)",
      pidFree: "Ya da kendin yaz",
      done: "Tüm adımlar bitti mi?",
      yes: "Evet",
      partial: "Kısmen",
      no: "Hayır",
      minutes: "Geçen dakika",
      scale: "1 = hiç katılmıyorum · 5 = tamamen katılıyorum. Tekrar dokununca kalkar.",
      q1: "Q1 Görev uygunluğu — Alışverişi gereksiz adım olmadan bitirdim.",
      q2: "Q2 Kendini açıklama — Da, Angebot, Fehlt ve fiyatlar açıktı.",
      q3: "Q3 Beklentiye uygunluk — Uygulama bir alışveriş uygulaması gibi davrandı.",
      q4: "Q4 Öğrenilebilirlik — Ana akışı kılavuz olmadan çabuk öğrendim.",
      q5: "Q5 Kontrol — Adres, yarıçap ve ürünleri her an değiştirebildim.",
      q6: "Q6 Hata toleransı — Hata olunca bilgi aldım ve devam edebildim.",
      q7: "Q7 Kişiselleştirme — Dil veya yazı boyutu bana uydu.",
      d1: "Nerede duraksadın?",
      d2: "Stok ışıklarına canlı raf gibi güvendin mi?",
      d2note: "Not",
      d3: "Yeni adres eski marketleri ve rotayı değiştirdi mi?",
      d4: "Bu tahmini toplamla öder miydin?",
      d4why: "Kısa neden",
      unsure: "Emin değilim",
      notTested: "Denemedim",
      submit: "Gönder",
      sending: "Gönderiliyor…",
      thanks: "Teşekkürler. Yanıtların kaydedildi.",
      fail: "Kaydedilemedi. Yanıtları kopyala.",
      copyJson: "JSON kopyala",
      copyCsv: "CSV satırını kopyala",
      savePdf: "PDF kaydet",
      download: "İndir",
      close: "Kapat",
      clear: "Baştan başla",
      need: "En az bir yanıt ver.",
      copied: "Kopyalandı"
    },
    ar: {
      button: "اختبار الاستخدام",
      title: "اختبار الاستخدام",
      lead: "حوالي 12 دقيقة. المخزون والأسعار تقديرية. لا تدفع فعليًا.",
      resumed: "عادت إجاباتك الأخيرة. يمكنك تحديد أي خيار أو إلغاءه.",
      pid: "الاسم (اختياري)",
      pidFree: "أو اكتب رقمًا حرًا",
      done: "هل أنهيت كل الخطوات؟",
      yes: "نعم",
      partial: "جزئيًا",
      no: "لا",
      minutes: "الدقائق المستغرقة",
      scale: "1 = لا أوافق أبدًا · 5 = أوافق تمامًا. اضغط مرة أخرى للإلغاء.",
      q1: "Q1 ملاءمة المهمة — أنهيت التسوق بلا خطوات زائدة.",
      q2: "Q2 الوضوح — كانت Da وAngebot وFehlt والأسعار مفهومة.",
      q3: "Q3 مطابقة التوقع — تصرف التطبيق كتطبيق تسوق.",
      q4: "Q4 سهولة التعلم — فهمت المسار الرئيسي بسرعة بلا دليل.",
      q5: "Q5 التحكم — غيّرت العنوان والنطاق والأصناف في أي وقت.",
      q6: "Q6 تحمّل الخطأ — عند الخطأ وصلتني معلومة واستطعت المتابعة.",
      q7: "Q7 التخصيص — ناسبتني اللغة أو حجم الخط.",
      d1: "أين ترددت؟",
      d2: "هل وثقت بمؤشرات التوفر كمخزون رف حقيقي؟",
      d2note: "ملاحظة",
      d3: "هل استبدل العنوان الجديد المتاجر والمسار القديم؟",
      d4: "هل تدفع بناءً على هذا المجموع التقديري؟",
      d4why: "سبب قصير",
      unsure: "غير متأكد",
      notTested: "لم أختبر",
      submit: "إرسال",
      sending: "جارٍ الإرسال…",
      thanks: "شكرًا. تم حفظ إجاباتك.",
      fail: "تعذر الحفظ. انسخ الإجابات حتى لا تضيع.",
      copyJson: "نسخ JSON",
      copyCsv: "نسخ سطر CSV",
      savePdf: "حفظ PDF",
      download: "تنزيل",
      close: "إغلاق",
      clear: "البدء من جديد",
      need: "أجب عن سؤال واحد على الأقل.",
      copied: "تم النسخ"
    },
    id: {
      button: "Uji kegunaan",
      title: "Uji kegunaan",
      lead: "Sekitar 12 menit. Stok dan harga adalah perkiraan. Jangan bayar sungguhan.",
      resumed: "Jawaban terakhir dibuka lagi. Setiap pilihan bisa dicentang atau dibatalkan.",
      pid: "Nama (opsional)",
      pidFree: "Atau tulis sendiri",
      done: "Semua langkah selesai?",
      yes: "Ya",
      partial: "Sebagian",
      no: "Tidak",
      minutes: "Menit yang dipakai",
      scale: "1 = sangat tidak setuju · 5 = sangat setuju. Ketuk lagi untuk batal.",
      q1: "Q1 Kesesuaian tugas — Belanja selesai tanpa langkah berlebih.",
      q2: "Q2 Jelas sendiri — Da, Angebot, Fehlt, dan harga mudah dipahami.",
      q3: "Q3 Sesuai harapan — Aplikasi berperilaku seperti aplikasi belanja.",
      q4: "Q4 Mudah dipelajari — Alur utama cepat dipahami tanpa panduan.",
      q5: "Q5 Dapat dikendalikan — Alamat, radius, dan barang bisa diubah kapan saja.",
      q6: "Q6 Toleran kesalahan — Saat salah, saya diberi tahu dan bisa lanjut.",
      q7: "Q7 Personalisasi — Bahasa atau ukuran teks sesuai.",
      d1: "Di mana kamu ragu?",
      d2: "Apakah lampu stok kamu percaya seperti rak sungguhan?",
      d2note: "Catatan",
      d3: "Apakah alamat baru mengganti toko dan rute lama?",
      d4: "Apakah kamu akan membayar dari total perkiraan ini?",
      d4why: "Alasan singkat",
      unsure: "Tidak yakin",
      notTested: "Tidak diuji",
      submit: "Kirim",
      sending: "Mengirim…",
      thanks: "Terima kasih. Jawaban tersimpan.",
      fail: "Gagal menyimpan. Salin jawabannya.",
      copyJson: "Salin JSON",
      copyCsv: "Salin baris CSV",
      savePdf: "Simpan PDF",
      download: "Unduh",
      close: "Tutup",
      clear: "Mulai lagi",
      need: "Isi minimal satu jawaban.",
      copied: "Tersalin"
    },
    ku: {
      button: "Testa bikêrhatinê",
      title: "Testa bikêrhatinê",
      lead: "Nêzîkî 12 deqîqe. Stok û biha texmîn in. Bi rastî pere nede.",
      resumed: "Bersivên te yên dawî vegeriyan. Tu dikarî her yekê hilbijêrî an jê bibî.",
      pid: "Nav (ne mecbûrî)",
      pidFree: "An bi xwe binivîse",
      done: "Hemû gavan qediyan?",
      yes: "Erê",
      partial: "Hinek",
      no: "Na",
      minutes: "Deqîqe",
      scale: "1 = qet ne razî · 5 = bi temamî razî. Dîsa bitikîne da were rakirin.",
      q1: "Q1 Lihevhatina kar — Min kirrîn bê gavên zêde qedand.",
      q2: "Q2 Zelalbûn — Da, Angebot, Fehlt û biha zelal bûn.",
      q3: "Q3 Li gor hêviyê — Sepan wek sepanek kirrînê xebitî.",
      q4: "Q4 Fêrbûn — Rêya sereke bê rêber zû hat fêmkirin.",
      q5: "Q5 Kontrol — Navnîşan, tîrêj û tişt her dem hatin guhertin.",
      q6: "Q6 Tehemula çewtiyê — Dema çewtî hebû ez agahdar bûm û min berdewam kir.",
      q7: "Q7 Kesane — Ziman an mezinahiya nivîsê li min hat.",
      d1: "Tu li ku rawestiyayî?",
      d2: "Te bawerî bi roniyên stokê wek refek zindî anî?",
      d2note: "Nîşe",
      d3: "Navnîşana nû firoşgeh û rêya kevin guhert?",
      d4: "Tu bi vî bihayê giştî yê texmînkirî bidî?",
      d4why: "Sedemek kurt",
      unsure: "Ne piştrast",
      notTested: "Nehatiye ceribandin",
      submit: "Bişîne",
      sending: "Tê şandin…",
      thanks: "Spas. Bersiv hatin tomarkirin.",
      fail: "Tomarkirin bi ser neket. Bersivan kopî bike.",
      copyJson: "JSON kopî bike",
      copyCsv: "Rêzika CSV kopî bike",
      savePdf: "Wek PDF tomar bike",
      download: "Daxe",
      close: "Bigire",
      clear: "Ji nû ve",
      need: "Herî kêm yek bersiv bide.",
      copied: "Hat kopîkirin"
    }
  };

  function langCode() {
    try {
      var lang =
        (global.SparlioI18n && global.SparlioI18n.getLang && global.SparlioI18n.getLang()) ||
        document.documentElement.lang ||
        "de";
      lang = String(lang || "de").toLowerCase();
      if (COPY[lang]) return lang;
      var short = lang.slice(0, 2);
      if (COPY[short]) return short;
    } catch (_) {}
    return "de";
  }

  function tr(key) {
    var pack = COPY[langCode()] || COPY.de;
    return pack[key] || COPY.en[key] || COPY.de[key] || key;
  }

  var SHEET = {
    en: {
      title: "sparlio. — Usability user test & survey",
      proto: "Prototype: sparlio · about 25 minutes · test data only",
      instr: "Use test data only. Do not enter real payment or account details. Stock and euro totals are estimates. Do not make a real payment.",
      part1: "Part 1 · Test tasks",
      part2: "Part 2 · Questionnaire",
      part3: "Part 3 · Debrief",
      colTask: "Task",
      colDo: "Success when",
      colDone: "Done?",
      date: "Date",
      time: "Total time (min)",
      taskNote: "T9 is extra. You can skip it.",
      helpNote: "Help / mistake (optional)",
      scale: "Choose one number. 1 = strongly disagree · 3 = neutral · 5 = strongly agree. Tap again to clear.",
      note: "Own questionnaire based on DIN EN ISO 9241-110:2020. It is not a validated measuring instrument.",
      d1: "What was useful for you?",
      d2: "Where did you hesitate or have problems?",
      d3: "What would you improve?",
      d4: "Do you trust the displayed prices and stock? Why or why not?",
      tasks: [
        ["Create a list with 5 items", "5 items are on the list."],
        ["Compare two markets", "You found a price comparison."],
        ["Find an offer for one item", "The offer is identified correctly."],
        ["Delete an item and restore it", "The item is back on the list."],
        ["Change the text size", "A different size is set."],
        ["Find a recipe for 2 people", "A matching recipe is shown."],
        ["Find an alternative ingredient", "An alternative is shown."],
        ["Choose pickup and a payment method", "The choice is visible. Do not pay."],
        ["Change the address (optional)", "Shops and the route match the new address."]
      ],
      qs: [
        ["1", "Task suitability", "Aufgabenangemessenheit", "The app supports me in planning my shopping."],
        ["2", "Task suitability", "Aufgabenangemessenheit", "I reach my goal without unnecessary steps."],
        ["3", "Self-descriptiveness", "Selbstbeschreibungsfähigkeit", "Buttons and icons are understandable."],
        ["4", "Self-descriptiveness", "Selbstbeschreibungsfähigkeit", "I know which action is possible next."],
        ["5", "Conformity with expectations", "Erwartungskonformität", "The app reacts as expected."],
        ["6", "Conformity with expectations", "Erwartungskonformität", "Operation is consistent across the views."],
        ["7", "Learnability", "Erlernbarkeit", "I was able to learn how to use the app quickly."],
        ["8", "Learnability", "Erlernbarkeit", "I could discover new functions myself."],
        ["9", "Controllability", "Steuerbarkeit", "I can decide the course of the interaction myself."],
        ["10", "Controllability", "Steuerbarkeit", "I can change or interrupt what I am doing."],
        ["11", "Robustness against user errors", "Robustheit gegen Benutzungsfehler", "Mistakes are easy to correct."],
        ["12", "Robustness against user errors", "Robustheit gegen Benutzungsfehler", "The app helps me avoid mistakes."],
        ["13", "User engagement", "Benutzerbindung", "I find using the app pleasant."],
        ["14", "User engagement", "Benutzerbindung", "I would use the app in everyday life."],
        ["15", "Individualization (extra)", "Individualisierbarkeit (Zusatz)", "I can adapt the display to my needs."],
        ["16", "Individualization (extra)", "Individualisierbarkeit (Zusatz)", "The adaptation options are sufficient."]
      ]
    },
    de: {
      title: "sparlio. — Usability-Test und Fragebogen",
      proto: "Prototyp: sparlio · etwa 25 Minuten · nur Testdaten",
      instr: "Nur Testdaten verwenden. Keine echten Zahlungs- oder Kontodaten eingeben. Bestand und Euro-Summen sind Schätzungen. Keine echte Zahlung.",
      part1: "Teil 1 · Testaufgaben",
      part2: "Teil 2 · Fragebogen",
      part3: "Teil 3 · Nachbesprechung",
      colTask: "Aufgabe",
      colDo: "Erfolgskriterium",
      colDone: "Erledigt?",
      date: "Datum",
      time: "Gesamtzeit (Min.)",
      taskNote: "T9 ist ein Zusatz. Du kannst ihn auslassen.",
      helpNote: "Hilfe / Fehler (optional)",
      scale: "Eine Zahl wählen. 1 = stimme gar nicht zu · 3 = neutral · 5 = stimme vollständig zu. Nochmal tippen löscht.",
      note: "Eigener normorientierter Fragebogen (DIN EN ISO 9241-110:2020), kein validiertes Messinstrument.",
      d1: "Was war für dich nützlich?",
      d2: "Wo hast du gezögert oder Probleme gehabt?",
      d3: "Was würdest du verbessern?",
      d4: "Vertraust du den angezeigten Preisen und Beständen? Warum oder warum nicht?",
      tasks: [
        ["Liste mit 5 Artikeln erstellen", "5 Artikel sind vorhanden."],
        ["Zwei Märkte vergleichen", "Preisvergleich gefunden."],
        ["Angebot für einen Artikel finden", "Angebot richtig identifiziert."],
        ["Artikel löschen und wiederherstellen", "Artikel ist wieder in der Liste."],
        ["Schriftgröße ändern", "Andere Größe ist eingestellt."],
        ["Rezept für 2 Personen finden", "Passendes Rezept wird angezeigt."],
        ["Alternative Zutat finden", "Alternative wird angezeigt."],
        ["Abholung und Zahlungsart auswählen", "Auswahl ist sichtbar. Keine Zahlung."],
        ["Adresse ändern (optional)", "Märkte und Route passen zur neuen Adresse."]
      ],
      qs: [
        ["1", "Aufgabenangemessenheit", "Task suitability", "Die App unterstützt mich bei der Einkaufsplanung."],
        ["2", "Aufgabenangemessenheit", "Task suitability", "Ich erreiche mein Ziel ohne unnötige Schritte."],
        ["3", "Selbstbeschreibungsfähigkeit", "Self-descriptiveness", "Schaltflächen und Symbole sind verständlich."],
        ["4", "Selbstbeschreibungsfähigkeit", "Self-descriptiveness", "Ich weiß, welche Aktion als Nächstes möglich ist."],
        ["5", "Erwartungskonformität", "Conformity with expectations", "Die App reagiert wie erwartet."],
        ["6", "Erwartungskonformität", "Conformity with expectations", "Die Bedienung ist über die Ansichten hinweg einheitlich."],
        ["7", "Erlernbarkeit", "Learnability", "Ich konnte die Bedienung schnell erlernen."],
        ["8", "Erlernbarkeit", "Learnability", "Neue Funktionen konnte ich selbst entdecken."],
        ["9", "Steuerbarkeit", "Controllability", "Ich kann den Bedienablauf selbst bestimmen."],
        ["10", "Steuerbarkeit", "Controllability", "Ich kann Vorgänge ändern oder unterbrechen."],
        ["11", "Robustheit gegen Benutzungsfehler", "Robustness against user errors", "Fehler lassen sich einfach korrigieren."],
        ["12", "Robustheit gegen Benutzungsfehler", "Robustness against user errors", "Die App hilft mir, Fehler zu vermeiden."],
        ["13", "Benutzerbindung", "User engagement", "Die Nutzung empfinde ich als angenehm."],
        ["14", "Benutzerbindung", "User engagement", "Ich würde die App im Alltag verwenden."],
        ["15", "Individualisierbarkeit (Zusatz)", "Individualization (extra)", "Ich kann die Darstellung an meine Bedürfnisse anpassen."],
        ["16", "Individualisierbarkeit (Zusatz)", "Individualization (extra)", "Die Anpassungsmöglichkeiten sind ausreichend."]
      ]
    }
  };

  function sheet() {
    return SHEET[langCode()] || SHEET.en;
  }

  function blankDraft() {
    return {
      participant: "",
      participantFree: "",
      completed: "",
      minutes: "",
      tasks: [false, false, false, false, false, false, false, false, false],
      taskNotes: ["", "", "", "", "", "", "", "", ""],
      q: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
      d1: "",
      d2: "",
      d3: "",
      d4: "",
      opened_at: Date.now() / 1000
    };
  }

  function loadDraft() {
    try {
      var raw = localStorage.getItem(DRAFT_KEY);
      if (!raw) return blankDraft();
      var data = JSON.parse(raw);
      var base = blankDraft();
      if (!data || typeof data !== "object") return base;
      base.participant = String(data.participant || "");
      base.participantFree = String(data.participantFree || "");
      base.completed = String(data.completed || "");
      base.minutes = data.minutes === 0 || data.minutes ? String(data.minutes) : "";
      base.d1 = String(data.d1 || "");
      base.d2 = String(data.d2 || "");
      base.d3 = String(data.d3 || "");
      base.d4 = String(data.d4 || "");
      base.opened_at = Number(data.opened_at) || base.opened_at;
      if (Array.isArray(data.tasks)) {
        for (var t = 0; t < TASK_COUNT; t++) base.tasks[t] = !!data.tasks[t];
      }
      if (Array.isArray(data.taskNotes)) {
        for (var nte = 0; nte < TASK_COUNT; nte++) base.taskNotes[nte] = String(data.taskNotes[nte] || "");
      }
      if (Array.isArray(data.q)) {
        for (var i = 0; i < Q_COUNT; i++) {
          var n = Number(data.q[i] || 0);
          base.q[i] = n >= 1 && n <= 5 ? n : 0;
        }
      }
      return base;
    } catch (_) {
      return blankDraft();
    }
  }

  function saveDraft(draft) {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
    } catch (_) {}
  }

  function clearDraft() {
    try {
      localStorage.removeItem(DRAFT_KEY);
    } catch (_) {}
  }

  function draftHasAnswers(draft) {
    if (!draft) return false;
    if (draft.participant || draft.participantFree || draft.completed) return true;
    if ((draft.tasks || []).some(Boolean)) return true;
    if ((draft.taskNotes || []).some(function (text) { return String(text || "").trim(); })) return true;
    if (draft.d1 || draft.d2 || draft.d3 || draft.d4) return true;
    return (draft.q || []).some(function (n) {
      return n >= 1;
    });
  }

  function payloadFrom(draft) {
    var pid = (draft.participant || "").trim();
    var elapsed = draft.opened_at ? Math.max(0, Date.now() / 1000 - Number(draft.opened_at)) : 0;
    var minutes = Math.max(0, Math.min(240, Math.round(elapsed / 60)));
    var body = {
      participant_id: pid,
      completed: draft.completed || "",
      minutes: minutes,
      tasks: (draft.tasks || []).slice(0, TASK_COUNT),
      task_notes: (draft.taskNotes || []).slice(0, TASK_COUNT).map(function (text) {
        return String(text || "").trim();
      }),
      d1: draft.d1 || "",
      d2: draft.d2 || "",
      d3: draft.d3 || "",
      d4: draft.d4 || "",
      language: langCode(),
      opened_at: draft.opened_at || Date.now() / 1000,
      page: (global.location && location.pathname) || "/",
      user_email: "",
      honeypot: ""
    };
    for (var i = 1; i <= Q_COUNT; i++) {
      var score = draft.q[i - 1];
      body["q" + i] = score >= 1 && score <= 5 ? score : null;
    }
    try {
      if (global.SparlioAuth && typeof global.SparlioAuth.getSession === "function") {
        var s = global.SparlioAuth.getSession();
        if (s && s.email) body.user_email = String(s.email);
      }
    } catch (_) {}
    if (!body.user_email) {
      try {
        var raw = localStorage.getItem("sparlio_active_user_v1") || "";
        var u = raw ? JSON.parse(raw) : null;
        if (u && u.email) body.user_email = String(u.email);
      } catch (_) {}
    }
    return body;
  }

  function csvEscape(value) {
    var text = value == null ? "" : String(value);
    if (/[",\n]/.test(text)) return '"' + text.replace(/"/g, '""') + '"';
    return text;
  }

  function csvRow(body) {
    var cells = [
      body.participant_id,
      body.language,
      body.completed,
      body.minutes,
      body.d1,
      body.d2,
      body.d3,
      body.d4
    ];
    for (var qi = 1; qi <= Q_COUNT; qi++) cells.splice(3 + qi, 0, body["q" + qi]);
    return cells.map(csvEscape).join(",");
  }

  function copyText(text) {
    if (global.SparlioTesterPolish && global.SparlioTesterPolish.copyText) {
      return global.SparlioTesterPolish.copyText(text);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(
        function () {
          return true;
        },
        function () {
          return false;
        }
      );
    }
    return Promise.resolve(false);
  }

  function esc(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  var root = null;
  var draft = null;
  var resumed = false;
  var clock = null;

  function el(id) {
    return document.getElementById(id);
  }

  function choiceButtons(name, options, current) {
    return options
      .map(function (opt) {
        var on = current === opt.value ? " is-on" : "";
        return (
          '<button type="button" class="sp-ut-choice' +
          on +
          '" data-group="' +
          name +
          '" data-value="' +
          opt.value +
          '">' +
          esc(opt.label) +
          "</button>"
        );
      })
      .join("");
  }

  function likert(index, current) {
    var html = "";
    for (var n = 1; n <= 5; n++) {
      html +=
        '<button type="button" class="sp-ut-score' +
        (current === n ? " is-on" : "") +
        '" data-q="' +
        index +
        '" data-n="' +
        n +
        '">' +
        n +
        "</button>";
    }
    return html;
  }

  function livedMinutes() {
    if (!draft || !draft.opened_at) return 0;
    return Math.max(0, Math.min(240, Math.round((Date.now() / 1000 - Number(draft.opened_at)) / 60)));
  }

  function livedDate() {
    var when = new Date(((draft && draft.opened_at) || Date.now() / 1000) * 1000);
    try {
      return when.toLocaleString(langCode(), { day: "2-digit", month: "2-digit", year: "numeric" });
    } catch (_) {
      return when.toLocaleDateString();
    }
  }

  function paint() {
    if (!root) return;
    var doc = sheet();
    var rtl = langCode() === "ar" || document.documentElement.getAttribute("dir") === "rtl";
    root.dir = rtl ? "rtl" : "ltr";
    el("sp-ut-title").textContent = doc.title;
    el("sp-ut-lead").textContent = doc.proto;
    var note = el("sp-ut-resumed");
    note.textContent = tr("resumed");
    note.hidden = !resumed;
    el("sp-ut-instr").textContent = doc.instr;
    el("sp-ut-part1").textContent = doc.part1;
    el("sp-ut-part2").textContent = doc.part2;
    el("sp-ut-part3").textContent = doc.part3;
    el("sp-ut-name-label").textContent = tr("pid");
    el("sp-ut-name").value = draft.participant || "";
    el("sp-ut-date-label").textContent = doc.date;
    el("sp-ut-date").textContent = livedDate();
    el("sp-ut-time-label").textContent = doc.time;
    el("sp-ut-time").textContent = String(livedMinutes());
    el("sp-ut-task-note").textContent = doc.taskNote;
    el("sp-ut-scale").textContent = doc.scale;
    el("sp-ut-note").textContent = doc.note;
    el("sp-ut-close").setAttribute("aria-label", tr("close"));
    el("sp-ut-submit").textContent = tr("submit");
    el("sp-ut-clear").textContent = tr("clear");
    var tasks = el("sp-ut-tasks");
    tasks.innerHTML =
      "<tr><th>#</th><th>" +
      esc(doc.colTask) +
      "</th><th>" +
      esc(doc.colDo) +
      "</th><th>" +
      esc(doc.colDone) +
      "</th></tr>";
    doc.tasks.forEach(function (row, index) {
      var trRow = document.createElement("tr");
      trRow.innerHTML =
        "<td>T" +
        (index + 1) +
        "</td><td>" +
        esc(row[0]) +
        "</td><td>" +
        esc(row[1]) +
        '</td><td><button type="button" class="sp-ut-tick' +
        (draft.tasks[index] ? " is-on" : "") +
        '" data-task="' +
        index +
        '">' +
        (draft.tasks[index] ? "✓" : "") +
        "</button></td>";
      tasks.appendChild(trRow);
      var noteRow = document.createElement("tr");
      noteRow.className = "sp-ut-help";
      noteRow.innerHTML =
        '<td colspan="4"><input type="text" maxlength="240" data-note="' +
        index +
        '" placeholder="' +
        esc(doc.helpNote) +
        '" value="' +
        esc((draft.taskNotes || [])[index] || "") +
        '" /></td>';
      tasks.appendChild(noteRow);
    });
    var qs = el("sp-ut-qs");
    qs.innerHTML = "";
    doc.qs.forEach(function (row, index) {
      var block = document.createElement("article");
      block.className = "sp-ut-q" + (index % 2 ? " is-alt" : "");
      block.innerHTML =
        '<div class="sp-ut-qid">' +
        esc(row[0]) +
        "</div><div><p class=\"sp-ut-principle\">" +
        esc(row[1]) +
        "</p><p class=\"sp-ut-iso\">" +
        esc(row[2]) +
        "</p><p class=\"sp-ut-say\">" +
        esc(row[3]) +
        '</p></div><div class="sp-ut-scores">' +
        likert(index + 1, draft.q[index]) +
        "</div>";
      qs.appendChild(block);
    });
    el("sp-ut-d1-label").textContent = doc.d1;
    el("sp-ut-d1").value = draft.d1;
    el("sp-ut-d2-label").textContent = doc.d2;
    el("sp-ut-d2").value = draft.d2;
    el("sp-ut-d3-label").textContent = doc.d3;
    el("sp-ut-d3").value = draft.d3;
    el("sp-ut-d4-label").textContent = doc.d4;
    el("sp-ut-d4").value = draft.d4;
    var chip = document.querySelector('#sp-fb-types [data-type="usability"]');
    if (chip) chip.textContent = tr("button");
  }

  function readInputs() {
    if (!el("sp-ut-d1")) return;
    draft.participant = el("sp-ut-name").value || "";
    draft.d1 = el("sp-ut-d1").value || "";
    draft.d2 = el("sp-ut-d2").value || "";
    draft.d3 = el("sp-ut-d3").value || "";
    draft.d4 = el("sp-ut-d4").value || "";
    if (!draft.taskNotes) draft.taskNotes = ["", "", "", "", "", "", "", "", ""];
    root.querySelectorAll("[data-note]").forEach(function (input) {
      var noteIndex = Number(input.getAttribute("data-note"));
      if (noteIndex >= 0 && noteIndex < TASK_COUNT) draft.taskNotes[noteIndex] = input.value || "";
    });
    saveDraft(draft);
  }

  function ensure() {
    if (root) return;
    root = document.createElement("div");
    root.id = "sp-ut-root";
    root.hidden = true;
    root.innerHTML =
      '<div class="sp-ut-backdrop" id="sp-ut-backdrop"></div>' +
      '<div class="sp-ut-sheet" role="dialog" aria-modal="true" aria-labelledby="sp-ut-title">' +
      '<div class="sp-ut-banner"><div><h2 id="sp-ut-title"></h2><p id="sp-ut-lead"></p></div>' +
      '<button type="button" id="sp-ut-close" class="sp-ut-x">×</button></div>' +
      '<p id="sp-ut-resumed" class="sp-ut-resumed" hidden></p>' +
      '<div class="sp-ut-meta">' +
      '<label id="sp-ut-name-label" for="sp-ut-name"></label>' +
      '<input id="sp-ut-name" type="text" maxlength="80" autocomplete="name" />' +
      '<span id="sp-ut-date-label"></span><strong id="sp-ut-date"></strong>' +
      '<span id="sp-ut-time-label"></span><strong id="sp-ut-time"></strong>' +
      "</div>" +
      '<p id="sp-ut-instr"></p>' +
      '<h3 id="sp-ut-part1"></h3><table class="sp-ut-table" id="sp-ut-tasks"></table>' +
      '<p id="sp-ut-task-note" class="sp-ut-scale"></p>' +
      '<h3 id="sp-ut-part2"></h3><p id="sp-ut-scale" class="sp-ut-scale"></p><div id="sp-ut-qs"></div>' +
      '<p id="sp-ut-note" class="sp-ut-scale"></p>' +
      '<h3 id="sp-ut-part3"></h3>' +
      '<label class="sp-ut-label" id="sp-ut-d1-label" for="sp-ut-d1"></label>' +
      '<textarea id="sp-ut-d1" maxlength="800" rows="2"></textarea>' +
      '<label class="sp-ut-label" id="sp-ut-d2-label" for="sp-ut-d2"></label>' +
      '<textarea id="sp-ut-d2" maxlength="800" rows="2"></textarea>' +
      '<label class="sp-ut-label" id="sp-ut-d3-label" for="sp-ut-d3"></label>' +
      '<textarea id="sp-ut-d3" maxlength="800" rows="2"></textarea>' +
      '<label class="sp-ut-label" id="sp-ut-d4-label" for="sp-ut-d4"></label>' +
      '<textarea id="sp-ut-d4" maxlength="800" rows="2"></textarea>' +
      '<p id="sp-ut-status" class="sp-ut-status"></p>' +
      '<div id="sp-ut-fallback" class="sp-ut-fallback" hidden>' +
      '<button type="button" id="sp-ut-json"></button><button type="button" id="sp-ut-csv"></button></div>' +
      '<div class="sp-ut-actions">' +
      '<button type="button" id="sp-ut-submit" class="sp-ut-primary"></button>' +
      '<button type="button" id="sp-ut-clear" class="sp-ut-quiet"></button>' +
      "</div></div>";
    document.body.appendChild(root);

    root.addEventListener("click", function (ev) {
      var choice = ev.target.closest(".sp-ut-choice");
      if (choice) {
        var group = choice.getAttribute("data-group");
        var value = choice.getAttribute("data-value");
        draft[group] = draft[group] === value ? "" : value;
        saveDraft(draft);
        paint();
        return;
      }
      var score = ev.target.closest(".sp-ut-score");
      if (score) {
        readInputs();
        var idx = Number(score.getAttribute("data-q")) - 1;
        var n = Number(score.getAttribute("data-n"));
        draft.q[idx] = draft.q[idx] === n ? 0 : n;
        saveDraft(draft);
        paint();
        return;
      }
      var tick = ev.target.closest("[data-task]");
      if (tick) {
        readInputs();
        var taskIndex = Number(tick.getAttribute("data-task"));
        draft.tasks[taskIndex] = !draft.tasks[taskIndex];
        saveDraft(draft);
        paint();
      }
    });
    ["sp-ut-name", "sp-ut-d1", "sp-ut-d2", "sp-ut-d3", "sp-ut-d4"].forEach(function (id) {
      el(id).addEventListener("input", readInputs);
      el(id).addEventListener("change", readInputs);
    });
    root.addEventListener("input", function (ev) {
      if (ev.target && ev.target.getAttribute && ev.target.getAttribute("data-note") != null) readInputs();
    });
    el("sp-ut-close").addEventListener("click", close);
    el("sp-ut-backdrop").addEventListener("click", close);
    el("sp-ut-clear").addEventListener("click", function () {
      clearDraft();
      draft = blankDraft();
      resumed = false;
      paint();
      setStatus("", "");
    });
    el("sp-ut-json").addEventListener("click", function () {
      copyText(JSON.stringify(payloadFrom(draft), null, 2)).then(function (ok) {
        if (ok) el("sp-ut-json").textContent = tr("copied");
      });
    });
    el("sp-ut-csv").addEventListener("click", function () {
      copyText(csvRow(payloadFrom(draft))).then(function (ok) {
        if (ok) el("sp-ut-csv").textContent = tr("copied");
      });
    });
    el("sp-ut-submit").addEventListener("click", submit);
    try {
      global.addEventListener("sparlio:lang", function () {
        if (!root.hidden) {
          readInputs();
          paint();
        }
        else {
          var chip = document.querySelector('#sp-fb-types [data-type="usability"]');
          if (chip) chip.textContent = tr("button");
        }
      });
    } catch (_) {}
  }

  function setStatus(text, kind) {
    var status = el("sp-ut-status");
    if (!status) return;
    status.textContent = text || "";
    status.className = "sp-ut-status" + (kind ? " is-" + kind : "");
  }

  function open() {
    ensure();
    var existing = loadDraft();
    resumed = draftHasAnswers(existing);
    draft = existing;
    if (!draft.opened_at) draft.opened_at = Date.now() / 1000;
    saveDraft(draft);
    paint();
    setStatus("", "");
    el("sp-ut-fallback").hidden = true;
    root.hidden = false;
    if (clock) clearInterval(clock);
    clock = setInterval(function () {
      var node = el("sp-ut-time");
      if (node) node.textContent = String(livedMinutes());
    }, 1000);
  }

  function close() {
    if (!root) return;
    readInputs();
    root.hidden = true;
    if (clock) {
      clearInterval(clock);
      clock = null;
    }
  }

  function answerLines(body) {
    var doc = sheet();
    var lines = [
      doc.title,
      tr("pid") + ": " + (body.participant_id || "—"),
      doc.date + ": " + livedDate(),
      doc.time + ": " + (body.minutes == null ? "—" : body.minutes),
      "",
      doc.part1
    ];
    doc.tasks.forEach(function (row, index) {
      lines.push("T" + (index + 1) + ". " + row[0] + " — " + ((body.tasks || [])[index] ? tr("yes") : tr("no")));
    });
    lines.push("", doc.part2);
    doc.qs.forEach(function (row, index) {
      var score = body["q" + (index + 1)];
      lines.push(row[0] + " " + row[1] + " — " + row[3]);
      lines.push(String(score == null ? "—" : score));
    });
    lines.push("", doc.part3, doc.d1, body.d1 || "—", doc.d2, body.d2 || "—", doc.d3, body.d3 || "—", doc.d4, body.d4 || "—");
    return lines;
  }

  function savePdf() {
    readInputs();
    var body = payloadFrom(draft);
    var win = global.open("", "_blank", "noopener,width=720,height=900");
    if (!win) return;
    var rtl = langCode() === "ar";
    var rows = answerLines(body)
      .map(function (line) {
        return "<p>" + esc(line) + "</p>";
      })
      .join("");
    win.document.write(
      "<!DOCTYPE html><html dir='" +
        (rtl ? "rtl" : "ltr") +
        "'><head><meta charset='utf-8'><title>" +
        esc(tr("title")) +
        "</title><style>body{font-family:Segoe UI,sans-serif;color:#163020;background:#fff;margin:32px}h1{font-size:22px}p{margin:0 0 6px;white-space:pre-wrap}</style></head><body><h1>" +
        esc(tr("title")) +
        "</h1>" +
        rows +
        "<script>setTimeout(function(){window.print()}, 250)<\/script></body></html>"
    );
    win.document.close();
  }

  function downloadJson() {
    readInputs();
    var blob = new Blob([JSON.stringify(payloadFrom(draft), null, 2)], { type: "application/json" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "sparlio-usability-test.json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () {
      URL.revokeObjectURL(a.href);
    }, 1000);
  }

  async function submit() {
    readInputs();
    var body = payloadFrom(draft);
    var any =
      body.participant_id ||
      body.completed ||
      (body.tasks || []).some(Boolean) ||
      (body.task_notes || []).some(Boolean) ||
      body.d1 ||
      body.d2 ||
      body.d3 ||
      body.d4 ||
      [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16].some(function (n) {
        return body["q" + n];
      });
    if (!any) {
      setStatus(tr("need"), "err");
      return;
    }
    var button = el("sp-ut-submit");
    button.disabled = true;
    button.textContent = tr("sending");
    el("sp-ut-fallback").hidden = true;
    setStatus("", "");
    try {
      var fetcher = global.SparlioApi && global.SparlioApi.fetch ? global.SparlioApi.fetch : global.fetch;
      var res = await fetcher("/api/usability-test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      var data = await res.json().catch(function () {
        return {};
      });
      if (!res.ok || !data.ok) throw new Error(data.detail || "fail");
      clearDraft();
      draft = blankDraft();
      resumed = false;
      paint();
      setStatus(tr("thanks"), "ok");
    } catch (_) {
      setStatus(tr("fail"), "err");
      el("sp-ut-json").textContent = tr("copyJson");
      el("sp-ut-csv").textContent = tr("copyCsv");
      el("sp-ut-fallback").hidden = false;
    } finally {
      button.disabled = false;
      button.textContent = tr("submit");
    }
  }

  function bootLabel() {
    var chip = document.querySelector('#sp-fb-types [data-type="usability"]');
    if (chip) chip.textContent = tr("button");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootLabel);
  } else {
    bootLabel();
  }

  global.SparlioUsability = {
    open: open,
    label: function () {
      return tr("button");
    }
  };
})(typeof window !== "undefined" ? window : globalThis);
