(function () {
  "use strict";

  if (window.AG_TOOLTIPS && window.AG_TOOLTIPS.__loaded) return;

  // 36 Canonical Bilingual Parameter Tooltip Definitions (ui_audit_report.md §4.1–4.5)
  var TIPS = {
    kpi_active_sessions: {
      title: { tr: "Aktif İşlenen Sohbet", en: "Active Sessions" },
      body: {
        tr: "Şu anda yanıt üreten (Düşünüyor…) veya araç çalıştıran ana sohbet ve bağlı alt ajanların anlık sayısıdır.",
        en: "Live count of main conversations and linked subagents currently thinking or executing tools."
      }
    },
    kpi_active_context: {
      title: { tr: "Aktif Bağlam Yükü", en: "Active Context Load" },
      body: {
        tr: "Yalnızca şu an çalışan (aktif) oturumların mevcut bağlam pencerelerinde tutulan toplam anlık token yüküdür.",
        en: "Combined current context-window token load across currently active sessions."
      }
    },
    kpi_cumulative_tokens: {
      title: { tr: "Kümülatif Token Hacmi", en: "Cumulative Tokens" },
      body: {
        tr: "Seçili zaman aralığında (24s / 7g / Tümü) tüm model turlarında işlenen toplam girdi, önbellek okuması ve çıktı token hacmidir.",
        en: "Total input, cache-read, and output tokens processed across all model turns in the selected time range."
      }
    },
    kpi_cache_hit: {
      title: { tr: "Ortalama Cache İsabeti", en: "Average Cache Hit Rate" },
      body: {
        tr: "Toplam prompt girdisi içinde önbellekten (cache_read) karşılanan paydır: Cache / (Input + Cache). Yüksek oran kota tüketimini ciddi azaltır (varsayılan ağırlık 0.10×).",
        en: "Share of prompt tokens served from cache: Cache / (Input + Cache). Higher hit rates dramatically reduce quota burn (default weight 0.10×)."
      }
    },
    data_source_mode: {
      title: { tr: "Veri Kaynağı Modu", en: "Data Source Mode" },
      body: {
        tr: "Verilerin yalnızca yerel transcript.jsonl dosyalarından mı (Disk Modu) yoksa Antigravity yerel ConversationService API + Disk hibritinden mi okunduğunu gösterir. Sıfır LLM tokenı harcar.",
        en: "Shows whether telemetry reads local transcript.jsonl files only (Disk Mode) or hybrid ConversationService API + Disk. Consumes zero LLM tokens."
      }
    },
    time_range: {
      title: { tr: "Zaman Aralığı Filtresi", en: "Time Range Filter" },
      body: {
        tr: "KPI toplamları ve sohbet listesi için kullanılan zaman penceresini (24s / 7g / Tümü) filtreler; hesap kota pencerelerini etkilemez.",
        en: "Filters KPI totals and listed conversations by time window (24h / 7d / All) without altering account quota windows."
      }
    },
    context_cap_ref: {
      title: { tr: "Referans Bağlam Tavanı", en: "Reference Context Ceiling" },
      body: {
        tr: "Bağlam doluluk çubuğunun %100 referans tavanını belirler. Otomatik kipte her modelin doğal penceresi kullanılır (Claude 200K, Gemini 4 512K, Gemini 3 1M).",
        en: "Sets the 100% denominator for context bars. Auto mode uses each model's native window (200K Claude, 512K Gemini 4, 1M Gemini 3)."
      }
    },
    autostart: {
      title: { tr: "Otomatik Başlat", en: "Launch at Login" },
      body: {
        tr: "Bilgisayar açıldığında yerel izleme sunucusunun arka planda sessizce başlatılıp başlatılmayacağını belirler; tercih accounts.json içinde saklanır.",
        en: "Controls whether the local monitor server launches silently in the background on OS login; persisted in accounts.json."
      }
    },
    col_status: {
      title: { tr: "Çalışma Durumu", en: "Run Status" },
      body: {
        tr: "Sohbetin anlık çalışma durumunu (Düşünüyor…, Araç çalışıyor…, Alt Ajan (N), İptal veya Boşta) gerçek zamanlı gösterir.",
        en: "Real-time run state of the conversation (Thinking…, Tool running…, Subagent (N), Cancelling, or Idle)."
      }
    },
    col_conversation: {
      title: { tr: "Sohbet & Son Aktivite", en: "Chat & Last Activity" },
      body: {
        tr: "Ana sohbetin başlığı, kısa UUID kimliği, son hareket zamanı ve toplam adım sayısıdır. Alt ajanı bulunan satırlara tıklayarak bireysel kırılımı açabilirsiniz.",
        en: "Conversation title, short UUID, last activity time, and step count. Click rows with subagents to expand individual breakdowns."
      }
    },
    col_subagents: {
      title: { tr: "Alt Ajanlar & Swarm", en: "Subagents & Swarm" },
      body: {
        tr: "Bu ana sohbete bağlı swarm işçileri (Swarm) ve alt ajanların (Alt Ajan) sayısını ve o an aktif olanları gösterir.",
        en: "Count of linked swarm workers and subagents spawned under this parent conversation, highlighting currently active ones."
      }
    },
    col_model_tool: {
      title: { tr: "Model & Son Araç", en: "Model & Last Tool" },
      body: {
        tr: "Sohbette en son yanıt üreten LLM model kimliğini ve tetiklenen en son araç çağrısını (read_file, run_command vb.) gösterir.",
        en: "Most recent LLM model identifier and the latest tool call invoked in this session."
      }
    },
    col_context: {
      title: { tr: "Anlık Bağlam (Context)", en: "Current Context" },
      body: {
        tr: "Son model turunda bağlam penceresinde bulunan toplam token (Input + Cache + Output) ve model tavanına göre doluluk oranıdır.",
        en: "Latest turn context-window occupancy (Input + Cache + Output) and fill percentage against the model ceiling."
      }
    },
    col_cumulative: {
      title: { tr: "Kümülatif Token", en: "Cumulative Tokens" },
      body: {
        tr: "Oturumun başından beri tüm turlarda tüketilen toplam token hacmi ve Girdi (In) / Önbellek (Cache) / Çıktı (Out) dağılımıdır.",
        en: "Total tokens accumulated across all turns since session start, broken down into Input / Cache / Output."
      }
    },
    col_sigma_rollup: {
      title: { tr: "Σ Kümülatif Alt Ajan Toplamı", en: "Σ Subagent Rollup" },
      body: {
        tr: "Σ işareti, gösterilen değerin ana sohbet + bağlı tüm swarm işçileri ve alt ajanların kümülatif toplamı olduğunu belirtir. Satıra tıklayarak bireysel değerleri açın.",
        en: "The Σ badge indicates a rolled-up total combining the main chat plus all linked swarm workers and subagents. Click the row to inspect individual rows."
      }
    },
    col_cache_pct: {
      title: { tr: "Cache % (Önbellek Oranı)", en: "Cache % (Hit Ratio)" },
      body: {
        tr: "Bu oturumdaki Cache Read / (Input + Cache Read) oranıdır; tekrarlanan prompt bağlamının önbellekten ne kadar verimli okunduğunu ölçer.",
        en: "Prompt cache hit ratio — Cache Read / (Input + Cache Read) — measuring how efficiently repeated context is reused."
      }
    },
    col_sparkline: {
      title: { tr: "Bağlam Büyüme Eğilimi", en: "Context Growth Trend" },
      body: {
        tr: "Oturumun son 24 model turundaki bağlam penceresi büyüme eğrisini gösteren mini zaman serisi grafiğidir.",
        en: "Sparkline chart showing context-window growth across the last 24 planner turns in this session."
      }
    },
    quota_5h_window: {
      title: { tr: "5 Saatlik Kota Penceresi", en: "5-Hour Quota Window" },
      body: {
        tr: "Son 5 saatlik kayan penceredeki ağırlıklı Gemini token tüketimi, tahmini kalan % ve pencerenin yenilenmesine kalan süredir (Claude turları hariç).",
        en: "Rolling 5-hour weighted Gemini token usage, estimated remaining quota %, and countdown until window reset (Claude turns excluded)."
      }
    },
    quota_7d_window: {
      title: { tr: "7 Günlük Kota Penceresi", en: "7-Day Quota Window" },
      body: {
        tr: "Son 7 günlük (168 saatlik) kayan penceredeki ağırlıklı Gemini token tüketimi, tahmini kalan % ve bu hesaptaki toplam model tur sayısıdır.",
        en: "Rolling 7-day (168h) weighted Gemini token consumption, estimated remaining quota %, and total model turns recorded on this account."
      }
    },
    plan_tier: {
      title: { tr: "Abonelik Planı & Çarpan", en: "Subscription Plan & Multiplier" },
      body: {
        tr: "Hesabın Google AI kota çarpanıdır: Pro (1×), Ultra (5×), Ultra (20×) veya Özel Limit. Özel dışındaki planlar öğrenilen Pro 1× tabanından otomatik ölçeklenir.",
        en: "Account Google AI quota multiplier: Pro (1×), Ultra (5×), Ultra (20×), or Custom. Non-custom plans auto-scale from the learned Pro 1× baseline."
      }
    },
    account_active: {
      title: { tr: "Aktif Kayıt Hesabı", en: "Active Recording Account" },
      body: {
        tr: "Yeni oluşan Gemini model turlarının hangi hesaba yazılacağını belirler; Aktif Yap tıklandığında zaman damgalı geçiş (switches) kaydedilir.",
        en: "Determines which account receives newly recorded Gemini turns; clicking Set Active logs a timestamped account switch boundary."
      }
    },
    account_manual_limits: {
      title: { tr: "Manuel Özel Limitler", en: "Manual Custom Limits" },
      body: {
        tr: "Yalnızca Özel Limit planlı hesaplarda 5 saatlik ve 7 günlük ağırlıklı token tavanlarını elle belirlemenizi sağlar; OLS toplu uygulamasından etkilenmez.",
        en: "Manually configures 5-hour and 7-day weighted token caps for Custom-plan accounts; unaffected when applying learned OLS limits."
      }
    },
    account_dnd: {
      title: { tr: "Sürükle-Bırak Hesap Sıralama", en: "Drag-and-Drop Reordering" },
      body: {
        tr: "Hesap kartlarını tutup sürükleyerek sırasını değiştirebilirsiniz; yeni sıra accounts.json dosyasına atomik ve kalıcı olarak kaydedilir.",
        en: "Grab and drag account cards to reorder them; the new sequence is atomically persisted in accounts.json."
      }
    },
    claude_exclusion: {
      title: { tr: "Claude Turları Hariç", en: "Claude Turns Excluded" },
      body: {
        tr: "Claude / Anthropic modelleri ayrı kota havuzuna sahip olduğundan Google Gemini 5s/7g hesap kota sayaçlarına dahil edilmez.",
        en: "Claude / Anthropic turns draw from a separate quota pool and are excluded from Google Gemini 5h/7d account meters."
      }
    },
    calib_remain_pct: {
      title: { tr: "Kota Yüzde Kalibrasyonu", en: "Quota % Calibration" },
      body: {
        tr: "Antigravity arayüzünde gördüğünüz gerçek kalan 5s/7g % değerini girin; anlık göstergeler sabitlenir ve gözlem çiftleri OLS öğrenme motorunu eğitir.",
        en: "Enter the actual remaining 5h/7d % seen in Antigravity to anchor the meter immediately and feed observation pairs into the OLS learner."
      }
    },
    calib_reset_window: {
      title: { tr: "Pencere Sıfırlama (%100)", en: "Window Reset (100%)" },
      body: {
        tr: "Seçili hesabın 5 saatlik veya 7 günlük kotası %100'e yenilendiğinde yeni başlangıç işaretçisi kaydeder; geçmiş öğrenme çiftleri bozulmadan korunur.",
        en: "Records a fresh 100% window-reset boundary when a 5h or 7d quota refreshes while preserving past learning pairs."
      }
    },
    ols_weights: {
      title: { tr: "Öğrenilen Token & Model Ağırlıkları", en: "Learned Token & Model Weights" },
      body: {
        tr: "Gözlemlerinizden otomatik olarak hem token ağırlıklarını (In 1.0×, Cache, Out) hem de model ailesi bazlı kota çarpanlarını öğrenir. Yeni veya gelecekteki modeller yeterli gözlem birikene kadar nötr olarak 1.0× çarpanıyla başlar.",
        en: "Automatically learns both token weights (In 1.0×, Cache, Out) and per-model-family quota multipliers from your observations. New or future models start neutrally at 1.0× until enough observations accumulate."
      }
    },
    ols_pro_base: {
      title: { tr: "Plan-Normalize OLS (Pro 1× Baz)", en: "Plan-Normalized OLS (Pro 1× Base)" },
      body: {
        tr: "Farklı planlardaki (1× / 5× / 20×) gözlemlerin plan çarpanına bölünerek ortak AI Pro (1×) tabanında kestirilen %100 5s/7g kota limitidir.",
        en: "Estimated 100% quota limits normalized to a common AI Pro (1×) baseline by dividing observations across 1×/5×/20× plans by their multipliers."
      }
    },
    ols_pairs_fit: {
      title: { tr: "Fark Çiftleri & Uyum Skoru", en: "Delta Pairs & Fit Score" },
      body: {
        tr: "Aynı hesap içi ardışık gözlemlerden sıfırlama sınırı geçmeden çıkarılan Δ% / Δtoken çifti sayısını ve regresyon tutarlılık yüzdesini gösterir.",
        en: "Shows same-account Δ% / Δtoken difference pairs extracted without crossing resets, plus regression fit consistency %."
      }
    },
    ols_apply_learned: {
      title: { tr: "Öğrenilen Limitleri Uygula", en: "Apply Learned Limits" },
      body: {
        tr: "Keşfedilen AI Pro (1×) temel limitlerini Özel dışındaki tüm hesaplara kendi plan çarpanıyla (round(ProBaz × çarpan)) uygular; Özel hesaplara dokunmaz.",
        en: "Applies inferred AI Pro (1×) base limits across all non-custom accounts via round(ProBase × multiplier), leaving Custom accounts untouched."
      }
    },
    obs_history: {
      title: { tr: "Gözlem Kayıt Geçmişi", en: "Observation History" },
      body: {
        tr: "Daha önce kaydettiğiniz % kalibrasyon noktalarını listeler; hatalı girilmiş bir gözlemi silerek OLS tahminini anında yeniden hesaplayabilirsiniz.",
        en: "Lists previous % calibration checkpoints so you can inspect or delete inaccurate entries and immediately recompute OLS limits."
      }
    },
    drawer_base_instructions: {
      title: { tr: "Taban Talimat & Araç Şeması", en: "Base Instructions & Tool Schemas" },
      body: {
        tr: "Oturumun ilk turundan ölçülen sabit sistem talimatları, kurallar ve araç şemalarının bağlamda kapladığı tahmini taban token yüküdür.",
        en: "Estimated baseline context footprint of system prompts, rules, and tool schemas measured on the session's first turn."
      }
    },
    drawer_conv_tokens: {
      title: { tr: "Sohbet & Mesaj Geçmişi Yükü", en: "Conversation History Load" },
      body: {
        tr: "Taban talimatların üzerine biriken kullanıcı iletileri, model yanıtları ve araç çıktılarının mevcut bağlamda kapladığı token payıdır.",
        en: "Portion of the active context window occupied by user messages, model responses, and tool outputs beyond base instructions."
      }
    },
    drawer_free_context: {
      title: { tr: "Kalan Boş Bağlam Alanı", en: "Remaining Free Context" },
      body: {
        tr: "Seçili oturumun model bağlam tavanına ulaşmadan önce kalan tahmini kullanılabilir token boşluğudur.",
        en: "Estimated remaining context-window headroom before reaching the model's maximum context ceiling."
      }
    },
    drawer_turn_breakdown: {
      title: { tr: "Tur Bazlı Token Dökümü", en: "Turn-by-Turn Token Breakdown" },
      body: {
        tr: "Her model turunda yeni işlenen girdi (Input), önbellekten okunan (Cache), üretilen yanıt (Output), kümülatif bağlam ve çağrılan araçları listeler.",
        en: "Lists fresh Input tokens, Cache Read tokens, generated Output tokens, cumulative Context size, and invoked tools for every turn."
      }
    },
    theme_met_scada_tufte: {
      title: { tr: "Tema Telemetri Metaforu", en: "Theme Telemetry Metaphor" },
      body: {
        tr: "MET: sayfa açılışından beri geçen görev süresi; Veri-Mürekkep: Tufte kutusuz yoğunluk ilkesi; Fider/Bara/Şalter: aktif hesap güç hattı gösterimidir.",
        en: "MET: mission elapsed time since load; Data-Ink: Tufte's frameless density principle; Feeder/Busbar/Breaker: account power-line representation."
      }
    }
  };

  // Seamless alias map (supports Themes 18 & 19 data-param keys + alternate shorthand keys)
  var PARAM_ALIASES = {
    active_sessions: "kpi_active_sessions",
    active_chats: "kpi_active_sessions",
    active_context: "kpi_active_context",
    cumulative_tokens: "kpi_cumulative_tokens",
    cache_hit: "kpi_cache_hit",
    data_source: "data_source_mode",
    data_mode: "data_source_mode",
    context_ceiling: "context_cap_ref",
    col_session: "col_conversation",
    col_chat: "col_conversation",
    col_agents: "col_subagents",
    col_model: "col_model_tool",
    col_tokens: "col_cumulative",
    col_cache: "col_cache_pct",
    col_trend: "col_sparkline",
    table_status: "col_status",
    table_chat: "col_conversation",
    table_agents: "col_subagents",
    table_model: "col_model_tool",
    table_context: "col_context",
    table_tokens: "col_cumulative",
    table_cache: "col_cache_pct",
    table_trend: "col_sparkline",
    sigma_rollup: "col_sigma_rollup",
    subagent_rollup: "col_sigma_rollup",
    quota_5h: "quota_5h_window",
    quota_7d: "quota_7d_window",
    quota_sync: "calib_remain_pct",
    calib_sync: "calib_remain_pct",
    quota_reset: "calib_reset_window",
    quota_reset_5h: "calib_reset_window",
    quota_reset_7d: "calib_reset_window",
    ols_learning: "ols_pro_base",
    ols_engine: "ols_pro_base",
    apply_learned: "ols_apply_learned",
    observations: "obs_history",
    turn_inspector: "drawer_turn_breakdown",
    inspector_turns: "drawer_turn_breakdown",
    inspector_instructions: "drawer_base_instructions",
    token_input: "drawer_turn_breakdown",
    token_cache: "drawer_turn_breakdown",
    token_output: "drawer_turn_breakdown"
  };

  function resolveTipKey(raw) {
    if (!raw) return null;
    var k = String(raw).trim();
    if (TIPS[k]) return k;
    if (PARAM_ALIASES[k] && TIPS[PARAM_ALIASES[k]]) return PARAM_ALIASES[k];
    return null;
  }

  function trFold(s) {
    return String(s)
      .replace(/İ/g, "i")
      .replace(/I/g, "ı")
      .toLowerCase();
  }

  function normalizeLabel(raw) {
    var s = trFold(raw || "");
    // Strip theme index prefixes like "01 //", "01.a //", "ch.01 //", "i.", "ii.", "iii.", "iv.", "§ 1."
    s = s
      .replace(/^(?:ch\.?\s*\d+|0?\d(?:\.[a-z])?)\s*(?:\/\/|\/|·|-)\s*/i, "")
      .replace(/^(?:i{1,3}v?|iv)\.\s*/i, "")
      .replace(/^\/\/\s*/, "")
      .replace(/^[\[\(⚡💾↺↻⏸▸▾•·\s]+/, "")
      .replace(/[\]\)\s:]+$/, "")
      .replace(/\s+/g, " ")
      .trim();
    return s;
  }

  // Normalized bilingual TR + EN auto-matching table across all 19 themes
  var LABEL_TO_KEY = Object.create(null);

  function addLabels(key, list) {
    for (var i = 0; i < list.length; i++) {
      LABEL_TO_KEY[normalizeLabel(list[i])] = key;
    }
  }

  addLabels("kpi_active_sessions", [
    "Aktif İşlenen Sohbet", "Aktif İşlenen Chat", "Aktif İşlenen Oturum", "Aktif İşlenenler",
    "Aktif Sohbetler", "Aktif Oturum", "Aktif Oturumlar", "Aktif Süreçler", "Aktif Çalışanlar",
    "Aktif İşlem", "Etkin Oturumlar", "Aktif Yük", "Active Chats", "Active Sessions",
    "Active Processes", "Active Load"
  ]);
  addLabels("kpi_active_context", [
    "Aktif Bağlam Yükü", "Aktif Sohbet Bağlamı", "Aktif Chat Bağlamı (Context)",
    "Aktif Bağlam", "Anlık Aktif Bağlam", "Anlık Bağlam Hacmi", "Etkin Bağlam Yükü",
    "Active Context", "Active Context Load", "Live Context Load"
  ]);
  addLabels("kpi_cumulative_tokens", [
    "Kümülatif Token (Son 7 Gün)", "Kümülatif Token (7g)", "Kümülatif Token (7G)",
    "Kümülatif Token (7 Gün)", "Kümülatif (7G)", "Kümülatif (7g)", "Kümülatif (Son 7 Gün)",
    "Kümülatif (7 Gün)", "Dönem Hacmi (Son 7 Gün)", "7 Günlük Sarfiyat", "Kümülatif Token Hacmi",
    "7G TOPLAM", "7D TOTAL", "Cumulative Tokens (7d)", "Cumulative (7d)", "Period Volume (Last 7d)",
    "7-Day Usage"
  ]);
  addLabels("kpi_cache_hit", [
    "Ortalama Cache İsabeti", "Ortalama Cache İsabet Oranı", "Cache İsabet Oranı",
    "Cache İsabet", "Önbellek İsabeti", "Önbellek Verimi", "Önbellek (Cache) İsabeti",
    "Önbellek & Pro 1× Bazı", "Average Cache Hit", "Avg Cache Hit", "Cache Hit Rate",
    "Cache Efficiency", "Cache Hit"
  ]);
  addLabels("col_status", [
    "Durum", "Durum / Alarm", "Status", "Status / Alarm"
  ]);
  addLabels("col_conversation", [
    "Sohbet & Son Aktivite", "Sohbet / Son Aktivite", "Sohbet // Son Aktivite",
    "Süreç / Sohbet Başlığı", "Süreç / Sohbet Etiketi", "Oturum & Kimlik",
    "Oturum & Konu Başlığı", "Oturum Başlığı & Kimlik", "Oturum ve Son Etkinlik",
    "Oturum Başlığı", "Oturum / İz", "İşlem / Sohbet", "Görev / Son Sinyal",
    "Chat & Activity", "Chat / Activity", "Session Title", "Session & ID",
    "Session & Topic", "Process / Chat", "Session / Trace"
  ]);
  addLabels("col_subagents", [
    "Alt Ajanlar", "Alt Birimler", "Ajan Ağacı", "Hiyerarşi", "Alt Ajan",
    "Subagents", "Subunits", "Agent Tree", "Hierarchy"
  ]);
  addLabels("col_model_tool", [
    "Model & Son Araç", "Model & Son Komut", "Model & Araç", "Model ve Araç",
    "Model ve Son Araç", "Model & Last Tool", "Model & Tool", "Model & Last Command"
  ]);
  addLabels("col_context", [
    "Anlık Bağlam", "Anlık Bağlam (Context)", "Anlık Bağlam Yükü", "Bağlam",
    "Bağlam (Menzil)", "Context", "Current Context", "CTX"
  ]);
  addLabels("col_cumulative", [
    "Kümülatif Token", "Kümülatif Token (In / Cache / Out)", "Kümülatif Token Akışı",
    "Kümülatif", "Cumulative Tokens", "Cumulative Tokens (In / Cache / Out)"
  ]);
  addLabels("col_cache_pct", [
    "Cache %", "Cache", "Önbellek", "Önb.", "HIT%"
  ]);
  addLabels("col_sparkline", [
    "Eğilim", "Vektör", "İz", "Trend", "Vector", "Trace"
  ]);
  addLabels("quota_5h_window", [
    "5 Saatlik", "5 Saatlik Pencere", "5 Saat", "5s", "5-Hour", "5-Hour Window", "5h"
  ]);
  addLabels("quota_7d_window", [
    "7 Günlük", "7 Günlük Pencere", "Haftalık (7g)", "7 Gün", "7g", "7-Day", "7-Day Window", "Weekly (7d)", "7d"
  ]);
  addLabels("calib_remain_pct", [
    "Kota Kalibrasyonu", "Kota Kalibrasyonu & Öğrenme", "Kota Gözlem Kalibrasyonu",
    "Kota Eşitleme", "Kota Eşitleme & Sıfırlama", "Yüzde Kalibrasyonu",
    "Kalibrasyon & Gözlem Reçetesi", "Kalibrasyon & OLS Gözlemi", "Kalibrasyon & OLS",
    "Kalibrasyon", "Kalibrasyon Girişi", "Quota Calibration", "Quota Calibration & Learning",
    "Quota Sync", "Calibration", "Calibration & OLS"
  ]);
  addLabels("calib_reset_window", [
    "5s Sıfırla", "7g Sıfırla", "5s Sıfırla (%100)", "7g Sıfırla (%100)",
    "5s Yenilendi", "7g Yenilendi", "5s Yenilendi (%100)", "7g Yenilendi (%100)",
    "5s Penceresi Yenilendi", "7g Penceresi Yenilendi",
    "5 Saatlik Pencere Yenilendi (%100)", "7 Günlük Pencere Yenilendi (%100)",
    "5S SIFIRLANDI (%100)", "7G SIFIRLANDI (%100)", "5S=%100 SIFIRLA", "7G=%100 SIFIRLA",
    "Reset 5h", "Reset 7d", "Reset 5h (100%)", "Reset 7d (100%)", "5h Reset", "7d Reset"
  ]);
  addLabels("ols_pro_base", [
    "Plan-Normalize OLS", "Plan-Normalize OLS Tahmin Motoru", "Plan-Normalize OLS Tahmin Denklemi",
    "AI Pro (1×) Baz · Otomatik Ölçek (1× / 5× / 20×)", "AI Pro (1×) Baz · Otomatik Ölçek",
    "AI Pro (1×) Baz · 1×/5×/20×", "AI Pro (1×) Referans Bazı", "AI Pro (1×) Temel Ölçek",
    "Plan-Normalized OLS", "Plan-Normalized OLS Estimator", "AI Pro (1×) Reference Base"
  ]);
  addLabels("ols_apply_learned", [
    "Öğrenilen Limitleri Uygula", "Öğrenilen Bazı Uygula", "Öğrenileni Uygula",
    "Apply Learned Limits", "Apply Learned Base", "Apply Learned"
  ]);
  addLabels("autostart", [
    "Otomatik Başlat", "Launch at Login", "Autostart"
  ]);
  addLabels("drawer_turn_breakdown", [
    "Tur Bazlı Bağlam Büyümesi", "Tur Bazlı Bağlam Büyümesi (Context Tokens)",
    "Son Model Turları (Token Dökümü)", "Model Turları & Araç Çağrıları",
    "Model Turları Dökümü", "Bağlam Penceresi Doluluğu", "Bağlam Penceresi Dağılımı",
    "Turn-by-Turn Context Growth", "Model Turns & Tool Calls", "Context Window Allocation"
  ]);

  function getLang() {
    if (window.AG_I18N && typeof window.AG_I18N.getLang === "function") {
      return window.AG_I18N.getLang() === "en" ? "en" : "tr";
    }
    return (document.documentElement.lang || "").toLowerCase().indexOf("en") === 0 ? "en" : "tr";
  }

  function isEinkOrReducedMotion() {
    try {
      if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        return true;
      }
      var p = (window.location.pathname || "").toLowerCase();
      var s = (window.location.search || "").toLowerCase();
      if (p.indexOf("14-eink-carta") !== -1 || s.indexOf("14-eink-carta") !== -1) return true;
      var sc = document.querySelector("script[data-theme-id='14-eink-carta']");
      if (sc) return true;
    } catch (_e) {}
    return false;
  }

  function detectSurfaceTheme() {
    try {
      var p = (window.location.pathname || "").toLowerCase();
      var q = (window.location.search || "").toLowerCase();
      if (
        p.indexOf("14-eink-carta") !== -1 ||
        q.indexOf("14-eink-carta") !== -1 ||
        document.querySelector("script[data-theme-id='14-eink-carta']")
      ) {
        return "eink";
      }
      var bg = window.getComputedStyle(document.body).backgroundColor || "";
      var m = bg.match(/(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/);
      if (m) {
        var lum = (0.299 * Number(m[1]) + 0.587 * Number(m[2]) + 0.114 * Number(m[3])) / 255;
        return lum > 0.55 ? "light" : "dark";
      }
    } catch (_e) {}
    return "dark";
  }

  function injectStyles() {
    if (document.getElementById("agParamTooltipsStyles")) return;
    var st = document.createElement("style");
    st.id = "agParamTooltipsStyles";
    var noMotion = isEinkOrReducedMotion();
    st.textContent = [
      "span.ag-info-btn{display:inline-flex;align-items:center;justify-content:center;width:14px;height:14px;min-width:14px;max-width:14px;margin-left:4px;padding:0;border-radius:999px !important;border:1px solid currentColor;background:transparent;color:inherit;font-family:Georgia,'Times New Roman',serif !important;font-style:italic !important;font-weight:700 !important;font-size:9.5px !important;line-height:1 !important;letter-spacing:0 !important;text-transform:none !important;vertical-align:middle;flex:0 0 auto;cursor:help;user-select:none;box-sizing:border-box;opacity:0.56;" +
        (noMotion ? "transition:none !important;" : "transition:opacity 100ms ease;") +
        "}",
      "span.ag-info-btn:hover,span.ag-info-btn:focus-visible{opacity:1;outline:1.5px solid currentColor;outline-offset:1px;}",
      "#agParamPopover.ag-param-popover{position:fixed;top:0;left:0;z-index:2147483600;pointer-events:none;max-width:304px;width:max-content;padding:9px 11px;border-radius:6px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,sans-serif;font-size:11.5px;line-height:1.42;text-transform:none;letter-spacing:0;box-sizing:border-box;opacity:0;visibility:hidden;will-change:transform;contain:layout style;backdrop-filter:none !important;-webkit-backdrop-filter:none !important;}",
      "#agParamPopover.ag-param-popover.is-open{opacity:1;visibility:visible;}",
      "#agParamPopover.ag-param-popover.theme-dark{background:#16181E;color:#ECEEF2;border:1px solid #353946;box-shadow:0 8px 24px rgba(0,0,0,0.42);}",
      "#agParamPopover.ag-param-popover.theme-light{background:#FFFFFF;color:#14161A;border:1px solid #D0D4DD;box-shadow:0 8px 24px rgba(15,23,42,0.14);}",
      "#agParamPopover.ag-param-popover.theme-eink{background:#ECEAE2;color:#191918;border:2px solid #191918;border-radius:0 !important;box-shadow:none !important;}",
      ".ag-tip-title{font-weight:700;font-size:11.5px;margin-bottom:3px;line-height:1.3;}",
      ".ag-tip-body{font-weight:400;font-size:11px;opacity:0.88;line-height:1.42;}"
    ].join("\n");
    (document.head || document.documentElement).appendChild(st);
  }

  // Zero-lag 60fps singleton portal element
  var popoverEl = null;
  var popTitleEl = null;
  var popBodyEl = null;
  var activeAnchor = null;
  var activeKey = null;
  var isPinned = false;

  function ensurePopover() {
    if (popoverEl && popoverEl.isConnected) return popoverEl;
    popoverEl = document.getElementById("agParamPopover");
    if (!popoverEl) {
      popoverEl = document.createElement("div");
      popoverEl.id = "agParamPopover";
      popoverEl.className = "ag-param-popover";
      popoverEl.setAttribute("role", "tooltip");
      popoverEl.setAttribute("aria-hidden", "true");
      popoverEl.setAttribute("data-i18n-skip", "1");

      popTitleEl = document.createElement("div");
      popTitleEl.className = "ag-tip-title";
      popBodyEl = document.createElement("div");
      popBodyEl.className = "ag-tip-body";
      popoverEl.appendChild(popTitleEl);
      popoverEl.appendChild(popBodyEl);
      (document.body || document.documentElement).appendChild(popoverEl);
    } else {
      popTitleEl = popoverEl.querySelector(".ag-tip-title");
      popBodyEl = popoverEl.querySelector(".ag-tip-body");
    }
    return popoverEl;
  }

  function renderPopoverContent(key) {
    var tip = TIPS[key];
    if (!tip) return false;
    var lang = getLang();
    popTitleEl.textContent = (tip.title && (tip.title[lang] || tip.title.tr)) || key;
    popBodyEl.textContent = (tip.body && (tip.body[lang] || tip.body.tr)) || "";
    return true;
  }

  function positionPopover(anchorEl) {
    if (!popoverEl || !anchorEl || !anchorEl.isConnected) return;
    var rect = anchorEl.getBoundingClientRect();
    var vw = window.innerWidth;
    var vh = window.innerHeight;
    var popW = popoverEl.offsetWidth || 260;
    var popH = popoverEl.offsetHeight || 64;
    var margin = 8;

    // Prefer above anchor; flip below if insufficient space
    var y = rect.top - popH - 8;
    if (y < margin) {
      y = rect.bottom + 8;
    }
    if (y + popH > vh - margin) {
      y = Math.max(margin, vh - popH - margin);
    }

    var x = rect.left + rect.width / 2 - popW / 2;
    if (x + popW > vw - margin) {
      x = vw - popW - margin;
    }
    if (x < margin) {
      x = margin;
    }

    popoverEl.style.transform =
      "translate3d(" + Math.round(x) + "px," + Math.round(y) + "px,0)";
  }

  function show(targetEl, rawKey) {
    if (window.__agDndDragging === true) return;
    var key = resolveTipKey(rawKey || (targetEl && targetEl.getAttribute("data-tip-key")));
    if (!key || !targetEl || !targetEl.isConnected) return;

    ensurePopover();
    var mode = detectSurfaceTheme();
    popoverEl.classList.remove("theme-dark", "theme-light", "theme-eink");
    popoverEl.classList.add("theme-" + mode);

    if (!renderPopoverContent(key)) return;
    activeAnchor = targetEl;
    activeKey = key;

    // Measure & position via GPU translate3d only
    popoverEl.classList.add("is-open");
    positionPopover(targetEl);
    popoverEl.setAttribute("aria-hidden", "false");
  }

  function hide() {
    isPinned = false;
    activeAnchor = null;
    activeKey = null;
    if (!popoverEl) return;
    popoverEl.classList.remove("is-open");
    popoverEl.setAttribute("aria-hidden", "true");
  }

  // Strictly idempotent badge injector
  var FORBIDDEN_PARENTS = {
    SCRIPT: true,
    STYLE: true,
    NOSCRIPT: true,
    OPTION: true,
    SELECT: true,
    INPUT: true,
    TEXTAREA: true,
    SVG: true,
    IMG: true,
    CANVAS: true,
    IFRAME: true
  };

  function hasInfoBadge(el) {
    if (!el || el.nodeType !== 1) return true;
    if (el.getAttribute("data-ag-tip-attached")) return true;
    if (el.querySelector && el.querySelector(":scope > .ag-info-btn")) return true;
    return false;
  }

  function attachBadge(el, rawKey) {
    if (!el || el.nodeType !== 1) return false;
    if (FORBIDDEN_PARENTS[el.tagName]) return false;
    if (el.closest && el.closest(".ag-param-popover, .ag-info-btn, svg")) return false;
    // Allow explicit data-param inside theme-switcher menu (e.g. autostart), skip switcher chrome buttons
    if (
      el.closest &&
      el.closest("#agThemeSwitcherHost") &&
      !el.hasAttribute("data-param")
    ) {
      return false;
    }

    var key = resolveTipKey(rawKey);
    if (!key) return false;
    if (hasInfoBadge(el)) return false;

    // Prevent nested duplicate badges for the same key inside the same tight wrapper
    var existingChildSame = el.querySelector
      ? el.querySelector('.ag-info-btn[data-tip-key="' + key + '"]')
      : null;
    if (existingChildSame) {
      el.setAttribute("data-ag-tip-attached", key);
      return false;
    }
    var ancSame = el.parentElement && el.parentElement.closest
      ? el.parentElement.closest('[data-ag-tip-attached="' + key + '"]')
      : null;
    if (ancSame) return false;

    var badge = document.createElement("span");
    badge.className = "ag-info-btn";
    badge.setAttribute("data-no-drag", "1");
    badge.setAttribute("data-dnd-ignore", "1");
    badge.setAttribute("data-tip-key", key);
    badge.setAttribute("data-i18n-skip", "1");
    badge.setAttribute("tabindex", "0");
    badge.setAttribute("role", "button");
    badge.setAttribute("aria-label", getLang() === "en" ? "Info" : "Bilgi");
    badge.textContent = "i";

    el.setAttribute("data-ag-tip-attached", key);
    el.appendChild(badge);
    return true;
  }

  function ownTextSummary(el) {
    // Fast text extraction ignoring already-attached .ag-info-btn
    var txt = "";
    for (var i = 0; i < el.childNodes.length; i++) {
      var n = el.childNodes[i];
      if (n.nodeType === 3) {
        txt += n.nodeValue;
      } else if (n.nodeType === 1 && !n.classList.contains("ag-info-btn")) {
        if (n.tagName !== "SVG" && n.tagName !== "INPUT" && n.tagName !== "SELECT") {
          txt += " " + (n.textContent || "");
        }
      }
    }
    return txt.replace(/\s+/g, " ").trim();
  }

  function inferKeyFromElement(el) {
    if (!el || el.nodeType !== 1) return null;
    var explicit = el.getAttribute("data-param");
    if (explicit) return resolveTipKey(explicit);

    // Known status/mode IDs across themes
    var id = el.id || "";
    if (
      id === "modeBadge" ||
      id === "modeLabel" ||
      id === "modeReadout" ||
      id === "tkrMode" ||
      id === "dataModeBadge"
    ) {
      return "data_source_mode";
    }
    if (
      id === "learnStatus" ||
      id === "olsStatus" ||
      id === "olsReadout" ||
      id === "modelStatusText"
    ) {
      return "ols_weights";
    }
    if (id === "obsToggleBtn" || id === "obsHistoryBtn") {
      return "obs_history";
    }
    if (id === "applyLearnedBtn" || id === "btnApplyLearned") {
      return "ols_apply_learned";
    }

    var tag = el.tagName;
    if (FORBIDDEN_PARENTS[tag]) return null;
    // Skip regular data cells (except explicit data-param handled above)
    if (tag === "TD" || tag === "TR" || tag === "TBODY" || tag === "TABLE" || tag === "BODY" || tag === "HTML") {
      return null;
    }

    // Check Σ subagent rollup badges specifically (exact text "Σ" or "[Σ]")
    var rawText = ownTextSummary(el);
    if (!rawText) return null;
    if (rawText === "Σ" || rawText === "[Σ]") {
      if (tag === "SPAN" && el.children.length === 0) {
        return "col_sigma_rollup";
      }
      return null;
    }

    // Keep scanning strictly on concise label/header/badge/button nodes (0 lag on huge tables)
    if (rawText.length > 74) return null;
    if (tag !== "TH" && tag !== "BUTTON" && el.children.length > 3) return null;

    // Context-aware disambiguation for generic short tokens like "Cache" / "5s" / "7g"
    var norm = normalizeLabel(rawText);
    if (!norm) return null;

    if (Object.prototype.hasOwnProperty.call(LABEL_TO_KEY, norm)) {
      var k = LABEL_TO_KEY[norm];
      // Prevent false positives on range filter buttons ("7g", "24s") vs quota window labels
      if ((norm === "5s" || norm === "5h" || norm === "7g" || norm === "7d") && tag === "BUTTON") {
        return null;
      }
      // For table headers, prefer col_* keys
      if (tag === "TH") {
        if (k === "kpi_cumulative_tokens") return "col_cumulative";
        if (k === "kpi_active_context") return "col_context";
        if (k === "kpi_cache_hit") return "col_cache_pct";
      }
      return k;
    }

    // Targeted regex matches for dynamic counters/labels
    if (/^(?:gözlem geçmişi|gözlem kayıtları|geçmiş|kayıtlar|observations)\s*\(\d+\)/i.test(norm)) {
      return "obs_history";
    }
    if (/^(?:geçmiş gözlemler|gözlem kayıtları|observations):\s*\d+/i.test(norm)) {
      return "obs_history";
    }
    if (/^kümülatif(?:\s+token)?\s*\((?:son 7 gün|son 24 saat|7g|24s|tümü|listelenenler|7d|24h|all)\)$/i.test(norm)) {
      return tag === "TH" ? "col_cumulative" : "kpi_cumulative_tokens";
    }
    if (/^dönem hacmi\s*\(/i.test(norm)) {
      return "kpi_cumulative_tokens";
    }
    if (/^(?:5s|5 saatlik|5h|5-hour)\s*(?:pencere|kota|window|quota)?$/i.test(norm) && tag !== "BUTTON") {
      return "quota_5h_window";
    }
    if (/^(?:7g|7 günlük|haftalık|7d|7-day)\s*(?:pencere|kota|window|quota)?$/i.test(norm) && tag !== "BUTTON") {
      return "quota_7d_window";
    }
    if (/^(?:1×|5×|20×)\s*pro\s*(?:baz|taban|ölçeği|base)?$/i.test(norm)) {
      return "plan_tier";
    }
    if (tag === "SPAN" && (norm === "met" || norm === "veri-mürekkep oranı")) {
      return "theme_met_scada_tufte";
    }

    return null;
  }

  var SCAN_SELECTOR = [
    "[data-param]",
    "th",
    ".kpi-head",
    ".kpi-label",
    ".kpi-title",
    ".kpi-k",
    ".lcd-k",
    ".m-lbl",
    ".sum-head",
    ".stat-label",
    ".metric-label",
    ".rail-title",
    ".subbar-title",
    ".section-title",
    ".panel-title",
    ".win-tag",
    ".win-label",
    ".quota-label",
    ".geo-meter-head",
    ".burette-lbl",
    ".ols-head",
    ".ols-badge",
    ".learn-badge",
    ".plan-mult-lbl",
    ".ribbon-label",
    ".cal-label",
    ".cal-title",
    ".code-tag",
    ".sigma-tag",
    ".sigma-badge",
    "#modeBadge",
    "#modeLabel",
    "#modeReadout",
    "#applyLearnedBtn",
    "#obsToggleBtn",
    "button"
  ].join(",");

  var isScanning = false;

  function scan(root) {
    if (window.__agDndDragging === true) return;
    var container = root && root.nodeType === 1 ? root : document.body;
    if (!container) return;

    isScanning = true;
    try {
      // Check root itself first
      var rootKey = inferKeyFromElement(container);
      if (rootKey) attachBadge(container, rootKey);

      var nodes = container.querySelectorAll(SCAN_SELECTOR);
      for (var i = 0; i < nodes.length; i++) {
        var el = nodes[i];
        if (hasInfoBadge(el)) continue;
        var key = inferKeyFromElement(el);
        if (key) {
          attachBadge(el, key);
        }
      }
    } finally {
      isScanning = false;
    }
  }

  // rAF-batched MutationObserver with DnD pause
  var pendingRoots = new Set();
  var rafId = 0;
  var deferredAfterDrag = false;
  var observer = null;

  function scheduleScan() {
    if (rafId) return;
    rafId = window.requestAnimationFrame(flushScans);
  }

  function flushScans() {
    rafId = 0;
    if (window.__agDndDragging === true) {
      deferredAfterDrag = true;
      return;
    }
    if (!pendingRoots.size) return;
    var batch = Array.from(pendingRoots);
    pendingRoots.clear();
    for (var i = 0; i < batch.length; i++) {
      var n = batch[i];
      if (n && n.isConnected && n.nodeType === 1) {
        scan(n);
      }
    }
  }

  function startObserver() {
    if (observer || typeof window.MutationObserver !== "function" || !document.body) return;
    observer = new window.MutationObserver(function (mutations) {
      if (isScanning) return;
      for (var i = 0; i < mutations.length; i++) {
        var m = mutations[i];
        if (m.type === "childList") {
          for (var j = 0; j < m.addedNodes.length; j++) {
            var added = m.addedNodes[j];
            if (
              added &&
              added.nodeType === 1 &&
              !added.classList.contains("ag-info-btn") &&
              added.id !== "agParamPopover"
            ) {
              pendingRoots.add(added);
            }
          }
        }
      }
      if (pendingRoots.size) {
        if (window.__agDndDragging === true) {
          deferredAfterDrag = true;
        } else {
          scheduleScan();
        }
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
  }

  function getInfoBtnFromEvent(e) {
    if (!e || !e.target || typeof e.target.closest !== "function") return null;
    return e.target.closest(".ag-info-btn");
  }

  function bindDelegatedEvents() {
    document.addEventListener("pointerover", function (e) {
      var btn = getInfoBtnFromEvent(e);
      if (!btn) return;
      isPinned = false;
      show(btn, btn.getAttribute("data-tip-key"));
    });

    document.addEventListener("pointerout", function (e) {
      var btn = getInfoBtnFromEvent(e);
      if (!btn || isPinned) return;
      var related = e.relatedTarget;
      if (related && btn.contains(related)) return;
      if (activeAnchor === btn) hide();
    });

    document.addEventListener("focusin", function (e) {
      var btn = getInfoBtnFromEvent(e);
      if (!btn) return;
      show(btn, btn.getAttribute("data-tip-key"));
    });

    document.addEventListener("focusout", function (e) {
      var btn = getInfoBtnFromEvent(e);
      if (!btn) return;
      if (activeAnchor === btn) hide();
    });

    // Prevent clicking/pressing ⓘ inside buttons or table rows from triggering parent click/drag
    document.addEventListener(
      "pointerdown",
      function (e) {
        var btn = getInfoBtnFromEvent(e);
        if (btn) {
          e.stopPropagation();
          return;
        }
        hide();
      },
      true
    );

    document.addEventListener(
      "click",
      function (e) {
        var btn = getInfoBtnFromEvent(e);
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        if (isPinned && activeAnchor === btn) {
          hide();
        } else {
          show(btn, btn.getAttribute("data-tip-key"));
          isPinned = true;
        }
      },
      true
    );

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" || e.key === "Esc") {
        hide();
        return;
      }
      if (e.key === "Enter" || e.key === " ") {
        var btn = getInfoBtnFromEvent(e);
        if (btn) {
          e.preventDefault();
          e.stopPropagation();
          if (isPinned && activeAnchor === btn) {
            hide();
          } else {
            show(btn, btn.getAttribute("data-tip-key"));
            isPinned = true;
          }
        }
      }
    });

    window.addEventListener("scroll", hide, true);
    window.addEventListener("resize", hide);
    window.addEventListener("ag:dndstart", hide);
    window.addEventListener("ag:dndend", function () {
      if (deferredAfterDrag || pendingRoots.size) {
        deferredAfterDrag = false;
        scheduleScan();
      }
    });

    window.addEventListener("ag:langchange", function () {
      var ariaLbl = getLang() === "en" ? "Info" : "Bilgi";
      var badges = document.querySelectorAll(".ag-info-btn");
      for (var i = 0; i < badges.length; i++) {
        badges[i].setAttribute("aria-label", ariaLbl);
      }
      if (activeAnchor && activeKey && popoverEl && popoverEl.classList.contains("is-open")) {
        renderPopoverContent(activeKey);
        positionPopover(activeAnchor);
      }
    });
  }

  function registerTip(key, def) {
    if (!key || !def || typeof def !== "object") return;
    TIPS[key] = {
      title: def.title || { tr: key, en: key },
      body: def.body || { tr: "", en: "" }
    };
  }

  window.AG_TOOLTIPS = {
    __loaded: true,
    version: "1.0.0",
    TIPS: TIPS,
    aliases: PARAM_ALIASES,
    scan: scan,
    show: show,
    hide: hide,
    registerTip: registerTip
  };

  function boot() {
    injectStyles();
    ensurePopover();
    bindDelegatedEvents();
    scan(document.body);
    startObserver();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
