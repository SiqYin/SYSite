/* 雪萤小驿 · 交互脚本
   1) 卡片点击 → 气泡弹窗内在线播放（视频走 B 站播放器，音频走网易云播放器）
   2) 排序（热度 / 投稿时间 × 正序 / 倒序），默认热度倒序
   3) 筛选（年份 / 合集 / 专辑）与视图切换（网格 / 时间轴）
   4) 「显示更多」折叠
   5) 精选栏跟随排序实时同步
   6) 语言切换、进场动画、匿名访问计数
*/

  var I18N = window.SYS_I18N || {};
  var t = function (k) {
    var cur = I18N[window.SYS_LOCALE || "zh-CN"] || I18N["zh-CN"] || {};
    var base = I18N["zh-CN"] || {};
    return cur[k] || base[k] || k;
  };

  /* ==================== 轻提示 / 顶部进度条 ==================== */
  var toastEl = document.getElementById("toast");
  var toastTimer = null;
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove("show"); }, 2400);
  }

  var loadbar = document.getElementById("loadbar");
  function loadStart() {
    if (!loadbar) return;
    loadbar.classList.add("on");
    loadbar.firstElementChild.style.transform = "scaleX(.18)";
    setTimeout(function () { if (loadbar.firstElementChild) loadbar.firstElementChild.style.transform = "scaleX(.52)"; }, 120);
  }
  function loadEnd() {
    if (!loadbar) return;
    loadbar.firstElementChild.style.transform = "scaleX(1)";
    setTimeout(function () {
      loadbar.classList.remove("on");
      loadbar.firstElementChild.style.transform = "scaleX(0)";
    }, 320);
  }

  /* ==================== 播放弹窗 ==================== */
  var mask = document.getElementById("modal");
  var modal = mask ? mask.querySelector(".modal") : null;
  var mTitle = document.getElementById("m-title");
  var mMeta = document.getElementById("m-meta");
  var mStage = document.getElementById("m-stage");
  var mFoot = document.getElementById("m-foot");
  var lastFocus = null;

  var bgmWasPlaying = false;

  function openModal(p) {
    // 音频不走中央弹窗：起播并滑出底部 Dock（展开后进入全屏聆听室），页面照常滚动。
    if (isAudioItem(p)) { startStation(p); return; }
    // 视频弹窗：打开时暂停 BGM（渐弱、保留位置），关闭时恢复。
    // needsUnmute 也算「本来该在播」，否则被浏览器策略静音拦住时会再也恢复不了。
    if (bgm.audio) {
      bgmWasPlaying = !bgm.audio.paused || bgm.pendingPlay || bgm.needsUnmute;
      bgm.pendingPlay = false;
      bgmPauseFade();
    }
    if (!mask) return;
    lastFocus = document.activeElement;
    mTitle.textContent = p.title || "";
    mMeta.textContent = p.meta || "";
    var kick = mask.querySelector(".modal-kicker");
    if (kick) kick.textContent = p.platform || "";
    mStage.innerHTML = '<div class="loading-note">' + t("player.loading") + "</div>";

    var foot = "";
    if (p.source) {
      foot += '<a class="pill-link primary" href="' + attr(p.source) + '" target="_blank" rel="noopener noreferrer">' +
              esc(p.sourceLabel || t("player.openSource")) +
              ' <svg class="ic ic-line ic-sm" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-external"></use></svg></a>';
    }
    if (p.platform) foot += '<span class="mnote">' + esc(p.platform) + "</span>";
    mFoot.innerHTML = foot;

    mask.classList.add("open");
    mask.removeAttribute("inert");
    mask.setAttribute("aria-hidden", "false");
    syncBodyLock();
    if (modal) modal.scrollTop = 0;
    var mc = mask.querySelector(".modal-close");
    if (mc) { try { mc.focus({ preventScroll: true }); } catch (e) { mc.focus(); } }
    setTimeout(function () { inject(p); }, 60);
  }

  function inject(p) {
    // 媒体弹窗只承载视频：点击后才挂载官方 iframe，关闭即卸载。
    renderVideoOrEmbed(p);
    if (p.kind === "video") {
      try { buildAndBindFoot(p, "modal"); } catch (e) {}
    }
  }

  /* ---------------- 自有音频播放器 ----------------
     用原生 <audio> + 我们自己画的界面：海报、动态歌词、进度、上一首下一首。
     数据（音频直链 + LRC 歌词）是构建期取好放在 assets/player-data.json 里的。
     取不到直链、或播放中途报错 → 自动回落官方播放器，并在底部说明。 */
  var PLAYER_CFG = window.SYS_PLAYER || {};
  var LYR_LINE_H = 58;        // 歌词每行高度（初值，随后从 CSS 变量 --lyr-line 同步）
  var LYR_MID = 2;            // 当前行停在第几行（= (可见行数-1)/2，从 --lyr-mid 同步）
  /* 小屏/矮屏时 CSS 会同时调 --lyr-line 与 --lyr-rows，这里必须一起同步，
     否则轮转位移会错位（歌词面板现在是竖长条，可见行数不再是写死的 5 行）。 */
  function syncLyrLineH() {
    try {
      var cs = getComputedStyle(document.documentElement);
      var v = parseFloat(cs.getPropertyValue("--lyr-line"));
      if (v > 10) LYR_LINE_H = v;
      var m = parseFloat(cs.getPropertyValue("--lyr-mid"));
      if (m >= 0) LYR_MID = m;
      /* 再用面板实测高度覆盖：歌词面板是竖长条，高度随视口变化，
         写死行数会让当前行偏离正中、下方留一大片空白。 */
      var clip = document.getElementById("lyr-clip");
      if (clip && LYR_LINE_H > 10) {
        var hh = clip.clientHeight;
        if (hh > LYR_LINE_H * 1.5) {
          LYR_MID = Math.max(0, Math.round((hh / LYR_LINE_H - 1) / 2));
        }
      }
    } catch (e) {}
    if (el && el.lyrics && lrcEls.length) {
      var cur = lastLrcIdx < 0 ? 0 : lastLrcIdx;
      applyLyrPos(cur);
    }
  }
  var room = document.getElementById("room");
  var dock = document.getElementById("dock");
  var lyrTrack = document.getElementById("lyr-track");

  /* 是否音频内容；顺带把官方 embed 地址里的 songId 反推到 p.song。
     openModal 与 startStation 必须用同一判定。*/
  function isAudioItem(p) {
    if (!p) return false;
    if (!p.song && p.embed && /music\.163\.com/.test(p.embed)) {
      var mm = /[?&]id=(\d+)/.exec(p.embed);
      if (mm) p.song = mm[1];
    }
    return p.kind !== "video" && !!p.song;
  }
  function stationBusy() { return !!(dock && dock.classList.contains("open")); }
  var AUDIO = {};             // songId -> {q:{档位:链接}, l:歌词, t:译文, __build:{t:构建时间}}
  var audioReady = null;

  /* 网易云「对外播放入口」：302 跳到 CDN，**带签名的是 CDN 那一跳，入口本身不过期**。
     构建期抓下来的 CDN 直链只有约 30 分钟寿命（实测线上 8/8 全部 403），
     而定时重建 + Pages CDN 缓存追不上失效速度 —— 这是「BGM 不出声 / 播放界面变外链」
     这一类问题的总根因。所以：入口地址当默认音源，构建期直链只在刚构建、还新鲜时优先。*/
  var NETEASE_OUTER = "https://music.163.com/song/media/outer/url?id=";
  var SRC_FRESH_SEC = 20 * 60;
  function stableUrl(song) { return NETEASE_OUTER + encodeURIComponent(song) + ".mp3"; }
  /* 构建期直链里自带签发时间（UTC yyyyMMddHHmmss），按它判断是否新鲜。
     只看构建时间会误以为快照里几小时前的直链还能用，先撞一串 403 才落到稳定入口。 */
  function signedFresh(u) {
    var m = /\/(20\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})\//.exec(u || "");
    if (!m) return false;
    var ts = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]) / 1000;
    return Math.abs(Date.now() / 1000 - ts) < SRC_FRESH_SEC;
  }
  /* 音源候选链：稳定入口与构建期直链互为兜底，一串试完才提示失败。
     只有签发时间仍新鲜的直链才优先；过期的排到稳定入口后面，避免无谓的 403 等待。 */
  function srcCandidates(song) {
    var q = ((AUDIO[song] || {}).q) || {};
    var fresh = [], stale = [];
    for (var i = 0; i < Q_ORDER.length; i++) {
      var u = q[Q_ORDER[i]];
      if (!u) continue;
      if (signedFresh(u)) fresh.push(u); else stale.push(u);
    }
    var out = [], seen = {};
    function push(u) { if (u && !seen[u]) { seen[u] = 1; out.push(u); } }
    if (fresh.length) {
      fresh.forEach(push);
      push(stableUrl(song));
      stale.forEach(push);
    } else {
      push(stableUrl(song));
      stale.forEach(push);
    }
    return out;
  }
  var pl = null;              // 当前播放列表
  var plIdx = -1;
  var currentSong = "";       // 当前曲目 id
  var qAvail = [], qLevel = "";  // 可用音质档位与当前档位
  var el = {};                // 聆听室内播放器元素引用（静态 DOM，常驻）
  var dk = {};                // 底部 Dock 元素引用
  var lrcLines = [], lrcEls = [], lastLrcIdx = -1;
  var lyrUserOff = 0, lyrOffTimer = 0;   // 歌词手动滚动偏移（滚轮）
  var seeking = false;
  var roomReturnFocus = null;

  function loadAudioData() {
    if (audioReady) return audioReady;
    var url = (window.SYS_PREFIX || "") + "assets/player-data.json";
    audioReady = fetch(url).then(function (r) { return r.json(); }).then(function (j) {
      AUDIO = j || {};
      return AUDIO;
    }).catch(function () { AUDIO = {}; return AUDIO; });
    return audioReady;
  }

  function collectPlaylist() {
    var out = [], byId = {};
    var nodes = document.querySelectorAll('[data-kind="audio"][data-song]');
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      if (n.classList.contains("is-hidden") || n.classList.contains("filtered-out") || (n.closest && n.closest(".is-hidden, .filtered-out"))) continue;
      var song = n.getAttribute("data-song");
      if (!song) continue;
      var im = n.querySelector(".card-cover img") || n.querySelector("img");
      var sb = n.querySelector(".card-sub");
      var cover = im ? (im.getAttribute("src") || "") : "";
      if (byId[song]) {
        if (!byId[song].cover && cover) byId[song].cover = cover;
        continue;
      }
      var item = {
        song: song,
        title: n.getAttribute("data-title") || "",
        meta: n.getAttribute("data-meta") || "",
        cover: cover,
        album: sb ? sb.textContent : "",
        source: n.getAttribute("data-source") || "",
        label: n.getAttribute("data-source-label") || "",
        platform: n.getAttribute("data-platform") || ""
      };
      byId[song] = item;
      out.push(item);
    }
    return out;
  }

  function parseLrc(text) {
    var out = [];
    if (!text) return out;
    var lines = String(text).split(/\r?\n/);
    for (var i = 0; i < lines.length; i++) {
      var m = lines[i].match(/^((?:\[\d+:\d+(?:[.:]\d+)?\])+)(.*)$/);
      if (!m) continue;
      var body = (m[2] || "").trim();
      var stamps = m[1].match(/\[(\d+):(\d+(?:[.:]\d+)?)\]/g) || [];
      for (var j = 0; j < stamps.length; j++) {
        var mm = stamps[j].match(/\[(\d+):(\d+(?:[.:]\d+)?)\]/);
        if (!mm) continue;
        var t = parseInt(mm[1], 10) * 60 + parseFloat(mm[2].replace(":", "."));
        if (body) out.push({ t: t, s: body });
      }
    }
    if (out.length) {
      out.sort(function (a, b) { return a.t - b.t; });
      return out;
    }
    // 未同步歌词：网易云有部分曲目只提供纯文本（本站有几首还带吴语拼音对照）。
    // 这类没有时间戳，就整段显示、不做高亮跟随，但绝不能当成「没有歌词」丢掉。
    for (var k = 0; k < lines.length; k++) {
      var s = lines[k].replace(/\[[^\]]*\]/g, "").replace(/\u00a0/g, " ").trim();
      if (s) out.push({ t: null, s: s });
    }
    return out;
  }

  /* 判断「正文 + 翻译」形态的通用规则。

     网易云上常见三种排布：
     1. lrc 是正文、tlyric 是翻译（各带时间戳）→ 交给 mergeTrans 按时间对齐；
     2. lrc / tlyric 都无时间戳（纯文本）→ 按行号对齐；
     3. 翻译（本站多是吴语拼音）直接写在 lrc 里，与汉字正文行交替出现、tlyric 为空
        → 需要把这类纯拉丁行抽出来当译文挂到相邻正文行下面。

     第 3 种靠两个特征识别，避免把真正的英文歌词误判成译文：
       a) 该行不含任何 CJK/假名/谚文，且只由拉丁字母、数字、常用标点组成；
       b) 这类行在整段里占比不低，且大多是「上一行是正文」的交替结构。
     两条都满足才当译文处理。 */
  var CJK_RE = /[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]/;
  var LATIN_ONLY_RE = /^[A-Za-z0-9\s'’\u00b7.,:;!?()[\]\-_/]+$/;

  function isLatinLine(s) {
    return s.length >= 4 && !CJK_RE.test(s) && LATIN_ONLY_RE.test(s);
  }

  function splitInlineTranslation(lines) {
    if (!lines.length || lines[0].t !== null) return lines;   // 只处理无时间戳的纯文本
    var latinIdx = [];
    for (var i = 0; i < lines.length; i++) if (isLatinLine(lines[i].s)) latinIdx.push(i);
    if (!latinIdx.length) return lines;

    var adjacent = 0;
    for (var j = 0; j < latinIdx.length; j++) {
      var k = latinIdx[j];
      if (k > 0 && CJK_RE.test(lines[k - 1].s) && latinIdx.indexOf(k - 1) < 0) adjacent++;
    }
    if (adjacent / latinIdx.length < 0.6 || latinIdx.length / lines.length < 0.25) {
      return lines;   // 更像真的英文歌词，原样保留
    }

    var out = [];
    var isLatin = {};
    for (var a = 0; a < latinIdx.length; a++) isLatin[latinIdx[a]] = true;
    for (var m = 0; m < lines.length; m++) {
      if (isLatin[m]) {
        // 挂到最近的一条还没有译文的正文行上
        for (var back = out.length - 1; back >= 0; back--) {
          if (!out[back].tr) { out[back].tr = lines[m].s; break; }
        }
      } else {
        out.push({ t: lines[m].t, s: lines[m].s });
      }
    }
    return out;
  }

  function mergeTrans(main, trans) {
    if (!trans || !trans.length || !main.length) return main;
    // 未同步歌词按行号对齐（两侧都没有时间戳）
    if (main[0].t === null) {
      for (var i = 0; i < main.length && i < trans.length; i++) main[i].tr = trans[i].s;
      return main;
    }
    // 同步歌词：取时间最接近的一行挂上去
    for (var a = 0; a < main.length; a++) {
      var best = null, bestD = 999;
      for (var b = 0; b < trans.length; b++) {
        if (trans[b].t === null) continue;
        var d = Math.abs(trans[b].t - main[a].t);
        if (d < bestD) { bestD = d; best = trans[b]; }
      }
      if (best && bestD <= 0.6) main[a].tr = best.s;
    }
    return main;
  }

  function fmtTime(s) {
    if (!isFinite(s) || s < 0) s = 0;
    var m = Math.floor(s / 60), sec = Math.floor(s % 60);
    return m + ":" + (sec < 10 ? "0" : "") + sec;
  }

  function icon(name) {
    // 统一引用页面顶部内联的 icons.svg sprite（build_site.py 的 icon_sprite()），几何与旧版一致
    return '<svg class="ic ic-fill" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-' + (name || "") + '"></use></svg>';
  }

  /* 同一时刻只允许一路音频：站内播放器要出声前，先把 BGM 压下去。
     bgmWasPlaying 记着「本来在播」，关闭播放器时再渐强恢复。 */
  function hushBgm() {
    try {
      if (bgm.audio && !bgm.audio.paused) {
        bgmWasPlaying = true;
        bgm.audio.pause();
      }
    } catch (e) {}
  }
  function pauseBgmForStation() {
    if (!bgm.audio) return;
    bgmWasPlaying = !bgm.audio.paused || bgm.pendingPlay || bgm.needsUnmute;
    bgm.pendingPlay = false;
    if (!bgm.audio.paused) bgmPauseFade();
  }

  /* 聆听室 + Dock 元素引用（静态 DOM 常驻，无需每次点击重建） */
  function initStationRefs() {
    var $ = function (id) { return document.getElementById(id); };
    if (!$("op")) return;
    el.root = $("op"); el.bg = $("op-bg"); el.art = $("op-art");
    el.title = $("op-title"); el.sub = $("op-sub");
    el.lyrics = $("lyr-track"); el.lyrBox = $("lyr-box");
    el.trBtn = $("op-tr"); el.ttBtn = $("op-tt"); el.qBar = $("op-q");
    el.prev = $("op-prev"); el.toggle = $("op-toggle"); el.next = $("op-next");
    el.cur = $("op-cur"); el.dur = $("op-dur"); el.seek = $("op-seek");
    el.fill = $("op-fill"); el.knob = $("op-knob");
    el.vol = $("op-vol"); el.volbar = $("op-volbar"); el.volfill = $("op-volfill"); el.volknob = $("op-volknob");
    dk.root = dock;
    dk.art = $("dk-art"); dk.title = $("dk-title"); dk.sub = $("dk-sub");
    dk.prev = $("dk-prev"); dk.toggle = $("dk-toggle"); dk.next = $("dk-next");
    dk.cur = $("dk-cur"); dk.dur = $("dk-dur"); dk.seek = $("dk-seek");
    dk.fill = $("dk-fill"); dk.knob = $("dk-knob");
    dk.trBtn = $("dk-tr"); dk.ttBtn = $("dk-tt"); dk.qBar = $("dk-q");
    dk.vol = $("dk-vol"); dk.volbar = $("dk-volbar"); dk.volfill = $("dk-volfill"); dk.volknob = $("dk-volknob");
    dk.open = $("dk-open"); dk.close = $("dk-close"); dk.problem = $("dk-problem");
    // 记录音乐页左栏初始展示（停止播放后恢复）
    var now = document.getElementById("music-now");
    if (now && !now._initDone) {
      now._initDone = true;
      var nt = document.getElementById("music-now-title");
      var ns = document.getElementById("music-now-sub");
      var na = document.getElementById("music-now-art");
      now._initTitle = nt ? nt.textContent : "";
      now._initSub = ns ? ns.textContent : "";
      now._initArt = na ? (na.getAttribute("src") || "") : "";
    }
  }

  function ensureAudio() {
    if (!el.root) initStationRefs();
    if (!el.root) return null;
    if (el.audio) return el.audio;
    // 音源：原生 audio（常驻聆听室 DOM，切歌只换 src，保证同一时刻仅一路播放）
    el.audio = document.createElement("audio");
    el.audio.preload = "metadata";
    el.audio.volume = 0.9;
    el.root.appendChild(el.audio);
    bindAudioEvents();
    return el.audio;
  }

  function stationHasTrack() { return !!(el && el.audio && currentItem && currentSong); }

  var stationSeq = 0;
  function previewStationItem(item) {
    currentSong = item.song;
    currentItem = item;
    var cov = item.cover ? assetUrl(item.cover) : "";
    el.title.textContent = item.title || "";
    el.sub.textContent = [item.album, item.platform].filter(Boolean).join(" · ");
    dk.title.textContent = item.title || "";
    dk.sub.textContent = [item.album, item.platform].filter(Boolean).join(" · ");
    if (cov) {
      el.art.src = cov; el.art.alt = item.title || "";
      el.bg.style.backgroundImage = "url(" + JSON.stringify(cov) + ")";
      dk.art.src = cov; dk.art.alt = "";
    }
    el.lyrics.innerHTML = '<p class="lyr-empty">' + esc(t("player.loading")) + "</p>";
    el.lyrics.style.transform = "translateY(0px)";
    paintNowPlaying();
    paintNowProgressReset();
  }

  function startStation(p) {
    var a = ensureAudio();
    if (!a) return;
    pl = collectPlaylist();
    plIdx = -1;
    for (var i = 0; i < pl.length; i++) {
      if (pl[i].song === p.song) { plIdx = i; break; }
    }
    if (plIdx < 0) {
      // 从首页精选 / Folio / 搜索结果等入口点开：也给它一个可切歌的播放列表
      var item = {
        song: p.song, title: p.title || "", meta: p.meta || "", cover: p.cover || "",
        album: p.meta || "", source: p.source || "", label: p.sourceLabel || "",
        platform: p.platform || ""
      };
      if (pl.length) pl.unshift(item); else pl = [item];
      plIdx = 0;
    }
    pauseBgmForStation();
    hideBgmAsk();
    if (dock) { dock.classList.add("open"); dock.removeAttribute("inert"); dock.setAttribute("aria-hidden", "false"); }
    document.body.classList.add("has-dock");
    syncLyrLineH();
    lyrUserOff = 0;
    var my = ++stationSeq;
    var boot = function () {
      if (my !== stationSeq) return;
      try {
        load(pl[plIdx]);
      } catch (e) {
        // 极端情况下也不让界面变成空白：保留全部控件，给出问题态
        if (window.console && console.warn) console.warn("[player] load failed", e);
        try { showPlayerProblem(t("player.streamFail")); } catch (e2) {}
      }
      hushBgm();
      var pr = a.play();
      if (pr && pr.catch) pr.catch(function () { /* 自动播放被拦截时保持暂停态 */ });
      paintNowPlaying();
    };
    previewStationItem(pl[plIdx]);
    if (AUDIO && Object.keys(AUDIO).length) { boot(); return; }
    // 首次点击才按需拉取直链/歌词（约 180KB）；数据回来后完整装载
    loadAudioData().then(boot, boot);
  }

  function bindAudioEvents() {
    var a = el.audio;
    a.addEventListener("timeupdate", function () {
      if (!seeking) syncProgress();
      syncLyrics();
      paintNowProgress();
    });
    a.addEventListener("loadedmetadata", function () {
      a._tries = 0;          // 成功载入就清零重试计数
      el._ci = 0;
      el._cands = el._cands || [];
      a._refetched = false;
      if (isFinite(a.duration)) {
        el.dur.textContent = fmtTime(a.duration);
        dk.dur.textContent = fmtTime(a.duration);
      }
      syncProgress();
    });
    a.addEventListener("play", function () { paintPlayState(true); });
    a.addEventListener("pause", function () { paintPlayState(false); });
    a.addEventListener("playing", function () { paintPlayState(true); });
    a.addEventListener("ended", function () { nextTrack(1); });
    a.addEventListener("error", function () {
      // 停止播放器拆 src 时也会触发 error，此时不算失败
      if (!a.src || el._teardown) return;
      var cands = el._cands || [];
      el._ci = (el._ci || 0) + 1;
      // 1) 沿候选链换下一个音源（稳定接口 ↔ 构建期直链，互为兜底）
      if (el._ci < cands.length) {
        a.src = cands[el._ci];
        a.load();
        a.play().catch(function () {});
        return;
      }
      // 2) 候选链用尽：可能拿到的是浏览器缓存里的旧 player-data，强制重拉一次再试
      if (!a._refetched) {
        a._refetched = true;
        audioReady = null;
        AUDIO = {};
        loadAudioData().then(function () {
          el._cands = srcCandidates(currentSong);
          el._ci = 0;
          if (el._cands.length) {
            a.src = el._cands[0];
            a.load();
            a.play().catch(function () {});
          } else {
            showPlayerProblem(t("player.notPlayable"));
          }
        });
        return;
      }
      showPlayerProblem(t("player.streamFail"));
    });
  }

  function stationToggle() {
    var a = el && el.audio;
    if (!a) return;
    hushBgm();
    if (a.paused) a.play().catch(function () {}); else a.pause();
  }
  function stationToggleMute() {
    var a = el && el.audio;
    if (!a) return;
    a.muted = !a.muted;
    paintVol();
  }
  function setVolume(ratio) {
    var a = el && el.audio;
    if (!a) return;
    a.muted = false;
    a.volume = Math.max(0, Math.min(1, ratio));
    paintVol();
  }
  function toggleTr() {
    trOn = !trOn;
    try { localStorage.setItem("sys-lyrics-tr", trOn ? "1" : "0"); } catch (e) {}
    paintTrState();
  }
  function toggleTt() {
    ttOn = !ttOn;
    try { localStorage.setItem("sys-lyrics-tt", ttOn ? "1" : "0"); } catch (e) {}
    paintTtState();
    if (ttOn && lyricLang() !== "zh-CN" && lrcLines.length) { ensureLyricTrans(); if (ttMap) applyLyricTrans(); }
  }
  function firstVisibleAudioNode() {
    var lists = [document.querySelectorAll(".track-list [data-play]"),
                 document.querySelectorAll('[data-play][data-kind="audio"]')];
    for (var k = 0; k < lists.length; k++) {
      for (var i = 0; i < lists[k].length; i++) {
        var n = lists[k][i];
        if (n.classList.contains("is-hidden") || n.classList.contains("filtered-out") || (n.closest && n.closest(".is-hidden, .filtered-out"))) continue;
        return n;
      }
    }
    return null;
  }
  function playFirstVisible() {
    var n = firstVisibleAudioNode();
    if (n) startStation(payloadOf(n));
  }

  function openRoom() {
    if (!room || !stationHasTrack()) return;
    roomReturnFocus = document.activeElement;
    room.classList.add("open");
    room.removeAttribute("inert");
    room.setAttribute("aria-hidden", "false");
    document.body.classList.add("room-open");
    syncBodyLock();
    try { bringToFront(room); } catch (e) {}
    requestAnimationFrame(function () { syncLyrLineH(); applyLyrPos(lastLrcIdx < 0 ? 0 : lastLrcIdx); });
    setTimeout(function () { syncLyrLineH(); }, 80);
    var c = document.getElementById("room-close");
    if (c) { try { c.focus({ preventScroll: true }); } catch (e) { c.focus(); } }
  }
  function closeRoom() {
    if (!room || !room.classList.contains("open")) return;
    room.classList.remove("open");
    room.setAttribute("aria-hidden", "true");
    room.setAttribute("inert", "");
    document.body.classList.remove("room-open");
    syncBodyLock();
    if (roomReturnFocus && roomReturnFocus.focus) {
      try { roomReturnFocus.focus({ preventScroll: true }); } catch (e) { roomReturnFocus.focus(); }
    }
    roomReturnFocus = null;
  }
  function stopStation() {
    closeRoom();
    if (dock) { dock.classList.remove("open"); dock.setAttribute("aria-hidden", "true"); dock.setAttribute("inert", ""); }
    document.body.classList.remove("has-dock");
    removeFallbackNote();
    var resume = (bgmWasPlaying || bgm.pendingPlay || bgm.needsUnmute) && bgm.enabled;
    bgmWasPlaying = false;
    bgm.pendingPlay = false;
    bgm.needsUnmute = false;
    if (el && el.audio) {
      el._teardown = true;
      try { el.audio.pause(); el.audio.removeAttribute("src"); el.audio.load(); } catch (e) {}
    }
    if (resume && bgm.audio) {
      if (!bgm.curUrl) bgmPlayAt(bgm.idx || 0);
      else bgmResumeFade();
    }
    lrcLines = []; lrcEls = []; lastLrcIdx = -1; lyrUserOff = 0;
    pl = null; plIdx = -1; currentSong = ""; currentItem = null;
    if (el) {
      if (el.lyrics) { el.lyrics.innerHTML = ""; el.lyrics.style.transform = "translateY(0px)"; }
      if (el.title) el.title.textContent = "";
      if (el.sub) el.sub.textContent = "";
      if (el.cur) el.cur.textContent = "0:00";
      if (el.dur) el.dur.textContent = "0:00";
      paintBar(el.fill, el.knob, el.seek, 0);
      if (el.bg) el.bg.style.backgroundImage = "";
      if (el.art) { el.art.removeAttribute("src"); el.art.alt = ""; }
      if (el.audio) { el._cands = []; }
    }
    if (dk) {
      if (dk.art) { dk.art.removeAttribute("src"); dk.art.alt = ""; }
      if (dk.title) dk.title.textContent = "";
      if (dk.sub) dk.sub.textContent = "";
      if (dk.cur) dk.cur.textContent = "0:00";
      if (dk.dur) dk.dur.textContent = "0:00";
      paintBar(dk.fill, dk.knob, dk.seek, 0);
    }
    paintPlayState(false);
    paintNowPlaying();
    // 焦点别留在已隐藏的 Dock/聆听室里
    var ae = document.activeElement;
    if (ae && ae.closest && (ae.closest("#dock") || ae.closest("#room"))) {
      var back = document.getElementById("music-now-open") || document.querySelector(".music-crumb") || document.body;
      try { back.focus({ preventScroll: true }); } catch (e) {}
    }
  }

  function paintPlayState(playing) {
    var ic = playing ? "pause" : "play";
    var lab = playing ? t("bgm.pause") : t("bgm.play");
    var toggles = [el && el.toggle, dk && dk.toggle];
    for (var i = 0; i < toggles.length; i++) {
      var b = toggles[i];
      if (!b) continue;
      b.innerHTML = icon(ic);
      b.setAttribute("aria-label", lab);
      b.title = lab;
    }
    if (room) room.classList.toggle("is-playing", !!playing);
    var now = document.getElementById("music-now");
    if (now) now.classList.toggle("is-playing", !!playing);
    paintTrackRows();
    paintNowPlaying();
  }

  function paintNowProgress() {
    var bar = document.getElementById("music-now-fill");
    if (!bar) return;
    var a = el && el.audio;
    var r = (a && isFinite(a.duration) && a.duration > 0) ? (a.currentTime / a.duration) * 100 : 0;
    bar.style.transform = "scaleX(" + (Math.max(0, Math.min(100, r)) / 100) + ")";
  }

  function paintNowPlaying() {
    var now = document.getElementById("music-now");
    if (!now) return;
    var art = document.getElementById("music-now-art");
    var title = document.getElementById("music-now-title");
    var sub = document.getElementById("music-now-sub");
    var state = document.getElementById("music-now-state");
    var playing = !!(el && el.audio && !el.audio.paused);
    if (currentItem) {
      if (art && currentItem.cover) {
        var src = assetUrl(currentItem.cover);
        if (art.getAttribute("src") !== src) art.setAttribute("src", src);
      }
      if (title) title.textContent = currentItem.title || "";
      if (sub) sub.textContent = [currentItem.album, currentItem.platform].filter(Boolean).join(" · ");
      if (state) state.textContent = playing ? t("music.playing") : t("music.paused");
    } else {
      if (now._initDone) {
        if (art && now._initArt) art.setAttribute("src", now._initArt);
        if (title) title.textContent = now._initTitle || "";
        if (sub) sub.textContent = now._initSub || "";
      }
      if (state) state.textContent = t("music.idle");
      paintNowProgressReset();
    }
    now.classList.toggle("is-playing", !!playing);
    paintTrackRows();
  }
  function paintNowProgressReset() {
    var bar = document.getElementById("music-now-fill");
    if (bar) bar.style.transform = "scaleX(0)";
  }

  function paintTrackRows() {
    var rows = document.querySelectorAll(".track-row[data-song]");
    if (!rows.length) return;
    var playing = !!(el && el.audio && !el.audio.paused);
    for (var i = 0; i < rows.length; i++) {
      var id = rows[i].getAttribute("data-song");
      var cur = !!currentSong && id === currentSong;
      rows[i].classList.toggle("is-current", cur);
      rows[i].classList.toggle("is-playing", cur && playing);
      if (cur) rows[i].setAttribute("aria-current", "true");
      else rows[i].removeAttribute("aria-current");
    }
  }

  /* 聆听室 / Dock 控件绑定一次即可（DOM 静态常驻） */
  var stationUiBound = false;
  function bindStationUi() {
    if (stationUiBound) return;
    stationUiBound = true;
    initStationRefs();
    var seekRatio = function (ratio) {
      var a = el && el.audio;
      if (a && isFinite(a.duration)) a.currentTime = a.duration * ratio;
    };
    // 聆听室
    if (el.toggle) el.toggle.addEventListener("click", stationToggle);
    if (el.prev) el.prev.addEventListener("click", function () { nextTrack(-1); });
    if (el.next) el.next.addEventListener("click", function () { nextTrack(1); });
    if (el.vol) el.vol.addEventListener("click", stationToggleMute);
    if (el.seek) bindSeek(el.seek, seekRatio, t("player.seek"));
    if (el.volbar) bindSeek(el.volbar, setVolume, t("player.volumeSlider"));
    if (el.trBtn) el.trBtn.addEventListener("click", toggleTr);
    if (el.ttBtn) el.ttBtn.addEventListener("click", toggleTt);
    // Dock
    if (dk.toggle) dk.toggle.addEventListener("click", stationToggle);
    if (dk.prev) dk.prev.addEventListener("click", function () { nextTrack(-1); });
    if (dk.next) dk.next.addEventListener("click", function () { nextTrack(1); });
    if (dk.vol) dk.vol.addEventListener("click", stationToggleMute);
    if (dk.seek) bindSeek(dk.seek, seekRatio, t("player.seek"));
    if (dk.volbar) bindSeek(dk.volbar, setVolume, t("player.volumeSlider"));
    if (dk.trBtn) dk.trBtn.addEventListener("click", toggleTr);
    if (dk.ttBtn) dk.ttBtn.addEventListener("click", toggleTt);
    if (dk.open) dk.open.addEventListener("click", function () {
      if (stationHasTrack()) openRoom(); else playFirstVisible();
    });
    if (dk.close) dk.close.addEventListener("click", stopStation);
    var rc = document.getElementById("room-close");
    if (rc) rc.addEventListener("click", closeRoom);
    // 音乐页：左栏大封面 / 播放全部
    var nowOpen = document.getElementById("music-now-open");
    if (nowOpen) nowOpen.addEventListener("click", function () {
      if (stationHasTrack()) openRoom(); else playFirstVisible();
    });
    var pa = document.querySelector("[data-play-all]");
    if (pa) pa.addEventListener("click", playFirstVisible);
  }

  /* 译文开关：默认开。开启时按钮变色并在右下角带一个小勾，关闭则去掉并隐藏所有译文行。 */
  var trOn = true;
  try { if (localStorage.getItem("sys-lyrics-tr") === "0") trOn = false; } catch (e) {}

  /* 翻译歌词开关：默认开。与「字音」并存，只控制当前行的译文行。 */
  var ttOn = true;
  try { if (localStorage.getItem("sys-lyrics-tt") === "0") ttOn = false; } catch (e) {}

  function canShowLyricTrans() {
    if (lyricLang() === "zh-CN") return false;
    if (!lrcLines.length) return false;
    if (ttMap && currentSong) {
      var m = ttMap[String(currentSong)];
      if (!m || !Object.keys(m).length) return false;
    }
    return true;
  }

  function paintTtState() {
    var box = (el && el.lyrBox) || document.getElementById("lyr-box");
    var show = canShowLyricTrans();
    if (box) box.classList.toggle("no-tt", !ttOn || !show);
    ["op-tt", "dk-tt"].forEach(function (id) {
      var b = document.getElementById(id);
      if (!b) return;
      b.classList.toggle("is-hidden", !show);
      b.classList.toggle("on", ttOn);
      b.setAttribute("aria-pressed", ttOn ? "true" : "false");
      b.title = t("player.lyricTrans");
    });
  }

  function paintTrState() {
    var box = (el && el.lyrBox) || document.getElementById("lyr-box");
    if (box) box.classList.toggle("no-tr", !trOn);
    ["op-tr", "dk-tr"].forEach(function (id) {
      var b = document.getElementById(id);
      if (!b) return;
      b.classList.toggle("on", trOn);
      b.setAttribute("aria-pressed", trOn ? "true" : "false");
      b.title = t("player.trHint");
    });
  }

  /* 进度/音量条纯 transform 更新（杜绝高频 width/left 触发布局回流） */
  function paintBar(fill, knob, seek, ratio) {
    var r = Math.max(0, Math.min(1, isFinite(ratio) ? ratio : 0));
    if (fill) fill.style.transform = "scaleX(" + r + ")";
    if (knob) {
      var w = (seek && seek.clientWidth) ? seek.clientWidth : (fill && fill.parentElement ? fill.parentElement.clientWidth : 0);
      knob.style.setProperty("--kx", (w * r).toFixed(1) + "px");
    }
  }

  function paintVol() {
    if (!el || !el.audio) return;
    var a = el.audio;
    var v = a.muted ? 0 : a.volume;
    paintBar(el.volfill, el.volknob, el.volbar, v);
    paintBar(dk.volfill, dk.volknob, dk.volbar, v);
    var ic = a.muted ? icon("mute") : icon("volume");
    var lab = a.muted ? t("player.unmute") : t("player.mute");
    ["op-vol", "dk-vol"].forEach(function (id) {
      var b = document.getElementById(id);
      if (!b) return;
      b.innerHTML = ic;
      b.setAttribute("aria-label", lab);
      b.title = lab;
    });
    ["op-volbar", "dk-volbar"].forEach(function (id) {
      var s = document.getElementById(id);
      if (s) s.setAttribute("aria-valuenow", String(Math.round(v * 100)));
    });
  }

  function bindSeek(bar, onRatio, label) {
    if (!bar) return;
    if (!bar.hasAttribute("role")) bar.setAttribute("role", "slider");
    if (!bar.hasAttribute("tabindex")) bar.setAttribute("tabindex", "0");
    if (label) bar.setAttribute("aria-label", label);
    function ratioOf(ev) {
      var r = bar.getBoundingClientRect();
      return Math.max(0, Math.min(1, (ev.clientX - r.left) / (r.width || 1)));
    }
    bar.addEventListener("pointerdown", function (ev) {
      ev.preventDefault();
      bar.classList.add("dragging");
      bar.setPointerCapture && bar.setPointerCapture(ev.pointerId);
      onRatio(ratioOf(ev));
      function move(e2) { onRatio(ratioOf(e2)); }
      function up() {
        bar.classList.remove("dragging");
        bar.removeEventListener("pointermove", move);
        bar.removeEventListener("pointerup", up);
        bar.removeEventListener("pointercancel", up);
      }
      bar.addEventListener("pointermove", move);
      bar.addEventListener("pointerup", up);
      bar.addEventListener("pointercancel", up);
    });
    bar.addEventListener("keydown", function (ev) {
      var cur = parseFloat(bar.getAttribute("aria-valuenow") || "0") || 0;
      var next = null;
      if (ev.key === "ArrowRight" || ev.key === "ArrowUp") next = cur + 5;
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") next = cur - 5;
      else if (ev.key === "Home") next = 0;
      else if (ev.key === "End") next = 100;
      if (next === null) return;
      ev.preventDefault();
      next = Math.max(0, Math.min(100, next));
      bar.setAttribute("aria-valuenow", String(next));
      onRatio(next / 100);
    });
  }

  function syncProgress() {
    if (!el || !el.audio) return;
    var a = el.audio;
    var d = a.duration || 0;
    var ratio = d ? (a.currentTime / d) : 0;
    var r = ratio * 100;
    paintBar(el.fill, el.knob, el.seek, ratio);
    paintBar(dk.fill, dk.knob, dk.seek, ratio);
    if (el.cur) el.cur.textContent = fmtTime(a.currentTime);
    if (dk.cur) dk.cur.textContent = fmtTime(a.currentTime);
    if (d) {
      if (el.dur) el.dur.textContent = fmtTime(d);
      if (dk.dur) dk.dur.textContent = fmtTime(d);
    }
    if (el.seek) el.seek.setAttribute("aria-valuenow", String(Math.round(r)));
    if (dk.seek) dk.seek.setAttribute("aria-valuenow", String(Math.round(r)));
    paintNowProgress();
  }

  /* 音质档位：与网易云一致（标准/较高/极高/无损）。
     请求某个档位但曲目没有时，接口会自动降级并返回实际码率，
     所以构建期就按「返回的实际码率」归档，前端只列真正存在的档位。 */
  var Q_ORDER = ["lossless", "320", "192", "128"];

  function fillQualityBars(q) {
    var labels = { "lossless": t("q.lossless"), "320": t("q.320"), "192": t("q.192"), "128": t("q.128") };
    var bars = [el.qBar, dk.qBar];
    for (var bi = 0; bi < bars.length; bi++) {
      var bar = bars[bi];
      if (!bar) continue;
      if (qAvail.length < 2) {
        bar.innerHTML = "";
        bar.classList.add("is-hidden");
        continue;
      }
      bar.classList.remove("is-hidden");
      bar.innerHTML = qAvail.map(function (k) {
        return '<button class="op-q-btn" type="button" data-q="' + k + '" aria-pressed="false">' + esc(labels[k]) + "</button>";
      }).join("");
      var btns = bar.querySelectorAll(".op-q-btn");
      for (var i = 0; i < btns.length; i++) {
        (function (b) {
          b.addEventListener("click", function () { setQuality(b.getAttribute("data-q")); });
        })(btns[i]);
      }
    }
  }

  function load(item) {
    currentSong = item.song;
    currentItem = item;
    var d = AUDIO[item.song] || {};
    var q = d.q || {};
    el.title.textContent = item.title || "";
    el.sub.textContent = [item.album, item.platform].filter(Boolean).join(" · ");
    dk.title.textContent = item.title || "";
    dk.sub.textContent = [item.album, item.platform].filter(Boolean).join(" · ");
    if (item.cover) {
      var coverUrl = assetUrl(item.cover);
      el.art.src = coverUrl; el.art.alt = item.title || "";
      el.bg.style.backgroundImage = "url(" + JSON.stringify(coverUrl) + ")";
      dk.art.src = coverUrl; dk.art.alt = "";
    }
    [el.prev, dk.prev].forEach(function (b) { if (b) b.disabled = pl.length < 2; });
    [el.next, dk.next].forEach(function (b) { if (b) b.disabled = pl.length < 2; });
    // 左栏先建好并绑定：后面歌词/音源出任何问题都不会让「分享」「加入 BGM」消失
    try { buildAndBindFoot(item, "room"); } catch (e) {}
    var oldEmbed = el.root.querySelector(".op-embed");
    if (oldEmbed && oldEmbed.parentNode) oldEmbed.parentNode.removeChild(oldEmbed);

    // 歌词：优先用 tlyric 当译文；没有 tlyric 时，尝试把内联在正文里的拼音抽出来当译文
    var mainLines = parseLrc(d.l);
    var transLines = parseLrc(d.t);
    var lines = transLines.length ? mergeTrans(mainLines, transLines)
                                  : splitInlineTranslation(mainLines);
    lrcLines = lines; lrcEls = []; lastLrcIdx = -1; lyrUserOff = 0;
    var hasTr = lines.some(function (x) { return x.tr; });
    if (!lines.length) {
      el.lyrics.innerHTML = '<p class="lyr-empty">' + esc(t("player.empty")) + "</p>";
      if (el.trBtn) el.trBtn.classList.add("is-hidden");
      if (dk.trBtn) dk.trBtn.classList.add("is-hidden");
      el.lyrics.style.transform = "translateY(0px)";
    } else {
      if (el.trBtn) el.trBtn.classList.toggle("is-hidden", !hasTr);
      if (dk.trBtn) dk.trBtn.classList.toggle("is-hidden", !hasTr);
      // 每行固定高度（CSS --lyr-line），靠 translateY 轮转；当前行固定在面板正中
      el.lyrics.innerHTML = lines.map(function (ln, i) {
        return '<div class="lyr-line" data-i="' + i + '"><span class="lyr-txt">' + esc(ln.s) + "</span>" +
               (ln.tr ? '<span class="lyr-tr">' + esc(ln.tr) + "</span>" : "") + "</div>";
      }).join("");
      el.lyrics.style.transform = "translateY(" + (LYR_MID * LYR_LINE_H) + "px)";
      var nodes = el.lyrics.querySelectorAll(".lyr-line");
      for (var i = 0; i < nodes.length; i++) {
        lrcEls.push(nodes[i]);
        (function (n, idx) {
          n.addEventListener("click", function () {
            if (lrcLines[idx].t === null) return;   // 未同步歌词不能跳转
            el.audio.currentTime = lrcLines[idx].t;
          });
        })(nodes[i], i);
      }
    }
    paintTrState();
    paintTtState();
    if (ttOn && lyricLang() !== "zh-CN" && lrcLines.length) { ensureLyricTrans(); if (ttMap) applyLyricTrans(); }

    // 音源：取可用档位里最高的做默认，前端可切换
    qAvail = Q_ORDER.filter(function (k) { return q[k]; });
    fillQualityBars(q);
    qLevel = qAvail[0] || "";
    el._teardown = false;
    el._cands = srcCandidates(item.song);
    el._ci = 0;
    el.audio._refetched = false;
    if (el._cands.length) {
      el.audio.src = el._cands[0];
      el.audio.load();
      removeFallbackNote();
      paintQ();
    } else {
      showPlayerProblem(t("player.notPlayable"));
    }
    paintVol();
    paintNowPlaying();
    paintNowProgress();
    paintPlayState(false);
  }

  /* 底栏：分享（生成分享小卡）+ 加入 BGM 播放单；聆听室用 room-share/room-bgm-add，视频弹窗沿用 btn-share/btn-bgm-add */
  function buildAndBindFoot(item, ctx) {
    var isRoom = ctx === "room";
    var host = isRoom ? document.getElementById("room-foot") : mFoot;
    if (!host) return;
    host.innerHTML = buildFoot(item, isRoom);
    var shId = isRoom ? "room-share" : "btn-share";
    var bgmId = isRoom ? "room-bgm-add" : "btn-bgm-add";
    var sh = document.getElementById(shId);
    if (sh) sh.addEventListener("click", function () {
      try { shareCardOf(item); }
      catch (e) { console.warn("[share] 生成失败", e); toast(t("player.copyFail")); }
    });
    var ba = document.getElementById(bgmId);
    if (ba) {
      loadBgmMeta(function () {          // 已在播放单 → 直接显示禁用态
        var inList = bgm.list.some(function (m) { return m.song === item.song; });
        if (inList) { ba.textContent = t("bgm.already"); ba.classList.add("bgm-added"); ba.disabled = true; }
      });
      ba.addEventListener("click", function () {
        bgmAdd(item.song, ba, { t: item.title, c: item.cover, a: item.album });
      });
    }
  }

  function paintQ() {
    var bars = [el.qBar, dk.qBar];
    for (var bi = 0; bi < bars.length; bi++) {
      var bar = bars[bi];
      if (!bar) continue;
      var btns = bar.querySelectorAll(".op-q-btn");
      for (var i = 0; i < btns.length; i++) {
        var on = btns[i].getAttribute("data-q") === qLevel;
        btns[i].classList.toggle("on", on);
        btns[i].setAttribute("aria-pressed", on ? "true" : "false");
      }
    }
  }

  /* 切音质：保住当前进度与播放状态，只换音源（等 loadedmetadata 再设 currentTime） */
  function setQuality(level) {
    var q = ((AUDIO[currentSong] || {}).q) || {};
    if (!level || !q[level] || level === qLevel) return;
    var a = el.audio;
    if (!a) return;
    var pos = a.currentTime || 0;
    var playing = !a.paused;
    qLevel = level;
    paintQ();
    // 选定档位排在最前，其余候选（含稳定接口）跟在后面兜底
    var rest = srcCandidates(currentSong).filter(function (u) { return u !== q[level]; });
    el._cands = [q[level]].concat(rest);
    el._ci = 0;
    a._refetched = false;
    el._teardown = false;
    var restore = function () {
      a.removeEventListener("loadedmetadata", restore);
      if (pos > 0 && isFinite(a.duration)) {
        try { a.currentTime = Math.min(pos, Math.max(0, a.duration - 0.5)); } catch (e) {}
      }
      if (playing) a.play().catch(function () {});
    };
    a.addEventListener("loadedmetadata", restore);
    a.src = q[level];
    a.load();
  }

  function buildFoot(item, isRoom) {
    var s = "";
    if (item.source) {
      s += '<a class="pill-link primary" href="' + attr(item.source) + '" target="_blank" rel="noopener noreferrer">' +
           esc(item.label || item.sourceLabel || t("player.openSource")) +
           ' <svg class="ic ic-line ic-sm" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-external"></use></svg></a>';
    }
    if (!isRoom && item.platform) s += '<span class="mnote">' + esc(item.platform) + "</span>";
    // 分享：生成带二维码的分享小卡
    s += '<button class="pill-link" id="' + (isRoom ? "room-share" : "btn-share") + '" type="button">' +
         esc(t("share.title")) + "</button>";
    if (item.song) {
      s += '<button class="pill-link" id="' + (isRoom ? "room-bgm-add" : "btn-bgm-add") + '" type="button">' +
           esc(t("bgm.add")) + "</button>";
    }
    return s;
  }


  function nextTrack(step) {
    if (!el || !el.audio) return;
    if (!pl || pl.length < 2) return;
    plIdx = (plIdx + step + pl.length) % pl.length;
    lastLrcIdx = -1;
    load(pl[plIdx]);
    hushBgm();
    el.audio.play().catch(function () {});
  }

  function syncLyrics() {
    if (!el || !el.audio) return;
    if (!lrcLines.length || lrcLines[0].t === null) return;   // 未同步歌词不做高亮跟随
    var t = el.audio.currentTime + 0.15;
    var idx = -1;
    for (var i = 0; i < lrcLines.length; i++) {
      if (lrcLines[i].t <= t) idx = i; else break;
    }
    if (idx === lastLrcIdx) return;
    if (lrcEls[lastLrcIdx]) lrcEls[lastLrcIdx].classList.remove("on");
    lastLrcIdx = idx;
    // 轮转：当前行始终落在中间（保留用户滚轮偏移，6s 后自然归零）
    var cur = idx < 0 ? 0 : idx;
    applyLyrPos(cur);
    if (idx >= 0 && lrcEls[idx]) lrcEls[idx].classList.add("on");
  }

  /* 播放失败时的「问题态」：**保留自建播放器**（封面/歌词/音质/分享/加入 BGM 全在），
     只在底部加一条说明 + 「重试」「用官方播放器」两个入口；Dock 上同时出现一条轻量提示。
     官方播放器只在用户主动点时以附加块出现在聆听室里，绝不替换自建界面。*/
  function showPlayerProblem(note) {
    if (!el || !el.root) return;
    try { if (el.audio) el.audio.pause(); } catch (e) {}
    removeFallbackNote();
    el.root.classList.add("op-failed");
    if (dock) dock.classList.add("op-failed");
    var hasOfficial = !!(currentItem && (currentItem.embed || currentItem.song));
    function addButtons(box) {
      var rb = document.createElement("button");
      rb.type = "button";
      rb.className = "op-fn-btn";
      rb.textContent = t("player.retry");
      rb.addEventListener("click", function () { retryPlay(); });
      box.appendChild(rb);
      if (hasOfficial) {
        var ob = document.createElement("button");
        ob.type = "button";
        ob.className = "op-fn-btn";
        ob.textContent = t("player.useOfficial");
        ob.addEventListener("click", function () { embedOfficial(currentItem); });
        box.appendChild(ob);
      }
    }
    var box = document.createElement("div");
    box.className = "op-fallback-note";
    var txt = document.createElement("span");
    txt.className = "op-fn-text";
    txt.textContent = note;
    box.appendChild(txt);
    addButtons(box);
    el.root.appendChild(box);
    var dp = dk.problem || document.getElementById("dk-problem");
    if (dp) {
      dp.hidden = false;
      dp.innerHTML = "";
      var tx2 = document.createElement("span");
      tx2.className = "op-fn-text";
      tx2.textContent = note;
      dp.appendChild(tx2);
      addButtons(dp);
    }
  }

  function retryPlay() {
    var a = el && el.audio;
    if (!a) return;
    removeFallbackNote();
    el._cands = srcCandidates(currentSong);
    el._ci = 0;
    a._refetched = false;
    el._teardown = false;
    if (!el._cands.length) { showPlayerProblem(t("player.notPlayable")); return; }
    a.src = el._cands[0];
    a.load();
    a.play().catch(function () {});
  }

  /* 把官方播放器作为「附加块」插入：音频进聆听室，视频进弹窗舞台（不替换任何东西） */
  function embedOfficial(item) {
    if (!item) return;
    var url = item.embed || (item.song
      ? "https://music.163.com/outchain/player?type=2&auto=1&height=66&id=" + encodeURIComponent(item.song)
      : "");
    if (!url) return;
    var isAudio = !!item.song || item.kind === "audio";
    var host = isAudio ? (el && el.root) : mStage;
    if (!host) return;
    if (isAudio) openRoom();
    var old = host.querySelector(".op-embed");
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = document.createElement("div");
    wrap.className = "op-embed";
    wrap.innerHTML = '<iframe src="' + attr(url) + '" allow="autoplay" referrerpolicy="no-referrer" ' +
                     'frameborder="0" scrolling="no" title="' + attr(item.title || "") + '"></iframe>';
    host.appendChild(wrap);
    wrap.scrollIntoView && wrap.scrollIntoView({ block: "nearest" });
  }

  function fallbackToOfficial(note) { showPlayerProblem(note); }

  function removeFallbackNote() {
    var ns = document.querySelectorAll(".op-fallback-note");
    for (var i = 0; i < ns.length; i++) ns[i].remove();
    var dp = document.getElementById("dk-problem");
    if (dp) { dp.hidden = true; dp.innerHTML = ""; }
    if (dock) dock.classList.remove("op-failed");
    if (el && el.root) el.root.classList.remove("op-failed");
  }

  /* ---------------- 视频：官方嵌入原样 ----------------
     视频不做任何包装：官方播放器是跨域 iframe，读不到它的 DOM，
     也不支持 postMessage，官方也没有隐藏品牌或替换控件的参数。
     我们自己的界面在弹窗的标题栏与底部操作区（打开原平台），那一层就是「我们的播放器」。 */
  function renderVideoOrEmbed(p) {
    if (!p.embed) {
      mStage.innerHTML = '<div class="loading-note">' + t("player.noEmbed") + "</div>";
      return;
    }
    loadStart();
    if (p.kind === "audio") {
      mStage.innerHTML = '<iframe class="audio-frame" src="' + attr(p.embed) + '" allow="autoplay" ' +
        'referrerpolicy="no-referrer" title="' + attr(p.title) + '"></iframe>';
      var af = mStage.querySelector("iframe");
      if (af) af.addEventListener("load", loadEnd);
      setTimeout(loadEnd, 1800);
      return;
    }
    // 深墨舞台：封面模糊预案 + 装载指示；官方 iframe 懒挂载，load 后藏掉指示器。
    // 参数（hideCoverInfo=1&danmaku=0&high_quality=1&autoplay=0 等）由构建期写进 data-embed，原样保留。
    mStage.innerHTML =
      '<div class="ratio vstage">' +
        '<span class="vstage-poster" aria-hidden="true"></span>' +
        '<span class="vstage-load" aria-hidden="true"><span class="sm-spin"></span>' +
          '<span>' + esc(t("player.loading")) + '</span></span>' +
        '<iframe src="' + attr(p.embed) + '" tabindex="-1" scrolling="no" border="0" frameborder="no" framespacing="0" ' +
          'allowfullscreen="true" allow="autoplay; fullscreen" ' +
          'sandbox="allow-scripts allow-same-origin allow-presentation allow-popups" ' +
          'title="' + attr(p.title || "") + '"></iframe>' +
      '</div>';
    var vp = mStage.querySelector(".vstage-poster");
    if (vp && p.cover) vp.style.backgroundImage = "url(" + JSON.stringify(assetUrl(p.cover)) + ")";
    var fr = mStage.querySelector("iframe");
    if (fr) {
      fr.addEventListener("load", function () {
        loadEnd();
        var st = fr.closest ? fr.closest(".vstage") : null;
        if (st) st.classList.add("is-ready");
      });
    }
    setTimeout(loadEnd, 1800);
  }

  /* 视频弹窗关闭（音频的停止走 stopStation）：立即卸载 iframe，避免关闭后仍在播放/残留 */
  function closeModal() {
    var resume = (bgmWasPlaying || bgm.pendingPlay || bgm.needsUnmute) && bgm.enabled;
    bgmWasPlaying = false;
    bgm.pendingPlay = false;
    bgm.needsUnmute = false;
    if (!mask) return;
    mask.classList.remove("open");
    mask.setAttribute("aria-hidden", "true");
    mask.setAttribute("inert", "");
    syncBodyLock();
    // 恢复 BGM 必须放在「弹窗标记已清除」之后：bgmPlayAt 看到弹窗还开着会直接让位。
    if (resume && bgm.audio) {
      if (!bgm.curUrl) bgmPlayAt(bgm.idx || 0);
      else bgmResumeFade();
    }
    if (mStage) mStage.innerHTML = "";
    if (mFoot) mFoot.innerHTML = "";
    if (lastFocus && lastFocus.focus) {
      try { lastFocus.focus({ preventScroll: true }); } catch (e) { lastFocus.focus(); }
    }
    lastFocus = null;
  }

  /* 统一页面滚动锁：任意全屏弹层/抽屉打开期间锁定背景滚动，全部关闭时解除并复位 zTop */
  function syncBodyLock() {
    var hasModal = !!(document.querySelector("#modal.open,#room.open"));
    var hasOv = !!(document.querySelector("#share-modal.open,#search-pop.open,#bgm-panel.open"));
    var hasDrawer = !!(document.querySelector("#mdrawer.open"));
    document.body.classList.toggle("ov-lock", hasOv);
    document.documentElement.classList.toggle("drawer-open", hasDrawer);
    document.body.classList.toggle("drawer-open", hasDrawer);
    document.body.style.overflow = (hasModal || hasOv || hasDrawer) ? "hidden" : "";
    if (!hasModal && !hasOv && !hasDrawer) {
      if (typeof resetZTop === "function") resetZTop();
    }
  }

  /* Tab 焦点循环：显式过滤隐藏/inert 节点，避免焦点掉进不可见按钮或 iframe */
  function trapFocus(container, e) {
    if (!container) return;
    var nodes = container.querySelectorAll('button:not([disabled]), a[href], input:not([disabled]), select, textarea, [tabindex="0"]');
    var list = [];
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      if (n.tabIndex < 0) continue;
      if (n.closest && n.closest("[inert], .is-hidden")) continue;
      var cs = getComputedStyle(n);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      var r = n.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      list.push(n);
    }
    if (!list.length) return;
    var active = document.activeElement;
    var idx = -1;
    for (var k = 0; k < list.length; k++) if (list[k] === active) { idx = k; break; }
    e.preventDefault();
    if (e.shiftKey) {
      list[idx <= 0 ? list.length - 1 : idx - 1].focus();
    } else {
      list[idx < 0 || idx >= list.length - 1 ? 0 : idx + 1].focus();
    }
  }

  if (mask) {
    mask.addEventListener("click", function (e) { if (e.target === mask) closeModal(); });
    var cb = mask.querySelector(".modal-close");
    if (cb) cb.addEventListener("click", closeModal);
  }
  document.addEventListener("keydown", function (e) {
    var shareBox = document.getElementById("share-modal");
    var bgp = document.getElementById("bgm-panel");
    var mdr = document.getElementById("mdrawer");
    if (e.key === "Escape") {
      if (shareBox && shareBox.classList.contains("open")) { closeShareModal(); return; }
      if (SP.open) { closeSearchPop(); return; }
      if (room && room.classList.contains("open")) { closeRoom(); return; }
      if (mask && mask.classList.contains("open")) { closeModal(); return; }
      if (bgp && bgp.classList.contains("open")) { closeBgmDrawer(); return; }
      if (mdr && mdr.classList.contains("open") && typeof closeMobileDrawer === "function") closeMobileDrawer();
      return;
    }
    if (e.key === "Tab") {
      if (shareBox && shareBox.classList.contains("open")) { trapFocus(shareBox, e); return; }
      if (SP.open) { var sp = document.getElementById("search-pop"); if (sp) trapFocus(sp, e); return; }
      if (room && room.classList.contains("open")) { trapFocus(room, e); return; }
      if (mask && mask.classList.contains("open")) { trapFocus(mask, e); return; }
      if (bgp && bgp.classList.contains("open")) { trapFocus(bgp, e); return; }
      if (mdr && mdr.classList.contains("open")) trapFocus(mdr, e);
    }
  });

  function attr(s) { return esc(s); }

  /* 事件委托：动态插入的结果卡片也能点 */
  function payloadOf(el) {
    return {
      title: el.getAttribute("data-title") || "",
      meta: el.getAttribute("data-meta") || "",
      embed: el.getAttribute("data-embed") || "",
      kind: el.getAttribute("data-kind") || "video",
      song: el.getAttribute("data-song") || "",
      source: el.getAttribute("data-source") || "",
      sourceLabel: el.getAttribute("data-source-label") || "",
      platform: el.getAttribute("data-platform") || "",
      cover: (function () {
        var im = el.querySelector(".card-cover img") || el.querySelector(".mini-thumb img");
        return im ? im.getAttribute("src") : "";
      })(),
      qr: el.getAttribute("data-qr") || "",
      qrm: el.getAttribute("data-qrm") || "",   // 构建期嵌好的二维码点阵（base64）
      copy: el.getAttribute("data-copy") === "1"
    };
  }
  document.addEventListener("click", function (ev) {
    var el = ev.target.closest ? ev.target.closest("[data-play]") : null;
    if (!el) return;
    if (ev.target.closest("a")) return;
    ev.preventDefault();
    openModal(payloadOf(el));
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    var node = ev.target.closest ? ev.target.closest("[data-play]") : null;
    if (!node) return;
    if (ev.target.closest("a")) return;   // 行内外链用 Enter 正常打开
    ev.preventDefault();
    openModal(payloadOf(node));
  });

