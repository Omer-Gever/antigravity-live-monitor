(function () {
  "use strict";

  if (window.AG_I18N && window.AG_I18N.__loaded) return;

  var STORAGE_KEY = "ag_lang";
  var COOKIE_KEY = "ag_lang";
  var SUPPORTED = { tr: true, en: true };

  function normalizeLang(raw) {
    if (!raw) return null;
    var s = String(raw).trim().toLowerCase();
    if (s === "tr" || s.indexOf("tr-") === 0 || s.indexOf("tr_") === 0) return "tr";
    if (s === "en" || s.indexOf("en-") === 0 || s.indexOf("en_") === 0) return "en";
    return null;
  }

  function readQueryLang() {
    try {
      var m = /[?&]lang=(tr|en)(?:&|$)/i.exec(window.location.search || "");
      return m ? normalizeLang(m[1]) : null;
    } catch (_e) {
      return null;
    }
  }

  // The server writes the saved language on this script tag, so the first paint already uses it.
  function readServerLang() {
    var tag = document.currentScript;
    return tag && tag.getAttribute ? normalizeLang(tag.getAttribute("data-ui-lang")) : null;
  }

  function readStorageLang() {
    try {
      return normalizeLang(window.localStorage.getItem(STORAGE_KEY));
    } catch (_e) {
      return null;
    }
  }

  function readCookieLang() {
    try {
      var m = /(?:^|;\s*)ag_lang=([^;]+)/i.exec(document.cookie || "");
      return m ? normalizeLang(decodeURIComponent(m[1])) : null;
    } catch (_e) {
      return null;
    }
  }

  function persistLocalLang(lang) {
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch (_e) {}
    try {
      document.cookie =
        COOKIE_KEY + "=" + encodeURIComponent(lang) + "; path=/; max-age=31536000; SameSite=Lax";
    } catch (_e2) {}
  }

  function isHttpOrigin() {
    return window.location.protocol === "http:" || window.location.protocol === "https:";
  }

  function persistRemoteLang(lang) {
    if (!isHttpOrigin()) return;
    try {
      window
        .fetch("/api/ui/lang", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ lang: lang }),
          keepalive: true
        })
        .catch(function () {});
    } catch (_e) {}
  }

  // Canonical semantic data-i18n keys (used by Themes 18 & 19 and future themes)
  var KEY_DICT = {
    "apple.liquid_subtitle": { tr: "Canlı Bağlam & Kota İzleyici", en: "Live Context & Quota Monitor" },
    "status.connecting": { tr: "Bağlanıyor…", en: "Connecting…" },
    "status.loading": { tr: "Telemetri verileri yükleniyor…", en: "Loading telemetry data…" },
    "range.24h": { tr: "24s", en: "24h" },
    "range.7d": { tr: "7g", en: "7d" },
    "range.30d": { tr: "30g", en: "30d" },
    "range.all": { tr: "Tümü", en: "All" },
    "action.pause": { tr: "Duraklat", en: "Pause" },
    "action.resume": { tr: "Sürdür", en: "Resume" },
    "action.refresh": { tr: "Yenile", en: "Refresh" },
    "action.add": { tr: "Ekle", en: "Add" },
    "action.cancel": { tr: "İptal", en: "Cancel" },
    "action.close": { tr: "Kapat", en: "Close" },
    "action.save": { tr: "Kaydet", en: "Save" },
    "action.delete": { tr: "Sil", en: "Delete" },
    "kpi.active_sessions": { tr: "Aktif Sohbetler", en: "Active Sessions" },
    "kpi.active_chats": { tr: "Aktif İşlenen Sohbet", en: "Active Chats" },
    "kpi.active_context": { tr: "Aktif Bağlam", en: "Active Context" },
    "kpi.cumulative_tokens": { tr: "Kümülatif Token (7g)", en: "Cumulative Tokens (7d)" },
    "kpi.cache_hit": { tr: "Önbellek İsabeti", en: "Cache Hit Rate" },
    "cal.title": { tr: "Kota Kalibrasyonu & Öğrenme", en: "Quota Calibration & Learning" },
    "cal.reset_5h": { tr: "5s Sıfırla", en: "Reset 5h" },
    "cal.reset_7d": { tr: "7g Sıfırla", en: "Reset 7d" },
    "cal.sync": { tr: "Eşitle", en: "Sync" },
    "cal.apply_learned": { tr: "Öğrenilen Limitleri Uygula", en: "Apply Learned Limits" },
    "accounts.title": { tr: "Hesap Kotaları", en: "Account Quotas" },
    "accounts.dnd_hint": { tr: "Sürükleyip sıralayın · İsme tıklayıp düzenleyin", en: "Drag to reorder · Click name to rename" },
    "accounts.add": { tr: "+ Hesap Ekle", en: "+ Add Account" },
    "table.title": { tr: "Sohbet & Alt Ajan Telemetrisi", en: "Chat & Subagent Telemetry" },
    "filter.all": { tr: "Tümü", en: "All" },
    "filter.running": { tr: "Çalışanlar", en: "Running" },
    "filter.highctx": { tr: "Bağlam >100K", en: "Context >100K" },
    "ctx.auto": { tr: "Tavan: Otomatik", en: "Cap: Auto" },
    "col.status": { tr: "Durum", en: "Status" },
    "col.session": { tr: "Oturum Başlığı", en: "Session Title" },
    "col.agents": { tr: "Alt Ajanlar", en: "Subagents" },
    "col.model": { tr: "Model & Araç", en: "Model & Tool" },
    "col.context": { tr: "Bağlam", en: "Context" },
    "col.tokens": { tr: "Kümülatif Token", en: "Cumulative Tokens" },
    "col.cache": { tr: "Cache %", en: "Cache %" },
    "col.trend": { tr: "Eğilim", en: "Trend" },
    "inspector.select_prompt": { tr: "Bir oturum seçin", en: "Select a session" },
    "inspector.ctx_alloc": { tr: "Bağlam Penceresi Dağılımı", en: "Context Window Allocation" },
    "inspector.trajectory": { tr: "Tur Bazlı Bağlam Büyümesi", en: "Turn-by-Turn Context Growth" },
    "inspector.turns": { tr: "Model Turları & Araç Çağrıları", en: "Model Turns & Tool Calls" },
    "pro.rack": { tr: "Kotalar", en: "Quotas" },
    "pro.inspector": { tr: "Denetçi", en: "Inspector" },
    "tm.app_title": { tr: "Token Monitor", en: "Token Monitor" },
    "tm.tab.overview": { tr: "Genel Bakış", en: "Overview" },
    "tm.tab.antigravity": { tr: "Antigravity", en: "Antigravity" },
    "tm.tab.codex": { tr: "Codex", en: "Codex" },
    "tm.tab.claude": { tr: "Claude", en: "Claude" },
    "tm.active_now": { tr: "Şu An Çalışanlar", en: "Active Now" },
    "tm.recent_activity": { tr: "Son Aktivite", en: "Recent Activity" },
    "tm.reset_done": { tr: "100% Sıfırlandı", en: "100% Reset" },
    "tm.claude_waiting": { tr: "Bekleniyor", en: "Waiting" },
    "tm.claude_ready": { tr: "Hazır", en: "Ready" },
    "tm.cross_runs": { tr: "Cross Çalışmalar", en: "Cross-Provider Runs" },
    "tm.claude_empty": { tr: "Henüz Claude Code oturumu yok", en: "No Claude Code sessions yet" },
    "tm.claude.accounts": { tr: "Claude Hesapları", en: "Claude Accounts" },
    "tm.codex.accounts": { tr: "Codex Hesapları", en: "Codex Accounts" },
    "tm.antigravity.accounts": { tr: "Antigravity Hesapları", en: "Antigravity Accounts" },
    "tm.claude.sessions": { tr: "Claude Oturumları", en: "Claude Sessions" },
    "tm.claude.quota_5h": { tr: "Claude 5s Kalan", en: "Claude 5h Remaining" },
    "tm.claude.quota_7d": { tr: "Claude 7g Kalan", en: "Claude 7d Remaining" },
    "tm.claude.limits": { tr: "Limitler", en: "Limits" },
    "tm.claude.calibrate": { tr: "Kalibre", en: "Calibrate" },
    "tm.claude.limit_5h": { tr: "5s ağırlıklı limit", en: "5h weighted limit" },
    "tm.claude.limit_7d": { tr: "7g ağırlıklı limit", en: "7d weighted limit" },
    "tm.claude.warn_threshold": { tr: "Uyarı eşiği (%)", en: "Warning threshold (%)" },
    "tm.claude.window": { tr: "Pencere", en: "Window" },
    "tm.claude.remaining_pct": { tr: "Kalan %", en: "Remaining %" },
    "tm.claude.note": { tr: "Not (isteğe bağlı)", en: "Note (optional)" },
    "tm.claude.observations": { tr: "Son gözlemler", en: "Recent observations" },
    "tm.claude.delete_observation": { tr: "Gözlemi sil", en: "Delete observation" },
    "tm.claude.source_uncalibrated": { tr: "Tahmin (Kalibre Et)", en: "Est. (Calibrate)" },
    "tm.claude.source_budget": { tr: "Özel Bütçe", en: "Custom Budget" },
    "tm.claude.source_calibrated": { tr: "Kalibre", en: "Calib." },
    "tm.claude.source_learned": { tr: "Kalibre · Öğr.", en: "Calib. · Learned" },
    "tm.claude.learned_limit": { tr: "Öğrenilen Limit", en: "Learned Limit" },
    "tm.claude.learned_limit_short": { tr: "Öğr. Limit", en: "Learned" },
    "tm.claude.weighted": { tr: "Ağırlıklı", en: "Weighted" },
    "tm.claude.weighted_short": { tr: "ağırl.", en: "wgt" },
    "tm.claude.gross_short": { tr: "brüt", en: "raw" },
    "tm.claude.cost": { tr: "Maliyet", en: "Cost" },
    "tm.claude.peak": { tr: "Tepe", en: "Peak" },
    "tm.claude.prompts": { tr: "istem", en: "prompts" },
    "tm.claude.turns": { tr: "tur", en: "turns" },
    "tm.claude.reset_in_minutes": { tr: "Sıfırlanma (dk)", en: "Reset in (min)" },
    "tm.claude.reset_example": { tr: "ör. 180", en: "e.g. 180" },
    "tm.claude.reset_window": { tr: "%100 Yenilendi", en: "100% Reset" },
    "tm.claude.reset_tag": { tr: "Yenilendi", en: "Reset" },
    "tm.claude.auto_compaction": { tr: "Oto-Sıkıştırma", en: "Auto-Compaction" },
    "tm.claude.source_exact": { tr: "Kesin", en: "Exact" },
    "tm.claude.cache_read": { tr: "Cache Okuma", en: "Cache Read" },
    "tm.claude.cache_write": { tr: "Cache Yazma", en: "Cache Write" },
    "tm.claude.thinking": { tr: "Düşünme", en: "Thinking" },
    "tm.claude.sidechain": { tr: "Alt ajan turu (sidechain)", en: "Subagent turn (sidechain)" },
    "tm.claude.subagent": { tr: "Claude Alt Ajanı", en: "Claude Subagent" },
    "tm.claude.plan_custom": { tr: "Özel", en: "Custom" },
    "tm.cross_subtitle": { tr: "AG ↔ Codex ↔ Claude Ortak Görevler", en: "AG ↔ Codex ↔ Claude Shared Tasks" },
    "tm.cross_split": { tr: "İş Bölümü Dengesi", en: "Workload Split" },
    "tm.cross_call_chain": { tr: "Çağrı Zinciri", en: "Call Chain" },
    "tm.cross_balanced": { tr: "Dengeli", en: "Balanced" },
    "tm.cross_empty": { tr: "Henüz eşleşen AG ↔ Codex ↔ Claude ortak çalışması yok", en: "No matched AG ↔ Codex ↔ Claude cross-provider runs yet" },
    "tm.cross_root_ag": { tr: "Ana AG Sohbeti", en: "Main AG Chat" },
    "tm.cross_codex_subagent": { tr: "Codex Alt Ajanı", en: "Codex Subagent" },
    "tm.sources.title": { tr: "AI Kaynakları & Klasörler", en: "AI Sources & Folders" },
    "tm.sources.subtitle": { tr: "Yüklü AI araçları otomatik algılanır. Farklı bir klasör veya disk kullanıyorsanız özel yol tanımlayabilirsiniz.", en: "Installed AI tools are auto-detected. Set a custom path if your data lives in another folder or drive." },
    "tm.sources.custom_path": { tr: "Özel Klasör Yolu", en: "Custom Folder Path" },
    "tm.sources.visibility": { tr: "Görünürlük", en: "Visibility" },
    "tm.sources.auto": { tr: "Otomatik", en: "Auto" },
    "tm.sources.show": { tr: "Göster", en: "Show" },
    "tm.sources.hide": { tr: "Gizle", en: "Hide" },
    "tm.sources.detected_default": { tr: "Algılandı · Varsayılan", en: "Detected · Default" },
    "tm.sources.detected_custom": { tr: "Algılandı · Özel Klasör", en: "Detected · Custom Folder" },
    "tm.sources.detected_env": { tr: "Algılandı · Ortam Değişkeni", en: "Detected · Env Var" },
    "tm.sources.detected_wsl": { tr: "Algılandı · WSL", en: "Detected · WSL" },
    "tm.sources.detected_alt_drive": { tr: "Algılandı · Alternatif Disk", en: "Detected · Alternate Drive" },
    "tm.sources.detected_cli": { tr: "Algılandı · CLI", en: "Detected · CLI" },
    "tm.sources.detected_binary": { tr: "Algılandı · CLI İkili", en: "Detected · CLI Binary" },
    "tm.sources.not_found": { tr: "Bulunamadı", en: "Not Found" },
    "tm.kpi.active_processes": { tr: "Aktif Süreçler", en: "Active Processes" },
    "tm.kpi.active_context": { tr: "Aktif Bağlam Yükü", en: "Active Context Load" },
    "tm.kpi.cumulative_7d": { tr: "Kümülatif Token (7 Gün)", en: "Cumulative Tokens (7d)" },
    "tm.kpi.cache_hit": { tr: "Cache İsabet", en: "Cache Hit" },
    "tm.kpi.cache_efficiency": { tr: "Önbellek Verimi", en: "Cache Efficiency" },
    "tm.claude.ols_title": { tr: "Plan-Normalize OLS Tahmin Motoru", en: "Plan-Normalized OLS Estimator" },
    "tm.claude.obs_history": { tr: "Gözlem Geçmişi", en: "Observations" },
    "tm.claude.apply_learned": { tr: "Öğrenilen Limitleri Uygula", en: "Apply Learned Limits" },
    "tm.claude.calibration_label": { tr: "KALİBRASYON:", en: "CALIBRATION:" },
    "tm.claude.reset_5h": { tr: "5s Sıfırla", en: "Reset 5h" },
    "tm.claude.reset_7d": { tr: "7g Sıfırla", en: "Reset 7d" },
    "tm.claude.sync": { tr: "Eşitle", en: "Sync" },
    "tm.filter.large_ctx": { tr: "Bağlam >100K", en: "Context >100K" },
    "tm.drawer.kicker_codex": { tr: "TUR DENETÇİSİ · CODEX", en: "TURN INSPECTOR · CODEX" },
    "tm.drawer.kicker_claude": { tr: "TUR DENETÇİSİ · CLAUDE", en: "TURN INSPECTOR · CLAUDE" },
    "tm.drawer.kicker_ag": { tr: "TUR DENETÇİSİ · ANTIGRAVITY", en: "TURN INSPECTOR · ANTIGRAVITY" },
    "tm.drawer.ctx_breakdown": { tr: "Bağlam Penceresi Dağılımı", en: "Context Window Breakdown" },
    "tm.drawer.ctx_growth": { tr: "Tur Bazlı Bağlam Büyümesi", en: "Turn-by-Turn Context Growth" },
    "tm.drawer.model_turns": { tr: "Model Turları & Araç Çağrıları", en: "Model Turns & Tool Calls" },
    "tm.quota.source_ols_learned": { tr: "OLS · Öğr.", en: "OLS · Learned" },
    "tm.quota.window_5h": { tr: "5 Saatlik Pencere", en: "5h Window" },
    "tm.quota.window_7d": { tr: "7 Günlük Pencere", en: "7d Window" },
    "tm.quota.left": { tr: "Kalan", en: "Left" },
    "tm.account.rename_short": { tr: "Ad", en: "Name" },
    "tm.account.pro_base": { tr: "PRO BAZ", en: "PRO BASE" },
    "tm.account.custom_limit": { tr: "ÖZEL LİMİT", en: "CUSTOM LIMIT" },
    "tm.legend.running": { tr: "Çalışıyor", en: "Running" },
    "tm.legend.subagent": { tr: "Alt Ajan / Swarm", en: "Subagent / Swarm" },
    "tm.legend.idle": { tr: "Boşta", en: "Idle" }
  };

  // Turkish -> English exact dictionary (normalized keys built below for case/ellipsis tolerance)
  var EXACT_TR_EN = {
    // Theme names & titles
    "İsviçre Editoryal (Kağıt)": "Swiss Editorial (Paper)",
    "İsviçre Editoryal": "Swiss Editorial",
    "İsviçre Tipografik / Kağıt Editoryal": "Swiss Typographic / Paper Editorial",
    "Grafit Mühendislik": "Graphite Engineering",
    "Borsa & Telemetri Terminali": "Bloomberg Telemetry Terminal",
    "Borsa / Telemetri Terminali": "Market / Telemetry Terminal",
    "Borsa Terminali": "Market Terminal",
    "Endüstriyel Donanım (TE)": "Industrial Hardware (TE)",
    "Endüstriyel Donanım / Dieter Rams": "Industrial Hardware / Dieter Rams",
    "Endüstriyel Rams": "Industrial Rams",
    "İskandinav Gün Işığı": "Nordic Daylight",
    "Brutalist Teknik Katalog": "Brutalist Technical Catalog",
    "Masaüstü Sistem Monitörü": "Desktop System Monitor",
    "Masaüstü Monitör": "Desktop Monitor",
    "Sıcak Obsidyen & Bakır": "Warm Obsidian & Copper",
    "Sıcak Bakır & Arduvaz Gece Kokpiti": "Warm Copper & Slate Night Cockpit",
    "Bakır Gece Kokpiti": "Copper Night Cockpit",
    "Obsidyen & Bakır": "Obsidian & Copper",
    "Klasik Koyu (Orijinal)": "Classic Dark (Original)",
    "Japon Washi & Hanko": "Japanese Washi & Hanko",
    "1969 Apollo FIDO Konsolu": "1969 Apollo FIDO Console",
    "Edward Tufte Monografi": "Edward Tufte Monograph",
    "1926 Dessau Bauhaus": "1926 Dessau Bauhaus",
    "E-Ink Carta 1300": "E-Ink Carta 1300",
    "Endüstriyel SCADA HMI": "Industrial SCADA HMI",
    "Paris Mimarlık Atölyesi": "Paris Architecture Atelier",
    "1991 NeXTSTEP İş İstasyonu": "1991 NeXTSTEP Workstation",
    "Apple Liquid Glass (Tahoe)": "Apple Liquid Glass (Tahoe)",
    "Apple Liquid Glass Dark (Tahoe)": "Apple Liquid Glass Dark (Tahoe)",
    "Apple Pro Studio (Instruments)": "Apple Pro Studio (Instruments)",
    "ÖNBELLEK:": "CACHE:",
    "BAĞLAM:": "CONTEXT:",
    "KALİBRASYON:": "CALIBRATION:",
    "Gözlem Geçmişi": "Observations",
    "Yeni Input": "New Input",
    "Önbellekten Okunan": "Served from Cache",
    "Üretilen Yanıt": "Generated Output",
    "Girdi Token": "Input Tokens",
    "OLS · Öğr.": "OLS · Learned",
    "PRO BAZ": "PRO BASE",
    "ÖZEL LİMİT": "CUSTOM LIMIT",
    "(Aktif)": "(Active)",
    "TUR DENETÇİSİ · CODEX": "TURN INSPECTOR · CODEX",
    "TUR DENETÇİSİ · CLAUDE": "TURN INSPECTOR · CLAUDE",
    "TUR DENETÇİSİ · ANTIGRAVITY": "TURN INSPECTOR · ANTIGRAVITY",
    "Henüz kayıtlı kalibrasyon gözlemi yok.": "No calibration observations recorded yet.",
    "Henüz tur verisi yok": "No turn data yet",
    "Pro 1× temel limitlerini ve model katsayılarını öğrenmek için en az 2 kalibrasyon gözlemi girin.": "Enter at least 2 calibration observations to learn Pro 1× base limits and model multipliers.",
    "Sohbet": "Chat",
    "Boş": "Free",
    "Talimat:": "Instructions:",
    "Sohbet:": "Chat:",
    "Boş:": "Free:",
    "Sohbet Geçmişi:": "Chat History:",
    "Boş Kapasite:": "Free Capacity:",
    "Boş pencere kapasitesi": "Free window capacity",
    "Uçuş Direktörü": "Flight Director",
    "Yerel günlük okuması": "Local log readout",
    "Haftalık (7g) Pencere": "Weekly (7d) Window",
    "Haftalık (7 Gün)": "Weekly (7 Days)",
    "5 SAATLİK KOTA": "5-HOUR QUOTA",
    "HAFTALIK (7G) KOTA": "WEEKLY (7D) QUOTA",
    "DİTHER": "DITHER",
    "TASLAK 01 / İSVİÇRE EDİTORYAL SİCİLİ": "DRAFT 01 / SWISS EDITORIAL LEDGER",
    "TASLAK 10 // WASHI & SUMI DAIFUKUCHO DEFTERİ": "DRAFT 10 // WASHI & SUMI DAIFUKUCHO LEDGER",
    "TASLAK 11 · VEKTÖR RETİKÜL İZLEME": "DRAFT 11 · VECTOR RETICLE TELEMETRY",
    "ŞEMA-06 // REV.B": "SCHEMA-06 // REV.B",
    "Mandalı kilitli kanal aktif model turlarını kaydeder (Ölçek: 0..25..50..75..100).": "Latched channel records active model turns (Scale: 0..25..50..75..100).",
    "0 · 50 · 100 medyan eksenli nokta-çizgi gösterimi": "0 · 50 · 100 median-axis dot-line notation",
    "İzlenen yerel çalışma alanında oturum etkinlikleri, bağlam penceresi yoğunluğu ve önbellek isabet oranları çerçevesiz veri-mürekkep oranıyla aşağıda özetlenmiştir.": "Session activity, context-window density, and cache hit rates across the monitored local workspace are summarized below with frameless data-ink discipline.",
    "02 // AKTİF HESAP ŞALTERLERİ (TIKLA & GEÇİŞ YAP)": "02 // ACTIVE ACCOUNT BREAKERS (CLICK TO SWITCH)",
    "03 // AKTİF İŞLENEN SOHBET YÜKLERİ": "03 // ACTIVE RUNNING CHAT LOADS",
    "04 // KÜMÜLATİF ŞEBEKE SAYACI": "04 // CUMULATIVE GRID METER",
    "API BEKLEMEDE": "API STANDBY",
    "TR-02: YEREL DİSK": "TR-02: LOCAL DISK",
    "SAYAÇ-M01 // KÜMÜLATİF AKIŞ": "METER-M01 // CUMULATIVE FLOW",
    "TOPLAM AKIŞ": "TOTAL FLOW",
    "CACHE VERİMİ": "CACHE EFFICIENCY",
    "BAĞLAM YÜK DAĞILIMI": "CONTEXT LOAD SPLIT",
    "Google AI Ultra — Pro'ya göre 5× sınır": "Google AI Ultra — 5× Pro limit",
    "Google AI Ultra — Pro'ya göre 20× sınır": "Google AI Ultra — 20× Pro limit",
    "Taslak Canlı Önizleme": "Live Draft Preview",
    "Sol Taslak Önizleme": "Left Draft Preview",
    "Sağ Taslak Önizleme": "Right Draft Preview",
    "TOKEN MONITOR": "TOKEN MONITOR",
    "Antigravity Canlı Monitör": "Antigravity Live Monitor",
    "/ TELEMETRİ · 02": "/ TELEMETRY · 02",
    "İş İstasyonu": "Workstation",
    "ZAMAN ÇİZELGESİ": "TIMELINE",
    "ZAMAN ÇİZELGESİ DENETÇİSİ": "TIMELINE INSPECTOR",
    "Alt Ajan / Swarm": "Subagent / Swarm",
    "Adlandır": "Rename",
    "AÇIK": "OPEN",
    "KAPALI": "CLOSED",
    "[Özel]": "[Custom]",
    "■ ÇALIŞIYOR": "■ RUNNING",
    "■ İPTAL": "■ CANCEL",
    "İŞLEM KURALI:": "RULE:",
    "Cache İsabeti": "Cache Hit Rate",
    "CACHE İSABETİ": "CACHE HIT RATE",
    "GİRİŞ TOKEN": "INPUT TOKENS",
    "ÇIKIŞ TOKEN": "OUTPUT TOKENS",
    "Sohbet geçmişi": "Chat history",
    "Talimatlar ve araçlar (tahmini)": "Instructions & tools (est.)",
    "Talimatlar & araçlar (tahmini)": "Instructions & tools (est.)",
    "Talimatlar & Araçlar:": "Instructions & Tools:",
    "Talimatlar:": "Instructions:",
    "Talimatlar": "Instructions",
    "Boş kapasite": "Free capacity",
    "Kalan boş kapasite": "Remaining free capacity",
    "[ ] Boş kapasite": "[ ] Free capacity",
    "[ ] Yedek kapasite": "[ ] Reserve capacity",
    "[■] Sohbet geçmişi": "[■] Chat history",
    "[■] Aktif sohbet yükü": "[■] Active chat load",
    "[■] Talimatlar & araçlar (tahmini)": "[■] Instructions & tools (est.)",
    "[■] Sistem talimatları & araçlar": "[■] System instructions & tools",
    "Bağlam Penceresi (Context Window)": "Context Window",
    "Bağlam Penceresi Orantısı": "Context Window Proportion",
    "Ana koordinatör": "Main coordinator",
    "İlk tur prompt boyutu taban alınarak hesaplanır; Antigravity logları bu kırılımı ayrı yazmadığı için yaklaşık değerdir.": "Estimated from the first turn's prompt size; approximate because Antigravity logs do not split this separately.",
    "ÖNBELLEK (CA):": "CACHE (CA):",
    "ÇIKIŞ (OUT) :": "OUTPUT (OUT):",
    "GİRİŞ (IN) :": "INPUT (IN):",
    "GİRİŞ (IN):": "INPUT (IN):",
    "YÜK:": "LOAD:",
    "AKIŞ (": "FLOW (",
    "HEPSİ [": "ALL [",
    "ÇALIŞANLAR [": "RUNNING [",
    "YÜKSEK BAĞLAM >100K [": "HIGH CONTEXT >100K [",
    "Tümü (": "All (",
    "Çalışan (": "Running (",
    ">100K Bağlam (": ">100K Context (",
    "Yüksek Bağlam >100K (": "High Context >100K (",
    "👥 Hesap Kota Takibi (": "👥 Account Quota Tracking (",
    "Hesap Kota Takibi (": "Account Quota Tracking (",
    "Hesap Kota Biletleri (": "Account Quota Tickets (",
    "Hesap Bataryaları & Kota Pencereleri (": "Account Batteries & Quota Windows (",
    "Hesap Kotaları (": "Account Quotas (",
    "Hesaplar (": "Accounts (",
    "HESAP KOTA MATRİSİ (": "ACCOUNT QUOTA MATRIX (",
    "Çift Ölçekli Retikül Göstergeleri (": "Dual-Scale Reticle Gauges (",
    "Son Kaydedilen Gözlemler (": "Recent Observations (",
    "Kayıtlar (": "Records (",
    "CANLI VERİ (": "LIVE DATA (",
    "ANTIGRAVITY_LS_ADDRESS / CSRF env bulunamadı (Disk modu aktif)": "ANTIGRAVITY_LS_ADDRESS / CSRF env not found (Disk mode active)",
    "Ana sohbet + alt ajanlar toplamı": "Main chat + subagents total",
    "Akışı duraklat veya sürdür (P)": "Pause or resume stream (P)",
    "Akışı duraklat/sürdür (P)": "Pause/resume stream (P)",
    "Anlık yenile (R)": "Refresh now (R)",
    "Denetçi panelini gizle/göster (I)": "Toggle inspector panel (I)",
    "Hesap kota rafını gizle/göster (K)": "Toggle account quota rack (K)",
    "Öğrenilen Pro 1× temel limitlerini özel olmayan tüm hesaplara uygula": "Apply learned Pro 1× base limits to all non-custom accounts",
    "Sohbet, ID, model veya araç ara…": "Search chat, ID, model or tool…",
    "Oturum, model veya araç…": "Search session, model or tool…",
    "Hesap adı (ör. İş / Araştırma)": "Account name (e.g. Work / Research)",
    "Hesap adı (ör. Stüdyo)": "Account name (e.g. Studio)",
    "Aktif çerçeveyi yenile": "Reload active frame",
    "Üst çubuğu gizle (Kısayol: H)": "Hide top bar (Shortcut: H)",
    "Önceki tema (Sol Ok)": "Previous theme (Left Arrow)",
    "Sonraki tema (Sağ Ok)": "Next theme (Right Arrow)",
    "Aktif Hanko Mührü": "Active Hanko Seal",
    "Kanal mandalı kilitli": "Channel latch locked",
    "2. Dalga Taslak Galerisine Dön": "Back to Wave 2 Drafts Gallery",
    "2. Dalga deneysel taslak galerisine geç (10–17)": "Open Wave 2 experimental gallery (10–17)",
    "Yeni Gemini turları seçili": "New Gemini turns are billed to the selected",
    "hesaba işlenir.": "account.",
    "'a tıkla; yeni Gemini tokenları otomatik o hesaba yazılır (Claude turları kota hesabına dahil edilmez)": "to assign new Gemini tokens automatically to that account (Claude turns excluded)",
    "ile yeni Gemini turlarını yönlendirin.": "to route new Gemini turns.",
    "komutunu çalıştırın; yeni Gemini turları aktif hesaba işlenir.": "to route new Gemini turns to the active account.",
    "düğmesini seçin; yeni Gemini turları zaman damgalı olarak aktif hesaba yazılır.": "to log new Gemini turns with timestamps to that account.",
    "· Hesap geçişinde ilgili modülden": "· When switching accounts, select from the module",
    "Hesap değiştirdiğinde ilgili karttan": "When switching accounts, click",
    "Hesap değiştirdiğinizde ilgili karttan": "When switching accounts, click",
    "Hesap geçişinde ilgili hücreden": "When switching accounts, run",
    "Bir hesaba tıklayarak detaylarını açın": "Click an account for details",
    "seçilir (Claude turları hariç)": "(Claude turns excluded)",
    "profil kayıtlı · 5 saatlik ve 7 günlük kota büretleri)": "profiles registered · 5-hour & 7-day quota burettes)",
    "imi ana sohbet ile bağlı tüm alt ajanların toplamını gösterir.": "marks the combined total of main chat + all linked subagents.",
    "Tufte ilkesi gereği tüm kutu çerçeveleri ve dolgu çubukları kaldırılmıştır. Mikro kızıl nokta (": "Following Tufte's principle, all boxes and bar fills are removed. The crimson dot (",
    ") yalnızca aktif hesabı, çalışan ajanları veya kritik kota eşiklerini (≤%15) işaretler.": ") marks only the active account, running agents, or critical quota thresholds (≤15%).",
    "Tüm taslaklar sıfır harici bağımlılıkla gerçek canlı veriye (": "All drafts connect with zero dependencies to live local data (",
    "Tüm temalar sıfır harici bağımlılıkla gerçek canlı veriye (": "All themes connect with zero dependencies to live local data (",
    ") bağlanır; çevrimdışı açıldığında örnek veriyle çalışır.": ") and fall back to sample data when opened offline.",
    "veya": "or",
    "Token Monitor — Telemetri Sicili": "Token Monitor — Telemetry Ledger",
    "Token Monitor E-Mürekkep Telemetri Okuyucu": "Token Monitor E-Ink Telemetry Reader",
    "Token Monitor — Sıcak Obsidyen ve Bakır": "Token Monitor — Warm Obsidian & Copper",
    "Token Monitor": "Token Monitor",
    "Token Monitor — Grafit Mühendislik": "Token Monitor — Graphite Engineering",
    "Token Monitor — 8 Arayüz Taslağı": "Token Monitor — 8 UI Drafts",
    "Token Monitor — Arayüz Taslakları (01–08)": "Token Monitor — UI Drafts (01–08)",
    "Token Monitor — Brutalist Teknik Katalog": "Token Monitor — Brutalist Technical Catalog",
    "Token Monitor — İskandinav Gün Işığı": "Token Monitor — Nordic Daylight",
    "Token Monitor — Japon Washi & Sumi Mürekkep": "Token Monitor — Japanese Washi & Sumi Ink",
    "Token Monitor — Muhasebe Defteri": "Token Monitor — Accounting Ledger",
    "Token Monitor — Tufte Veri-Mürekkep": "Token Monitor — Tufte Data-Ink",
    "Token Monitor — Telemetri ve Kota Monografisi": "Token Monitor — Telemetry & Quota Monograph",
    "Token Monitor — Masaüstü Görünümü": "Token Monitor — Desktop View",
    "Token Monitor Taslak Seçici": "Token Monitor Draft Selector",
    "Token Monitor — Dessau 1926 Bauhaus Izgarası": "Token Monitor — Dessau 1926 Bauhaus Grid",
    "Token Monitor — İsviçre Editoryal": "Token Monitor — Swiss Editorial",
    "Token Monitor — 1969 Houston FIDO": "Token Monitor — 1969 Houston FIDO",
    "Token Monitor — Cahier d'Atelier & Telemetri Folyosu": "Token Monitor — Atelier Notebook & Telemetry Folio",
    "Token Monitor — NeXTSTEP / Motif Mühendislik İş İstasyonu": "Token Monitor — NeXTSTEP / Motif Engineering Workstation",
    "TM-SCADA // Endüstriyel Enerji Şebekesi Sinoptik HMI": "TM-SCADA // Industrial Power Grid Synoptic HMI",
    "TM-TERM // Canlı Telemetri Terminali": "TM-TERM // Live Telemetry Terminal",
    "TOKEN MONITOR TP-04 // Saha Telemetri Ünitesi": "TOKEN MONITOR TP-04 // Field Telemetry Unit",
    "Token Monitor // Telemetri Atölyesi": "Token Monitor // Telemetry Atelier",
    "Canlı Bağlam & Kota İzleyici": "Live Context & Quota Monitor",
    "Yerel Oturum & Kota Telemetrisi": "Local Session & Quota Telemetry",
    "Gerçek Zamanlı Oturum & Kota Ölçüm Donanımı": "Real-Time Session & Quota Telemetry Unit",
    "Aktif sohbet durumları & gerçek zamanlı yerel token telemetrisi": "Active chat states & real-time local token telemetry",
    "Yerel oturum telemetrisi, alt ajan toplamları ve çoklu hesap kota sicili": "Local session telemetry, subagent rollups & multi-account quota ledger",
    "Yapay zekâ kodlama araçlarının yerel oturum, alt ajan ve hesap kotası muhasebesi": "Local session, subagent & account quota ledger for AI coding tools",
    "Yerel oturum kayıtları, çok katmanlı hesap kotaları ve plan-normalize en küçük kareler (OLS) tahminlemesi.": "Local session logs, multi-tier account quotas & plan-normalized OLS estimation.",
    "Dört kanallı canlı oturum ve önbellek okuması": "Four-channel live session and cache readout",
    "MİMARİ TELEMETRİ KATALOĞU // YEREL İZLEME BİRİMİ": "ARCHITECTURAL TELEMETRY CATALOG // LOCAL MONITOR UNIT",
    "ENDÜSTRİYEL SCADA SİNOPTİK HMI": "INDUSTRIAL SCADA SYNOPTIC HMI",
    "NeXT // Token Monitor İş İstasyonu 3.0": "NeXT // Token Monitor Workstation 3.0",
    "ATÖLYE DENETİM PAFTASI": "ATELIER INSPECTION SHEET",
    "ATÖLYE NO. 13": "ATELIER NO. 13",
    "DESSAU 1926 · KONSTRÜKTİVİST İŞLEVSEL İZGARA": "DESSAU 1926 · CONSTRUCTIVIST FUNCTIONAL GRID",
    "Token Monitor — Monokrom E-Mürekkep Telemetri Okuyucu": "Token Monitor — Monochrome E-Ink Telemetry Reader",
    "MCC-HOUSTON // FIDO UÇUŞ TELEMETRİ KONSOLU": "MCC-HOUSTON // FIDO FLIGHT TELEMETRY CONSOLE",
    "Monografi XII · Edward Tufte Veri-Mürekkep Maksimalizmi": "Monograph XII · Edward Tufte Data-Ink Maximalism",
    "Atelier & Fanzin Folyosu": "Atelier & Zine Folio",
    "SİNOPTİK BARA ŞEMASI // YEREL KAYNAK → AKTİF HESAP ŞALTERİ → İŞLENEN SOHBETLER → KÜMÜLATİF AKIŞ": "SYNOPTIC BUSBAR DIAGRAM // LOCAL SOURCE → ACTIVE ACCOUNT BREAKER → RUNNING SESSIONS → CUMULATIVE FLOW",
    "YEREL JSONL + SERVİS OKUMASI": "LOCAL JSONL + SERVICE READOUT",
    "YEREL SİSTEM TELEMETRİSİ": "LOCAL SYSTEM TELEMETRY",
    "STANDART: TR-STD // YEREL KAYIT OKUYUCU": "STANDARD: EN-STD // LOCAL LOG READER",
    "SERİ: TM-FIELD-04 // YEREL TELEMETRİ ENSTRÜMANI": "SERIES: TM-FIELD-04 // LOCAL TELEMETRY INSTRUMENT",

    // KPI headers & subtitles
    "Aktif İşlenen Sohbet": "Active Chats",
    "Aktif İşlenen Chat": "Active Chats",
    "Aktif İşlenen Oturum": "Active Sessions",
    "Aktif İşlenenler": "Active Sessions",
    "Aktif Sohbetler": "Active Chats",
    "Aktif Oturum": "Active Session",
    "Aktif Oturumlar": "Active Sessions",
    "Aktif Süreçler": "Active Processes",
    "Aktif Çalışanlar": "Active Workers",
    "Aktif İşlem": "Active Process",
    "Aktif Yük": "Active Load",
    "AKTİF YÜK:": "ACTIVE LOAD:",
    "AKTİF:": "ACTIVE:",
    "Etkin Oturumlar": "Active Sessions",
    "i. Etkin Oturumlar": "i. Active Sessions",
    "I. Aktif Oturum": "I. Active Sessions",
    "01 // AKTİF İŞLENEN SOHBET": "01 // ACTIVE CHATS",
    "01.A // AKTİF İŞLENEN SOHBET": "01.A // ACTIVE CHATS",
    "CH.01 // AKTİF İŞLENEN CHAT": "CH.01 // ACTIVE CHATS",
    "// AKTİF OTURUM": "// ACTIVE SESSIONS",
    "Aktif Bağlam": "Active Context",
    "Aktif Bağlam Yükü": "Active Context Load",
    "Aktif Sohbet Bağlamı": "Active Chat Context",
    "Aktif Chat Bağlamı (Context)": "Active Chat Context",
    "Anlık Aktif Bağlam": "Live Active Context",
    "Anlık Bağlam": "Current Context",
    "Anlık Bağlam (Context)": "Current Context",
    "Anlık Bağlam Yükü": "Current Context Load",
    "Anlık Bağlam Hacmi": "Current Context Volume",
    "Etkin Bağlam Yükü": "Active Context Load",
    "ii. Etkin Bağlam Yükü": "ii. Active Context Load",
    "II. Aktif Bağlam": "II. Active Context",
    "02 // AKTİF SOHBET BAĞLAMI": "02 // ACTIVE CONTEXT",
    "01.B // AKTİF BAĞLAM YÜKÜ": "01.B // ACTIVE CONTEXT",
    "CH.02 // AKTİF BAĞLAM (CTX)": "CH.02 // ACTIVE CONTEXT",
    "// ANLIK BAĞLAM YÜKÜ": "// LIVE CONTEXT LOAD",
    "Kümülatif Token": "Cumulative Tokens",
    "Kümülatif Token (7g)": "Cumulative Tokens (7d)",
    "Kümülatif Token (7G)": "Cumulative Tokens (7d)",
    "Kümülatif Token (7 Gün)": "Cumulative Tokens (7d)",
    "Kümülatif Token (Son 7 Gün)": "Cumulative Tokens (7d)",
    "Kümülatif Token (In / Cache / Out)": "Cumulative Tokens (In / Cache / Out)",
    "Kümülatif Token Akışı": "Cumulative Token Flow",
    "Kümülatif (7G)": "Cumulative (7d)",
    "Kümülatif (7g)": "Cumulative (7d)",
    "Kümülatif": "Cumulative",
    "Kümülatif Sarfiyat": "Cumulative Usage",
    "7 Günlük Sarfiyat": "7-Day Usage",
    "7G TOPLAM": "7D TOTAL",
    "24S TOPLAM": "24H TOTAL",
    "TÜM TOPLAM": "ALL TOTAL",
    "7G Kümülatif": "7d Cumulative",
    "7g Kümülatif": "7d Cumulative",
    "24S Kümülatif": "24h Cumulative",
    "24s Kümülatif": "24h Cumulative",
    "Dönem Hacmi (Son 7 Gün)": "Period Volume (Last 7d)",
    "iii. Kümülatif Token Hacmi": "iii. Cumulative Token Volume",
    "III. Kümülatif (7g)": "III. Cumulative (7d)",
    "03 // KÜMÜLATİF TOKEN (SON 7 GÜN)": "03 // CUMULATIVE TOKENS (7D)",
    "01.C // KÜMÜLATİF (SON 7 GÜN)": "01.C // CUMULATIVE (7D)",
    "CH.03 // KÜMÜLATİF (7 GÜN)": "CH.03 // CUMULATIVE (7D)",
    "Ortalama Cache İsabeti": "Average Cache Hit",
    "Ortalama Cache İsabet Oranı": "Average Cache Hit Rate",
    "Cache İsabet": "Cache Hit",
    "Cache İsabet Oranı": "Cache Hit Rate",
    "Önbellek İsabeti": "Cache Hit Rate",
    "Önbellek Verimi": "Cache Efficiency",
    "Önbellek & Pro 1× Bazı": "Cache & Pro 1× Base",
    "iv. Önbellek (Cache) İsabeti": "iv. Cache Hit Rate",
    "IV. Cache İsabeti": "IV. Cache Hit",
    "04 // ORTALAMA CACHE İSABETİ": "04 // AVG CACHE HIT",
    "01.D // ORTALAMA CACHE İSABETİ": "01.D // AVG CACHE HIT",
    "CH.04 // CACHE İSABET ORANI": "CH.04 // CACHE HIT RATE",
    "// ÖNBELLEK VERİMİ": "// CACHE EFFICIENCY",
    "Tekrarlanan bağlam kazanımı": "Repeated context reuse savings",
    "Tekrarlanan bağlam okuma verimliliği": "Repeated prompt cache efficiency",
    "Aktif oturumların kümülatif bağlamı": "Combined context of active sessions",
    "Aktif toplam: 0 token": "Active total: 0 tokens",
    "Kümülatif: 0 token": "Cumulative: 0 tokens",
    "Toplam: 0 token": "Total: 0 tokens",
    "KÜMÜLATİF: 0 TOKEN": "CUMULATIVE: 0 TOKENS",
    "Kümülatif: --": "Cumulative: --",
    "Toplam Token": "Total Tokens",
    "Toplam": "Total",
    "TOPLAM İZLENEN:": "TOTAL TRACKED:",

    // Table headers (all 70 variants across 01..19)
    "Durum": "Status",
    "Durum / Alarm": "Status / Alarm",
    "Sohbet & Son Aktivite": "Chat & Activity",
    "Sohbet / Son Aktivite": "Chat / Activity",
    "Sohbet // Son Aktivite": "Chat // Activity",
    "Süreç / Sohbet Başlığı": "Process / Chat Title",
    "Süreç / Sohbet Etiketi": "Process / Chat Tag",
    "Oturum Başlığı": "Session Title",
    "Oturum / İz": "Session / Trace",
    "Oturum & Kimlik": "Session & ID",
    "Oturum & Konu Başlığı": "Session & Topic",
    "Oturum Başlığı & Kimlik": "Session Title & ID",
    "Oturum ve Son Etkinlik": "Session & Activity",
    "İşlem / Sohbet": "Process / Chat",
    "Görev / Son Sinyal": "Task / Last Signal",
    "Alt Ajanlar": "Subagents",
    "Alt Ajan": "Subagent",
    "Alt Birimler": "Subunits",
    "Ajan Ağacı": "Agent Tree",
    "Hiyerarşi": "Hierarchy",
    "Model & Son Araç": "Model & Last Tool",
    "Model & Son Komut": "Model & Last Command",
    "Model & Araç": "Model & Tool",
    "Model ve Araç": "Model & Tool",
    "Model ve Son Araç": "Model & Last Tool",
    "Bağlam": "Context",
    "Bağlam (Menzil)": "Context (Range)",
    "Önbellek": "Cache",
    "Önb.": "Cache",
    "Önbellek (Cache)": "Cache Read",
    "Okunan Önb.": "Cache Read",
    "Okunan": "Cache Read",
    "Eğilim": "Trend",
    "Vektör": "Vector",
    "İz": "Trace",
    "Girdi": "Input",
    "Giriş": "Input",
    "Çıktı": "Output",
    "Çıktı (Output)": "Output",
    "Çıkış": "Output",
    "Saat": "Time",
    "Tur": "Turn",
    "Araç": "Tool",
    "Araçlar": "Tools",
    "Araç Çağrıları": "Tool Calls",
    "Çalışan Araçlar": "Tools Used",
    "Komut": "Command",
    "Telemetri": "Telemetry",

    // Status pills & phases & run states
    "Düşünüyor…": "Thinking…",
    "Düşünüyor...": "Thinking...",
    "Düşünüyor": "Thinking",
    "Araç çalışıyor…": "Tool running…",
    "Araç çalışıyor...": "Tool running...",
    "Araç çalışıyor": "Tool running",
    "Çalışıyor": "Running",
    "Çalışanlar": "Running",
    "Sadece Çalışanlar": "Running Only",
    "Beklemede": "Idle",
    "Bekleniyor": "Waiting",
    "Boşta": "Idle",
    "İptal": "Cancel",
    "Vazgeç": "Cancel",
    "Kapatıldı": "Closed",
    "Bağlı işçi aktif": "Linked worker active",
    "İşçi aktif": "Worker active",
    "Aktif": "Active",
    "Aktif Hesap": "Active Account",
    "Aktif Hat": "Active Line",
    "Aktif Formül": "Active Formula",
    "Aktif kayıt hesabı": "Active recording account",
    "AKTİF KAYIT BİRİMİ": "ACTIVE RECORDING UNIT",
    "[AKTİF]": "[ACTIVE]",
    "[ AKTİF ]": "[ ACTIVE ]",
    "[ PASİF ]": "[ IDLE ]",
    "*AKTİF*": "*ACTIVE*",
    "[AKTİF // KİLİTLİ]": "[ACTIVE // LOCKED]",
    "ŞALTER KAPALI (AKTİF)": "BREAKER CLOSED (ACTIVE)",
    "Kapalı Şalter / Çalışan Yük": "Closed Breaker / Active Load",
    "Açık Ayırıcı (Beklemede)": "Open Isolator (Standby)",
    "Enerjili Bara": "Energized Busbar",
    "Seçili": "Selected",
    "Pasif": "Inactive",
    "Aktif Yap": "Set Active",
    "Seç": "Select",
    "Devreye Al": "Engage",
    "[DEVREYE AL]": "[ENGAGE]",
    "ANA · Ana Sohbet (Kendi)": "MAIN · Main Chat (Self)",
    "Ana Sohbet (Kendi)": "Main Chat (Self)",
    "Ana Süreç": "Main Process",
    "Koordinatör": "Coordinator",
    "Swarm İşçisi": "Swarm Worker",
    "Swarm İşçi": "Swarm Worker",
    "Swarm birimi": "Swarm unit",
    "Swarm vektörü": "Swarm vector",
    "İşçi": "Worker",
    "Tekil Sohbet": "Standalone Chat",
    "Tekil Oturum": "Standalone Session",
    "Tekil Hat": "Single Line",
    "Tekil": "Standalone",
    "Müstakil": "Standalone",
    "bağlı swarm/alt ajan": "linked swarm/subagents",
    "Alt modül": "Submodule",
    "bilinmiyor": "unknown",
    "hazır": "ready",
    "sıfırlanıyor": "resetting",
    "şimdi": "just now",
    "az önce": "just now",

    // Account management, Plans, Quotas
    "+ Hesap Ekle": "+ Add Account",
    "+ Hesap": "+ Account",
    "+ Yeni Hesap Profili": "+ New Account Profile",
    "+ Yeni Profil Etiketi": "+ New Profile Label",
    "[+ FİDER / HESAP EKLE]": "[+ ADD FEEDER / ACCOUNT]",
    "[+ HESAP EKLE]": "[+ ADD ACCOUNT]",
    "Özel Limit": "Custom Limit",
    "Özel": "Custom",
    "Limit": "Limits",
    "✎ Limit": "✎ Limits",
    "Limitler": "Limits",
    "Limit Düzenle": "Edit Limits",
    "[LİMİT DÜZENLE]": "[EDIT LIMITS]",
    "[LİMİT]": "[LIMITS]",
    "Limit Ayarla": "Set Limits",
    "Dozaj Limitleri": "Dosage Limits",
    "Limitleri Uygula": "Apply Limits",
    "Özel Limitleri Uygula": "Apply Custom Limits",
    "Oluştur": "Create",
    "[OLUŞTUR]": "[CREATE]",
    "Etiketi Oluştur": "Create Label",
    "Ekle": "Add",
    "Kaydet": "Save",
    "[KAYDET]": "[SAVE]",
    "Güncelle": "Update",
    "Sil": "Delete",
    "Evet, Sil": "Yes, Delete",
    "Kaldır": "Remove",
    "Kapat": "Close",
    "✕ Kapat": "✕ Close",
    "Kapat [Esc]": "Close [Esc]",
    "KAPAT [ESC]": "CLOSE [ESC]",
    "KAPAT [X]": "CLOSE [X]",
    "[KAPAT X]": "[CLOSE X]",
    "[YAPRAĞI KAPAT X]": "[CLOSE SHEET X]",
    "[İPTAL]": "[CANCEL]",
    "Kilidi Aç / Kapat [ESC]": "Unlock / Close [ESC]",
    "Hesaplar": "Accounts",
    "Antigravity Hesapları": "Antigravity Accounts",
    "Codex Hesapları": "Codex Accounts",
    "Claude Hesapları": "Claude Accounts",
    "Hesap Kotaları": "Account Quotas",
    "Hesap Kotaları & Kalibrasyon": "Account Quotas & Calibration",
    "Hesap Kanalları": "Account Channels",
    "HESAP KANALLARI": "ACCOUNT CHANNELS",
    "Hesap Kota Takibi": "Account Quota Tracking",
    "Hesap Kota Matrisi": "Account Quota Matrix",
    "Hesap Formülasyon Etiketleri": "Account Formula Labels",
    "Hesap Profilleri ve Menzil-Çerçeveli (Range-Frame) Kota Dağılımı": "Account Profiles & Range-Frame Quota Distribution",
    "Çoklu Hesap Kota Plakaları (1–16) & Abonelik Katmanları": "Multi-Account Quota Plates (1–16) & Subscription Tiers",
    "[ Hesap Kota Yöneticisi ]": "[ Account Quota Manager ]",
    "Kota Rayı": "Quota Rail",
    "Kotalar": "Quotas",
    "KOTA MASASI //": "QUOTA DESK //",
    "FİDER ŞALTER PANOSU //": "FEEDER BREAKER PANEL //",
    "(5 SAATLİK & 7 GÜNLÜK PENCERE)": "(5-HOUR & 7-DAY WINDOWS)",
    "(5S & 7G YÜK KOTALARI)": "(5H & 7D LOAD QUOTAS)",
    "· 5 Saatlik & Haftalık)": "· 5-Hour & Weekly)",
    "· 5 Saatlik ve Haftalık Sicil": "· 5-Hour & Weekly Ledger",
    "· 5 Saatlik ve Haftalık)": "· 5-Hour & Weekly)",
    "· 5S & 7G PENCERESİ)": "· 5H & 7D WINDOW)",
    "Yeni Hesap:": "New Account:",
    "Yeni Hesap": "New Account",
    "Yeni Profil:": "New Profile:",
    "Yeni Hesap Profili:": "New Account Profile:",
    "Yeni Hesap Plakası:": "New Account Plate:",
    "Yeni Profil Formülü:": "New Profile Formula:",
    "Yeni Telemetri Kanalı:": "New Telemetry Channel:",
    "YENİ HESAP KAYDI:": "NEW ACCOUNT ENTRY:",
    "YENİ HESAP PROFİLİ:": "NEW ACCOUNT PROFILE:",
    "YENİ HAT TANIMI:": "NEW LINE DEFINITION:",
    "YENİ FİDER TANIMI >": "NEW FEEDER DEFINITION >",
    "YENİ_HESAP >": "NEW_ACCOUNT >",
    "Sürükleyip sıralayın": "Drag to reorder",
    "Sürükleyip sıralayın · İsme tıklayıp düzenleyin": "Drag to reorder · Click name to rename",
    "Sürükleyip sırala": "Drag to reorder",
    "Adı düzenle": "Rename",
    "Adı değiştir": "Rename",
    "İsmi düzenle": "Rename",
    "Adı düzenlemek için tıklayın": "Click to rename",
    "Adı düzenlemek için tıkla": "Click to rename",
    "Adı değiştirmek için tıklayın": "Click to rename",
    "İsmi değiştirmek için tıkla": "Click to rename",
    "Yeniden adlandırmak için tıklayın": "Click to rename",
    "Hesap adını değiştir": "Rename account",
    "Hesap adını düzenlemek için tıklayın": "Click to rename account",
    "Fider adını düzenle": "Rename feeder",
    "Çağrı adını düzenlemek için tıklayın": "Click to rename callsign",
    "Hesabı kaldır": "Remove account",
    "Hesabı sil": "Delete account",
    "Bu hesabı kaldır": "Remove this account",
    "Profili kaldır": "Remove profile",
    "Fideri kaldır": "Remove feeder",
    "Kanalı kaldır": "Remove channel",
    "Kaydı sil": "Delete record",
    "Bu kaydı sil": "Delete this record",
    "Gözlemi sil": "Delete observation",
    "Bu hesap silinsin mi?": "Delete this account?",
    "Bu hesap kaldırılsın mı?": "Remove this account?",
    "Bu hesap kaydı kaldırılsın mı?": "Remove this account record?",
    "Bu hesap profili kaldırılsın mı?": "Remove this account profile?",
    "Bu profil kaydı silinsin mi?": "Delete this profile record?",
    "Bu hat kaldırılsın mı?": "Remove this line?",
    "Aktif hesap silinsin mi?": "Delete active account?",
    "Aktif hesap kaldırılsın mı?": "Remove active account?",
    "Aktif hat kaldırılsın mı?": "Remove active line?",
    "Aktif kanal silinsin mi?": "Delete active channel?",
    "Aktif fider silinsin mi?": "Delete active feeder?",
    "Fider silinsin mi?": "Delete feeder?",
    "BU HESAP PROFİLİ SİLİNSİN Mİ?": "DELETE THIS ACCOUNT PROFILE?",
    "BU HESAP SİLİNSİN Mİ?": "DELETE THIS ACCOUNT?",
    "HESAP SİLİNSİN Mİ?": "DELETE ACCOUNT?",
    "En fazla 16 hesap eklenebilir": "Maximum 16 accounts allowed",
    "En fazla 16 fider hesabı eklenebilir": "Maximum 16 feeder accounts allowed",
    "En az 1 hesap kalmalıdır": "At least 1 account must remain",
    "Sıralama kaydedilemedi": "Failed to save order",
    "Hesap sırası kaydedilemedi": "Failed to save account order",
    "Fider sırası kaydedilemedi": "Failed to save feeder order",
    "Bu hesaba geçiş yapmak için tıklayın": "Click to switch to this account",
    "Abonelik planı": "Subscription plan",
    "Standart Google AI Pro temel planı (1×)": "Standard Google AI Pro base plan (1×)",
    "Google AI Pro temel planı (1×)": "Google AI Pro base plan (1×)",
    "Standart Pro plan (1× referans baz)": "Standard Pro plan (1× reference base)",
    "Ultra 5× planı (20 TB — Pro'nun 5 katı)": "Ultra 5× plan (20 TB — 5× Pro)",
    "Ultra 20× planı (30 TB — Pro'nun 20 katı)": "Ultra 20× plan (30 TB — 20× Pro)",
    "Google AI Ultra 5× planı": "Google AI Ultra 5× plan",
    "Google AI Ultra 20× planı": "Google AI Ultra 20× plan",
    "Manuel 5 saatlik ve 7 günlük limitleri düzenle": "Edit manual 5-hour and 7-day limits",
    "Manuel 5 saatlik ve 7 günlük token limiti": "Manual 5-hour and 7-day token limit",
    "Manuel tanımlı 5s ve 7g limitleri": "Manually defined 5h and 7d limits",

    // Time ranges & quota windows
    "24s": "24h",
    "24S": "24H",
    "24 Saat": "24 Hours",
    "Son 24 Saat": "Last 24h",
    "5s": "5h",
    "5S": "5H",
    "5S:": "5H:",
    "7G:": "7D:",
    "[5S]": "[5H]",
    "[7G]": "[7D]",
    "7g": "7d",
    "7G": "7D",
    "7 Gün": "7 Days",
    "Son 7 Gün": "Last 7d",
    "Haftalık (7g)": "Weekly (7d)",
    "Haftalık (7G)": "Weekly (7D)",
    "30g": "30d",
    "30G": "30D",
    "30 Gün": "30 Days",
    "Son 30 Gün": "Last 30d",
    "Tümü": "All",
    "Hepsi": "All",
    "Tüm Zamanlar": "All Time",
    "Tüm Zamanlar Sarfiyatı": "All-Time Usage",
    "Tüm Geçmiş": "All History",
    "Tüm Kayıtlar": "All Records",
    "Tüm Sohbetler": "All Chats",
    "Tüm Hatlar": "All Lines",
    "Dönem:": "Period:",
    "5 Saatlik": "5-Hour",
    "5 Saatlik Pencere": "5-Hour Window",
    "7 Günlük": "7-Day",
    "7 Günlük Pencere": "7-Day Window",
    "5s %": "5h %",
    "7g %": "7d %",
    "5s Kalan %": "5h Left %",
    "7g Kalan %": "7d Left %",
    "5s kalan %": "5h left %",
    "7g kalan %": "7d left %",
    "5S KALAN %": "5H LEFT %",
    "7G KALAN %": "7D LEFT %",
    "5s Sıfırla": "Reset 5h",
    "7g Sıfırla": "Reset 7d",
    "5s Sıfırla (%100)": "Reset 5h (100%)",
    "7g Sıfırla (%100)": "Reset 7d (100%)",
    "5s Yenilendi": "5h Reset",
    "7g Yenilendi": "7d Reset",
    "↺ 5s Yenilendi": "↺ 5h Reset",
    "↺ 7g Yenilendi": "↺ 7d Reset",
    "5s Yenilendi (%100)": "5h Reset (100%)",
    "7g Yenilendi (%100)": "7d Reset (100%)",
    "5s Penceresi Yenilendi": "5h Window Reset",
    "7g Penceresi Yenilendi": "7d Window Reset",
    "5 Saatlik Pencere Yenilendi (%100)": "5-Hour Window Reset (100%)",
    "7 Günlük Pencere Yenilendi (%100)": "7-Day Window Reset (100%)",
    "5S SIFIRLANDI (%100)": "5H RESET (100%)",
    "7G SIFIRLANDI (%100)": "7D RESET (100%)",
    "5S YENİLENDİ (%100)": "5H RESET (100%)",
    "7G YENİLENDİ (%100)": "7D RESET (100%)",
    "[5S=%100 SIFIRLA]": "[RESET 5H=100%]",
    "[7G=%100 SIFIRLA]": "[RESET 7D=100%]",
    "Pencere sıfırlama:": "Window reset:",

    // Calibration & OLS learning engine
    "Kota Kalibrasyonu": "Quota Calibration",
    "Kota Kalibrasyonu:": "Quota Calibration:",
    "Kota Kalibrasyonu & Öğrenme": "Quota Calibration & Learning",
    "Kota Gözlem Kalibrasyonu": "Quota Observation Calibration",
    "Kota Eşitleme": "Quota Sync",
    "Kota Eşitleme:": "Quota Sync:",
    "KOTA EŞİTLEME & SIFIRLAMA": "QUOTA SYNC & RESET",
    "Kalibrasyon": "Calibration",
    "Kalibrasyon:": "Calibration:",
    "KALİBRASYON >": "CALIBRATION >",
    "KALİBRASYON & OLS": "CALIBRATION & OLS",
    "KALİBRASYON FACEPLATE >": "CALIBRATION FACEPLATE >",
    "KALİBRASYON GİRİŞİ:": "CALIBRATION INPUT:",
    "Kalibrasyon & Gözlem Reçetesi": "Calibration & Observation Formula",
    "Kalibrasyon & OLS Gözlemi": "Calibration & OLS Observation",
    "Yüzde Kalibrasyonu:": "Percentage Calibration:",
    "Yüzde Gözlemi & Pencere Sıfırlama": "Percentage Observation & Window Reset",
    "Kalibre Et": "Calibrate",
    "[KALİBRE ET]": "[CALIBRATE]",
    "Eşitle": "Sync",
    "Kaydet & Kalibre Et": "Save & Calibrate",
    "Gözlemi Kaydet": "Save Observation",
    "Uygula": "Apply",
    "Öğrenilen Limitleri Uygula": "Apply Learned Limits",
    "Öğrenilen Bazı Uygula": "Apply Learned Base",
    "Öğrenileni Uygula": "Apply Learned",
    "Plan-Normalize OLS": "Plan-Normalized OLS",
    "Plan-Normalize OLS Tahmin Motoru": "Plan-Normalized OLS Estimator",
    "Plan-Normalize OLS Tahmin Denklemi": "Plan-Normalized OLS Regression Equation",
    "AI Pro (1×) Baz · Otomatik Ölçek (1× / 5× / 20×)": "AI Pro (1×) Base · Auto Scale (1× / 5× / 20×)",
    "AI Pro (1×) Baz · Otomatik Ölçek": "AI Pro (1×) Base · Auto Scale",
    "AI Pro (1×) Baz · 1×/5×/20×": "AI Pro (1×) Base · 1×/5×/20×",
    "AI PRO (1×) BAZ · OTO ÖLÇEK (1× / 5× / 20×)": "AI PRO (1×) BASE · AUTO SCALE (1× / 5× / 20×)",
    "AI PRO (1×) BAZ · OTOMATİK ÖLÇEK (1× / 5× / 20×)": "AI PRO (1×) BASE · AUTO SCALE (1× / 5× / 20×)",
    "AI PRO (1×) REFERANS BAZI": "AI PRO (1×) REFERENCE BASE",
    "AI Pro (1×) Temel Ölçek": "AI Pro (1×) Base Scale",
    "AI Pro (1×) Temel Ölçek · 1× / 5× / 20×": "AI Pro (1×) Base Scale · 1× / 5× / 20×",
    "REFERANS BAZ: AI PRO 1× (1× / 5× / 20× ÖLÇEK)": "REF BASE: AI PRO 1× (1× / 5× / 20× SCALE)",
    "[BAZ: AI PRO 1× · OTOMATİK ÖLÇEK 1×/5×/20×]": "[BASE: AI PRO 1× · AUTO SCALE 1×/5×/20×]",
    "[PRO 1× BAZ REGRESYON · OTOMATİK FİDER ÇARPANI 1×/5×/20×]": "[PRO 1× BASE REGRESSION · AUTO FEEDER MULTIPLIER 1×/5×/20×]",
    "Otomatik ağırlık modeli hazırlanıyor…": "Preparing auto weight model…",
    "Otomatik ağırlık modeli hazırlanıyor...": "Preparing auto weight model...",
    "Otomatik ağırlık regresyonu hazırlanıyor…": "Preparing weighted regression…",
    "Otomatik regresyon modeli hazırlanıyor...": "Preparing regression model...",
    "AI Pro (1×) referans modeli hazırlanıyor…": "Preparing AI Pro (1×) reference model…",
    "AI Pro (1x) baz modeli hazırlanıyor…": "Preparing AI Pro (1x) base model…",
    "OLS Pro 1× bazı hesaplanıyor…": "Computing OLS Pro 1× base…",
    "Model ağırlıkları hesaplanıyor…": "Computing model weights…",
    "Öğrenme modeli bekleniyor…": "Awaiting learning model…",
    "Pro 1× baz bekleniyor…": "Awaiting Pro 1× base…",
    "MODEL VERİSİ BEKLENİYOR…": "AWAITING MODEL DATA…",
    "⚡ AI Pro (1×) Baz · Otomatik Ölçek (1× / 5× / 20×)": "⚡ AI Pro (1×) Base · Auto Scale (1× / 5× / 20×)",
    "Henüz gözlem kaydı yok.": "No observations recorded yet.",
    "Henüz kayıtlı kalibrasyon gözlemi yok.": "No calibration observations yet.",
    "Henüz kayıtlı yüzde gözlemi yok.": "No percentage observations yet.",
    "Kayıtlı gözlem bulunmuyor.": "No recorded observations.",
    "Kayıtlı gözlem yok.": "No recorded observations.",
    "KAYITLI GÖZLEM YOK.": "NO RECORDED OBSERVATIONS.",
    "KAYITLI KALİBRASYON GÖZLEMİ YOK.": "NO CALIBRATION OBSERVATIONS.",
    "Seçili hesap için gözlenen gerçek kalan yüzde değerini girerek OLS modelini besleyiniz:": "Enter the observed remaining percentage for the selected account to train the OLS model:",

    // Connection modes, controls, toolbar
    "API + Disk (Canlı)": "API + Disk (Live)",
    "⚡ API + Disk (Canlı)": "⚡ API + Disk (Live)",
    "API + DİSK (CANLI)": "API + DISK (LIVE)",
    "API + DİSK // CANLI": "API + DISK // LIVE",
    "API + DİSK · CANLI": "API + DISK · LIVE",
    "API + Disk": "API + Disk",
    "API+DİSK": "API+DISK",
    "Disk Modu": "Disk Mode",
    "Disk Modu (Bağımsız)": "Disk Mode (Standalone)",
    "💾 Disk Modu (Bağımsız)": "💾 Disk Mode (Standalone)",
    "DİSK MODU · BAĞIMSIZ": "DISK MODE · STANDALONE",
    "DİSK MODU // YEREL": "DISK MODE // LOCAL",
    "DİSK TELEMETRİSİ": "DISK TELEMETRY",
    "MOD: API + DİSK": "MODE: API + DISK",
    "MOD: SADECE DİSK": "MODE: DISK ONLY",
    "MOD: ÇEVRİMDIŞI DEMO": "MODE: OFFLINE DEMO",
    "MOD: --": "MODE: --",
    "KAYNAK: API + DİSK": "SOURCE: API + DISK",
    "KAYNAK: DİSK MODU": "SOURCE: DISK MODE",
    "KAYNAK: DEMO VERİSİ": "SOURCE: DEMO DATA",
    "KAYNAK: BAĞLANIYOR": "SOURCE: CONNECTING",
    "KAYNAK HATTI": "SOURCE LINE",
    "VERİ: API + DİSK": "DATA: API + DISK",
    "VERİ: SADECE DİSK": "DATA: DISK ONLY",
    "VERİ: ÇEVRİMDIŞI DEMO": "DATA: OFFLINE DEMO",
    "VERİ: --": "DATA: --",
    "VERİ AKIŞI": "DATA STREAM",
    "Canlı Akış": "Live Stream",
    "CANLI AKIŞ": "LIVE STREAM",
    "CANLI VERİ": "LIVE DATA",
    "CANLI": "LIVE",
    "AKIŞ: CANLI": "STREAM: LIVE",
    "TELEMETRİ: DEVREDE": "TELEMETRY: ONLINE",
    "TELEMETRİ GO": "TELEMETRY GO",
    "Bağlanıyor…": "Connecting…",
    "Bağlanıyor": "Connecting",
    "Başlatılıyor": "Initializing",
    "Bağlantı Bekleniyor": "Waiting for Connection",
    "Yeniden bağlanıyor…": "Reconnecting…",
    "YENİDEN BAĞLANIYOR": "RECONNECTING",
    "SİNYAL ARANIYOR": "ACQUIRING SIGNAL",
    "HAT BEKLENİYOR": "WAITING FOR LINE",
    "Akış Bekleniyor": "Awaiting Stream",
    "Duraklat": "Pause",
    "Devam Et": "Resume",
    "Sürdür": "Resume",
    "⏸ Duraklat": "⏸ Pause",
    "[DURAKLAT]": "[PAUSE]",
    "Akışı Duraklat": "Pause Stream",
    "[AKIŞ DURAKLAT]": "[PAUSE STREAM]",
    "Akışı Sürdür": "Resume Stream",
    "[AKIŞ DEVAM]": "[RESUME STREAM]",
    "Duraklatıldı": "Paused",
    "Akış Duraklatıldı": "Stream Paused",
    "Yenile": "Refresh",
    "↻ Yenile": "↻ Refresh",
    "[YENİLE]": "[REFRESH]",
    "[TARAMA TETİKLE]": "[TRIGGER SCAN]",
    "Çevrimdışı Önizleme": "Offline Preview",
    "Çevrimdışı Önizleme Verisi": "Offline Preview Data",
    "Çevrimdışı Örnek": "Offline Sample",
    "Çevrimdışı Örnek Veri": "Offline Sample Data",
    "Çevrimdışı": "Offline",
    "Örnek Veri (Çevrimdışı)": "Sample Data (Offline)",
    "Örnek Veri · Çevrimdışı": "Sample Data · Offline",
    "Örnek Veri": "Sample Data",
    "Örnek Mod": "Sample Mode",
    "Önizleme Modu": "Preview Mode",
    "Demo Verisi": "Demo Data",
    "DEMO SİMÜLASYON": "DEMO SIMULATION",
    "SİMÜLASYON: DEMO": "SIMULATION: DEMO",
    "SİMÜLASYON · ÇEVRİMDIŞI": "SIMULATION · OFFLINE",
    "ÇEVRİMDIŞI DEMO": "OFFLINE DEMO",
    "DOSYA KİPİ (file://)": "FILE MODE (file://)",
    "Arka uç sunucusuna ulaşılamadığı için çevrimdışı örnek telemetri gösteriliyor": "Backend unreachable; showing offline sample telemetry",

    // Filters & context ceiling
    "Bağlam >100K": "Context >100K",
    "Yüksek Bağlam (>100K)": "High Context (>100K)",
    "Süzgeç:": "Filter:",
    "Ara": "Search",
    "ARA >": "SEARCH >",
    "ETİKET ARA": "SEARCH TAG",
    "Otomatik": "Auto",
    "Tavan:": "Cap:",
    "Tavan: Otomatik": "Cap: Auto",
    "Tavan: Oto": "Cap: Auto",
    "Tavan: Oto (Model)": "Cap: Auto (Model)",
    "Tavan: 200K": "Cap: 200K",
    "Tavan: 256K": "Cap: 256K",
    "Tavan: 512K": "Cap: 512K",
    "Tavan: 1M": "Cap: 1M",
    "Ref. Bağlam: Oto": "Ref. Context: Auto",
    "Ref. Bağlam: Oto (Model)": "Ref. Context: Auto (Model)",
    "Ref. Bağlam: 200K": "Ref. Context: 200K",
    "Ref. Bağlam: 512K": "Ref. Context: 512K",
    "Ref. Bağlam: 1M": "Ref. Context: 1M",
    "Ref. Tavan: Oto (Model)": "Ref. Cap: Auto (Model)",
    "Ref. Tavan: 200K": "Ref. Cap: 200K",
    "Ref. Tavan: 512K": "Ref. Cap: 512K",
    "Ref. Tavan: 1M": "Ref. Cap: 1M",
    "SETPOINT: OTO (MODEL)": "SETPOINT: AUTO (MODEL)",
    "SETPOINT: 200K": "SETPOINT: 200K",
    "SETPOINT: 512K": "SETPOINT: 512K",
    "SETPOINT: 1M": "SETPOINT: 1M",
    "Tema: Koyu": "Theme: Dark",
    "Tema: Açık": "Theme: Light",
    "Daralt": "Collapse",
    "Genişlet": "Expand",
    "Gizle": "Hide",
    "MATRİSİ DARALT": "COLLAPSE MATRIX",
    "MATRİSİ AÇ": "EXPAND MATRIX",
    "Paftayı Daralt": "Collapse Sheet",
    "Paftayı Aç": "Expand Sheet",
    "[GÖRÜNÜM: 2×2 TÜMÜ]": "[VIEW: 2×2 ALL]",
    "[GÖRÜNÜM: AKTİF ODAK]": "[VIEW: ACTIVE FOCUS]",
    "Genel Bakış & Sohbetler": "Overview & Chats",
    "Tüm Kotalar & Kalibrasyon →": "All Quotas & Calibration →",
    "İlk Oturuma Kilitlen": "Lock First Session",

    // Section headers & tabs
    "Özet": "Summary",
    "Anlık Özet": "Live Summary",
    "Anlık Nicel Özet ve Kelime-Boyu Eğilimler": "Live Quantitative Summary & Word-Scale Trends",
    "Sohbet Telemetrisi": "Chat Telemetry",
    "Sohbet & Alt Ajan Telemetrisi": "Chat & Subagent Telemetry",
    "Ana Sohbetler ve Bağlı Swarm / Alt Ajan Ağaçları": "Main Chats & Linked Swarm / Subagent Trees",
    "Ana sohbetler, bağlı swarm işçileri ve alt ajan kümülatif dökümü": "Main chats, linked swarm workers & cumulative subagent breakdown",
    "Oturumlar ve Alt Ajan Ağaçları": "Sessions & Subagent Trees",
    "Süreç, Swarm ve Alt Ajan Sicil Cetveli": "Process, Swarm & Subagent Ledger",
    "OTURUM, SWARM VE ALT AJAN DİZİNİ": "SESSION, SWARM & SUBAGENT INDEX",
    "Tablo I — Oturum, Swarm ve Alt Ajan Telemetri Sicili": "Table I — Session, Swarm & Subagent Telemetry Ledger",
    "Oturum Kütüğü ve Kenetlenmiş Dalga Formu Okuyucusu": "Session Log & Docked Waveform Reader",
    "BÖLÜM 01": "SECTION 01",
    "BÖLÜM 02": "SECTION 02",
    "BÖLÜM 03": "SECTION 03",
    "BÖLÜM I // ORANLAR": "SECTION I // METRICS",
    "BÖLÜM II // HANKO KOTA ŞERİDİ": "SECTION II // HANKO QUOTA STRIP",
    "BÖLÜM III // OTURUM SİCİLİ": "SECTION III // SESSION LEDGER",
    "BÖLÜM A // ÇOK KANALLI KOTA ŞERİDİ": "SECTION A // MULTI-CHANNEL QUOTA STRIP",
    "BÖLÜM B // GÖREV GÜNLÜĞÜ VE ALT AJAN VEKTÖRLERİ": "SECTION B // MISSION LOG & SUBAGENT VECTORS",
    "01 / KOTA DEFTERİ": "01 / QUOTA LEDGER",
    "02 / TELEMETRİ CETVELİ": "02 / TELEMETRY TABLE",
    "I · Oranlar": "I · Metrics",
    "II · Hanko Kotalar": "II · Hanko Quotas",
    "III · Oturum Sicili": "III · Session Ledger",
    "MOD-01 // ÖZET": "MOD-01 // SUMMARY",
    "MOD-02 // KOTA BANKASI": "MOD-02 // QUOTA BANK",
    "MOD-03 // TELEMETRİ AKIŞI": "MOD-03 // TELEMETRY STREAM",
    "MOD-04 // TUR İNCELEME KASETİ": "MOD-04 // TURN INSPECTOR DECK",
    "[ Telemetri Özeti ]": "[ Telemetry Summary ]",
    "[ Süreç & Sohbet Listesi ]": "[ Process & Chat List ]",
    "[1] Özet": "[1] Summary",
    "[2] Kotalar": "[2] Quotas",
    "[3] Tur Denetçisi": "[3] Turn Inspector",
    "SİSTEM TELEMETRİ KATSAYILARI": "SYSTEM TELEMETRY COEFFICIENTS",
    "Veri-Mürekkep Oranı ve Aykırı Nokta Kuralı": "Data-Ink Ratio & Outlier Rule",
    "Verim": "Efficiency",

    // Drawer / Inspector / Empty states (all 14 variants!)
    "Denetçi": "Inspector",
    "Tur Denetçisi": "Turn Inspector",
    "TUR DENETÇİSİ": "TURN INSPECTOR",
    "[ANA]": "[MAIN]",
    "Sohbet Detayı": "Chat Details",
    "Oturum Detayı": "Session Details",
    "SOHBET OKUMA YAPRAĞI": "CHAT READING SHEET",
    "OTURUM AYRINTI YAPRAĞI": "SESSION DETAIL SHEET",
    "OTURUM TEKNİK FİŞİ": "SESSION TECHNICAL SHEET",
    "SÜREÇ DENETİM FACEPLATE": "PROCESS INSPECTOR FACEPLATE",
    "TEKNİK İNCELEME FÖYÜ // OTURUM DÖKÜMÜ": "TECHNICAL INSPECTION SHEET // SESSION LOG",
    "Ek Levha · Oturum Tur Muhasebesi": "Plate · Session Turn Ledger",
    "DALGA FORMU OKUYUCU [BEKLEMEDE]": "WAVEFORM READER [STANDBY]",
    "KENETLENMİŞ OSİLOSKOP // TUR DALGA FORMU OKUYUCUSU": "DOCKED OSCILLOSCOPE // TURN WAVEFORM READER",
    "FIDO VEKTÖR ZARFI // BAĞLAM YÖRÜNGESİ": "FIDO VECTOR ENVELOPE // CONTEXT TRAJECTORY",
    "Osiloskop: Bağlam Büyümesi": "Oscilloscope: Context Growth",
    "[ Tur Denetçisi ] — İncelemek için bir süreç seçin": "[ Turn Inspector ] — Select a process to inspect",
    "Bir oturum seçin": "Select a session",
    "Sohbet seçilmedi": "No chat selected",
    "Oturum seçilmedi": "No session selected",
    "SÜREÇ SEÇİLMEDİ": "NO PROCESS SELECTED",
    "Bireysel Oturum Ölçümleri": "Individual Session Metrics",
    "Bireysel Telemetri": "Individual Telemetry",
    "Bireysel Yazmaçlar": "Individual Registers",
    "Bağlam Penceresi Doluluğu": "Context Window Occupancy",
    "Bağlam Penceresi Dağılımı": "Context Window Allocation",
    "Bağlam Penceresi Kesiti": "Context Window Cross-Section",
    "BAĞLAM BELLEK HARİTASI": "CONTEXT MEMORY MAP",
    "BAĞLAM TAHLİLİ": "CONTEXT BREAKDOWN",
    "Bağlam Büyümesi": "Context Growth",
    "Tur Bazlı Bağlam Büyümesi": "Turn-by-Turn Context Growth",
    "Tur Bazlı Bağlam Büyümesi (Context Tokens)": "Turn-by-Turn Context Growth (Context Tokens)",
    "TUR BAZLI BAĞLAM BÜYÜME ŞEMASI": "TURN-BY-TURN CONTEXT GROWTH CHART",
    "TUR BAZLI BAĞLAM KAYITÇISI": "TURN-BY-TURN CONTEXT RECORDER",
    "Tur Bazlı Bağlam Dalga Formu": "Turn-by-Turn Context Waveform",
    "DALGA FORMU (BAĞLAM)": "WAVEFORM (CONTEXT)",
    "Tur Bazlı Bağlam Eğrisi": "Turn-by-Turn Context Curve",
    "Tur Bazlı Bağlam Kesit Eğrisi": "Turn-by-Turn Context Profile",
    "Tur Bazlı Bağlam İlerlemesi": "Turn-by-Turn Context Progression",
    "Geometrik Tur Bağlam Eğrisi": "Geometric Turn Context Curve",
    "Şekil 1. Menzil-Çerçeveli (Range-Frame) Tur Bazlı Bağlam Büyümesi": "Figure 1. Range-Frame Turn-by-Turn Context Growth",
    "I. OTURUM ÖZETİ & BAĞLAM DAĞILIMI": "I. SESSION SUMMARY & CONTEXT SPLIT",
    "II. TUR BAZLI BAĞLAM BÜYÜMESİ": "II. TURN-BY-TURN CONTEXT GROWTH",
    "III. MODEL TURLARI (TOKEN DÖKÜMÜ)": "III. MODEL TURNS (TOKEN BREAKDOWN)",
    "Model Turları & Araç Çağrıları": "Model Turns & Tool Calls",
    "Model Turları Dökümü": "Model Turns Breakdown",
    "MODEL TURLARI TELEMETRİ DÖKÜMÜ": "MODEL TURNS TELEMETRY LOG",
    "MODEL TURLARI TOKEN CETVELİ": "MODEL TURNS TOKEN LEDGER",
    "Son Model Turları (Token Dökümü)": "Recent Model Turns (Token Breakdown)",
    "Son Model Turları (Token Muhasebesi)": "Recent Model Turns (Token Ledger)",
    "Son Model Turları (Kayıtçı Dökümü)": "Recent Model Turns (Recorder Log)",
    "Son Model Turları Muhasebesi": "Recent Model Turns Ledger",
    "Tablo II. Model Turları ve Araç Çağrıları Dökümü": "Table II. Model Turns & Tool Calls Log",
    "Tur Bazlı Telemetri Dökümü": "Turn-by-Turn Telemetry Log",
    "TUR DÖKÜMÜ": "TURN LOG",
    "SON 40 TUR": "LAST 40 TURNS",
    "Talimat: —": "Instructions: —",
    "Sohbet: —": "Chat: —",
    "Boş: —": "Free: —",
    "Son güncelleme: —": "Last update: —",
    "Son güncelleme: -": "Last update: -",
    "Son eşitleme: —": "Last sync: —",
    "SON SENKRON: —": "LAST SYNC: —",
    "SON SENKRON: --:--:--": "LAST SYNC: --:--:--",
    "Son senkron: --:--:--": "Last sync: --:--:--",
    "Yükleniyor…": "Loading…",
    "Yükleniyor...": "Loading...",
    "Okunuyor…": "Reading…",
    "Okunuyor...": "Reading...",
    "Veriler yükleniyor…": "Loading data…",
    "Veriler okunuyor…": "Reading data…",
    "Telemetri verileri yükleniyor…": "Loading telemetry data…",
    "Telemetri verileri okunuyor…": "Reading telemetry data…",
    "Telemetri verisi yükleniyor…": "Loading telemetry data…",
    "Telemetri kayıtları okunuyor…": "Reading telemetry logs…",
    "Telemetri sicili yükleniyor…": "Loading telemetry ledger…",
    "Telemetri izleri yükleniyor…": "Loading telemetry traces…",
    "Telemetri okunuyor...": "Reading telemetry...",
    "SCADA TELEMETRİ VERİSİ OKUNUYOR...": "READING SCADA TELEMETRY DATA...",
    "DİSK TELEMETRİ HATTI TARANIYOR...": "SCANNING DISK TELEMETRY LINE...",
    "Disk telemetri kayıtları taranıyor...": "Scanning disk telemetry logs...",
    "DİSK TELEMETRİSİ TARANIYOR...": "SCANNING DISK TELEMETRY...",
    "DİSK KAYITLARI OKUNUYOR...": "READING DISK LOGS...",
    "Kayıt defteri okunuyor…": "Reading ledger…",
    "Muhasebe sicili okunuyor…": "Reading accounting ledger…",
    "FIDO görev kütüğü taranıyor…": "Scanning FIDO mission log…",
    "E-kağıt telemetri sayfası hazırlanıyor...": "Preparing e-paper telemetry sheet...",
    "Sohbetler yükleniyor…": "Loading chats…",
    "Oturumlar yükleniyor…": "Loading sessions…",
    "Oturum sicili yükleniyor…": "Loading session ledger…",
    "Süreç tablosu yükleniyor…": "Loading process table…",
    "Tüm geçmiş sohbetler diskten yükleniyor… (ilk seferde birkaç saniye sürebilir)": "Loading full chat history from disk… (first load may take a few seconds)",
    "Tüm geçmiş oturumlar diskten okunuyor…": "Reading all historical sessions from disk…",
    "Tüm geçmiş görev kayıtları diskten okunuyor…": "Reading all historical mission logs from disk…",
    "Seçilen filtreye uygun sohbet bulunamadı.": "No chats match the selected filter.",
    "Seçilen filtreye uygun oturum bulunamadı.": "No sessions match the selected filter.",
    "SEÇİLEN FİLTREYE UYGUN SÜREÇ / SOHBET KAYDI BULUNAMADI.": "NO PROCESS / CHAT RECORDS MATCH THE SELECTED FILTER.",
    "Tur kaydı yok": "No turn records",
    "Tur kaydı yok.": "No turn records.",
    "Tur kaydı bulunmuyor.": "No turn records found.",
    "Model turu kaydı yok": "No model turns recorded",
    "Henüz model turu kaydı yok": "No model turns recorded yet",
    "MODEL TURU KAYDI YOK": "NO MODEL TURNS RECORDED",
    "Kayıt yok": "No records",
    "Veri yok": "No data",
    "Log bulunamadı": "Log not found",
    "Bu sohbet için yerel transcript.jsonl bulunamadı.": "Local transcript.jsonl not found for this chat.",
    "Bu oturum için yerel transcript.jsonl bulunamadı.": "Local transcript.jsonl not found for this session.",
    "Yerel transcript.jsonl bulunamadı.": "Local transcript.jsonl not found.",
    "İncelemek için tablodan bir sohbet veya alt ajan seçin": "Select a chat or subagent row to inspect",
    "Tur dökümü görüntülemek için bir satıra tıklayın.": "Click a row to view its turn breakdown.",
    "Tur dökümü için tablodan bir satıra tıklayın.": "Click a table row for turn breakdown.",
    "Tur dökümünü incelemek için bir satıra tıklayın.": "Click a row to inspect turn breakdown.",
    "Kesit analizi için cetvelden bir oturum veya alt ajan seçin": "Select a session or subagent from the ledger to inspect",
    "Alt ajanı bulunan ana oturumlara tıklayarak bireysel kırılımı açabilirsiniz.": "Click parent sessions with subagents to expand individual breakdowns.",
    "Alt ajanı olan satırlara tıklayarak bireysel kırılımı açabilir, alt satırlardan tur dökümünü inceleyebilirsiniz.": "Click rows with subagents to expand breakdowns, then click child rows to inspect turns.",
    "Alt ajanı olan satırlara tıklayarak hiyerarşiyi açın; tekil/alt satırlara tıklayarak dalga formuna kilitlenin.": "Click rows with subagents to expand hierarchy; click any single/child row to lock waveform.",
    "— Yukarıdaki görev kütüğünden bir oturum veya alt ajan seçerek tur bazlı vektör dalga formunu kenetleyin.": "— Select a session or subagent from the mission log above to lock the turn waveform.",
    "— Yukarıdaki baradan veya fider kartından kesiciyi kapatarak aktif hesabı değiştirin": "— Close a breaker on the busbar or feeder bay above to switch the active account",
    "— Yeni Gemini turları seçili [AKTİF] hesaba yazılır (Claude hariç)": "— New Gemini turns are billed to the selected [ACTIVE] account (Claude excluded)",
    "— Sekmeden aktif hesap seçin veya 2×2 e-kağıt ızgarasında tüm pencereleri karşılaştırın": "— Pick active account from tabs or compare all windows in the 2×2 e-paper grid",
    "Yüksek Yük (≥%65)": "High Load (≥65%)",

    // Claude Code provider & 3-way cross-runs
    "Claude Hesapları": "Claude Accounts",
    "Claude Oturumları": "Claude Sessions",
    "Henüz Claude Code oturumu yok": "No Claude Code sessions yet",
    "Claude planı": "Claude plan",
    "Claude 5s Kalan": "Claude 5h Remaining",
    "Claude 7g Kalan": "Claude 7d Remaining",
    "5s ağırlıklı limit": "5h weighted limit",
    "7g ağırlıklı limit": "7d weighted limit",
    "Tahmin (Kalibre Et)": "Est. (Calibrate)",
    "Kalibre · Öğr.": "Calib. · Learned",
    "Özel Bütçe": "Custom Budget",
    "Öğrenilen Limit": "Learned Limit",
    "Öğr. Limit": "Learned",
    "Ağırlıklı": "Weighted",
    "ağırl.": "wgt",
    "brüt": "raw",
    "Maliyet": "Cost",
    "Tepe": "Peak",
    // Lookup ignores case, so a lone "tur" stays with the existing "Tur" entry (KEY_DICT has the plural).
    "istem": "prompts",
    "Sıfırlanma (dk)": "Reset in (min)",
    "ör. 180": "e.g. 180",
    "%100 Yenilendi": "100% Reset",
    "Yenilendi": "Reset",
    "Oto-Sıkıştırma": "Auto-Compaction",
    "Oto-Sıkıştırma (model-calls)": "Auto-Compaction (model-calls)",
    "Maliyet ağırlıklı tahmin. Gerçek kalan % değerini Kalibre ile girene kadar plan varsayılanı kullanılır.": "Cost-weighted estimate. Uses the plan default until you enter the actual remaining % through Calibrate.",
    "Belirlediğiniz ağırlıklı token bütçesinden hesaplandı": "Calculated from the weighted token budget you set",
    "Uyarı eşiği (%)": "Warning threshold (%)",
    "Kalibre": "Calibrate",
    "Not (isteğe bağlı)": "Note (optional)",
    "Son gözlemler": "Recent observations",
    "Girdiğiniz son kalan % değerine göre hesaplandı": "Calculated from your latest remaining % entry",
    "Yerel kayıttaki gerçek limit verisi": "Actual limit data from local logs",
    "Cache Okuma": "Cache Read",
    "Cache Yazma": "Cache Write",
    "Alt ajan turu (sidechain)": "Subagent turn (sidechain)",
    "Claude Alt Ajanı": "Claude Subagent",
    "↳ Claude Alt Ajanı": "↳ Claude Subagent",
    "Cross Çalışmalar (AG ↔ Codex ↔ Claude)": "Cross-Provider Runs (AG ↔ Codex ↔ Claude)",
    "Cross Çalışmalar (AG ↔ Claude)": "Cross-Provider Runs (AG ↔ Claude)",
    "İş Bölümü Dengesi (AG ↔ Codex ↔ Claude)": "Workload Split Balance (AG ↔ Codex ↔ Claude)",

    // Autostart & theme switcher
    "Otomatik Başlat": "Launch at Login",
    "Sistem açılışında açık": "Enabled at login",
    "Sistem açılışında kapalı": "Disabled at login",
    "Yerel sunucu gerekir": "Local server required",
    "Kaydediliyor…": "Saving…",
    "Kaydedilemedi": "Save failed",
    "Bağlantı hatası": "Connection error",

    // Placeholders, titles, aria-labels
    "Başlık, ID, model veya araç ara…": "Search title, ID, model or tool…",
    "Başlık, ID, model veya araç ara...": "Search title, ID, model or tool...",
    "Başlık, ID, model veya tool ara…": "Search title, ID, model or tool…",
    "Başlık, ID, model, araç...": "Search title, ID, model, tool...",
    "Başlık, kimlik, model, araç ara…": "Search title, ID, model, tool…",
    "BAŞLIK / ID / MODEL / ARAÇ ARA…": "SEARCH TITLE / ID / MODEL / TOOL…",
    "Oturum, ID, model veya araç ara…": "Search session, ID, model or tool…",
    "Oturum, ID, model, araç ara…": "Search session, ID, model, tool…",
    "Sohbet, ID, model, araç…": "Search chat, ID, model, tool…",
    "Sohbet, ID, model, araç...": "Search chat, ID, model, tool...",
    "Süreç, UUID, model, araç…": "Search process, UUID, model, tool…",
    "Çağrı kodu, başlık, model, araç…": "Search callsign, title, model, tool…",
    "Hesap adı (opsiyonel)": "Account name (optional)",
    "HESAP ADI (OPSİYONEL)": "ACCOUNT NAME (OPTIONAL)",
    "Hesap adı (isteğe bağlı)": "Account name (optional)",
    "Hesap adı (boş bırakılırsa otomatik)": "Account name (auto if empty)",
    "Hesap profil adı…": "Account profile name…",
    "Hesap adı (ör. Araştırma)": "Account name (e.g. Research)",
    "Hesap adı (ör. Atölye 2)": "Account name (e.g. Studio 2)",
    "Profil adı (ör. Atölye Ultra)": "Profile name (e.g. Studio Ultra)",
    "Fider / Hesap adı": "Feeder / Account name",
    "Kanal / hesap adı": "Channel / account name",
    "Örn: 45M veya 45000000": "e.g. 45M or 45000000",
    "Örn: 360M veya 360000000": "e.g. 360M or 360000000",
    "5 saatlik kalan yüzde": "5-hour remaining percentage",
    "7 günlük kalan yüzde": "7-day remaining percentage",
    "5 saatlik kotayı %100 yap": "Reset 5-hour quota to 100%",
    "7 günlük kotayı %100 yap": "Reset 7-day quota to 100%",
    "Seçili hesabın 5 saatlik kotası yenilendiyse %100 yap (geçmiş öğrenme korunur)": "Mark 5h quota refreshed to 100% (past observations preserved)",
    "Seçili hesabın 7 günlük kotası yenilendiyse %100 yap (geçmiş öğrenme korunur)": "Mark 7d quota refreshed to 100% (past observations preserved)",
    "Girilen kalan yüzdeleri kaydet ve modeli arka planda güncelle": "Save entered remaining % and update OLS model",
    "Keşfedilen AI Pro (1×) baz limitlerini uygula": "Apply learned AI Pro (1×) base limits",
    "Keşfedilen AI Pro (1×) temel limitlerini özel olmayan tüm hesaplara uygula": "Apply learned AI Pro (1×) base limits to all non-custom accounts",
    "Öğrenilen limitler AI Pro (1×) tabanına normalize edilir ve her hesabın seçili planına göre (1× / 5× / 20×) otomatik ölçeklenir.": "Learned limits normalize to AI Pro (1×) base and auto-scale per account plan (1× / 5× / 20×).",
    "Kalibre edilecek hesap": "Account to calibrate",
    "Kalibre edilecek hesabı seç": "Select account to calibrate",
    "Kalibre edilecek fider hesabı": "Feeder account to calibrate",
    "Kalibrasyon hesabı": "Calibration account",
    "Güncellenecek hesap": "Account to update",
    "Güncellenecek hesabı seç": "Select account to update",
    "Bağlam referans limiti": "Reference context limit",
    "Bağlam referans kapasitesi": "Reference context capacity",
    "Bağlam referans tavanı": "Reference context ceiling",
    "Bağlam çubuğu referans limiti": "Context bar reference limit",
    "Referans bağlam tavanı": "Reference context ceiling",
    "Referans Bağlam": "Reference Context",
    "Bağlam Tavanı": "Context Ceiling",
    "Canlı akışı duraklat/devam ettir (P)": "Pause/resume live stream (P)",
    "Canlı güncellemeyi duraklat/devam ettir": "Pause/resume live updates",
    "Şimdi yenile": "Refresh now",
    "Şimdi yenile (R)": "Refresh now (R)",
    "Veriyi yenile ve E-Mürekkep tam sayfa tazeleme darbesi uygula": "Refresh data with E-Ink full-page flash",
    "Kota yan rayını aç/kapat (B)": "Toggle quota sidebar (B)",
    "Yeni hesap profili ekle": "Add new account profile",
    "Yeni hesap fideri ekle": "Add new account feeder",
    "Veri kaynağı kipi": "Data source mode",
    "Zaman aralığı": "Time range",
    "Durum filtresi": "Status filter",
    "Sohbet filtresi": "Chat filter",
    "Sohbet ara": "Search chats",
    "Süreç ara": "Search processes",
    "Plan seçimi": "Plan selection",
    "Yeni hesap adı": "New account name",
    "Yeni hesap planı": "New account plan",
    "Yeni hesap abonelik planı": "New account subscription plan",
    "Aktif hesabı hızlı değiştir": "Quick-switch active account",
    "Açık / Koyu masaüstü görünümü": "Light / Dark desktop appearance",
    "Alt ajanları aç veya kapat": "Expand or collapse subagents",
    "Alt ajanları aç/kapat": "Expand/collapse subagents",
    "Alt süreç ağacını aç veya kapat": "Expand or collapse subagent tree",
    "Son 24 saat içinde aktif olan tüm sohbetler": "All conversations active in the last 24 hours",
    "Son 7 gün içindeki tüm sohbetler (kota penceresiyle uyumlu)": "All conversations in the last 7 days (matches quota window)",
    "Tüm geçmiş sohbetler (7 günden eskiler ilk tıklamada diskten yüklenir)": "All historical conversations (older than 7d load from disk on first click)",
    "Kümülatif toplam": "Cumulative total",
    "Aktif hesap 5 saatlik kalan kota batarya göstergesi": "Active account 5-hour remaining quota battery gauge",
    "Görev Geçen Süre (Mission Elapsed Time)": "Mission Elapsed Time (MET)",
    "Pencereyi daralt/genişlet": "Collapse/expand window",
    "Pencereyi gizle": "Hide window",
    "Hesap Kota Yöneticisi penceresini göster/gizle": "Show/hide Account Quota Manager window",
    "Telemetri Özeti penceresini göster/küçült": "Show/minimize Telemetry Summary window",
    "Tur Denetçisi penceresini aç/kapat": "Toggle Turn Inspector window",
    "Tur Denetçisi penceresini kapat": "Close Turn Inspector window",
    "Tur Denetçisini daralt/genişlet": "Collapse/expand Turn Inspector",

    // drafts/index.html gallery
    "Taslaklar": "Drafts",
    "Ana Panel": "Main Dashboard",
    "Tekli Önizleme": "Single Preview",
    "Yan Yana (2'li)": "Side by Side (2×)",
    "Sol Panel": "Left Panel",
    "Sağ Panel": "Right Panel",
    "Üst Çubuğu Gizle": "Hide Top Bar",
    "Üst Çubuğu Göster [H]": "Show Top Bar [H]",
    "Tam Ekran ↗": "Fullscreen ↗",
    "Yeni Sekmede Aç ↗": "Open in New Tab ↗",
    "Yeni Sekmede Tam Ekran Aç ↗": "Open Fullscreen in New Tab ↗",
    "Yeni Sekme ↗": "New Tab ↗",
    "Burada Önizle": "Preview Here",
    "Tam Boyut İnceleme:": "Full-Size Inspection:",
    "Görünümler": "Views",
    "Katalog (8)": "Catalog (8)",
    "Klavye Geçişi:": "Keyboard Switch:",
    "Önceki Taslak": "Previous Draft",
    "Sonraki Taslak": "Next Draft",
    "Önceki taslak (Sol Ok)": "Previous draft (Left Arrow)",
    "Sonraki taslak (Sağ Ok)": "Next draft (Right Arrow)",
    "Ana canlı panele dön": "Back to main live dashboard",
    "Taslak galerisine dön": "Back to drafts gallery",
    "Taslak dizinine dön": "Back to drafts index",
    "Aktif taslak çerçevesini yenile": "Reload active draft frame",
    "Üst çubuğu gizleyerek %100 ekran yüksekliğinde incele (Kısayol: H)": "Hide top bar for 100% viewport height (Shortcut: H)",
    "(Üst Çubuğu Gizle/Göster)": "(Hide/Show Top Bar)",
    "2. Dalga (10–17)": "Wave 2 (10–17)",
    "← Taslaklar": "← Drafts",
    "← TASLAKLAR": "← DRAFTS",
    "← 2. Dalga Galeri": "← Wave 2 Gallery",
    "Açık Tema, Mürekkep & Kağıt": "Light Theme, Ink & Paper",
    "Mat Kömür, 1px Keskin Kenar, Sıfır Glow": "Matte Charcoal, 1px Crisp Hairlines, Zero Glow",
    "Yüksek Yoğunluklu Tabular Monospace, Kehribar & Yeşil": "High-Density Tabular Monospace, Amber & Green",
    "Sıcak Gri Alüminyum, Turuncu Mekanik Aksan": "Warm Gray Aluminum, Orange Mechanical Accents",
    "Ferah Beyaz/Kül, Yumuşak Kontrast, Kurumsal SaaS": "Airy White/Ash, Soft Contrast, Enterprise SaaS",
    "Yüksek Kontrast Siyah/Krem, Kalın Çizgiler, Etiketli Izgara": "High-Contrast Black/Cream, Bold Rules, Tagged Grid",
    "Activity Monitor / macOS Yerel Uygulama Hissi, Sol Kenar Çubuklu": "Activity Monitor / Native macOS Feel with Left Sidebar",
    "Göz Yormayan Sıcak Koyu Ton, Yatay Şerit Kartlar": "Low-Strain Warm Dark Tone, Horizontal Strip Cards",
    "Hesap kaldırılsın mı?": "Remove account?",
    "Log yok": "No log",
    "Henüz model turu yok": "No model turns yet",
    "Manuel 5s/7g limitleri": "Manual 5h/7d limits",
    "Sunucuya ulaşılamıyor — yeniden bağlanılıyor…": "Server unreachable — reconnecting…",
    "Seçilen ölçütlere uygun oturum kaydı bulunamadı.": "No session records match the selected criteria.",
    "SEÇİLEN FİLTREYE UYGUN SOHBET KAYDI BULUNAMADI.": "NO CHAT RECORDS MATCH THE SELECTED FILTER.",
    "Henüz model turu kaydı bulunmuyor.": "No model turns recorded yet.",
    "KAYITLI MODEL TURU YOK": "NO RECORDED MODEL TURNS",
    "[KAPAT]": "[CLOSE]",
    "[SİL]": "[DELETE]",
    "[DEVAM ET]": "[RESUME]",
    "Yerel transcript.jsonl kaydı bulunamadı.": "Local transcript.jsonl record not found.",
    "Yerel transcript.jsonl kaydı okunamadı.": "Could not read the local transcript.jsonl record.",
    "YEREL TRANSCRIPT.JSONL BULUNAMADI.": "LOCAL TRANSCRIPT.JSONL NOT FOUND.",
    "Özel Pro baz": "Custom Pro base",
    "03 // KÜMÜLATİF TOKEN (SON 24 SAAT)": "03 // CUMULATIVE TOKENS (24H)",
    "03 // KÜMÜLATİF TOKEN (TÜM GEÇMİŞ)": "03 // CUMULATIVE TOKENS (ALL)",
    "03 // KÜMÜLATİF TOKEN (LİSTE)": "03 // CUMULATIVE TOKENS (LISTED)",
    "CH.03 // KÜMÜLATİF (24 SAAT)": "CH.03 // CUMULATIVE (24H)",
    "CH.03 // KÜMÜLATİF (TÜMÜ)": "CH.03 // CUMULATIVE (ALL)",
    "CH.03 // KÜMÜLATİF (LİSTE)": "CH.03 // CUMULATIVE (LISTED)",
    "01.C // KÜMÜLATİF (SON 24 SAAT)": "01.C // CUMULATIVE (24H)",
    "01.C // KÜMÜLATİF (TÜM GEÇMİŞ)": "01.C // CUMULATIVE (ALL)",
    "01.C // KÜMÜLATİF (LİSTE)": "01.C // CUMULATIVE (LISTED)",
    "★ EN İYİ UYUM: CACHE DIŞI TOKEN (IN+OUT) · PRO 1× BAZ 5S ≈ 12.0M · 7G ≈ 84.0M · UYUM %94": "★ BEST FIT: NON-CACHE TOKENS (IN+OUT) · PRO 1× BASE 5H ≈ 12.0M · 7D ≈ 84.0M · FIT 94%",
    "· +1 bağlı": "· +1 subagent",
    "· +1 alt birim": "· +1 subunit",
    "// 1 ADIM": "// 1 STEP",
    "ALT AJAN · Alt Ajan": "SUBAGENT · Subagent",
    "ALT AJAN // Alt Ajan": "SUBAGENT // Subagent",
    "SWARM // Swarm İşçisi": "SWARM // Swarm Worker",
    "Manuel 5s ve 7g token limiti": "Manual 5h and 7d token limit",
    "Tamam": "OK",
    "Özel Limit — Manuel 5s/7g limitleri": "Custom Limit — Manual 5h/7d limits",
    "Limitleri Kaydet": "Save Limits",
    "Seçili görünüm veya arama kriterine uygun sohbet bulunamadı.": "No chats match the selected view or search.",
    "Bu sohbet için yerel transcript.jsonl kaydı bulunamadı.": "No local transcript.jsonl record found for this chat.",
    "Google AI Ultra — 5× Pro kapasitesi": "Google AI Ultra — 5× Pro capacity",
    "Google AI Ultra — 20× Pro kapasitesi": "Google AI Ultra — 20× Pro capacity",
    "Seçilen filtreye uygun oturum kaydı bulunamadı.": "No session records match the selected filter.",
    "Model turu kaydı bulunmuyor": "No model turns recorded",
    "Ana sohbet + tüm alt ajanlar toplamı": "Main chat + all subagents total",
    "▶ Devam Et": "▶ Resume",
    "Kanal silinsin mi?": "Delete channel?",
    "KÜMÜLATİF (24S)": "CUMULATIVE (24H)",
    "KÜMÜLATİF (TÜMÜ)": "CUMULATIVE (ALL)",
    "Seçilen telemetri filtresine uygun görev kaydı bulunamadı.": "No mission records match the selected telemetry filter.",
    "RETİKÜL 100%": "RETICLE 100%",
    "Manuel limitler:": "Manual limits:",
    "Son 7 Günlük Gözlem Penceresi": "7d Observation Window",
    "Tüm Kayıtlar Gözlem Penceresi": "All Records Observation Window",
    "Seçilen ölçütlere karşılık gelen oturum kaydı bulunamadı.": "No session records match the selected criteria.",
    "TUR KAYDI BULUNAMADI": "NO TURN RECORDS FOUND",
    "Plaka silinsin mi?": "Delete plate?",
    "Seçilen Kriterlere Uygun Oturum Bulunamadı": "No Sessions Match the Selected Criteria",
    "Google AI Ultra (5×) — Ultra 5× planı (20 TB — Pro'nun 5 katı)": "Google AI Ultra (5×) — Ultra 5× plan (20 TB — 5× Pro)",
    "Google AI Ultra (20×) — Ultra 20× planı (30 TB — Pro'nun 20 katı)": "Google AI Ultra (20×) — Ultra 20× plan (30 TB — 20× Pro)",
    "AI Ultra (5×) — Ultra 5× planı (20 TB — Pro'nun 5 katı)": "AI Ultra (5×) — Ultra 5× plan (20 TB — 5× Pro)",
    "AI Ultra (20×) — Ultra 20× planı (30 TB — Pro'nun 20 katı)": "AI Ultra (20×) — Ultra 20× plan (30 TB — 20× Pro)",
    "Hesap silinsin mi?": "Delete account?",
    "Bu hesap profili silinsin mi?": "Delete this account profile?",
    "Modelin etkin bağlam tavanı (varsayılan)": "Effective model context cap (default)",
    "III. Kümülatif (24s)": "III. Cumulative (24h)",
    "III. Kümülatif (Tümü)": "III. Cumulative (All)",
    "[EVET, SİL]": "[YES, DELETE]",
    "[VAZGEÇ]": "[CANCEL]",
    "TAMAM": "OK",
    "KÜMÜLATİF TOKEN (SON 24 SAAT)": "CUMULATIVE TOKENS (24H)",
    "KÜMÜLATİF TOKEN (TÜM GEÇMİŞ)": "CUMULATIVE TOKENS (ALL)",
    "KÜMÜLATİF TOKEN (LİSTE)": "CUMULATIVE TOKENS (LISTED)",
    "Seçilen filtreye uygun sohbet kaydı bulunamadı.": "No chats match the selected filter.",
    "LOG YOK": "NO LOG",
    "AKTİF İŞLENEN YÜK YOK": "NO ACTIVE LOAD",
    "TÜM": "ALL",
    "Ana sohbet + alt birimler toplamı": "Main chat + subunits total",
    "Arama veya filtre ölçütüne uyan oturum kaydı bulunamadı.": "No sessions match the search or filter.",
    "Bu oturum için yerel transcript.jsonl kaydı bulunamadı.": "No local transcript.jsonl record found for this session.",
    "Seçili filtre veya arama ölçütüne uygun süreç bulunamadı.": "No processes match the selected filter or search.",
    "Bu süreç için yerel transcript.jsonl kaydı bulunamadı.": "No local transcript.jsonl record found for this process.",
    "Pro 1× OLS modeli hazırlanıyor…": "Preparing Pro 1× OLS model…",
    "Seçili filtre veya arama kriterine uygun sohbet bulunamadı.": "No chats match the selected filter or search.",
    "Yerel transcript.jsonl kaydı yok.": "No local transcript.jsonl record.",
    "Seçili filtreye uygun oturum bulunamadı.": "No sessions match the selected filter.",
    "TÜM TOKEN": "ALL TOKENS",
    "Talimat": "Instructions",
    "24 Saatlik Sarfiyat": "24-Hour Usage",
    "Silinsin mi?": "Delete?",
    "Pencere açıkken hesap değişti. Liste yenilendi, seçimini kontrol et.": "The account changed while this was open. The list was refreshed, please check your choice.",
    "Gelecekteki bir saat seçilemez.": "The time cannot be in the future.",
    "Bu saat ilk kayıtlı geçişten önce.": "This time is before the first recorded switch.",
    "Bitiş, başlangıçtan sonra olmalı.": "The end must be after the start.",
    "Bu aralık zaten bu hesapta kayıtlı.": "This period is already recorded on this account.",
    "Bu düzeltme başka geçişleri de siler. Önce onaylaman gerekiyor.": "This would also remove other switches. Please confirm that first.",
    "Geçerli bir tarih ve saat gir.": "Enter a valid date and time.",
    "Sunucudan yanıt gelmedi. İşlem kaydedilmiş olabilir, kayıtlı hesabı ve saati kontrol et.": "The server did not answer. The change may have been saved, please check the recorded account and time.",
    "Sunucuya ulaşılamadı. Seçimini yeniden dene.": "The server could not be reached. Please try your choice again.",
    "Bu hesap artık yok.": "This account no longer exists.",
    "Geri alınacak bir düzeltme kalmadı.": "There is no correction left to undo.",
    "Sunucu isteği tamamlayamadı. Hiçbir şey değişmedi.": "The server could not complete the request. Nothing was changed.",
    "Kaynak ayarları yüklenemedi.": "Unable to load source settings.",
    "Kaynak ayarları kaydedilemedi.": "Unable to save source settings.",
    "Geçiş kayıtları yüklenemedi.": "Unable to load the recorded switches.",
    "Akademik Kenar Notları": "Academic Margin Notes",
    "Alt Okuma Yaprağı: Sohbet ve Tur Detayları": "Lower Reading Sheet: Chat & Turn Details",
    "Ana görünüm seçici": "Main view switcher",
    "Asimetrik Oranlar ve Hanko Hesap Şeridi": "Asymmetric Ratios & Hanko Account Strip",
    "Canlı Telemetri Özeti": "Live Telemetry Summary",
    "Defter Bölümleri": "Ledger Sections",
    "Dikey Bölüm Sırt İndeksi": "Vertical Section Spine Index",
    "Enerji Şebekesi Sinoptik Bara Diyagramı": "Power Grid Synoptic Busbar Diagram",
    "Görev Günlüğü ve Kenetlenmiş Dalga Formu Okuyucusu": "Mission Log & Docked Waveform Reader",
    "Hesap Kartları": "Account Cards",
    "Hesap Kesici Fiderleri ve Kalibrasyon Ünitesi": "Account Breaker Feeders & Calibration Unit",
    "Hesap Kotaları ve Kalibrasyon": "Account Quotas & Calibration",
    "Hızlı Hesap Seçici Sekmeler": "Quick Account Tabs",
    "Kenetlenmiş Telemetri Dalga Formu Okuyucusu": "Docked Telemetry Waveform Reader",
    "Oturum Telemetri Izgarası": "Session Telemetry Grid",
    "SCADA Enerji ve Token Akış Sinoptik Şeması": "SCADA Power & Token Flow Synoptic",
    "Sistem katsayıları": "System coefficients",
    "Sohbet Detay İnceleyici": "Chat Detail Inspector",
    "Sohbet Tur Denetçisi": "Chat Turn Inspector",
    "Sohbet Tur İnceleme Kaseti": "Chat Turn Inspection Deck",
    "Sohbet ve Alt Ajan Kayıt Defteri": "Chat & Subagent Ledger",
    "Süreç filtresi": "Process filter",
    "Temel Telemetri Özeti": "Key Telemetry Summary",
    "Tur Zaman Çizelgesi Denetçisi": "Turn Timeline Inspector",
    "Uçuş Güvertesi Telemetri Kayıtçıları": "Flight Deck Telemetry Recorders",
    "Çok Kanallı Hesap Kota Telemetrisi": "Multi-Channel Account Quota Telemetry",
    "Özet Büyüklükler": "Summary Figures",
    "Özet Telemetri Göstergeleri": "Summary Telemetry Readouts",
    "Özet göstergeler": "Summary readouts",
    "Özet ve Kalibrasyon": "Summary & Calibration",
    "Oturum Telemetri Sicili": "Session Telemetry Ledger",
    "Oturum Telemetri Tablosu": "Session Telemetry Table",
    "Oturum Telemetrisi": "Session Telemetry",
    "Oturum filtresi": "Session filter",
    "Oturum ve Alt Ajan Sicili": "Session & Subagent Ledger",
    "Oturum ve alt ajan izleme tablosu": "Session & subagent monitoring table",
    "Oturum ve alt ajan tablosu": "Session & subagent table",
    "Sohbet Denetim HMI Faceplate": "Chat Inspection HMI Faceplate",
    "ANTIGRAVITY_LS_ADDRESS / CSRF env bulunamadı veya loopback değil (Disk modu aktif)": "ANTIGRAVITY_LS_ADDRESS / CSRF env not found or not loopback (Disk mode active)",
    "BAĞLAM PENCERESİ YAPI ŞEMASI": "CONTEXT WINDOW STRUCTURE",
    "Gözlem kaydı bulunmuyor.": "No observations recorded.",
    "Henüz kalibrasyon gözlemi kaydedilmedi.": "No calibration observations recorded yet.",
    "Henüz kayıtlı gözlem bulunmuyor.": "No observations recorded yet.",
    "Henüz kayıtlı gözlem yok.": "No observations recorded yet.",
    "KAYITLI KALİBRASYON GÖZLEMİ BULUNMUYOR.": "NO CALIBRATION OBSERVATIONS RECORDED.",
    "■ TALİMATLAR & ARAÇLAR (TAHMİNİ)": "■ INSTRUCTIONS & TOOLS (EST.)",
    "□ BOŞ KAPASİTE": "□ FREE CAPACITY",
    "▤ SOHBET GEÇMİŞİ": "▤ CHAT HISTORY",
    "01 // YEREL KAYNAK TRAFOLARI": "01 // LOCAL SOURCE TRANSFORMERS",
    "TR-01: YEREL API": "TR-01: LOCAL API",
    "TRAFO-15 //": "XFMR-15 //",
    "Ana Bara": "Main Bus",
    "5 Saat": "5 Hours",
    "HAFTALIK": "WEEKLY",
    "<- TASLAKLAR": "<- DRAFTS",
    "ANA": "MAIN",
    "Girdi (Input)": "Input",
    "Grubu kapat": "Collapse group",
    "▾ Gizle": "▾ Hide"
  };

  function trLower(s) {
    return String(s)
      .replace(/İ/g, "i")
      .replace(/I/g, "ı")
      .toLowerCase();
  }

  function normLookupKey(s) {
    return trLower(String(s).replace(/\s+/g, " ").trim()).replace(/\.\.\./g, "…");
  }

  function isAllUpper(s) {
    var letters = s.replace(/[^A-Za-zÇĞİÖŞÜçğıöşü]/g, "");
    return letters.length >= 2 && letters === letters.toLocaleUpperCase("tr-TR");
  }

  // Build normalized lookup table
  var NORM_TR_EN = Object.create(null);

  function addEntry(trStr, enStr) {
    if (!trStr || typeof enStr !== "string") return;
    EXACT_TR_EN[trStr] = enStr;
    NORM_TR_EN[normLookupKey(trStr)] = enStr;
  }

  (function buildLookup() {
    var ks = Object.keys(EXACT_TR_EN);
    for (var i = 0; i < ks.length; i++) {
      var k = ks[i];
      NORM_TR_EN[normLookupKey(k)] = EXACT_TR_EN[k];
    }
    var semKeys = Object.keys(KEY_DICT);
    for (var j = 0; j < semKeys.length; j++) {
      var sk = semKeys[j];
      var def = KEY_DICT[sk];
      if (def && def.tr && def.en && !NORM_TR_EN[normLookupKey(def.tr)]) {
        NORM_TR_EN[normLookupKey(def.tr)] = def.en;
      }
    }
  })();

  function translateRangeToken(tok) {
    var n = normLookupKey(tok);
    if (n === "son 7 gün" || n === "7 gün" || n === "7g") return "7d";
    if (n === "son 24 saat" || n === "24 saat" || n === "24s") return "24h";
    if (n === "son 30 gün" || n === "30 gün" || n === "30g") return "30d";
    if (n === "tümü" || n === "hepsi" || n === "tüm zamanlar" || n === "tüm geçmiş") return "All";
    if (n === "listelenenler" || n === "liste") return "Listed";
    if (n === "seçili" || n === "seçili dönem") return "Selected";
    return tok;
  }

  // All 26+ dynamic regex patterns (ordered most-specific first)
  var PATTERNS = [
    // 1. Relative times (both spaced and unspaced: "48 sn önce" / "48sn önce", optional "// " prefix)
    [/^(\/\/\s*)?(\d+)\s*sn\s+önce$/i, "$1$2s ago"],
    [/^(\/\/\s*)?(\d+)\s*dk\s+önce$/i, "$1$2m ago"],
    [/^(\/\/\s*)?(\d+)\s*sa\s+önce$/i, "$1$2h ago"],
    [/^(\/\/\s*)?(\d+)\s*(?:gün|g)\s+önce$/i, "$1$2d ago"],
    [/^(\/\/\s*)?(?:şimdi|az önce)$/i, "$1just now"],
    [/^(\/\/\s*)?([\d.,]+)\s*adım$/i, function (_m, p, n) { return (p || "") + n + (n === "1" ? " step" : " steps"); }],

    // 1b. Drawer chart ceiling & context fullness banners
    [/^(?:Max|Tavan|TEPE|Tepe|MAKS|Maks):?\s*([^\s(]+)\s*\((\d+)\s*(?:tur|TUR|t)\)$/i, function (_m, v, n) { return "Peak: " + v + " (" + n + (n === "1" ? " turn)" : " turns)"); }],
    [/^(?:TAVAN|Tavan)\s+([^\s]+)$/i, "CAP $1"],
    [/^TEPE:\s*([^\s/]+)\s*\/\/\s*(\d+)\s*TUR$/i, function (_m, v, n) { return "PEAK: " + v + " // " + n + (n === "1" ? " TURN" : " TURNS"); }],
    [/^\(([\d.,]+)\s*tur\)$/i, function (_m, n) { return "(" + n + (n === "1" ? " turn)" : " turns)"); }],
    [/^Tur\s+(\d+)$/i, "Turn $1"],
    [/^Bağlam Penceresi (?:Vektör )?Dağılımı\s*\(%(\d+(?:\.\d+)?)\s*Dolu\)$/i, "Context Window Allocation ($1% Full)"],
    [/^Bağlam Penceresi Menzil Dağılımı\s*\((.+)\)$/i, "Context Window Range Split ($1)"],
    [/^BAĞLAM DOLULUĞU:\s*%(\d+(?:\.\d+)?)$/i, "CONTEXT LOAD: $1%"],
    [/^BAĞLAM YÜKÜ:\s*([^\s]+)\s*tok$/i, "CONTEXT LOAD: $1 tok"],
    [/^YÜK:\s*%(\d+(?:\.\d+)?)$/i, "LOAD: $1%"],
    [/^5S YÜK:\s*(≥\s*)?%(\d+(?:\.\d+)?)\s*\|\s*7G:\s*(≥\s*)?%(\d+(?:\.\d+)?)$/i, "5H LOAD:$1$2% | 7D:$3$4%"],
    [/^AKTİF:\s*(\d+)\s*SÜREÇ\s*\|\s*\+(\d+)\s*ALT BİRİM$/i, "ACTIVE: $1 PROC | +$2 SUBUNITS"],
    [/^TOPLAM İZLENEN:\s*(\d+)\s*ANA\s*\+\s*(\d+)\s*İŞÇİ$/i, "TOTAL TRACKED: $1 MAIN + $2 WORKERS"],
    [/^HESAP-(\d+)\s*\/\/\s*AKTİF KAYIT BİRİMİ$/i, "ACC-$1 // ACTIVE RECORDING UNIT"],
    [/^HESAP-(\d+)\s*\/\/\s*BEKLEMEDE$/i, "ACC-$1 // STANDBY"],
    [/^ID:\s*([^\s/]+)\s*\/\/\s*ANA SOHBET:\s*(.+)$/i, "ID: $1 // MAIN CHAT: $2"],
    [/^↳\s*(\d+)\s*Alt Ajan$/i, function (_m, n) { return "↳ " + n + (n === "1" ? " Subagent" : " Subagents"); }],
    [/^(\d+)\s*Swarm,\s*(\d+)\s*Alt Ajan$/i, function (_m, sw, sb) { return sw + " Swarm, " + sb + (sb === "1" ? " Subagent" : " Subagents"); }],
    [/^■\s*ALT AJAN\s*\((\d+)\)$/i, "■ SUBAGENT ($1)"],
    [/^(\d+)\s*\/\s*(\d+)\s*ANA OTURUM$/i, "$1 / $2 MAIN SESSIONS"],
    [/^(\d+)\s*birim aç$/i, "Expand $1 units"],
    [/^\+(\d+)\s*alt sohbet$/i, "+$1 subchats"],
    [/^Seçili Hesap Kalibrasyonu\s*\(Hesap (\d+)\)$/i, "Selected Account Calibration (Account $1)"],
    [/^Seçili Hesap Kalibrasyonu\s*\((.+)\)$/i, "Selected Account Calibration ($1)"],
    [/^(.+?)\s*—\s*Denetim Faceplate açmak için tıklayın$/i, "$1 — Click to open Inspector Faceplate"],
    [
      /^(.+?)\s*—\s*5S Kalan:\s*(≤\s*)?%([\d.]+)\s*\|\s*7G Kalan:\s*(≤\s*)?%([\d.]+)\s*—\s*Şalteri kapatmak için tıklayın$/i,
      function (_m, head, b5, p5, b7, p7) {
        return head.replace(/^Hesap (\d+)(?= \()/, "Account $1").replace(/\(Özel\)/gi, "(Custom)") + " — 5H Left: " + (b5 || "") + p5 + "% | 7D Left: " + (b7 || "") + p7 + "% — Click to close breaker";
      }
    ],
    // Compact quota segment of theme 08. "5s %74 · 7g ≤ %66" is translated segment by segment.
    [
      /^(?:(5)s|(7)g)\s*(≤\s*)?(?:%\s*([\d.,]+)|([\d.,]+)\s*%)$/i,
      function (_m, five, _seven, bound, before, after) {
        return (five ? "5h " : "7d ") + (bound || "") + (before || after) + "%";
      }
    ],
    [/^5s\s*\(([^)]+)\)$/i, "5h ($1)"],
    [/^7g\s*\(([^)]+)\)$/i, "7d ($1)"],
    [/^Özel Limit\s*—\s*(.+)$/i, function (_m, r) { return "Custom Limit — " + translateText(r, "en"); }],
    [/^([^—]+?)\s*—\s*Google AI Pro temel planı \(1×\)$/i, "$1 — Google AI Pro base plan (1×)"],
    [/^([^—]+?)\s*—\s*Google AI Ultra — Pro'ya göre (\d+)× sınır$/i, "$1 — Google AI Ultra ($2× Pro limit)"],
    [/^([^—]+?)\s*—\s*Manuel 5s\/7g limitleri$/i, "$1 — Manual 5h/7d limits"],
    [/^([^—]+?)\s*—\s*Standart Pro plan \(1× referans baz\)$/i, "$1 — Standard Pro plan (1× reference base)"],
    [/^([^—]+?)\s*—\s*Ultra (\d+)× planı \(([^)]+)\)$/i, "$1 — Ultra $2× plan ($3)"],
    [/^([^—]+?)\s*—\s*Manuel 5 saatlik ve 7 günlük (?:token limiti|limitleri düzenle)$/i, "$1 — Manual 5h and 7d token limits"],

    // 2. Quota countdowns ("4s 21dk sonra sıfırlanır", "4s 21dk sonra", "4s 21dk", "12 dk sonra sıfırlanır")
    [
      /^(\d+)s\s*(\d+)dk(?:\s+sonra(\s+sıfırlanır)?)?$/i,
      function (_m, h, mn, hasResets) {
        if (hasResets) return "resets in " + h + "h " + mn + "m";
        if (_m.toLowerCase().indexOf("sonra") !== -1) return "in " + h + "h " + mn + "m";
        return h + "h " + mn + "m";
      }
    ],
    [
      /^(\d+)\s*dk(?:\s+sonra(\s+sıfırlanır)?)?$/i,
      function (_m, mn, hasResets) {
        if (hasResets) return "resets in " + mn + "m";
        if (_m.toLowerCase().indexOf("sonra") !== -1) return "in " + mn + "m";
        return mn + "m";
      }
    ],

    // 3. OLS learning engine server.py statusText (full dynamic sentence)
    [
      /^Otomatik ağırlık\s*\(([^)]+)\):\s*(.+)$/i,
      function (_m, paren, rest) {
        var pEn = paren
          .replace(/varsayılan/gi, "default")
          .replace(/(\d+)\s*gözlem/gi, "$1 obs")
          .replace(/(\d+)\s*çift/gi, "$1 pairs")
          .replace(/Pro 1× baz/gi, "Pro 1× base");
        var rEn = rest
          .replace(/Gözlem bekleniyor/gi, "Awaiting observations")
          .replace(/\bModeller:\s*/gi, "Models: ")
          .replace(/\bModel çarpanları:\s*/gi, "Model multipliers: ")
          .replace(/\b5s\s*([≈~])/gi, "5h $1")
          .replace(/\b7g\s*([≈~])/gi, "7d $1")
          .replace(/uyum\s*%(\d+(?:\.\d+)?)/gi, "fit $1%")
          .replace(/uyum\s*(\d+(?:\.\d+)?)%/gi, "fit $1%");
        return "Auto weights (" + pEn + "): " + rEn;
      }
    ],
    [
      /^(?:AI\s+)?Pro\s*\(?1[×x]\)?\s*baz\s*(?:\(([^)]+)\))?:\s*(.+)$/i,
      function (_m, paren, rest) {
        var pEn = paren
          ? " (" + paren.replace(/gözlem/gi, "obs").replace(/çift/gi, "pairs") + ")"
          : "";
        var rEn = rest
          .replace(/\b5s\s*([≈~])/gi, "5h $1")
          .replace(/\b7g\s*([≈~])/gi, "7d $1")
          .replace(/(\d+)\s*gözlem/gi, "$1 obs")
          .replace(/R²\s*uyum\s*%(\d+(?:\.\d+)?)/gi, "R² fit $1%")
          .replace(/uyum\s*%(\d+(?:\.\d+)?)/gi, "fit $1%");
        return "AI Pro (1×) base" + pEn + ": " + rEn;
      }
    ],
    [
      /^★\s*En İyi Uyum:\s*(.+)$/i,
      function (_m, rest) {
        return (
          "★ Best Fit: " +
          rest
            .replace(/Cache Dışı Token/gi, "Non-Cache Tokens")
            .replace(/keşfedilen/gi, "inferred")
            .replace(/baz/gi, "base")
            .replace(/\b5s\s*([≈~])/gi, "5h $1")
            .replace(/\b7g\s*([≈~])/gi, "7d $1")
            .replace(/uyum\s*%(\d+(?:\.\d+)?)/gi, "fit $1%")
        );
      }
    ],

    // 4. Token breakdown compact lines (dot-separated, space-separated, and standalone G:/Ö:/Ç:)
    [/^G:\s*([^\s·]+)\s*·\s*Ö:\s*([^\s·]+)\s*·\s*Ç:\s*(.+)$/i, "In: $1 · Ca: $2 · Out: $3"],
    [/^G:\s*([^\s·]+)\s+Ö:\s*([^\s·]+)\s+Ç:\s*(.+)$/i, "I:$1 C:$2 O:$3"],
    [/^G:\s*([^\s]+)$/i, "I:$1"],
    [/^Ö:\s*([^\s]+)$/i, "C:$1"],
    [/^Ç:\s*([^\s]+)$/i, "O:$1"],
    [/^Girdi:\s*([^·|]+)\s*([·|])\s*(?:Önbellek|Önb):\s*([^·|]+)\s*([·|])\s*Çıktı:\s*(.+)$/i, "Input: $1 $2 Cache: $3 $4 Output: $5"],
    [/^Giriş:\s*([^·|]+)\s*([·|])\s*Cache:\s*([^·|]+)\s*([·|])\s*Çıkış:\s*(.+)$/i, "Input: $1 $2 Cache: $3 $4 Output: $5"],
    [/^GİRİŞ:\s*([^|]+)\|\s*(?:ÖNBELLEK|CACHE):\s*([^|]+)\|\s*ÇIKIŞ:\s*(.+)$/i, "INPUT: $1| CACHE: $2| OUTPUT: $3"],
    [/^Kümülatif:\s*(.+?)\s*\(Ana:\s*(.+?)\s*\+\s*(?:Alt Ajanlar|Alt Birimler):\s*(.+?)\)$/i, "Cumulative: $1 (Main: $2 + Subagents: $3)"],
    [/^KÜMÜLATİF:\s*(.+?)\s*\(ANA:\s*(.+?)\s*\+\s*(?:ALT AJANLAR|ALT BİRİMLER):\s*(.+?)\)$/, "CUMULATIVE: $1 (MAIN: $2 + SUBAGENTS: $3)"],
    [/^(?:Kümülatif|KÜMÜLATİF|Etkin kümülatif|Aktif toplam):\s*([^\s]+)(?:\s*(?:token|TOKEN|tok))?$/i, function (_m, v) { return "Cumulative: " + v + (/\s*(?:token|tok)/i.test(_m) ? " tokens" : ""); }],
    [/^Toplam:\s*([^\s]+)(?:\s*token|\s*tok)?$/i, "Total: $1 tokens"],

    // 5. Steps, turns, agent counts, hierarchy
    // Turkish groups thousands with a dot ("1.461 tur").
    [/^([·•]\s*)?([\d.,]+)\s*adım$/i, function (_m, p, n) { return (p || "") + n + (n === "1" ? " step" : " steps"); }],
    [/^([\d.,]+)\s*(?:model turu|tur)$/i, function (_m, n) { return n + (n === "1" ? " turn" : " turns"); }],
    [/^([\d.,]+)\s*Hesap$/i, function (_m, n) { return n + (n === "1" ? " Account" : " Accounts"); }],
    [/^([\d.,]+)\s*SÜREÇ$/i, function (_m, n) { return n + (n === "1" ? " PROCESS" : " PROCESSES"); }],
    [/^([\d.,]+)\s*KAYIT$/i, function (_m, n) { return n + (n === "1" ? " RECORD" : " RECORDS"); }],
    [/^([\d.,]+)\s*ana sohbet(?:\s+listeleniyor)?$/i, function (_m, n) { return n + (n === "1" ? " main chat" : " main chats"); }],
    [/^([\d.,]+)\s*Swarm$/i, "$1 Swarm"],
    [/^([\d.,]+)\s*(?:Alt Ajan|Alt Birim|Alt|Ajan)$/i, function (_m, n) { return n + (n === "1" ? " Subagent" : " Subagents"); }],
    [/^\+(\d+)\s*(?:aktif|akt|AKTİF|AKT)$/i, "+$1 active"],
    [/^Alt Ajan\s*\((\d+)\)$/, "Subagent ($1)"],
    [/^ALT AJAN\s*\((\d+)\)$/i, "SUBAGENT ($1)"],
    [/^(▸\s*)?Aç\s*\((\d+)\)$/i, function (_m, p, n) { return (p || "") + "Expand (" + n + ")"; }],
    [/^(▾\s*)?Kapat\s*\((\d+)\)$/i, function (_m, p, n) { return (p || "") + "Collapse (" + n + ")"; }],
    [/^([·•]\s*)?(\()?\+1\s*(?:bağlı ajan|bağlı birim|bağlı|alt ajan|ajan|fider)(\))?$/i, "$1$2+1 subagent$3"],
    [/^([·•]\s*)?(\()?(\+\d+)\s*(?:bağlı ajan|bağlı birim|bağlı|alt ajan|ajan|fider)(\))?$/i, "$1$2$3 subagents$4"],
    [/^\/\s*([^\s(]+)\s*\((\d+)\s*ajan\)$/i, "/ $1 ($2 agents)"],

    // 6. Status summary counts (including trailing (+N alt ajan / ajan / alt / bağlı ajan))
    [
      /^(\d+)\s*boşta\s*([·•/])\s*(\d+)\s*ana(?:\s*(?:sohbet|oturum|süreç))?(?:\s*\(\+(\d+)\s*(?:bağlı ajan|alt ajan|ajan|alt)\))?$/i,
      function (_m, idle, sep, main, kids) {
        return idle + " idle " + sep + " " + main + " main" + (kids ? " (+" + kids + (kids === "1" ? " subagent)" : " subagents)") : "");
      }
    ],
    [/^(\d+)\s*boşta$/i, "$1 idle"],
    [/^(\d+)\s*(?:aktif|AKTİF)$/i, "$1 active"],
    [/^(\d+)\s*ana süreç$/i, function (_m, n) { return n + (n === "1" ? " main proc" : " main procs"); }],
    [/^(\d+)\s*ANA SÜREÇ$/i, function (_m, n) { return n + (n === "1" ? " MAIN PROC" : " MAIN PROCS"); }],
    [/^(\d+)\s*(?:boşta|beklemede)\s*([·•/])\s*(\d+)\s*toplam$/i, "$1 idle $2 $3 total"],
    [/^(\d+)\s*(?:toplam\s+)?izlenen\s*([·•/])\s*(\d+)\s*boşta$/i, "$1 tracked $2 $3 idle"],
    [
      /^(\d+)\s*ana (?:sohbet|oturum)\s*\((\d+)\s*çalışıyor(?:,\s*(\d+)\s*boşta)?(?:,\s*\+(\d+)\s*(?:bağlı swarm\/alt ajan|bağlı ajan|alt ajan))?\)$/i,
      function (_m, tot, run, idle, kids) {
        return (
          tot +
          " main (" +
          run +
          " running" +
          (idle ? ", " + idle + " idle" : "") +
          (kids ? ", +" + kids + " linked" : "") +
          ")"
        );
      }
    ],

    // 7. Remaining %, plan multiplier, timestamps, sync labels, account option tags
    [/^%?([\d.,]+)%?\s*kalan$/i, "$1% left"],
    [/^([\d.,]+×)\s*Pro\s*(?:baz|taban|ölçeği|bazı)?$/i, "$1 Pro base"],
    [/^5s yenilenme:\s*(.+)$/i, function (_m, rhs) { return "5h reset: " + translateText(rhs, "en"); }],
    [/^5s:\s*(.+)$/i, function (_m, rhs) { return "5h: " + translateText(rhs, "en"); }],
    [/^7g:\s*(.+)$/i, function (_m, rhs) { return "7d: " + translateText(rhs, "en"); }],
    [/^(?:Son güncelleme|Son eşitleme|Son senkron|Eşitleme):\s*(.+)$/i, "Last sync: $1"],
    [/^SAAT\s+(\d{2}:\d{2}:\d{2})$/i, "TIME $1"],
    [/^\[Özel\s*·\s*%([\d.]+)\]$/i, "[Custom · $1%]"],
    [
      /^(.+?)(?:\s*(?:\(Aktif\)|\[AKTİF\]|\*AKTİF\*|[-—]\s*Aktif|\(Özel\)|\[Özel\]))$/i,
      function (full) {
        return full
          .replace(/\(Aktif\)/gi, "(Active)")
          .replace(/\[AKTİF\]/g, "[ACTIVE]")
          .replace(/\*AKTİF\*/g, "*ACTIVE*")
          .replace(/([-—])\s*Aktif\b/gi, "$1 Active")
          .replace(/\(Özel\)/gi, "(Custom)")
          .replace(/\[Özel\]/gi, "[Custom]")
          .replace(/^Hesap (\d+)(?=\s*[(\[·*]|\s+[-—]\s)/, "Account $1")
          .replace(/· Özel(?=\s*(?:\((?:Aktif|Active)\)|\[ACTIVE\]))/, "· Custom");
      }
    ],

    // 8. Observations history buttons & headers (explicit Turkish İ/I uppercase variants!)
    [
      /^(?:Gözlem Geçmişi|Gözlem Kayıtları|GÖZLEM KAYITLARI|Geçmiş|Kayıtlar)\s*\((\d+)\)(\s*(?:—\s*(?:Gizle|GİZLE|Göster|GÖSTER)|\[-\]|\[\+\]|▴|▾))?$/i,
      function (_m, n, tail) {
        var tEn = "";
        if (tail) {
          tEn = tail
            .replace(/GİZLE/g, "HIDE")
            .replace(/Gizle/gi, "Hide")
            .replace(/GÖSTER/g, "SHOW")
            .replace(/Göster/gi, "Show");
        }
        return "Observations (" + n + ")" + tEn;
      }
    ],
    [
      /^\[(?:GEÇMİŞ GÖZLEMLER|GÖZLEM KAYITLARI):\s*(\d+)([^\]]*)\]$/i,
      "[OBSERVATIONS: $1$2]"
    ],
    [/^Son Kaydedilen Gözlemler\s*\((\d+)\)?$/i, "Recent Observations ($1)"],

    // 9. Period-parameterized KPI titles
    [
      /^((?:01\.C|03|CH\.03)\s*\/\/\s*)?(?:III\.\s*)?Kümülatif(?:\s+Token)?\s*\(([^)]+)\)$/i,
      function (_m, pfx, rng) {
        return (pfx || "") + "Cumulative Tokens (" + translateRangeToken(rng) + ")";
      }
    ],
    [
      /^Dönem Hacmi\s*\(([^)]+)\)$/i,
      function (_m, rng) {
        return "Period Volume (" + translateRangeToken(rng) + ")";
      }
    ],
    [
      /^(.+?)\s+Gözlem Penceresi$/i,
      function (_m, rng) {
        return translateRangeToken(rng) + " Observation Window";
      }
    ],

    // 10. Drawer / Inspector / Parent chat references & tooltips
    [/^([·•]\s*)?Ana (?:Sohbet|Görev):\s*(.+)$/i, "$1Main Chat: $2"],
    [/^Talimatlar ve araçlar \(tahmini\):\s*(.+)$/i, "Instructions & tools (est.): $1"],
    [/^Talimat:\s*(.+)$/i, "Instructions: $1"],
    [/^Sohbet:\s*(.+)$/i, "Chat: $1"],
    [/^Boş:\s*(.+)$/i, "Free: $1"],
    [/^Modelin etkin bağlam tavanı\s*\((.+)\)$/i, "Effective model context cap ($1)"],
    [/^Ana sohbet \+ (\d+) alt ajan toplam bağlam kotası$/i, function (_m, n) { return "Combined context cap for main chat + " + n + (n === "1" ? " subagent" : " subagents"); }],
    [/^Hesap (\d+)\s+abonelik planı$/i, "Account $1 subscription plan"],
    [/^Hesap (\d+)\s+hesabını kaldır$/i, "Remove Account $1"],
    [/^Hesap (\d+)\s+planı$/i, "Account $1 plan"],
    [/^(.+?)\s+abonelik planı$/i, "$1 subscription plan"],
    [/^(.+?)\s+hesabını kaldır$/i, "Remove account $1"],
    [/^(.+?)\s+planı$/i, "$1 plan"],
    [/^Görünüm:\s*(.+)$/i, "View: $1"],
    [/^\[ Tur Denetçisi \]\s*—\s*ALT AJAN · (.+)$/, "[ Turn Inspector ] — SUBAGENT · $1"],
    [/^\[ Tur Denetçisi \]\s*—\s*(.+)$/i, "[ Turn Inspector ] — $1"],
    [/^Tümü\s*\((\d+)\)$/i, "All ($1)"],
    [/^Çalışan(?:lar)?\s*\((\d+)\)$/i, "Running ($1)"],
    [/^(?:Yüksek Bağlam\s*>100K|>100K Bağlam)\s*\((\d+)\)$/i, "Context >100K ($1)"],
    [/^HEPSİ\s*\[(\d+)\]$/i, "ALL [$1]"],
    [/^ÇALIŞANLAR\s*\[(\d+)\]$/i, "RUNNING [$1]"],
    [/^YÜKSEK BAĞLAM >100K\s*\[(\d+)\]$/i, "HIGH CONTEXT >100K [$1]"],
    [/^Hesap\s+(\d+)$/, "Account $1"],
    [/^\[ANA\](\s+.*)?$/, "[MAIN]$1"],
    [/^HESAP\s+(\d+)$/, "ACCT $1"],
    // 10. Percent-first numbers and short labels that only appear in some themes
    [/^%(\d+(?:\.\d+)?)(\])?$/, "$1%$2"],
    [/^%(\d+(?:\.\d+)?)\s*dolu$/i, "$1% full"],
    [/^Hesap (\d+):\s*%(\d+(?:\.\d+)?)$/, "Account $1: $2%"],
    [/^([^|·]+):\s*%(\d+(?:\.\d+)?)$/, "$1: $2%"],
    [/^(\S+ \/) 5s$/, "$1 5h"],
    [/^CACHE\s+%(\d+(?:\.\d+)?)$/i, "CACHE $1%"],
    [/^([\d.,]+×)\s*BAZ$/i, "$1 base"],
    [/^(\/\/\s*)?([\d.,]+)\s*ADIM$/, "$1$2 steps"],
    [/^([·•]\s*)?(\+\d+)\s*alt birim$/i, "$1$2 subunits"],
    [/^BARA-(\d+)$/, "BUS-$1"],
    [/^ANA (AG|Antigravity|Codex|Claude)$/, "MAIN $1"],
    [/^ALT AJAN (\/\/ .+)$/, function (_m, rest) { return "SUBAGENT " + rest; }],
    [
      /^(ID:\s*\S+\s*[|·•]\s*)(ANA HAT|ANA SOHBET|Ana Sohbet|Ana Oturum|ANA):\s*(.+)$/,
      function (_m, id, label, title) {
        var en = { "ANA HAT": "MAIN LINE", "ANA SOHBET": "MAIN CHAT", "Ana Sohbet": "Main Chat", "Ana Oturum": "Main Session", "ANA": "MAIN" };
        return id + en[label] + ": " + title;
      }
    ],
    [/^([0-9a-f]{8}) \(Ana: (.+)$/, "$1 (Main: $2"],
    [/^Menzil:\s*(.+?)\s*\(medyan\s+(.+)\)$/, "Range: $1 (median $2)"],
    [/^(\d+)\s*gözlem$/i, function (_m, n) { return n + (n === "1" ? " observation" : " observations"); }],
    [/^(Out .+\|)\s*5s\s+(\S+)$/, "$1 5h $2"],
    [/^7g\s+(\S+)$/, "7d $1"],
    [
      /^(AĞIRLIK MODELİ|ÖĞRENEN MODEL|REGRESYON MODELİ|MODEL|Ağırlık)\s*\((\d+)\s*gözlem(,\s*PRO 1×) BAZ\):\s*(.+)$|^(Ağırlık)\s*\((\d+)\s*gözlem\):\s*(.+)$/i,
      function (_m, label, n, base, rest, label2, n2, rest2) {
        var en = { "AĞIRLIK MODELİ": "WEIGHT MODEL", "ÖĞRENEN MODEL": "LEARNING MODEL", "REGRESYON MODELİ": "REGRESSION MODEL", "MODEL": "MODEL" };
        var tail = (rest || rest2).replace(/GİRİŞ/g, "IN").replace(/ÇIKIŞ/g, "OUT").replace(/KEŞFEDİLEN/g, "LEARNED")
          .replace(/TAHMİNİ/g, "EST.").replace(/5S(?=[\s:])/g, "5H").replace(/7G(?=[\s:])/g, "7D")
          .replace(/5s(?=[\s:])/g, "5h").replace(/7g(?=[\s:])/g, "7d")
          .replace(/UYUM(:?)\s*%([\d.]+)/g, "FIT$1 $2%").replace(/uyum(:?)\s*%([\d.]+)/g, "fit$1 $2%");
        return label ? (en[label] || label) + " (" + n + " OBS" + base + " BASE): " + tail : "Weights (" + n2 + " obs): " + tail;
      }
    ],
    [/^(In [\d.]+x · Ca [\d.]+x · Out [\d.]+x \|) 5s ≈ (\S+) · 7g ≈ (\S+) \(%([\d.]+) uyum\)$/i, "$1 5h ≈ $2 · 7d ≈ $3 (fit $4%)"],
    [/^(?!1 )([\d.,]+[KMB]?) token$/i, "$1 tokens"],
    [/^([\d.,]+[KMB]? \/ [\d.,]+[KMB]?) token$/i, "$1 tokens"],
    [/^HAT-(\d+)$/, "LINE-$1"],
    [/^Hesap (\d+) \(((?:Pro|Ultra) [\d.]+×)\)$/, "Account $1 ($2)"],
    [/^ALT AJAN · (.+)$/, "SUBAGENT · $1"],
    [/^Hesap (\d+) \[((?:Pro|Ultra) [\d.]+×)\]$/, "Account $1 [$2]"],
    [/^(\d+)\s*etkin$/i, "$1 active"],
    [/^Kanal (\d+)$/, "Channel $1"],
    [/^Hesap (\d+) \(((?:AI )?(?:Pro|Ultra) \(?\d+×\)?)\)$/, "Account $1 ($2)"],
    [/^Fider (\d+)$/, "Feeder $1"],
    [/^([0-9a-f]{8}) · Ana: (.+)$/, "$1 · Main: $2"],
    [/^Pro 1× \((\d+) (?:gözlem|obs)\): 5s ~ (\S+) · 7g ~ (\S+)$/, "Pro 1× ($1 obs): 5h ~ $2 · 7d ~ $3"],
    [/^Pro 1× \((\d+)\): 5s ~ (\S+) · 7g ~ (\S+)$/, "Pro 1× ($1): 5h ~ $2 · 7d ~ $3"],
    [/^Profil (\d+)$/, "Profile $1"],
    [/^\[AJN\] (.+)$/, "[SUB] $1"],
    [/^1 ana sohbet bekleme \(IDLE\) durumunda$/, "1 main chat on standby (IDLE)"],
    [/^(\d+) ana sohbet bekleme \(IDLE\) durumunda$/, "$1 main chats on standby (IDLE)"],
    [/^Hesap (\d+) · Özel \(Active\)$/, "Account $1 · Custom (Active)"],
    [/^(.+) · Özel \(Active\)$/, "$1 · Custom (Active)"],
    [/^Hesap (\d+) \[((?:AI )?(?:Pro|Ultra) \(?\d+×\)?)\]$/, "Account $1 [$2]"],
    [/^#(\d+) Hesap (\d+)$/, "#$1 Account $2"],
    [/^(Q\d+) Hesap (\d+)$/, "$1 Account $2"],
    [/^(Q\d+) Fider (\d+)$/, "$1 Feeder $2"]
  ];

  var currentLang = "tr";
  var userSetManually = false;
  var hasEverBeenEn = false;

  function translateText(raw, langOverride) {
    if (raw === null || raw === undefined) return "";
    var str = String(raw);
    var target = normalizeLang(langOverride) || currentLang;

    // Semantic key lookup first (e.g. "kpi.active_sessions")
    if (Object.prototype.hasOwnProperty.call(KEY_DICT, str)) {
      return KEY_DICT[str][target] || KEY_DICT[str].tr || str;
    }

    if (target === "tr") return str;

    var leadMatch = /^\s*/.exec(str);
    var trailMatch = /\s*$/.exec(str);
    var lead = leadMatch ? leadMatch[0] : "";
    var trail = trailMatch ? trailMatch[0] : "";
    var core = str.slice(lead.length, str.length - trail.length);
    if (!core) return str;

    // 1. Direct exact lookup
    if (Object.prototype.hasOwnProperty.call(EXACT_TR_EN, core)) {
      return lead + EXACT_TR_EN[core] + trail;
    }

    // 2. Case/whitespace/ellipsis-normalized lookup
    var upper = isAllUpper(core);
    var nk = normLookupKey(core);
    if (Object.prototype.hasOwnProperty.call(NORM_TR_EN, nk)) {
      var mapped = NORM_TR_EN[nk];
      return lead + (upper ? mapped.toUpperCase() : mapped) + trail;
    }

    // 3. Structural regex rules
    var normalizedCore = core.replace(/\s+/g, " ");
    for (var i = 0; i < PATTERNS.length; i++) {
      var re = PATTERNS[i][0];
      var rep = PATTERNS[i][1];
      if (re.test(normalizedCore)) {
        var res = normalizedCore.replace(re, rep);
        if (upper && typeof rep === "string") {
          res = res.toUpperCase();
        }
        return lead + res + trail;
      }
    }

    // 4. Composite bullet/separator fragments (e.g. "· Ç: 12K" or "· Ö: 45K")
    if (normalizedCore.indexOf("·") !== -1) {
      var parts = normalizedCore.split("·");
      if (parts.length >= 2 && parts.length <= 5) {
        var changed = false;
        var outParts = [];
        for (var p = 0; p < parts.length; p++) {
          var sub = parts[p];
          var trSub = translateText(sub, "en");
          if (trSub !== sub) changed = true;
          outParts.push(trSub);
        }
        if (changed) {
          return lead + outParts.join("·") + trail;
        }
      }
    }

    return str;
  }

  // Lossless WeakMap storage
  var origTextMap = new WeakMap();
  var lastWrittenTextMap = new WeakMap();
  var origAttrMap = new WeakMap();
  var lastWrittenAttrMap = new WeakMap();
  var origKeyTextMap = new WeakMap();
  var lastKeyNodeMap = new WeakMap();
  var origDocTitle = null;
  var lastWrittenDocTitle = null;

  var SKIP_TAGS = {
    SCRIPT: true,
    STYLE: true,
    NOSCRIPT: true,
    TEMPLATE: true,
    TEXTAREA: true
  };
  var TRANSLATABLE_ATTRS = ["placeholder", "title", "aria-label"];

  var applyDepth = 0;

  function shouldSkipElement(el) {
    if (!el || el.nodeType !== 1) return true;
    if (SKIP_TAGS[el.tagName]) return true;
    if (
      el.hasAttribute("data-i18n-skip") ||
      el.classList.contains("ag-info-btn") ||
      el.classList.contains("ag-param-popover")
    ) {
      return true;
    }
    return false;
  }

  function hasSkipAncestor(node) {
    var cur = node && node.nodeType === 1 ? node : node ? node.parentElement : null;
    while (cur && cur.nodeType === 1) {
      if (shouldSkipElement(cur)) return true;
      cur = cur.parentElement;
    }
    return false;
  }

  // While the page loads, the parser may still append to the last open node.
  // Leave it alone; boot() translates whatever was skipped.
  function isStillParsing(node) {
    if (document.readyState !== "loading") return false;
    for (var cur = node; cur && cur !== document.documentElement; cur = cur.parentNode) {
      if (cur.nextSibling) return false;
    }
    return true;
  }

  function getDirectTextNode(el) {
    for (var i = 0; i < el.childNodes.length; i++) {
      var n = el.childNodes[i];
      if (n.nodeType === 3 && n.nodeValue && n.nodeValue.trim()) {
        return n;
      }
    }
    return null;
  }

  function translateExplicitElement(el) {
    var key = el.getAttribute("data-i18n");
    if (key && !isStillParsing(el)) {
      var txtNode = getDirectTextNode(el);
      var orig = origKeyTextMap.get(el);
      var prevNode = lastKeyNodeMap.get(el);
      if (orig === undefined) {
        orig = txtNode ? txtNode.nodeValue : (KEY_DICT[key] ? KEY_DICT[key].tr : "");
        origKeyTextMap.set(el, orig);
      } else if (txtNode) {
        var lw = lastWrittenTextMap.get(txtNode);
        // Detect app-replaced textContent (new Text node OR modified value) so live mode/title is never clobbered
        if (
          (prevNode && txtNode !== prevNode) ||
          (lw !== undefined && txtNode.nodeValue !== lw && txtNode.nodeValue !== orig)
        ) {
          orig = txtNode.nodeValue;
          origKeyTextMap.set(el, orig);
        }
      }

      var desired;
      if (currentLang === "tr") {
        desired = orig || (KEY_DICT[key] ? KEY_DICT[key].tr : "");
      } else {
        // Prefer exact translation of this element's current/original Turkish text.
        // Only fall back to KEY_DICT[key].en when orig still matches the default static key text (or is empty),
        // so dynamically injected conversation titles / live modes never get reverted to static placeholder keys!
        var byOrig = orig ? translateText(orig, "en") : "";
        var keyDef = KEY_DICT[key];
        var matchesStaticKey =
          !orig || (keyDef && keyDef.tr && normLookupKey(orig) === normLookupKey(keyDef.tr));
        if (byOrig && byOrig !== orig) {
          desired = byOrig;
        } else if (matchesStaticKey && keyDef && keyDef.en) {
          desired = keyDef.en;
        } else {
          desired = byOrig || orig;
        }
      }

      if (desired !== undefined && desired !== null) {
        if (txtNode) {
          if (txtNode.nodeValue !== desired) {
            txtNode.nodeValue = desired;
          }
          origTextMap.set(txtNode, orig);
          lastWrittenTextMap.set(txtNode, desired);
          lastKeyNodeMap.set(el, txtNode);
        } else if (desired) {
          var created = document.createTextNode(desired);
          var firstInfo = el.querySelector(":scope > .ag-info-btn");
          if (firstInfo) el.insertBefore(created, firstInfo);
          else el.appendChild(created);
          origTextMap.set(created, orig || desired);
          lastWrittenTextMap.set(created, desired);
          lastKeyNodeMap.set(el, created);
        }
      }
    }

    var attrBindings = [
      ["data-i18n-placeholder", "placeholder"],
      ["data-i18n-title", "title"],
      ["data-i18n-aria", "aria-label"]
    ];
    for (var b = 0; b < attrBindings.length; b++) {
      var kAttr = el.getAttribute(attrBindings[b][0]);
      if (!kAttr) continue;
      var targetAttr = attrBindings[b][1];
      var val = translateText(kAttr, currentLang);
      if (el.getAttribute(targetAttr) !== val) {
        el.setAttribute(targetAttr, val);
      }
    }
  }

  function translateTextNode(node) {
    if (!node || node.nodeType !== 3) return;
    var val = node.nodeValue;
    if (!val || !val.trim()) return;
    var parent = node.parentElement;
    if (!parent || hasSkipAncestor(parent)) return;
    if (parent.hasAttribute("data-i18n")) return;
    if (isStillParsing(node)) return;

    var orig = origTextMap.get(node);
    var lastW = lastWrittenTextMap.get(node);

    if (orig === undefined) {
      orig = val;
      origTextMap.set(node, orig);
    } else if (lastW !== undefined && val !== lastW && val !== orig) {
      // Live SSE render replaced text content -> refresh source truth
      orig = val;
      origTextMap.set(node, orig);
    }

    if (currentLang === "tr") {
      if (val !== orig) {
        node.nodeValue = orig;
      }
      lastWrittenTextMap.set(node, orig);
    } else {
      var en = translateText(orig, "en");
      if (val !== en) {
        node.nodeValue = en;
      }
      lastWrittenTextMap.set(node, en);
    }
  }

  function translateElementAttrs(el) {
    if (!el || el.nodeType !== 1 || shouldSkipElement(el)) return;
    if (hasSkipAncestor(el)) return;

    if (
      el.hasAttribute("data-i18n") ||
      el.hasAttribute("data-i18n-placeholder") ||
      el.hasAttribute("data-i18n-title") ||
      el.hasAttribute("data-i18n-aria")
    ) {
      translateExplicitElement(el);
    }

    var oMap = origAttrMap.get(el);
    var lMap = lastWrittenAttrMap.get(el);

    for (var i = 0; i < TRANSLATABLE_ATTRS.length; i++) {
      var attr = TRANSLATABLE_ATTRS[i];
      if (!el.hasAttribute(attr)) continue;
      if (
        (attr === "placeholder" && el.hasAttribute("data-i18n-placeholder")) ||
        (attr === "title" && el.hasAttribute("data-i18n-title")) ||
        (attr === "aria-label" && el.hasAttribute("data-i18n-aria"))
      ) {
        continue;
      }
      var cur = el.getAttribute(attr);
      if (!cur || !cur.trim()) continue;

      if (!oMap) {
        oMap = {};
        origAttrMap.set(el, oMap);
      }
      if (!lMap) {
        lMap = {};
        lastWrittenAttrMap.set(el, lMap);
      }

      if (oMap[attr] === undefined) {
        oMap[attr] = cur;
      } else if (lMap[attr] !== undefined && cur !== lMap[attr] && cur !== oMap[attr]) {
        oMap[attr] = cur;
      }

      var next = currentLang === "tr" ? oMap[attr] : translateText(oMap[attr], "en");
      if (cur !== next) {
        el.setAttribute(attr, next);
      }
      lMap[attr] = next;
    }
  }

  function translateDocTitle() {
    if (typeof document.title !== "string" || !document.title) return;
    if (origDocTitle === null) {
      origDocTitle = document.title;
    } else if (
      lastWrittenDocTitle !== null &&
      document.title !== lastWrittenDocTitle &&
      document.title !== origDocTitle
    ) {
      origDocTitle = document.title;
    }
    var desired = currentLang === "tr" ? origDocTitle : translateText(origDocTitle, "en");
    if (document.title !== desired) {
      document.title = desired;
    }
    lastWrittenDocTitle = desired;
  }

  function translateRoot(root) {
    var target = root || document.body || document.documentElement;
    if (!target) return;
    // Fast path: untouched TR page needs no full DOM walk except explicit data-i18n
    if (currentLang === "tr" && !hasEverBeenEn) {
      return;
    }

    applyDepth++;
    try {
      if (target === document || target === document.documentElement) {
        translateDocTitle();
        target = document.body || document.documentElement;
      }

      if (target.nodeType === 3) {
        translateTextNode(target);
        return;
      }
      if (target.nodeType !== 1 || shouldSkipElement(target) || hasSkipAncestor(target)) {
        return;
      }

      translateElementAttrs(target);

      var walker = document.createTreeWalker(
        target,
        NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT,
        {
          acceptNode: function (node) {
            if (node.nodeType === 1) {
              if (shouldSkipElement(node)) return NodeFilter.FILTER_REJECT;
              return NodeFilter.FILTER_ACCEPT;
            }
            if (node.nodeType === 3) {
              if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_SKIP;
              return NodeFilter.FILTER_ACCEPT;
            }
            return NodeFilter.FILTER_SKIP;
          }
        }
      );

      var cur;
      while ((cur = walker.nextNode())) {
        if (cur.nodeType === 1) {
          translateElementAttrs(cur);
        } else if (cur.nodeType === 3) {
          translateTextNode(cur);
        }
      }
    } finally {
      applyDepth--;
    }
  }

  // Wrap window.confirm cleanly so native confirmation prompts translate too
  (function wrapNativeConfirm() {
    if (typeof window.confirm !== "function" || window.confirm.__agI18nWrapped) return;
    var origConfirm = window.confirm.bind(window);
    var wrapped = function (msg) {
      return origConfirm(currentLang === "en" ? translateText(msg, "en") : msg);
    };
    wrapped.__agI18nWrapped = true;
    try {
      window.confirm = wrapped;
    } catch (_e) {}
  })();

  // MutationObserver with strict DnD pause
  var pendingNodes = new Set();
  var rafId = 0;
  var MAX_FLUSHES_PER_FRAME = 20;
  var frameFlushes = 0;
  var deferredAfterDrag = false;
  var observer = null;

  function scheduleFlush() {
    if (rafId) return;
    rafId = window.requestAnimationFrame(flushMutations);
  }

  // Observer callbacks run before the browser paints, so translating right away keeps
  // Turkish source text off the screen. The cap stops a loop with another observer.
  function flushBeforePaint() {
    if (frameFlushes >= MAX_FLUSHES_PER_FRAME) {
      scheduleFlush();
      return;
    }
    if (!frameFlushes) {
      window.requestAnimationFrame(function () {
        frameFlushes = 0;
      });
    }
    frameFlushes++;
    flushMutations();
  }

  function hasPendingAncestor(node, batch) {
    for (var cur = node.parentNode; cur; cur = cur.parentNode) {
      if (batch.has(cur)) return true;
    }
    return false;
  }

  function flushMutations() {
    if (rafId) {
      window.cancelAnimationFrame(rafId);
      rafId = 0;
    }
    if (window.__agDndDragging === true) {
      deferredAfterDrag = true;
      return;
    }
    if (!pendingNodes.size) return;
    var batchSet = pendingNodes;
    pendingNodes = new Set();
    var batch = Array.from(batchSet);
    var loading = document.readyState === "loading";

    if (currentLang === "tr" && !hasEverBeenEn) return;

    applyDepth++;
    try {
      for (var i = 0; i < batch.length; i++) {
        var node = batch[i];
        if (!node || !node.isConnected) continue;
        if (loading && hasPendingAncestor(node, batchSet)) continue;
        if (node.nodeType === 3) {
          translateTextNode(node);
        } else if (node.nodeType === 1) {
          if (node.tagName === "TITLE") {
            translateDocTitle();
          } else {
            translateRoot(node);
          }
        }
      }
    } finally {
      applyDepth--;
    }
  }

  function startObserver() {
    if (observer || typeof window.MutationObserver !== "function") return;
    var root = document.documentElement;
    if (!root) return;
    observer = new window.MutationObserver(function (mutations) {
      if (applyDepth > 0) return;
      if (currentLang === "tr" && !hasEverBeenEn) return;
      for (var i = 0; i < mutations.length; i++) {
        var m = mutations[i];
        if (m.type === "characterData") {
          if (m.target) pendingNodes.add(m.target);
        } else if (m.type === "attributes") {
          if (m.target) pendingNodes.add(m.target);
        } else if (m.type === "childList") {
          for (var j = 0; j < m.addedNodes.length; j++) {
            var added = m.addedNodes[j];
            if (added && (added.nodeType === 1 || added.nodeType === 3)) {
              pendingNodes.add(added);
            }
          }
        }
      }
      if (pendingNodes.size) {
        if (window.__agDndDragging === true) {
          deferredAfterDrag = true;
        } else {
          flushBeforePaint();
        }
      }
    });
    observer.observe(root, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: TRANSLATABLE_ATTRS
    });
  }

  window.addEventListener("ag:dndend", function () {
    if (deferredAfterDrag || pendingNodes.size) {
      deferredAfterDrag = false;
      scheduleFlush();
    }
  });

  // Names in the sample data that themes show when the server is unreachable. They stay out of
  // the dictionary so that a real account or chat with the same name is never renamed.
  var DEMO_TR_EN = {
    "Acil Yedek": "Emergency Backup",
    "Ana Araştırma": "Main Research",
    "Ana Geliştirici": "Main Developer",
    "Ana Hesap": "Main Account",
    "Ar-Ge Kümesi": "R&D Cluster",
    "Ar-Ge Ultra 20×": "R&D Ultra 20×",
    "Atölye Ana Hesap": "Atelier Main Account",
    "Atölye Baş Mimar": "Atelier Lead Architect",
    "Atölye Ultra": "Atelier Ultra",
    "CH-01 Ana": "CH-01 Main",
    "CH-02 Stüdyo": "CH-02 Studio",
    "CH-03 Küme": "CH-03 Cluster",
    "Deney Atölyesi": "Experiment Workshop",
    "Deneysel Kalibrasyon": "Experimental Calibration",
    "Dessau Ana": "Dessau Main",
    "Hesaplamalı Küme": "Compute Cluster",
    "IRIX_Kurumsal_20x": "IRIX_Enterprise_20x",
    "Kişisel Eskiz Defteri": "Personal Sketchbook",
    "Kişisel Pro": "Personal Pro",
    "Kurumsal Stüdyo": "Enterprise Studio",
    "Küme 20×": "Cluster 20×",
    "Lab_Ozel_Kota": "Lab_Custom_Quota",
    "NeXT_Ana_Muhendis": "NeXT_Lead_Engineer",
    "Paris Yayın Kolektifi": "Paris Publishing Collective",
    "Stüdyo Ana Hesap": "Studio Main Account",
    "Stüdyo Ultra": "Studio Ultra",
    "SunOS_Yedek_Pro": "SunOS_Backup_Pro",
    "Sınır Deneyleri": "Limit Experiments",
    "Test Ortamı": "Test Environment",
    "Test Profili": "Test Profile",
    "Test Sandığı": "Test Sandbox",
    "Tipografi Kümesi": "Typography Cluster",
    "Weimar Stüdyo": "Weimar Studio",
    "Yedek Pro": "Backup Pro",
    "Yedek Test": "Backup Test",
    "Yedek Test Hattı": "Backup Test Line",
    "Özel Deneysel": "Custom Experimental",
    "1440×900 Taşma & Sözdizimi Denetimi": "1440×900 Overflow & Syntax Check",
    "1991 NeXTSTEP İş İstasyonu ve Fransız Fanzin Folyosu": "1991 NeXTSTEP Workstation and French Fanzine Folio",
    "2. Dalga Deneysel Arayüz Mimarisi ve Telemetri": "Wave 2 Experimental UI Architecture and Telemetry",
    "60fps FLIP Hesap Sürükle-Bırak Motoru": "60fps FLIP Account Drag-and-Drop Engine",
    "Birim Testler": "Unit Tests",
    "Plan Çarpanı": "Plan Multiplier",
    "Şema İnceleme": "Schema Review",
    "Antigravity Canlı Monitör Tasarım Keşfi": "Antigravity Live Monitor Design Exploration",
    "Apple HIG Kuralları & Tema 18–20": "Apple HIG Rules & Themes 18–20",
    "Apple HIG Kuralları ve Tema 18–19 Tasarımı": "Apple HIG Rules and Theme 18–19 Design",
    "Apple Liquid Glass & Pro Studio Tema Mimarisi": "Apple Liquid Glass & Pro Studio Theme Architecture",
    "Arayüz Tasarım Taslakları ve Telemetri Mimarisi": "UI Design Drafts and Telemetry Architecture",
    "Arayüz Tasarım Taslakları ve Yerel Telemetri Mimarisi": "UI Design Drafts and Local Telemetry Architecture",
    "Artımlı Byte-Offset Log Okuyucu ve Önbellek Katmanı": "Incremental Byte-Offset Log Reader and Cache Layer",
    "Artımlı JSONL Byte-Offset Okuyucu Optimizasyonu": "Incremental JSONL Byte-Offset Reader Optimization",
    "Artımlı JSONL Okuyucu ve Byte-Offset Optimizasyonu": "Incremental JSONL Reader and Byte-Offset Optimization",
    "Artımlı JSONL Okuyucu ve Önbellek Optimizasyonu": "Incremental JSONL Reader and Cache Optimization",
    "Artımlı transcript.jsonl Byte-Offset Okuyucu Optimizasyonu": "Incremental transcript.jsonl Byte-Offset Reader Optimization",
    "Artımlı transcript.jsonl Okuyucu Performans İyileştirmesi": "Incremental transcript.jsonl Reader Performance Work",
    "Bağımsız Windows Başlatıcısı (start.bat) Soket Yoklaması": "Standalone Windows Launcher (start.bat) Socket Probe",
    "Bloomberg Terminali & Endüstriyel Donanım Taslakları": "Bloomberg Terminal & Industrial Hardware Drafts",
    "Byte-offset önbellek doğrulaması": "Byte-offset cache verification",
    "Canlı Telemetri Arayüz Taslakları ve Swarm Mimarisi": "Live Telemetry UI Drafts and Swarm Architecture",
    "Deneysel Anti-AI Tasarım Dili ve Swarm Koordinasyonu": "Experimental Anti-AI Design Language and Swarm Coordination",
    "Dosya değişim imzası testi": "File change signature test",
    "Dosya değişim imzası ve mtime_ns doğrulaması": "File change signature and mtime_ns verification",
    "E-Ink Carta 1300 & ISA-101 SCADA Sinoptik HMI": "E-Ink Carta 1300 & ISA-101 SCADA Synoptic HMI",
    "E-Ink Carta 1300 Monokrom & SCADA Sinoptik Taslakları": "E-Ink Carta 1300 Monochrome & SCADA Synoptic Drafts",
    "E-Ink Carta Okuyucu ve Endüstriyel SCADA Mimik Diyagramı": "E-Ink Carta Reader and Industrial SCADA Mimic Diagram",
    "Eski accounts.json Şema Kontrolü": "Legacy accounts.json Schema Check",
    "Fransız Atölye Fanzini ve NeXTSTEP İş İstasyonu": "French Atelier Fanzine and NeXTSTEP Workstation",
    "Galeri ve /drafts Sunucu Rotalaması": "Gallery and /drafts Server Routing",
    "Japon Washi Defteri ve Apollo Uçuş Konsolu": "Japanese Washi Ledger and Apollo Flight Console",
    "Kalite ve Sözdizimi Doğrulama İşçisi": "Quality and Syntax Verification Worker",
    "Kalite ve Sözdizimi Doğrulayıcı": "Quality and Syntax Verifier",
    "Konstrüktivist Izgara ve İkinci Dalga Tasarımlar": "Constructivist Grid and Second-Wave Designs",
    "Masaüstü Monitör ve Sıcak Obsidyen Kokpit": "Desktop Monitor and Warm Obsidian Cockpit",
    "Masaüstü ve Gece Kokpiti Taslakları": "Desktop and Night Cockpit Drafts",
    "NeXTSTEP / Motif Pencere Yöneticisi ve 2. Dalga Arayüz Mimarisi": "NeXTSTEP / Motif Window Manager and Wave 2 UI Architecture",
    "OLS Ağırlık Doğrulaması": "OLS Weight Verification",
    "OLS Regresyon Kota Tahmin Motoru Doğrulaması": "OLS Regression Quota Estimator Verification",
    "Paris Atölye Fanzin & NeXTSTEP İş İstasyonu": "Paris Atelier Fanzine & NeXTSTEP Workstation",
    "Plan-Normalize OLS Kota Regresyon Kalibrasyonu": "Plan-Normalized OLS Quota Regression Calibration",
    "Plan-Normalize OLS Kota Regresyon Motoru Testi": "Plan-Normalized OLS Quota Regression Engine Test",
    "Plan-Normalize OLS Kota Tahmin Motoru Doğrulaması": "Plan-Normalized OLS Quota Estimator Verification",
    "Plan-Normalize OLS Kota Tahmin Motoru Kalibrasyonu": "Plan-Normalized OLS Quota Estimator Calibration",
    "Plan-Normalize OLS Regresyon Kota Motoru Doğrulaması": "Plan-Normalized OLS Regression Quota Engine Verification",
    "Plan-Normalize OLS Regresyon Motoru Doğrulaması": "Plan-Normalized OLS Regression Engine Verification",
    "Plan-Normalize OLS Regresyon Motoru ve Çoklu Abonelik Katmanları": "Plan-Normalized OLS Regression Engine and Multiple Subscription Tiers",
    "SCADA Sinoptik Bara Diyagramı ve Swarm Dağıtım Şebekesi": "SCADA Synoptic Busbar Diagram and Swarm Distribution Grid",
    "Statik Taslak Rotaları ve Galeri Kabuğu": "Static Draft Routes and Gallery Shell",
    "Statik Taslak Rotaları ve Galeri İndeksi": "Static Draft Routes and Gallery Index",
    "Sunucu /drafts Rotalaması ve Galeri": "Server /drafts Routing and Gallery",
    "Sözdizimi ve Anti-AI Kalite Denetimi": "Syntax and Anti-AI Quality Check",
    "Sözdizimi ve Anti-AI Kalite Kapısı İşçisi": "Syntax and Anti-AI Quality Gate Worker",
    "TR/EN i18n ve Parametre İpuçları": "TR/EN i18n and Parameter Tooltips",
    "Taslak Doğrulama ve Sözdizimi Denetimi": "Draft Verification and Syntax Check",
    "Taşma & DOM Sözdizimi Denetimi": "Overflow & DOM Syntax Check",
    "Tufte Sparkline & Bauhaus Atölye Arayüzleri": "Tufte Sparkline & Bauhaus Atelier UIs",
    "Windows Başlatıcı Betiği (start.bat) Port Kontrolü": "Windows Launcher Script (start.bat) Port Check",
    "Windows Başlatıcı Betiği Port Kontrolü": "Windows Launcher Script Port Check",
    "Windows Başlatıcı Betiği Port Yoklaması": "Windows Launcher Script Port Probe",
    "Windows Başlatıcı start.bat Port 8765 Kontrolü": "Windows Launcher start.bat Port 8765 Check",
    "Windows PowerShell start.bat Port 8765 Başlatıcı Kontrolü": "Windows PowerShell start.bat Port 8765 Launcher Check",
    "accounts.json Geriye Dönük Uyumluluk Kontrolü": "accounts.json Backward Compatibility Check",
    "Çoklu Arayüz Taslakları ve Yerel Telemetri Mimarisi": "Multiple UI Drafts and Local Telemetry Architecture",
    "Çoklu Hesap Geçiş Zaman Damgası Denetimi": "Multi-Account Switch Timestamp Check",
    "Çoklu Plan Çarpanı Regresyon Birim Testleri": "Multi-Plan Multiplier Regression Unit Tests",
    "Önbellek imzası ve dosya boyutu karşılaştırması": "Cache signature and file size comparison",
    "İki Dilli TR/EN ve İpucu Altyapısı": "Bilingual TR/EN and Tooltip Infrastructure",
    "İkinci Dalga Deneysel Arayüz Folyoları ve Mimarlık Seçkisi": "Second-Wave Experimental UI Folios and Architecture Selection",
    "İkinci Dalga Deneysel Telemetri Mimarileri": "Second-Wave Experimental Telemetry Architectures",
    "İkinci Dalga Sözdizimi ve Tasarım Denetçisi": "Second-Wave Syntax and Design Checker",
    "İskandinav & Brutalist Arayüz Taslağı": "Nordic & Brutalist UI Draft",
    "İsviçre Editoryal & Grafit Mühendislik Taslakları": "Swiss Editorial & Graphite Engineering Drafts",
    "Editoryal ve Grafit Taslaklar": "Editorial and Graphite Drafts",
    "Terminal ve Endüstriyel Taslaklar": "Terminal and Industrial Drafts",
    "Galeri ve Statik Rota": "Gallery and Static Route",
    "Kalite ve Kural Denetçisi": "Quality and Rules Checker",
    "Japon Washi ve Apollo FIDO Konsolu": "Japanese Washi and Apollo FIDO Console",
    "Washi Defteri ve Apollo FIDO": "Washi Ledger and Apollo FIDO",
    "Washi ve Apollo FIDO": "Washi and Apollo FIDO",
    "Tufte Monograf ve Bauhaus Atölye": "Tufte Monograph and Bauhaus Atelier",
    "Tufte Monografi ve Bauhaus Atölyesi": "Tufte Monograph and Bauhaus Atelier",
    "Tufte ve Bauhaus Atölyesi": "Tufte and Bauhaus Atelier",
    "E-Ink Carta ve SCADA Mimik": "E-Ink Carta and SCADA Mimic",
    "E-Ink Carta ve SCADA Mimik Diyagramı": "E-Ink Carta and SCADA Mimic Diagram",
    "Fransız Zine ve İş İstasyonu": "French Zine and Workstation",
    "Anti-AI Kalite Denetçisi": "Anti-AI Quality Checker",
    "Denetim ve Doğrulama": "Inspection and Verification",
    "Kalite Denetçisi": "Quality Checker",
    "API Sözleşme Ön İnceleme Ajanı": "API Contract Pre-Review Agent",
    "API Şema Ön İnceleme Ajanı": "API Schema Pre-Review Agent",
    "Birim Test Koşucusu": "Unit Test Runner",
    "Plan Çarpanı Uyum Kontrolü": "Plan Multiplier Fit Check",
    "Plan Çarpanı Ölçekleme Kontrolü": "Plan Multiplier Scaling Check",
    "Regresyon Birim Test Koşucusu": "Regression Unit Test Runner",
    "regresyon-analiz": "regression-analysis",
    "regresyon-test": "regression-test",
    "veri-denetimi": "data-audit",
    "veri-migrasyon": "data-migration",
    "Şema Uyumluluk Ön İnceleme": "Schema Compatibility Pre-Review",
    "Alt Ajan": "Subagent"
  };

  function translateDemo(value) {
    if (currentLang !== "en") return value;
    if (typeof value === "string") {
      return value.split(" · ").map(function (part) {
        if (Object.prototype.hasOwnProperty.call(DEMO_TR_EN, part)) return DEMO_TR_EN[part];
        return part.replace(/^Swarm İşçisi @/, "Swarm Worker @");
      }).join(" · ");
    }
    if (Array.isArray(value)) return value.map(translateDemo);
    if (value && typeof value === "object") {
      var out = {};
      Object.keys(value).forEach(function (k) { out[k] = translateDemo(value[k]); });
      return out;
    }
    return value;
  }

  function setLang(lang, opts) {
    var next = normalizeLang(lang) || "tr";
    var options = opts || {};
    var prev = currentLang;
    if (!options.fromRemoteSync) {
      userSetManually = true;
    }
    if (next === "en") hasEverBeenEn = true;
    currentLang = next;
    document.documentElement.lang = next;
    persistLocalLang(next);
    if (!options.skipRemote) {
      persistRemoteLang(next);
    }

    if (document.body) {
      translateRoot(document.documentElement);
    }

    if (prev !== next || options.forceEvent) {
      try {
        var ev = new CustomEvent("ag:langchange", {
          detail: { lang: next, prev: prev }
        });
        window.dispatchEvent(ev);
        document.dispatchEvent(
          new CustomEvent("ag:langchange", {
            detail: { lang: next, prev: prev }
          })
        );
      } catch (_e) {}
    }
    return currentLang;
  }

  function registerDict(entries) {
    if (!entries || typeof entries !== "object") return;
    var ks = Object.keys(entries);
    for (var i = 0; i < ks.length; i++) {
      var k = ks[i];
      var v = entries[k];
      if (typeof v === "string") {
        addEntry(k, v);
      } else if (v && typeof v === "object") {
        KEY_DICT[k] = { tr: v.tr || k, en: v.en || v.tr || k };
        if (v.tr && v.en) addEntry(v.tr, v.en);
      }
    }
  }

  // Initialize language synchronously
  var qLang = readQueryLang();
  var initLang =
    qLang ||
    readServerLang() ||
    readStorageLang() ||
    readCookieLang() ||
    normalizeLang(document.documentElement.lang) ||
    "tr";

  if (!SUPPORTED[initLang]) initLang = "tr";
  currentLang = initLang;
  if (currentLang === "en") hasEverBeenEn = true;
  document.documentElement.lang = currentLang;

  if (qLang) {
    persistLocalLang(qLang);
    persistRemoteLang(qLang);
  } else if (isHttpOrigin()) {
    // Sync authoritative server preference from accounts.json if user hasn't toggled manually
    try {
      window
        .fetch("/api/ui/lang", { cache: "no-store" })
        .then(function (r) {
          return r.ok ? r.json() : null;
        })
        .then(function (d) {
          if (userSetManually || !d) return;
          var srv = normalizeLang(d.uiLang || d.lang);
          if (srv && srv !== currentLang) {
            setLang(srv, { skipRemote: true, fromRemoteSync: true });
          }
        })
        .catch(function () {});
    } catch (_e) {}
  }

  window.AG_I18N = {
    __loaded: true,
    version: "1.0.0",
    keys: KEY_DICT,
    getLang: function () {
      return currentLang;
    },
    setLang: setLang,
    t: translateText,
    translateRoot: translateRoot,
    translateDemo: translateDemo,
    registerDict: registerDict
  };

  function boot() {
    startObserver();
    if (currentLang === "en") {
      translateRoot(document.documentElement);
    }
  }

  if (document.readyState === "loading") {
    startObserver();
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
