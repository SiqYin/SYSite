/* 雪萤小驿 · 交互脚本
   1) 卡片点击 → 气泡弹窗内在线播放（视频走 B 站播放器，音频走网易云播放器）
   2) 排序（热度 / 投稿时间 × 正序 / 倒序），默认热度倒序
   3) 筛选（年份 / 合集 / 专辑）与视图切换（网格 / 时间轴）
   4) 「显示更多」折叠
   5) 精选栏跟随排序实时同步
   6) 语言切换、进场动画、匿名访问计数
*/
(function () {
  "use strict";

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
    loadbar.firstElementChild.style.width = "18%";
    setTimeout(function () { if (loadbar.firstElementChild) loadbar.firstElementChild.style.width = "52%"; }, 120);
  }
  function loadEnd() {
    if (!loadbar) return;
    loadbar.firstElementChild.style.width = "100%";
    setTimeout(function () {
      loadbar.classList.remove("on");
      loadbar.firstElementChild.style.width = "0";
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
    document.body.style.overflow = "hidden";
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
    var out = [];
    var nodes = document.querySelectorAll('[data-kind="audio"][data-song]');
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      if (n.classList.contains("is-hidden") || n.classList.contains("filtered-out")) continue;
      var im = n.querySelector(".card-cover img");
      var sb = n.querySelector(".card-sub");
      out.push({
        song: n.getAttribute("data-song"),
        title: n.getAttribute("data-title") || "",
        meta: n.getAttribute("data-meta") || "",
        cover: im ? im.getAttribute("src") : "",
        album: sb ? sb.textContent : "",
        source: n.getAttribute("data-source") || "",
        label: n.getAttribute("data-source-label") || "",
        platform: n.getAttribute("data-platform") || ""
      });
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
      el.bg.style.backgroundImage = "url(" + cov + ")";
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
    var ask = document.getElementById("ask-bgm");
    if (ask) ask.classList.remove("open");
    if (dock) { dock.classList.add("open"); dock.setAttribute("aria-hidden", "false"); }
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
    if (ttOn) { ensureLyricTrans(); if (ttMap) applyLyricTrans(); }
  }
  function firstVisibleAudioNode() {
    var lists = [document.querySelectorAll(".track-list [data-play]"),
                 document.querySelectorAll('[data-play][data-kind="audio"]')];
    for (var k = 0; k < lists.length; k++) {
      for (var i = 0; i < lists[k].length; i++) {
        var n = lists[k][i];
        if (n.classList.contains("is-hidden") || n.classList.contains("filtered-out")) continue;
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
    room.setAttribute("aria-hidden", "false");
    document.body.classList.add("room-open");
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
    document.body.classList.remove("room-open");
    if (roomReturnFocus && roomReturnFocus.focus) {
      try { roomReturnFocus.focus({ preventScroll: true }); } catch (e) { roomReturnFocus.focus(); }
    }
    roomReturnFocus = null;
  }
  function stopStation() {
    closeRoom();
    if (dock) { dock.classList.remove("open"); dock.setAttribute("aria-hidden", "true"); }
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
      if (el.fill) el.fill.style.width = "0%";
      if (el.knob) el.knob.style.left = "0%";
      if (el.bg) el.bg.style.backgroundImage = "";
      if (el.audio) { el._cands = []; }
    }
    if (dk) {
      if (dk.title) dk.title.textContent = "";
      if (dk.sub) dk.sub.textContent = "";
      if (dk.cur) dk.cur.textContent = "0:00";
      if (dk.dur) dk.dur.textContent = "0:00";
      if (dk.fill) dk.fill.style.width = "0%";
      if (dk.knob) dk.knob.style.left = "0%";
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
    bar.style.width = Math.max(0, Math.min(100, r)) + "%";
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
    if (bar) bar.style.width = "0%";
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

  function paintTtState() {
    var box = (el && el.lyrBox) || document.getElementById("lyr-box");
    if (box) box.classList.toggle("no-tt", !ttOn);
    ["op-tt", "dk-tt"].forEach(function (id) {
      var b = document.getElementById(id);
      if (!b) return;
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

  function paintVol() {
    if (!el || !el.audio) return;
    var a = el.audio;
    var v = a.muted ? 0 : a.volume;
    [[el.volfill, el.volknob], [dk.volfill, dk.volknob]].forEach(function (pair) {
      if (pair[0]) pair[0].style.width = (v * 100) + "%";
      if (pair[1]) pair[1].style.left = (v * 100) + "%";
    });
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
    var r = d ? (a.currentTime / d) * 100 : 0;
    if (el.fill) { el.fill.style.width = r + "%"; el.knob.style.left = r + "%"; }
    if (dk.fill) { dk.fill.style.width = r + "%"; dk.knob.style.left = r + "%"; }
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
      el.bg.style.backgroundImage = "url(" + coverUrl + ")";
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
    if (ttOn) { ensureLyricTrans(); if (ttMap) applyLyricTrans(); }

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

  /* 切音质：保住当前进度与播放状态，只换音源 */
  function setQuality(level) {
    var q = ((AUDIO[currentSong] || {}).q) || {};
    if (!level || !q[level] || level === qLevel) return;
    var a = el.audio;
    if (!a) return;
    var t = a.currentTime || 0;
    var playing = !a.paused;
    qLevel = level;
    paintQ();
    // 选定档位排在最前，其余候选（含稳定接口）跟在后面兜底
    var rest = srcCandidates(currentSong).filter(function (u) { return u !== q[level]; });
    el._cands = [q[level]].concat(rest);
    el._ci = 0;
    a._refetched = false;
    el._teardown = false;
    a.src = q[level];
    a.load();
    a.currentTime = t;
    if (playing) a.play().catch(function () {});
  }

  function buildFoot(item, isRoom) {
    var s = "";
    if (item.source) {
      s += '<a class="pill-link primary" href="' + attr(item.source) + '" target="_blank" rel="noopener noreferrer">' +
           esc(item.label || item.sourceLabel || t("player.openSource")) +
           ' <svg class="ic ic-line ic-sm" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-external"></use></svg></a>';
    }
    if (item.platform) s += '<span class="mnote">' + esc(item.platform) + "</span>";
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
    // 轮转：当前行始终落在第 3 行（上面 2 行、下面 2 行可见）
    var cur = idx < 0 ? 0 : idx;
    el.lyrics.style.transform = "translateY(" + (LYR_MID * LYR_LINE_H - cur * LYR_LINE_H) + "px)";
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
        'referrerpolicy="no-referrer" title="' + attr(p.title) + '" onload="window.__sysLoadEnd()"></iframe>';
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
  window.__sysLoadEnd = loadEnd;

  /* 视频弹窗关闭（音频的停止走 stopStation）：立即卸载 iframe，避免关闭后仍在播放/残留 */
  function closeModal() {
    var resume = (bgmWasPlaying || bgm.pendingPlay || bgm.needsUnmute) && bgm.enabled;
    bgmWasPlaying = false;
    bgm.pendingPlay = false;
    bgm.needsUnmute = false;
    if (!mask) return;
    mask.classList.remove("open");
    if (!room || !room.classList.contains("open")) document.body.style.overflow = "";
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

  /* Tab 焦点循环：聆听室与视频详情弹窗共用。显式按列表前后移动，避免滚容器/iframe 抢走焦点 */
  function trapFocus(container, e) {
    if (!container) return;
    var nodes = container.querySelectorAll('button:not([disabled]), a[href], input:not([disabled]), select, textarea, [tabindex="0"]');
    var list = [];
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].tabIndex >= 0) list.push(nodes[i]);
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
    if (e.key === "Escape") {
      if (shareBox && shareBox.classList.contains("open")) { closeShareModal(); return; }
      if (SP.open) { closeSearchPop(); return; }
      if (room && room.classList.contains("open")) { closeRoom(); return; }
      if (mask && mask.classList.contains("open")) { closeModal(); return; }
      if (bgp && bgp.classList.contains("open")) closeBgmDrawer();
      return;
    }
    if (e.key === "Tab") {
      if (shareBox && shareBox.classList.contains("open")) { trapFocus(shareBox, e); return; }
      if (SP.open) { var sp = document.getElementById("search-pop"); if (sp) trapFocus(sp, e); return; }
      if (room && room.classList.contains("open")) { trapFocus(room, e); return; }
      if (mask && mask.classList.contains("open")) { trapFocus(mask, e); return; }
      if (bgp && bgp.classList.contains("open")) trapFocus(bgp, e);
    }
  });

  function escapeHtml(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function attr(s) { return escapeHtml(s); }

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

  /* ==================== 区块控制器 ====================
     排序 / 筛选 / 折叠 / 时间轴会互相影响，所以统一由一个状态对象驱动，
     任何一项变化都走 applyView() 重算，避免出现「筛选后折叠计数对不上」这类问题。 */
  var sections = new WeakMap();

  function cardsOf(grid) {
    return [].slice.call(grid.children).filter(function (el) {
      return !el.classList.contains("year-mark");
    });
  }

  function stateOf(grid) {
    var st = sections.get(grid);
    if (!st) {
      st = { reveal: parseInt(grid.getAttribute("data-reveal") || "0", 10) || 0, step: 12, base: 0, mode: "grid", filters: {} };
      sections.set(grid, st);
    }
    return st;
  }

  function matches(card, name, want) {
    if (!want) return true;
    var have = card.getAttribute("data-f-" + name) || "";
    if (want === "__none__") return !have;
    return have.split("|").indexOf(want) >= 0;
  }

  function applyView(grid) {
    var st = stateOf(grid);
    var cards = cardsOf(grid);

    // 1) 筛选
    cards.forEach(function (c) {
      var ok = true;
      Object.keys(st.filters).forEach(function (name) {
        if (ok) ok = matches(c, name, st.filters[name]);
      });
      c.classList.toggle("filtered-out", !ok);
    });

    // 2) 折叠（只对通过筛选的卡片计数）
    var shown = 0;
    var total = 0;
    cards.forEach(function (c) {
      if (c.classList.contains("filtered-out")) { c.classList.add("is-hidden"); return; }
      total += 1;
      var visible = st.reveal === 0 || shown < st.reveal;
      c.classList.toggle("is-hidden", !visible);
      if (visible) shown += 1;
    });

    // 3) 时间轴年份标记
    var marks = grid.querySelectorAll(".year-mark");
    for (var i = 0; i < marks.length; i++) marks[i].remove();
    if (st.mode === "timeline") {
      var lastYear = null;
      cards.forEach(function (c) {
        if (c.classList.contains("is-hidden") || c.classList.contains("filtered-out")) return;
        var y = c.getAttribute("data-f-year") || "";
        if (y && y !== lastYear) {
          lastYear = y;
          var mark = document.createElement("div");
          mark.className = "year-mark";
          mark.innerHTML = '<span class="ym-num">' + esc(y) + '</span><span class="ym-line"></span>';
          grid.insertBefore(mark, c);
        }
      });
    }
    grid.classList.toggle("timeline", st.mode === "timeline");

    // 4) 空结果提示 + 计数 + 更多按钮
    var key = grid.getAttribute("data-filterable") || "";
    var empty = document.querySelector('[data-empty-for="' + key + '"]');
    if (empty) empty.classList.toggle("is-hidden", total > 0);
    var cnt = document.querySelector('[data-count-for="' + key + '"]');
    if (cnt) cnt.textContent = total + " / " + cards.length;

    var box = grid.parentElement;
    var btn = box ? box.querySelector("[data-more-btn]") : null;
    if (btn) {
      var left = total - shown;
      btn.disabled = left <= 0;
      btn.classList.toggle("more-done", left <= 0);
      var label = btn.querySelector("[data-more-label]");
      if (label) label.textContent = left <= 0 ? t("section.allShown") : t("more.expand");
    }
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  /* ---------------- 折叠 ---------------- */
  function bindReveal() {
    var boxes = document.querySelectorAll("[data-reveal]");
    for (var i = 0; i < boxes.length; i++) {
      (function (grid) {
        var st = stateOf(grid);
        st.reveal = parseInt(grid.getAttribute("data-reveal") || "12", 10);
        applyView(grid);

        var box = grid.parentElement;
        var btn = box ? box.querySelector("[data-more-btn]") : null;
        if (!btn) return;
        btn.addEventListener("click", function () {
          st.reveal += st.step;
          revealAnimate(grid, st);
          applyView(grid);
        });
      })(boxes[i]);
    }
  }

  function revealAnimate(grid, st) {
    var n = 0;
    cardsOf(grid).forEach(function (c) {
      if (c.classList.contains("filtered-out")) return;
      if (!c.classList.contains("revealed") && !c.classList.contains("is-hidden") && n < st.step) {
        c.classList.add("revealed");
        c.style.animationDelay = (n * 26) + "ms";
        n += 1;
      }
    });
  }

  /* ---------------- 筛选 ---------------- */
  function bindFilters() {
    var rows = document.querySelectorAll(".filter-row[data-filter]");
    for (var i = 0; i < rows.length; i++) {
      (function (row) {
        var name = row.getAttribute("data-filter");
        var host = row.closest("section") || document;
        var grid = host.querySelector("[data-filterable]");
        if (!grid) return;
        row.addEventListener("click", function (e) {
          var btn = e.target.closest(".chip-btn");
          if (!btn) return;
          var btns = row.querySelectorAll(".chip-btn");
          for (var j = 0; j < btns.length; j++) {
            var on = btns[j] === btn;
            btns[j].classList.toggle("on", on);
            btns[j].setAttribute("aria-pressed", on ? "true" : "false");
          }
          stateOf(grid).filters[name] = btn.getAttribute("data-value");
          applyView(grid);
          refreshBubbles(row);
        });
      })(rows[i]);
    }
  }

  /* ---------------- 视图切换（网格 / 时间轴） ---------------- */
  function bindViewSwitch() {
    var switches = document.querySelectorAll("[data-view-switch]");
    for (var i = 0; i < switches.length; i++) {
      (function (sw) {
        var host = sw.closest("section") || document;
        var grid = host.querySelector("[data-filterable]");
        if (!grid) return;
        var btns = sw.querySelectorAll("[data-set-view]");
        for (var j = 0; j < btns.length; j++) {
          btns[j].addEventListener("click", function () {
            for (var k = 0; k < btns.length; k++) {
              var on = btns[k] === this;
              btns[k].classList.toggle("on", on);
              btns[k].setAttribute("aria-pressed", on ? "true" : "false");
            }
            var mode = this.getAttribute("data-set-view");
            // 时间轴按年份连续分组：进入时间轴时自动切到「投稿时间」排序，避免热度序下年份来回跳
            if (mode === "timeline") {
              var key = grid.getAttribute("data-sortable") || "";
              var sb = key ? document.querySelector('[data-sortbar="' + key + '"]') : null;
              if (sb && sb.getAttribute("data-mode") !== "time") {
                var tb = sb.querySelector('[data-set-mode="time"]');
                if (tb) {
                  tb.click();
                  var seg = sb.querySelector(".seg");
                  if (seg) refreshBubbles(seg);
                }
              }
            }
            stateOf(grid).mode = mode;
            applyView(grid);
            refreshBubbles(sw);
          });
        }
      })(switches[i]);
    }
  }

  /* ---------------- 排序 ---------------- */
  function bindSort() {
    var bars = document.querySelectorAll("[data-sortbar]");
    for (var i = 0; i < bars.length; i++) {
      (function (bar) {
        var key = bar.getAttribute("data-sortbar");
        var grid = document.querySelector('[data-sortable="' + key + '"]');
        if (!grid) return;

        var modeBtns = bar.querySelectorAll("[data-set-mode]");
        var dirBtn = bar.querySelector("[data-toggle-dir]");
        var dirLabel = bar.querySelector("[data-dir-label]");

        function resort() {
          var mode = bar.getAttribute("data-mode") || "heat";
          var dir = bar.getAttribute("data-dir") || "desc";
          var field = mode === "heat" ? "data-heat" : "data-ts";
          var cards = cardsOf(grid);
          // FLIP：重排前记录可见卡片的屏幕位置，重排后按位移反向补偿再平滑归位
          var prev = [];
          if (!reducedMotion()) {
            cards.forEach(function (c) {
              var r = c.getBoundingClientRect();
              if (r.width > 0 && r.height > 0) prev.push({ el: c, r: r });
            });
          }
          cards.sort(function (a, b) {
            var av = parseFloat(a.getAttribute(field) || "0") || 0;
            var bv = parseFloat(b.getAttribute(field) || "0") || 0;
            if (av === bv) {
              var at = parseFloat(a.getAttribute("data-ts") || "0") || 0;
              var bt = parseFloat(b.getAttribute("data-ts") || "0") || 0;
              return dir === "desc" ? bt - at : at - bt;
            }
            return dir === "desc" ? bv - av : av - bv;
          });
          cards.forEach(function (c) { grid.appendChild(c); });

          applyView(grid);
          if (prev.length) {
            prev.forEach(function (p) {
              if (p.el.classList.contains("is-hidden") || p.el.classList.contains("filtered-out")) return;
              var nr = p.el.getBoundingClientRect();
              if (!nr.width) return;
              var dx = p.r.left - nr.left, dy = p.r.top - nr.top;
              if (Math.abs(dx) < 1 && Math.abs(dy) < 1) return;
              p.el.style.transition = "none";
              p.el.style.transform = "translate(" + dx + "px," + dy + "px)";
            });
            if (grid.offsetWidth) { /* 强制回流，确保起始位移已生效 */ }
            requestAnimationFrame(function () {
              prev.forEach(function (p) {
                if (!p.el.style.transform) return;
                p.el.style.transition = "transform .38s var(--ease)";
                p.el.style.transform = "";
              });
              setTimeout(function () {
                prev.forEach(function (p) { p.el.style.transition = ""; p.el.style.transform = ""; });
              }, 440);
            });
          }
          refreshFeatured();
        }

        for (var j = 0; j < modeBtns.length; j++) {
          if (modeBtns[j].getAttribute("data-set-mode") === (bar.getAttribute("data-mode") || "heat")) {
            modeBtns[j].classList.add("on");
          }
          modeBtns[j].addEventListener("click", function () {
            for (var k = 0; k < modeBtns.length; k++) {
              var on = modeBtns[k] === this;
              modeBtns[k].classList.toggle("on", on);
              modeBtns[k].setAttribute("aria-pressed", on ? "true" : "false");
            }
            bar.setAttribute("data-mode", this.getAttribute("data-set-mode"));
            resort();
            var seg = this.closest(".seg");
            if (seg) refreshBubbles(seg);
          });
        }
        if (dirBtn) {
          dirBtn.addEventListener("click", function () {
            var next = (bar.getAttribute("data-dir") || "desc") === "desc" ? "asc" : "desc";
            bar.setAttribute("data-dir", next);
            dirBtn.setAttribute("data-dir", next);
            if (dirLabel) dirLabel.textContent = next === "desc" ? t("sort.desc") : t("sort.asc");
            resort();
          });
        }
      })(bars[i]);
    }
  }

  /* ---------------- 气泡滑行高亮（筛选行 / 分段切换） ----------------
     在 .filter-row[data-filter] 与 .seg 里插入一个 .bubble-pill，
     按当前 .on 按钮的 offset 定位；切换时由 CSS transition 平滑滑过去。 */
  function ensureBubble(host) {
    if (!host) return null;
    var kids = host.children;
    for (var i = 0; i < kids.length; i++) {
      if (kids[i].classList && kids[i].classList.contains("bubble-pill")) return kids[i];
    }
    var pill = document.createElement("span");
    pill.className = "bubble-pill";
    pill.setAttribute("aria-hidden", "true");
    host.insertBefore(pill, host.firstChild);
    return pill;
  }
  function moveBubble(host, instant) {
    if (!host) return;
    var pill = ensureBubble(host);
    var active = host.querySelector(".chip-btn.on, .seg-btn.on");
    if (!pill) return;
    if (!active || !active.offsetWidth) { host.classList.remove("has-bubble"); return; }
    var snap = instant || reducedMotion();
    if (snap) pill.style.transition = "none";
    pill.style.width = active.offsetWidth + "px";
    pill.style.height = active.offsetHeight + "px";
    pill.style.transform = "translate(" + active.offsetLeft + "px," + active.offsetTop + "px)";
    host.classList.add("has-bubble");
    if (snap) requestAnimationFrame(function () { pill.style.transition = ""; });
  }
  function refreshBubbles(root) {
    var scope = root && root.querySelectorAll ? root : document;
    var hosts;
    if (scope.matches && scope.matches(".filter-row[data-filter], .seg")) hosts = [scope];
    else hosts = scope.querySelectorAll(".filter-row[data-filter], .seg");
    for (var i = 0; i < hosts.length; i++) moveBubble(hosts[i]);
  }
  function bindBubbleRows() {
    var hosts = document.querySelectorAll(".filter-row[data-filter], .seg");
    for (var i = 0; i < hosts.length; i++) moveBubble(hosts[i], true);
    // 先让原有筛选/排序/视图点击处理改好 .on，再在下一拍对齐气泡
    document.addEventListener("click", function (e) {
      var b = e.target && e.target.closest ? e.target.closest(".chip-btn, .seg-btn") : null;
      if (!b) return;
      var host = b.closest(".filter-row[data-filter], .seg");
      if (!host) return;
      setTimeout(function () { moveBubble(host); }, 0);
    });
    var rid = null;
    window.addEventListener("resize", function () {
      if (rid) clearTimeout(rid);
      rid = setTimeout(function () { refreshBubbles(document); }, 140);
    });
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
      document.fonts.ready.then(function () { refreshBubbles(document); });
    }
  }

  /* ==================== 视频页：系列合集 spotlight 联动筛选 ==================== */
  function bindSeries() {
    var cards = document.querySelectorAll("[data-series-filter]");
    if (!cards.length) return;
    function rowOf() { return document.querySelector('.videos-filters .filter-row[data-filter="coll"]'); }
    function sync() {
      var row = rowOf();
      var on = row ? row.querySelector(".chip-btn.on") : null;
      var val = on ? (on.getAttribute("data-value") || "") : "";
      for (var i = 0; i < cards.length; i++) {
        cards[i].setAttribute("aria-pressed", cards[i].getAttribute("data-series-filter") === val ? "true" : "false");
      }
    }
    for (var i = 0; i < cards.length; i++) {
      (function (card) {
        card.addEventListener("click", function () {
          var val = card.getAttribute("data-series-filter") || "";
          var row = rowOf();
          if (!row) return;
          var chips = row.querySelectorAll(".chip-btn");
          var target = null;
          for (var k = 0; k < chips.length; k++) {
            if ((chips[k].getAttribute("data-value") || "") === val) { target = chips[k]; break; }
          }
          if (!target) return;
          target.click();
          sync();
          var tools = document.querySelector(".videos-tools");
          if (tools && tools.scrollIntoView) {
            tools.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
          }
        });
      })(cards[i]);
    }
    document.addEventListener("click", function (e) {
      var chip = e.target && e.target.closest
        ? e.target.closest('.videos-filters .filter-row[data-filter="coll"] .chip-btn') : null;
      if (chip) setTimeout(sync, 0);
    });
    sync();
  }

  /* ==================== 精选栏跟随排序 ==================== */
  function miniFromCard(card, rank) {
    var img = card.querySelector(".card-cover img");
    var kind = card.getAttribute("data-kind") || "video";
    var title = card.getAttribute("data-title") || "";
    var meta = card.getAttribute("data-meta") || "";
    var square = kind === "audio" ? " sq" : "";
    var thumb = img ? '<span class="mini-thumb' + square + '"><img src="' + attr(img.getAttribute("src")) +
                      '" alt="" loading="lazy" decoding="async"></span>' : "";
    var rankCls = rank === 1 ? "" : (rank === 2 ? " r2" : " r3");
    return '<button class="mini" type="button" data-play="1" data-kind="' + attr(kind) + '"' +
           ' data-title="' + attr(title) + '" data-meta="' + attr(meta) + '"' +
           ' data-embed="' + attr(card.getAttribute("data-embed") || "") + '"' +
           ' data-source="' + attr(card.getAttribute("data-source") || "") + '"' +
           ' data-source-label="' + attr(card.getAttribute("data-source-label") || "") + '"' +
           ' data-platform="' + attr(card.getAttribute("data-platform") || "") + '">' +
           thumb + '<span class="mini-body"><span class="mini-title"><span class="mini-rank' + rankCls + '">' +
           rank + "</span>" + esc(title) + "</span>" +
           '<span class="mini-meta">' + esc(meta) + "</span></span></button>";
  }

  function refreshFeatured() {
    var holders = document.querySelectorAll("[data-top3]");
    for (var i = 0; i < holders.length; i++) {
      var holder = holders[i];
      var grid = document.querySelector('[data-sortable="' + holder.getAttribute("data-top3") + '"]');
      if (!grid) continue;
      var limit = parseInt(holder.getAttribute("data-top3-limit") || "20", 10);
      var cards = cardsOf(grid).filter(function (c) { return !c.classList.contains("is-hidden"); });
      // 取当前排序下真正靠前的卡片（含折叠起来但未被筛选掉的）
      if (cards.length < limit) {
        cards = cardsOf(grid).filter(function (c) { return !c.classList.contains("filtered-out"); });
      }
      var html = "";
      cards.slice(0, limit).forEach(function (c, idx) { html += miniFromCard(c, idx + 1); });
      holder.innerHTML = html;
    }
  }

  /* ==================== 语言切换 ====================
     每种语言是一份独立页面，菜单项就是普通链接。
     点击时把选择写进 localStorage —— 这样根路径的语言自动判断会尊重用户的手动选择，
     不会出现「选了简体又被自动弹回日文」这种来回跳。 */
  function reducedMotion() {
    try { return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches; }
    catch (e) { return false; }
  }
  function localeRoot() {
    return location.pathname.replace(/\/(zh-TW|en|ja)\//, "/").replace(/[^\/]*$/, "") || "/";
  }
  function rememberLocale(code) {
    try {
      if (code) {
        localStorage.setItem("sys-locale", code);
        localStorage.setItem("sys-locale-pick", "1");
      }
    } catch (e) {}
  }

  function bindLang() {
    var btn = document.getElementById("lang-btn");
    var menu = document.getElementById("lang-menu");
    if (!btn || !menu) return;
    var items = menu.querySelectorAll(".lang-item");
    var bubble = menu.querySelector(".lang-bubble");
    var active = menu.querySelector(".lang-item.is-active") || items[0];

    function moveBubble(el, instant) {
      if (!bubble || !el) return;
      // 用 offsetTop/offsetHeight（不受菜单开合 scale 过渡影响），避免量到动画中间值
      var top = el.offsetTop, h = el.offsetHeight;
      if (!h) return;
      var snap = instant || reducedMotion();
      if (snap) bubble.style.transition = "none";
      bubble.style.height = h + "px";
      bubble.style.transform = "translateY(" + top + "px)";
      menu.classList.add("has-bubble");
      if (snap) {
        requestAnimationFrame(function () { bubble.style.transition = ""; });
      }
    }
    function openMenu() {
      menu.classList.add("open");
      btn.setAttribute("aria-expanded", "true");
      requestAnimationFrame(function () { moveBubble(active, true); });
    }
    function closeMenu() {
      if (!menu.classList.contains("open")) return;
      menu.classList.remove("open");
      btn.setAttribute("aria-expanded", "false");
    }

    for (var i = 0; i < items.length; i++) {
      items[i].addEventListener("click", function (e) {
        var raw = this.getAttribute("hreflang") || this.getAttribute("data-mlang") || "";
        // 「自动」：清掉手选，回到根路径按网络位置重新判断。
        if (raw.toLowerCase() === "auto") {
          e.preventDefault();
          try {
            localStorage.removeItem("sys-locale");
            localStorage.removeItem("sys-locale-pick");
          } catch (err) {}
          location.href = localeRoot();
          return;
        }
        // 只有「用户主动点」才算数：同时写下 pick 标记，首访语言判断才认这个选择。
        // 注意保留 hreflang 原始大小写（zh-TW），DETECT_SCRIPT 的 SUB 键区分大小写。
        rememberLocale(raw);
      });
      items[i].addEventListener("pointerenter", function () { moveBubble(this); });
      items[i].addEventListener("focus", function () { moveBubble(this); });
    }
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      if (menu.classList.contains("open")) closeMenu(); else openMenu();
    });
    menu.addEventListener("click", function (e) { e.stopPropagation(); });
    menu.addEventListener("pointerleave", function () { moveBubble(active); });
    document.addEventListener("click", function () { closeMenu(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.classList.contains("open")) {
        closeMenu();
        if (btn.focus) btn.focus();
      }
    });
    window.addEventListener("resize", function () {
      if (menu.classList.contains("open")) moveBubble(active, true);
    });
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        if (menu.classList.contains("open")) moveBubble(active, true);
      });
    }
  }

  /* ==================== 移动端底部导航 / “更多”抽屉 ==================== */
  function bindMobileNav() {
    var more = document.getElementById("mnav-more");
    var drawer = document.getElementById("mdrawer");
    if (!more || !drawer) return;
    var closeBtn = document.getElementById("mdrawer-close");
    var prevFocus = null;
    function setLock(on) {
      document.documentElement.classList.toggle("drawer-open", on);
      document.body.classList.toggle("drawer-open", on);
    }
    function focusables() {
      return drawer.querySelectorAll('a[href], button:not([disabled])');
    }
    function openDrawer() {
      prevFocus = document.activeElement;
      drawer.classList.add("open");
      drawer.setAttribute("aria-hidden", "false");
      more.setAttribute("aria-expanded", "true");
      setLock(true);
      if (closeBtn && closeBtn.focus) closeBtn.focus();
    }
    function closeDrawer() {
      if (!drawer.classList.contains("open")) return;
      drawer.classList.remove("open");
      drawer.setAttribute("aria-hidden", "true");
      more.setAttribute("aria-expanded", "false");
      setLock(false);
      if (prevFocus && prevFocus.focus) prevFocus.focus();
    }
    more.addEventListener("click", openDrawer);
    if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
    drawer.addEventListener("click", function (e) {
      if (e.target.closest && e.target.closest("[data-mdrawer-close]")) closeDrawer();
    });
    var langs = drawer.querySelectorAll("[data-mlang]");
    for (var i = 0; i < langs.length; i++) {
      langs[i].addEventListener("click", function (e) {
        var raw = this.getAttribute("data-mlang") || "";
        if (raw.toLowerCase() === "auto") {
          e.preventDefault();
          try {
            localStorage.removeItem("sys-locale");
            localStorage.removeItem("sys-locale-pick");
          } catch (err) {}
          location.href = localeRoot();
          return;
        }
        rememberLocale(raw);
      });
    }
    document.addEventListener("keydown", function (e) {
      if (!drawer.classList.contains("open")) return;
      if (e.key === "Escape") { e.preventDefault(); closeDrawer(); return; }
      if (e.key === "Tab") {
        var list = focusables();
        if (!list.length) return;
        var first = list[0], last = list[list.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    });
    window.addEventListener("resize", function () {
      if (window.innerWidth > 900) closeDrawer();
    });
  }

  /* ==================== 首页 Folio 胶囊切换器 ==================== */
  function bindFolio() {
    var root = document.querySelector("[data-folio]");
    if (!root) return;
    var slides = root.querySelectorAll("[data-folio-slide]");
    var tabs = root.querySelectorAll("[data-folio-go]");
    var numEl = root.querySelector("[data-folio-num]");
    var titleEl = root.querySelector("[data-folio-title]");
    var metaEl = root.querySelector("[data-folio-meta]");
    var pill = root.querySelector(".folio-pill");
    var stage = root.querySelector("[data-folio-stage]");
    if (!slides.length) return;
    var idx = 0, timer = null, paused = false, swiped = false, tStart = null;

    function pad(n) { return (n < 9 ? "0" : "") + (n + 1); }
    function movePill(tab) {
      if (!pill || !tab) return;
      pill.style.width = tab.offsetWidth + "px";
      pill.style.transform = "translateX(" + tab.offsetLeft + "px)";
    }
    function go(n) {
      idx = (n + slides.length) % slides.length;
      for (var i = 0; i < slides.length; i++) {
        var on = i === idx;
        slides[i].classList.toggle("is-active", on);
        slides[i].setAttribute("aria-hidden", on ? "false" : "true");
        slides[i].setAttribute("tabindex", on ? "0" : "-1");
      }
      for (var j = 0; j < tabs.length; j++) {
        var on2 = j === idx;
        tabs[j].classList.toggle("is-active", on2);
        tabs[j].setAttribute("aria-selected", on2 ? "true" : "false");
        tabs[j].setAttribute("tabindex", on2 ? "0" : "-1");
        if (on2) movePill(tabs[j]);
      }
      var s = slides[idx];
      if (numEl) numEl.textContent = pad(idx);
      if (titleEl) titleEl.textContent = s.getAttribute("data-title") || "";
      if (metaEl) metaEl.textContent = s.getAttribute("data-meta") || "";
    }
    function step(delta) { go(idx + delta); }
    function stop() { if (timer) { clearInterval(timer); timer = null; } }
    function start() {
      stop();
      if (reducedMotion() || slides.length < 2) return;
      timer = setInterval(function () {
        if (paused || document.hidden || !root.offsetParent) return;
        var m = document.getElementById("modal");
        if (m && m.classList.contains("open")) return;
        step(1);
      }, 6000);
    }

    var prev = root.querySelector("[data-folio-prev]");
    var next = root.querySelector("[data-folio-next]");
    if (prev) prev.addEventListener("click", function () { step(-1); });
    if (next) next.addEventListener("click", function () { step(1); });
    for (var k = 0; k < tabs.length; k++) {
      (function (tab, i) {
        tab.addEventListener("click", function () { go(i); });
        tab.addEventListener("keydown", function (e) {
          if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
            e.preventDefault();
            e.stopPropagation();
            var d = e.key === "ArrowRight" ? 1 : -1;
            var ni = (i + d + tabs.length) % tabs.length;
            go(ni);
            tabs[ni].focus();
          }
        });
      })(tabs[k], k);
    }
    root.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); }
      else if (e.key === "ArrowRight") { e.preventDefault(); step(1); }
    });
    root.addEventListener("pointerenter", function () { paused = true; });
    root.addEventListener("pointerleave", function () { paused = false; });
    root.addEventListener("focusin", function () { paused = true; });
    root.addEventListener("focusout", function (e) {
      if (!root.contains(e.relatedTarget)) paused = false;
    });
    if (stage) {
      stage.addEventListener("touchstart", function (e) {
        if (e.touches && e.touches.length === 1) {
          tStart = { x: e.touches[0].clientX, y: e.touches[0].clientY };
          swiped = false;
        }
      }, { passive: true });
      stage.addEventListener("touchend", function (e) {
        if (!tStart || !e.changedTouches || !e.changedTouches.length) return;
        var dx = e.changedTouches[0].clientX - tStart.x;
        var dy = e.changedTouches[0].clientY - tStart.y;
        if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy)) {
          swiped = true;
          if (dx < 0) step(1); else step(-1);
          setTimeout(function () { swiped = false; }, 380);
        }
        tStart = null;
      }, { passive: true });
      stage.addEventListener("click", function (e) {
        if (swiped) { e.preventDefault(); e.stopPropagation(); }
      }, true);
    }
    go(0);
    start();
    window.addEventListener("resize", function () {
      var cur = root.querySelector(".folio-tab.is-active");
      if (cur) movePill(cur);
    });
  }

  /* ==================== 页脚：分享本站链接 ==================== */
  function bindFooterShare() {
    var btn = document.getElementById("foot-share");
    if (!btn) return;
    btn.addEventListener("click", function () {
      copyToClipboard(location.href.split("#")[0], t("footer.copied"));
    });
  }

  /* ==================== 站内搜索 ==================== */
  /* ==================== 搜索：共用渲染 + 独立页 + 命令面板 ==================== */
  var PLAT_LABEL = { bilibili: "哔哩哔哩", netease: "网易云音乐", github: "GitHub" };
  function searchTypeLabel(k) {
    return t({ video: "nav.videos", audio: "nav.music", post: "nav.articles", project: "nav.projects" }[k] || "search.allTypes");
  }
  function searchMark(text, q) {
    var safe = esc(text);
    if (!q) return safe;
    var i = safe.toLowerCase().indexOf(q.toLowerCase());
    if (i < 0) return safe;
    return safe.slice(0, i) + "<em>" + safe.slice(i, i + q.length) + "</em>" + safe.slice(i + q.length);
  }
  function searchSortHits(list, ql) {
    return list.slice().sort(function (a, b) {
      if (ql) {
        var at = (a.t || "").toLowerCase().indexOf(ql) >= 0 ? 0 : 1;
        var bt = (b.t || "").toLowerCase().indexOf(ql) >= 0 ? 0 : 1;
        if (at !== bt) return at - bt;
      }
      return (b.h || 0) - (a.h || 0);
    });
  }
  function searchFilter(items, q, type) {
    var ql = (q || "").trim().toLowerCase();
    var out = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      if (type && it.k !== type) continue;
      if (ql && (it.s || "").indexOf(ql) === -1) continue;
      out.push(it);
    }
    return searchSortHits(out, ql);
  }
  function searchThumb(it, cls) {
    var sq = it.k === "audio" ? " sq" : "";
    if (it.c) {
      return '<span class="' + cls + sq + '"><img src="' + attr(it.c) + '" alt="" loading="lazy" decoding="async"></span>';
    }
    var ic = it.k === "post" ? "type" : it.k === "project" ? "code" : it.k === "audio" ? "music" : "play";
    return '<span class="' + cls + sq + ' sp-hit-noimg"><svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true">' +
      '<use href="#i-' + ic + '"></use></svg></span>';
  }
  function searchResHtml(it, q) {
    var inner = searchThumb(it, "sres-thumb card-cover") +
      '<span class="sres-body"><span class="sres-title">' + searchMark(it.t, q) + "</span>" +
      '<span class="sres-meta"><span class="sres-kind">' + esc(searchTypeLabel(it.k)) + "</span>" +
      (it.x ? "<span>" + esc(it.x) + "</span>" : "") +
      "<span>" + esc(it.m || "") + "</span></span></span>" +
      '<span class="sres-go" aria-hidden="true"><svg class="ic ic-fill" viewBox="0 0 24 24"><use href="#i-' +
      ((it.k === "video" || it.k === "audio") ? "play" : "external") + '"></use></svg></span>';
    if (it.e) {
      var kind = it.k === "audio" ? "audio" : "video";
      return '<article class="sres sres-play" data-play="1" data-kind="' + kind + '" tabindex="0" role="button"' +
        ' data-title="' + attr(it.t) + '" data-meta="' + attr(it.m) + '"' +
        ' data-embed="' + attr(it.e) + '" data-source="' + attr(it.u) + '"' +
        ' data-source-label="' + attr(it.l) + '" data-platform="' + attr(PLAT_LABEL[it.pl] || it.pl) + '">' +
        inner + "</article>";
    }
    return '<a class="sres" href="' + attr(it.u) + '" target="_blank" rel="noopener noreferrer">' + inner + "</a>";
  }

  /* ---------- 搜索命令面板（Header 图标 / `/` / Ctrl K） ---------- */
  var SP = { index: null, pending: null, failed: false, hits: [], state: { q: "", type: "" }, active: -1, open: false, lastFocus: null };
  function spEl(id) { return document.getElementById(id); }
  function spLoadIndex() {
    if (SP.index) return Promise.resolve(SP.index);
    if (SP.pending) return SP.pending;
    var pop = spEl("search-pop");
    var url = pop ? pop.getAttribute("data-index") : "";
    if (!url) { SP.failed = true; return Promise.reject(new Error("no index")); }
    SP.failed = false;
    SP.pending = fetch(url).then(function (r) {
      if (!r.ok) throw new Error("index " + r.status);
      return r.json();
    }).then(function (j) {
      SP.index = j || [];
      SP.pending = null;
      return SP.index;
    }).catch(function (e) {
      SP.pending = null;
      SP.failed = true;
      throw e;
    });
    return SP.pending;
  }
  function spSearchUrl(q, type) {
    var url = (window.SYS_PREFIX || "") + "search.html?q=" + encodeURIComponent(q || "");
    if (type) url += "&type=" + encodeURIComponent(type);
    return url;
  }
  function spHitHtml(it, q, idx) {
    var kind = it.k;
    var go = (kind === "video" || kind === "audio") ? "play" : "external";
    return '<a class="sp-hit" role="option" aria-selected="false" href="' + attr(it.u) + '" target="_blank" rel="noopener noreferrer"' +
      ' data-sp-idx="' + idx + '" data-kind="' + attr(kind) + '">' +
      searchThumb(it, "sp-hit-thumb") +
      '<span class="sp-hit-body"><span class="sp-hit-title">' + searchMark(it.t, q) + "</span>" +
      '<span class="sp-hit-meta"><span class="sp-kind">' + esc(searchTypeLabel(kind)) + "</span>" +
      "<span>" + esc(it.m || "") + "</span></span></span>" +
      '<span class="sp-hit-go" aria-hidden="true"><svg class="ic ic-fill" viewBox="0 0 24 24"><use href="#i-' + go + '"></use></svg></span></a>';
  }
  function spRender() {
    var results = spEl("sp-results"), stateEl = spEl("sp-state");
    if (!results || !stateEl) return;
    var q = SP.state.q.trim(), type = SP.state.type;
    SP.hits = [];
    SP.active = -1;
    if (!q && !type) { results.innerHTML = ""; stateEl.hidden = false; stateEl.textContent = t("search.hint"); return; }
    if (SP.failed) { results.innerHTML = ""; stateEl.hidden = false; stateEl.textContent = t("search.failed"); return; }
    if (!SP.index) { results.innerHTML = ""; stateEl.hidden = false; stateEl.textContent = t("search.loading"); return; }
    var hits = searchFilter(SP.index, q, type);
    SP.hits = hits;
    if (!hits.length) { results.innerHTML = ""; stateEl.hidden = false; stateEl.textContent = t("search.empty"); return; }
    stateEl.hidden = true;
    var order = ["video", "audio", "post", "project"];
    var html = "";
    order.forEach(function (kind) {
      if (type && kind !== type) return;
      var g = [];
      for (var i = 0; i < hits.length; i++) if (hits[i].k === kind) g.push(hits[i]);
      if (!g.length) return;
      var show = g.slice(0, type ? 12 : 5);
      html += '<div class="sp-group" data-group="' + kind + '"><div class="sp-group-head"><span class="sp-group-name">' +
        esc(searchTypeLabel(kind)) + '</span><span class="sp-group-n">' + g.length + "</span></div>";
      show.forEach(function (it) { html += spHitHtml(it, q, hits.indexOf(it)); });
      if (g.length > show.length) {
        html += '<a class="sp-more" href="' + attr(spSearchUrl(q, kind)) + '">' +
          esc(t("search.viewAll").replace("{n}", String(g.length))) + " →</a>";
      }
      html += "</div>";
    });
    results.innerHTML = html;
  }
  function spSetActive(n) {
    var list = document.querySelectorAll("#sp-results .sp-hit");
    if (!list.length) { SP.active = -1; return; }
    if (n < 0) n = list.length - 1;
    if (n >= list.length) n = 0;
    SP.active = n;
    for (var i = 0; i < list.length; i++) {
      var on = i === n;
      list[i].classList.toggle("is-active", on);
      list[i].setAttribute("aria-selected", on ? "true" : "false");
    }
    if (list[n].scrollIntoView) list[n].scrollIntoView({ block: "nearest" });
  }
  function spOpenHit(idx) {
    var it = SP.hits[idx];
    if (!it) return;
    closeSearchPop();
    if (it.k === "video" || it.k === "audio") {
      openModal({ kind: it.k, title: it.t, meta: it.m, embed: it.e, source: it.u, sourceLabel: it.l,
        platform: PLAT_LABEL[it.pl] || it.pl, cover: it.c });
    } else {
      window.open(it.u, "_blank", "noopener,noreferrer");
    }
  }
  function openSearchPop() {
    var pop = spEl("search-pop");
    if (!pop) return;
    SP.lastFocus = document.activeElement;
    SP.open = true;
    pop.classList.add("open");
    pop.setAttribute("aria-hidden", "false");
    document.body.classList.add("ov-lock");
    try { bringToFront(pop); } catch (e) {}
    var seg = pop.querySelector(".sp-types");
    if (seg) refreshBubbles(seg);
    spRender();
    setTimeout(function () {
      var inp = spEl("sp-input");
      if (inp) {
        try { inp.focus({ preventScroll: true }); } catch (e) { inp.focus(); }
        if (inp.select) inp.select();
      }
    }, 30);
    if (!SP.index && !SP.pending && !SP.failed) {
      spLoadIndex().then(function () { if (SP.open) spRender(); }, function () { if (SP.open) spRender(); });
    } else if (SP.index && SP.failed) {
      SP.failed = false;
    }
  }
  function closeSearchPop() {
    var pop = spEl("search-pop");
    if (!pop || (!SP.open && !pop.classList.contains("open"))) return;
    pop.classList.remove("open");
    pop.setAttribute("aria-hidden", "true");
    SP.open = false;
    syncOvLock();
    if (SP.lastFocus && SP.lastFocus.focus) {
      try { SP.lastFocus.focus({ preventScroll: true }); } catch (e) {}
    }
    SP.lastFocus = null;
  }
  function bindSearchPalette() {
    var pop = spEl("search-pop");
    if (!pop) return;
    var input = spEl("sp-input"), results = spEl("sp-results"), types = pop.querySelector(".sp-types");
    var btn = document.getElementById("search-btn");
    if (btn) btn.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button === 1) return;
      e.preventDefault();
      openSearchPop();
    });
    [].slice.call(pop.querySelectorAll("[data-sp-close]")).forEach(function (b) {
      b.addEventListener("click", function (e) { e.preventDefault(); closeSearchPop(); });
    });
    function kick() {
      if (!SP.index && !SP.pending && !SP.failed) {
        spLoadIndex().then(function () { if (SP.open) spRender(); }, function () { if (SP.open) spRender(); });
      } else { SP.failed = false; spRender(); }
    }
    if (input) input.addEventListener("input", function () {
      SP.state.q = input.value;
      SP.active = -1;
      kick();
    });
    if (types) types.addEventListener("click", function (e) {
      var b = e.target.closest(".seg-btn");
      if (!b) return;
      var btns = types.querySelectorAll(".seg-btn");
      for (var i = 0; i < btns.length; i++) {
        var on = btns[i] === b;
        btns[i].classList.toggle("on", on);
        btns[i].setAttribute("aria-pressed", on ? "true" : "false");
      }
      SP.state.type = b.getAttribute("data-sp-type") || "";
      SP.active = -1;
      refreshBubbles(types);
      kick();
    });
    if (results) results.addEventListener("click", function (e) {
      var hit = e.target.closest(".sp-hit");
      if (!hit) return;
      var kind = hit.getAttribute("data-kind");
      if (kind === "video" || kind === "audio") {
        e.preventDefault();
        spOpenHit(parseInt(hit.getAttribute("data-sp-idx"), 10));
      } else {
        closeSearchPop();
      }
    });
    pop.addEventListener("keydown", function (e) {
      var tgt = e.target;
      if (e.key === "ArrowDown") { e.preventDefault(); spSetActive(SP.active + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); spSetActive(SP.active - 1); }
      else if (e.key === "Home" && SP.hits.length && tgt && tgt.id === "sp-input") { e.preventDefault(); spSetActive(0); }
      else if (e.key === "End" && SP.hits.length && tgt && tgt.id === "sp-input") { e.preventDefault(); spSetActive(SP.hits.length - 1); }
      else if (e.key === "Enter") {
        if (tgt && tgt.closest && tgt.closest(".sp-more,.sp-close")) return;
        var items = pop.querySelectorAll("#sp-results .sp-hit");
        if (!items.length) return;
        e.preventDefault();
        var active = items[SP.active >= 0 ? SP.active : 0];
        if (!active) return;
        var kind = active.getAttribute("data-kind");
        if (kind === "video" || kind === "audio") spOpenHit(parseInt(active.getAttribute("data-sp-idx"), 10));
        else { closeSearchPop(); window.open(active.getAttribute("href"), "_blank", "noopener,noreferrer"); }
      }
    });
    document.addEventListener("keydown", function (e) {
      if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        if (SP.open) closeSearchPop(); else openSearchPop();
        return;
      }
      if (e.key === "/" && !e.metaKey && !e.ctrlKey && !e.altKey) {
        var ae = document.activeElement;
        var tag = ae && ae.tagName ? ae.tagName.toLowerCase() : "";
        var typing = tag === "input" || tag === "textarea" || tag === "select" || (ae && ae.isContentEditable);
        if (typing) return;
        if (document.querySelector("#modal.open,#share-modal.open,#room.open,#bgm-panel.open,body.room-open")) return;
        e.preventDefault();
        openSearchPop();
      }
    }, true);
  }

  function bindSearch() {
    var page = document.getElementById("search-page");
    if (!page) return;
    var input = document.getElementById("q");
    var results = document.getElementById("search-results");
    var note = document.getElementById("search-note");
    var state = { q: "", type: "", year: "" };
    var data = null, failed = false;
    var LIMIT = 60;

    function syncChips() {
      var rows = page.querySelectorAll(".filter-row");
      for (var i = 0; i < rows.length; i++) {
        var kind = rows[i].getAttribute("data-filter");
        var val = state[kind] || "";
        var btns = rows[i].querySelectorAll(".chip-btn");
        var found = false;
        for (var j = 0; j < btns.length; j++) {
          var on = (btns[j].getAttribute("data-value") || "") === val;
          if (on) found = true;
          btns[j].classList.toggle("on", on);
          btns[j].setAttribute("aria-pressed", on ? "true" : "false");
        }
        if (!found && btns.length) {
          btns[0].classList.add("on");
          btns[0].setAttribute("aria-pressed", "true");
          state[kind] = btns[0].getAttribute("data-value") || "";
        }
        refreshBubbles(rows[i]);
      }
    }
    function render() {
      var q = state.q.trim();
      if (!q && !state.type && !state.year) {
        note.textContent = t("search.hint");
        results.innerHTML = "";
        return;
      }
      if (failed) {
        note.textContent = t("search.failed");
        results.innerHTML = '<div class="sres-empty">' + esc(t("search.failed")) + "</div>";
        return;
      }
      if (!data) {
        note.textContent = t("search.loading");
        return;
      }
      var hit = data.filter(function (it) {
        if (state.type && it.k !== state.type) return false;
        if (state.year && String(it.d || "").slice(0, 4) !== state.year) return false;
        var ql = q.toLowerCase();
        return !(ql && (it.s || "").indexOf(ql) === -1);
      });
      hit = searchSortHits(hit, q.toLowerCase());
      note.textContent = t("search.count").replace("{n}", String(hit.length));
      if (!hit.length) { results.innerHTML = '<div class="sres-empty">' + esc(t("search.empty")) + "</div>"; return; }
      results.innerHTML = hit.slice(0, LIMIT).map(function (it) { return searchResHtml(it, q); }).join("");
    }
    input.addEventListener("input", function () { state.q = input.value; render(); });
    var rows = page.querySelectorAll(".filter-row");
    for (var i = 0; i < rows.length; i++) {
      (function (row) {
        var kind = row.getAttribute("data-filter");
        row.addEventListener("click", function (e) {
          var btn = e.target.closest(".chip-btn");
          if (!btn) return;
          state[kind] = btn.getAttribute("data-value");
          syncChips();
          render();
        });
      })(rows[i]);
    }
    var params = new URLSearchParams(location.search);
    state.q = params.get("q") || "";
    state.type = params.get("type") || "";
    state.year = params.get("year") || "";
    if (state.q) input.value = state.q;
    syncChips();
    render();
    fetch(page.getAttribute("data-index")).then(function (r) {
      if (!r.ok) throw new Error("index");
      return r.json();
    }).then(function (j) {
      data = j || [];
      failed = false;
      render();
    }).catch(function () {
      failed = true;
      render();
    });
  }

  /* ==================== 进场动画 / 顶栏 ==================== */
  function bindRise() {
    var els = document.querySelectorAll(".rise");
    if (!("IntersectionObserver" in window)) {
      for (var i = 0; i < els.length; i++) els[i].classList.add("in");
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          var el = en.target;
          setTimeout(function () { el.classList.add("in"); }, parseInt(el.getAttribute("data-delay") || "0", 10));
          io.unobserve(el);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.06 });
    for (var j = 0; j < els.length; j++) io.observe(els[j]);
  }

  function bindTopbar() {
    var bar = document.querySelector(".topbar");
    if (!bar) return;
    var onScroll = function () { bar.classList.toggle("is-stuck", window.scrollY > 8); };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    var brand = document.querySelector(".brand");
    if (brand && (location.pathname.endsWith("/") || location.pathname.endsWith("index.html"))) {
      brand.addEventListener("click", function (e) { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); });
    }
  }


  /* ================================================================
     分享小卡：Canvas 合成封面 + 标题 + 平台 + 二维码，长按保存到相册。
     二维码是构建期生成好的 PNG，运行时只管拼图，不引第三方库。
     ================================================================ */
  function currentPayload() {
    return currentItem || null;
  }

  // 当前播放/展示的条目（弹窗打开时记录）
  var currentItem = null;

  /* 圆角矩形路径：**必须自带 beginPath** —— 少了它，下一次 roundRect 会把
     上一段路径一起 fill 掉（分享卡封面曾被二维码白框整块涂白，就是这么来的）。*/
  function roundRectPath(g, x, y, w, h, r) {
    g.beginPath();
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
    return g;
  }
  function roundRect(g, x, y, w, h, r) { return roundRectPath(g, x, y, w, h, r); }

  function wrapText(g, text, maxW) {
    var out = [], cur = "";
    for (var i = 0; i < text.length; i++) {
      var test = cur + text[i];
      if (g.measureText(test).width > maxW && cur) { out.push(cur); cur = text[i]; } else { cur = test; }
    }
    if (cur) out.push(cur);
    return out;
  }

  /** 按最大行数截断并加省略号 */
  function fitLines(g, text, maxW, maxLines) {
    var raw = wrapText(g, String(text || ""), maxW);
    if (raw.length <= maxLines) return raw;
    var out = raw.slice(0, maxLines);
    var last = out[maxLines - 1];
    while (last.length > 1 && g.measureText(last + "…").width > maxW) last = last.slice(0, -1);
    out[maxLines - 1] = last + "…";
    return out;
  }

  /* 分享小卡：封面 + 标题 + 二维码。
     三条硬约束（全是踩过的坑）：
       1. **文字与二维码分区排布**，绝不重叠 —— 视频长标题曾被二维码白框整块盖住
       2. 二维码按整数倍绘制并关掉插值 —— 1 bit 图被 1.32× 插值放大后糊成灰块，
          看起来就像"没加载出来"；现在 PNG 用 scale=8/border=4 生成，绘制时 0.5× 取整
       3. 音频卡保持正方形封面（640×980 竖版）；视频卡用长方形横版（880×560） */
  // 全站二维码点阵表（assets/qr-matrix.json，按原链接索引）。只在真需要时拉一次，
  // 拉完缓存；并发调用一起等同一份结果。拉不到就交给图片兜底，不影响出卡。
  var QRM = null, QRM_WAIT = [];
  function qrmLookup(src, cb) {
    if (!src) { cb(""); return; }
    if (QRM) { cb(QRM[src] || ""); return; }
    QRM_WAIT.push([src, cb]);
    if (QRM_WAIT.length > 1) return;
    var url = assetUrl("assets/qr-matrix.json");
    var bv = window.SYS_BUILD || "";
    if (bv) url += (url.indexOf("?") < 0 ? "?" : "&") + "v=" + encodeURIComponent(bv);
    var settled = false;
    function done(map) {
      if (settled) return;
      settled = true;
      QRM = map || {};
      var q = QRM_WAIT; QRM_WAIT = [];
      for (var i = 0; i < q.length; i++) { try { q[i][1](QRM[q[i][0]] || ""); } catch (e) {} }
    }
    var x = new XMLHttpRequest();
    try { x.open("GET", url, true); } catch (e) { done({}); return; }
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      var map = {};
      try { map = JSON.parse(x.responseText) || {}; } catch (e) { map = {}; }
      done(map);
    };
    x.onerror = function () { done({}); };
    x.send();
  }

  function shareCardOf(item) {
    if (!item) return;
    var isVideo = item.kind === "video";
    var W = isVideo ? 880 : 640;
    var H = isVideo ? 560 : 980;
    var cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    var g = cv.getContext("2d");
    if (!g) { toast(t("player.copyFail")); return; }
    var FONT = getComputedStyle(document.body).fontFamily;

    // 背景
    var grd = g.createLinearGradient(0, 0, W, H);
    grd.addColorStop(0, "#f2f8fd");
    grd.addColorStop(1, "#dce9f5");
    g.fillStyle = grd;
    g.fillRect(0, 0, W, H);

    // 明信片纸面：浅白卡纸 + 细蓝描边
    g.fillStyle = "rgba(255,255,255,0.72)";
    roundRect(g, 14, 14, W - 28, H - 28, 26); g.fill();
    g.strokeStyle = "rgba(41,128,185,0.20)"; g.lineWidth = 2;
    roundRect(g, 14, 14, W - 28, H - 28, 26); g.stroke();

    // —— 版面分区：每块占互不相交的区间，从结构上杜绝重叠 ——
    var L = isVideo ? {
      brand: { x: 40, y: 58, size: 26, align: "left" },
      cover: { x: 40, y: 122, w: 520, h: 292 },                        // 16:9
      col: 592, colW: 248,
      title: { y: 116, lineH: 36, max: 3, size: 26 },
      subY: 226, subSize: 20,
      qr: { box: 190, x: 592, y: 268, size: 164 },
      capY: 498, capSize: 19
    } : {
      brand: { x: W / 2, y: 64, size: 30, align: "center" },
      cover: { x: 100, y: 104, w: 440, h: 440 },
      col: 0, colW: W - 120,
      title: { y: 604, lineH: 44, max: 2, size: 30 },
      subY: 700, subSize: 22,
      qr: { box: 200, x: (W - 200) / 2, y: 726, size: 164 },
      capY: 962, capSize: 20
    };
    var titleX = isVideo ? L.col : W / 2;
    var capX = isVideo ? L.qr.x + L.qr.box / 2 : W / 2;

    // 站点名
    g.fillStyle = "#1a5276";
    g.font = "500 " + L.brand.size + "px " + FONT;
    g.textAlign = L.brand.align;
    g.fillText(t("site.name"), L.brand.x, L.brand.y);

    // 封面占位（先画，加载成功再覆盖）
    var coverGrd = g.createLinearGradient(L.cover.x, L.cover.y, L.cover.x + L.cover.w, L.cover.y + L.cover.h);
    coverGrd.addColorStop(0, "#2980b9");
    coverGrd.addColorStop(1, "#1a5276");
    g.fillStyle = coverGrd;
    roundRect(g, L.cover.x, L.cover.y, L.cover.w, L.cover.h, 24);
    g.fill();
    g.fillStyle = "rgba(255,255,255,0.25)";
    g.font = "96px sans-serif";
    g.textAlign = "center";
    g.fillText("♪", L.cover.x + L.cover.w / 2, L.cover.y + L.cover.h / 2 + 34);
    g.fillStyle = "rgba(255,255,255,0.5)";
    g.font = "17px sans-serif";
    g.fillText(t("site.name"), L.cover.x + L.cover.w / 2, L.cover.y + L.cover.h - 26);

    function drawCover(img) {
      try {
        var r = Math.max(L.cover.w / img.width, L.cover.h / img.height);
        var dw = img.width * r, dh = img.height * r;
        g.save();
        g.beginPath();
        roundRectPath(g, L.cover.x, L.cover.y, L.cover.w, L.cover.h, 24);
        g.clip();
        g.drawImage(img, L.cover.x + (L.cover.w - dw) / 2, L.cover.y + (L.cover.h - dh) / 2, dw, dh);
        g.restore();
      } catch (e) { console.warn("[share] 封面绘制失败", e); }
    }

    var done = false;
    function finish() {
      if (done) return;
      done = true;

      // 标题（换行 + 超行省略）+ 副标题：都在封面与二维码之间的独立区间
      g.fillStyle = "#1a2a3a";
      g.font = "500 " + L.title.size + "px " + FONT;
      g.textAlign = isVideo ? "left" : "center";
      var lines = fitLines(g, item.title || "", L.colW, L.title.max);
      for (var i = 0; i < lines.length; i++) {
        g.fillText(lines[i], titleX, L.title.y + i * L.title.lineH);
      }
      g.fillStyle = "#5b7f9e";
      g.font = "400 " + L.subSize + "px " + FONT;
      g.fillText([item.album, item.platform].filter(Boolean).join(" · "), titleX, L.subY);

      // 蓝印：原朱红印章位置按配色要求改原站蓝
      (function () {
        var sw = 46, sh = 56, sx = W - 30 - sw, sy = 26;
        g.save();
        g.fillStyle = "#2980b9";
        roundRect(g, sx, sy, sw, sh, 8); g.fill();
        g.strokeStyle = "rgba(255,255,255,0.55)"; g.lineWidth = 1.5;
        roundRect(g, sx + 4, sy + 4, sw - 8, sh - 8, 5); g.stroke();
        g.fillStyle = "#ffffff";
        g.font = "600 21px " + FONT;
        g.textAlign = "center";
        var seal = window.SYS_SEAL || "雪螢";
        for (var si = 0; si < seal.length && si < 2; si++) {
          g.fillText(seal.charAt(si), sx + sw / 2, sy + 24 + si * 24);
        }
        g.restore();
      })();

      // 二维码白底框
      g.fillStyle = "#ffffff";
      roundRect(g, L.qr.x, L.qr.y, L.qr.box, L.qr.box, 18);
      g.fill();
      // 二维码优先用构建期嵌在 data-qrm 里的点阵直接画：没有网络请求、没有缓存、
      // 没有图片解码，一次成卡 —— 从根上消掉「二维码加载不出来」这个失败面。
      if (item.qrm && drawQrMatrix(item.qrm)) {
        caption();
        publish();
        return;
      }
      // 元素上没带点阵的入口（搜索结果 / 播放器队列 / 正在播放气泡 —— 这些卡片是 JS
      // 动态生成的，模板里没有 data-qrm）：按原链接查一次全站点阵表，查不到再退回图片。
      // 先把卡发出去并在码位显示转圈，码到位后再补画一次，不让整个弹窗干等。
      caption();
      setQrLoading(true);
      publish();
      qrmLookup(item.source, function (b64) {
        if (b64 && drawQrMatrix(b64)) { setQrLoading(false); publish(); return; }
        loadQr(0);
      });
    }

    // 二维码按「整数倍」绘制：源图是 1 bit 点阵，非整数倍缩放会让模块宽窄不一、
    // 糊成灰块 —— 看起来就像「二维码没加载出来」。从能整除且塞得进白框的倍数里挑最大。
    function qrDrawSize(nat) {
      if (!nat) return L.qr.size;
      var limit = L.qr.box - 6;
      for (var d = 1; d <= 8; d++) {
        if (nat % d) continue;
        if (nat / d <= limit) return nat / d;
      }
      return L.qr.size;
    }

    /* 直接用构建期嵌好的点阵画二维码：不请求图片、不看缓存、不受网络影响。
       base64 首字节是边长，其后是按位打包的 0/1。每格取整数像素，天然清晰。 */
    function drawQrMatrix(b64) {
      var bin = "";
      try { bin = atob(b64); } catch (e) { return false; }
      if (bin.length < 2) return false;
      var side = bin.charCodeAt(0);
      var need = side * side;
      var bits = [];
      for (var i = 1; i < bin.length && bits.length < need; i++) {
        var v = bin.charCodeAt(i);
        for (var k = 7; k >= 0 && bits.length < need; k--) bits.push((v >> k) & 1);
      }
      if (bits.length < need) return false;
      var module = Math.floor((L.qr.box - 12) / (side + 8));   // 四周各留 4 格白边
      if (module < 2) module = 2;
      var total = (side + 8) * module;
      var x0 = L.qr.x + (L.qr.box - total) / 2;
      var y0 = L.qr.y + (L.qr.box - total) / 2;
      g.fillStyle = "#ffffff";
      g.fillRect(x0, y0, total, total);
      g.fillStyle = "#000000";
      for (var r = 0; r < side; r++) {
        for (var c = 0; c < side; c++) {
          if (bits[r * side + c]) {
            g.fillRect(x0 + (c + 4) * module, y0 + (r + 4) * module, module, module);
          }
        }
      }
      return true;
    }

    function setQrLoading(on) {
      var lo = document.getElementById("share-load");
      if (lo) lo.classList.toggle("on", !!on);
    }

    function qrFail() {
      g.fillStyle = "#b9cddd";
      g.font = "400 17px " + FONT;
      g.textAlign = "center";
      g.fillText(t("share.scan"), L.qr.x + L.qr.box / 2, L.qr.y + L.qr.box / 2 + 6);
      qrSettled();
    }

    // 二维码这一步结束（成功或失败）：收起转圈，把最新的一张卡再发一次
    function qrSettled() {
      setQrLoading(false);
      publish();
    }

    function loadQr(attempt) {
      if (!item.qr) { qrFail(); return; }
      // 二维码文件名里没有版本标记，一旦浏览器缓存过一次 404/坏响应就会一直失败
      // （那块会显示浅灰「扫码打开」，看起来就像二维码没加载出来）。
      // 带上构建版本号，每次部署都是新 URL，从根上绕开陈旧缓存。
      var base = assetUrl(item.qr);
      var qv = window.SYS_BUILD || "";
      if (qv) base += (base.indexOf("?") < 0 ? "?" : "&") + "v=" + encodeURIComponent(qv);
      var q = new Image();
      q.onload = function () {
        if (q.naturalWidth > 0) {
          try {
            g.save();
            g.imageSmoothingEnabled = false;     // 1 bit 二维码：关掉插值才清晰
            var s = qrDrawSize(q.naturalWidth);  // 整数倍，模块宽度才是整数像素
            g.drawImage(q, L.qr.x + (L.qr.box - s) / 2,
                           L.qr.y + (L.qr.box - s) / 2, s, s);
            g.restore();
          } catch (e) { console.warn("[share] 二维码绘制失败", e); qrFail(); return; }
        } else { console.warn("[share] 二维码尺寸为 0", base); qrFail(); return; }
        qrSettled();
      };
      q.onerror = function () {
        console.warn("[share] 二维码加载失败（第 " + (attempt + 1) + " 次）", base);
        if (attempt < 1) { loadQr(attempt + 1); return; }   // 重试一次，带时间戳绕开缓存
        qrFail();
      };
      q.src = attempt ? base + (base.indexOf("?") < 0 ? "?" : "&") + "r=" + Date.now() : base;
    }

    // 卡片下方那行「扫码打开」小字（与二维码无关，先画好）
    function caption() {
      g.fillStyle = "#5b7f9e";
      g.font = "400 " + L.capSize + "px " + FONT;
      g.textAlign = "center";
      g.fillText(t("share.scan"), capX, L.capY);
    }

    // 把当前画布导出并送到分享弹窗（可重复调用：二维码到位后再发一次）
    function publish() {
      var url = "";
      try { url = cv.toDataURL("image/png"); }
      catch (e) { console.warn("[share] 画布导出失败", e); toast(t("player.copyFail")); return; }
      showShareModal(url, item);
    }

    // 封面：优先复用弹窗里已加载好的那张图；否则加载；再不行/超时就保留占位
    var ready = loadedCoverImg();
    if (ready) { drawCover(ready); finish(); }
    else if (item.cover) {
      var im = new Image();
      var fired = false;
      var once = function (ok) {
        if (fired) return;
        fired = true;
        if (ok) drawCover(im);
        finish();
      };
      im.onload = function () {
        if (im.naturalWidth > 0) once(true);
        else { console.warn("[share] 封面尺寸为 0", item.cover); once(false); }
      };
      im.onerror = function () { console.warn("[share] 封面加载失败", item.cover); once(false); };
      im.src = assetUrl(item.cover);
      setTimeout(function () { if (!fired) console.warn("[share] 封面超时", item.cover); once(false); }, 1500);
    } else { finish(); }
  }

  /* 图片地址归一化：卡片里的路径有的是相对路径（assets/...），
     在 /en/ 这类子目录页会 404；已是绝对/带前缀的保持不变。*/
  function assetUrl(u) {
    if (!u) return "";
    if (/^(https?:|data:|blob:|\/|\.\.?\/)/.test(u)) return u;
    return (window.SYS_PREFIX || "") + u;
  }
  /* 已经加载完成的封面图（自建播放器里的那张） */
  function loadedCoverImg() {
    var cands = [document.getElementById("op-art")];
    var inStage = mStage ? mStage.querySelector("img") : null;
    if (inStage) cands.push(inStage);
    for (var i = 0; i < cands.length; i++) {
      var im = cands[i];
      if (im && im.complete && im.naturalWidth > 0) return im;
    }
    return null;
  }

  /* 复制到剪贴板：优先异步 API，不可用/被拒时退回 execCommand（老浏览器与部分内置浏览器） */
  function copyToClipboard(text, okMsg) {
    var ok = function () { toast(okMsg || t("share.copied")); };
    var bad = function () { toast(t("player.copyFail")); };
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(ok, function () { legacyCopy(text, ok, bad); });
        return;
      }
    } catch (e) {}
    legacyCopy(text, ok, bad);
  }
  function legacyCopy(text, ok, bad) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, ta.value.length);
      var done = document.execCommand("copy");
      document.body.removeChild(ta);
      if (done) ok(); else bad();
    } catch (e) { bad(); }
  }

  var shareLastFocus = null;
  function syncOvLock() {
    var any = document.querySelector("#share-modal.open,#search-pop.open,#bgm-panel.open");
    if (any) document.body.classList.add("ov-lock"); else document.body.classList.remove("ov-lock");
  }
  function closeShareModal() {
    var box = document.getElementById("share-modal");
    if (!box || !box.classList.contains("open")) return;
    box.classList.remove("open");
    var lo = document.getElementById("share-load");
    if (lo) lo.classList.remove("on");
    syncOvLock();
    if (shareLastFocus && shareLastFocus.focus) { try { shareLastFocus.focus({ preventScroll: true }); } catch (e) {} }
    shareLastFocus = null;
  }

  function showShareModal(dataUrl, item) {
    var box = document.getElementById("share-modal");
    if (!box) return;
    shareLastFocus = document.activeElement;
    // 横版卡（视频）用更宽的容器，保证二维码显示尺寸足够扫
    var inner = box.querySelector(".sm-box");
    if (inner) inner.classList.toggle("wide", !!(item && item.kind === "video"));
    var img = document.getElementById("share-img");
    if (img) img.src = dataUrl;
    // 「加载中」转圈的位置：按两种卡上二维码白框的实际比例定位
    var lo = document.getElementById("share-load");
    if (lo) {
      var wide = !!(item && item.kind === "video");
      lo.style.left = (wide ? 67.3 : 34.4) + "%";
      lo.style.top = (wide ? 47.9 : 74.1) + "%";
      lo.style.width = (wide ? 21.6 : 31.3) + "%";
      lo.style.height = (wide ? 33.9 : 20.4) + "%";
    }
    var a = document.getElementById("share-dl");
    if (a) {
      a.href = dataUrl;
      a.download = (item && item.title ? item.title.slice(0, 40) : "share") + ".png";
    }
    // 备用分享方式：原链接一行，点一下自动复制（二维码扫不出来时就发链接）
    var cp = document.getElementById("share-copy");
    if (cp) {
      var link = (item && item.source) || "";
      cp.innerHTML = '<span class="sm-copy-label">' + esc(t("share.copyLink")) + '</span>' +
        '<span class="sm-copy-url">' + esc(link) + "</span>";
      cp.title = t("share.copyTip");
      cp.setAttribute("aria-label", t("share.copyTip"));
      cp.onclick = function () { if (link) copyToClipboard(link, t("share.copied")); };
    }
    // 打开点击落在外面（分享按钮可能藏在播放器/操作气泡里），
    // pointerdown 补丁顶不到刚开的窗，手动置顶，保证盖过开着的播放器
    bringToFront(box);
    box.classList.add("open");
    syncOvLock();
    setTimeout(function () {
      var x = document.getElementById("share-x");
      if (x) { try { x.focus({ preventScroll: true }); } catch (e) {} }
    }, 40);
  }

  /* ================================================================
     BGM 系统：独立音频通道 + 右上角管理面板 + 播放单（可拖拽排序）+ 四种播放顺序
     ================================================================ */
  var BGM_DEFAULT = ["3397931174", "3391836260", "3346195311", "2105851215", "2742796005"];
  var bgm = {
    audio: null,
    meta: {},          // songId -> {t, c, a}
    list: [],          // 播放单 [{song, t, c, a}]
    idx: 0,
    mode: "order",   // shuffle | order | reverse | loop
    queue: [],         // 第一轮乱序队列
    firstRoundDone: false,
    enabled: true,
    roundOne: false,
    asked: null,        // 是否已问过「要不要 BGM」：yes / no / null
    askTimer: null,
    fadeBase: 0.55,     // 淡入淡出的目标音量（渐弱前的音量）
    curUrl: ""          // 当前已加载的音源（判断"要不要重设 src"用）
  };

  function bgmAsset(name) { return (window.SYS_PREFIX || "") + "assets/" + name; }

  function loadBgmMeta(cb) {
    if (Object.keys(bgm.meta).length) { cb(); return; }
    fetch(bgmAsset("bgm-meta.json")).then(function (r) { return r.json(); }).then(function (j) {
      bgm.meta = j || {};
      cb();
    }).catch(function () { cb(); });
  }

  /* 曲名兜底：构建期元数据 → 当前列表里的卡片标题 → 空。
     **绝不回退成裸 id**（清单下方那串数字就是这么来的）。*/
  function songTitle(song) {
    var m = bgm.meta[song];
    if (m && m.t) return m.t;
    var list = pl || [];
    for (var i = 0; i < list.length; i++) {
      if (list[i].song === song && list[i].title) return list[i].title;
    }
    return "";
  }
  function bgmEntry(song, info) {
    var m = bgm.meta[song] || {};
    return {
      song: song,
      t: m.t || (info && info.t) || songTitle(song),
      c: m.c || (info && info.c) || "",
      a: m.a || (info && info.a) || ""
    };
  }

  function initBgm() {
    // ---------- 1) 先组播放单：全部来自本地（localStorage / 构建期常量），不等网络 ----------
    var wuIds = window.SYS_BGM_WU || [];            // 构建期注入的吴语歌单
    var stored = null;
    try { stored = JSON.parse(localStorage.getItem("sys-bgm-list") || "null"); } catch (e) {}
    var songIds = BGM_DEFAULT.slice();   // 默认 5 首
    // 尊重用户编辑过的播放单（删除/加入/排序后的集合）；空数组也视为有效状态
    if (stored && Array.isArray(stored)) {
      songIds = stored.map(function (x) {
        return typeof x === "string" ? x : ((x && x.song) || "");
      }).filter(Boolean);
    }
    var seen = {};
    bgm.list = [];
    for (var i = 0; i < songIds.length; i++) {
      if (!songIds[i] || seen[songIds[i]]) continue;
      seen[songIds[i]] = true;
      bgm.list.push(bgmEntry(songIds[i]));
    }
    bgm.initialCount = Math.min(BGM_DEFAULT.length, bgm.list.length);
    bgm.userReordered = false;   // 每次进站都重新随机，忽略历史拖拽顺序
    try {
      var m = localStorage.getItem("sys-bgm-mode");
      if (m) bgm.mode = m;
    } catch (e) {}
    // BGM 是否自动播放：以「询问结果」为准（首次进来先问一次）。
    // 键名用 sys-bgm-asked：旧键 sys-bgm-ask 被「手动点过 BGM 开关」也写过，
    // 写过一次就永远不再弹询问（气泡就是这么消失的）—— 换键让那批脏数据失效。
    var asked = null, sess = null;
    try { asked = localStorage.getItem("sys-bgm-asked"); } catch (e) {}
    try { sess = sessionStorage.getItem("sys-bgm-asked"); } catch (e) {}
    bgm.asked = asked;
    bgm.askedSession = sess;
    // 询问频率：每次「进站」都问一次。用 sessionStorage 记「这次会话问过了」——
    // 同一标签页里翻页、刷新不再重复问；关掉标签页或新开标签页＝新的一次进站，重新问。
    // 这次会话还没问过 → 先不播，等作答；问过 → 按上次的选择（localStorage）决定要不要播。
    bgm.enabled = (sess !== null && asked === "yes");
    // 这里**不能**再看 sys-bgm-off 来「兼容老访客」：手动开关过 BGM 也会把它写成 "0"，
    // 于是气泡又被静默吃掉（之前两轮都没弹出来就是它）。是否已作答只看 sys-bgm-asked。

    // ---------- 2) 立刻建 audio 并起播：不依赖任何 fetch ----------
    // 旧实现把整段初始化塞在 loadBgmMeta 回调里，且音源要等 176 KB 的
    // player-data.json —— 网络一慢、文件一旧，进页面就不出声。
    if (!bgm.audio) {
      bgm.audio = document.createElement("audio");
      bgm.audio.preload = "auto";
      bgm.audio.volume = 0.55;
      bgm.audio.addEventListener("ended", function () { bgmAdvance(true); });
      bgm.audio.addEventListener("error", bgmOnError);
      bgm.audio.addEventListener("playing", function () { bgm.failStreak = 0; bgmPaintProgress(); });
      bgm.audio.addEventListener("timeupdate", bgmPaintProgress);
      bgm.audio.addEventListener("loadedmetadata", bgmPaintProgress);
      document.body.appendChild(bgm.audio);
    }
    buildQueue();
    paintBgmBtn();
    if (bgm.enabled && bgm.asked) tryAutoStart();
    else if (bgm.askedSession === null) showBgmAsk();   // 本次进站还没问过：顶部询问是否播放

    // ---------- 3) 后台补元数据（标题/封面）与播放器数据，回来刷新面板 ----------
    loadBgmMeta(function () {
      for (var j = 0; j < bgm.list.length; j++) bgm.list[j] = bgmEntry(bgm.list[j].song);
      // 关键：bgm.queue 是「建队列那一刻」按引用拷进来的旧对象，上面那行只重建了
      // bgm.list；队列仍指向标题为空字符串的旧副本 —— 面板左下角「当前曲目」读的
      // 正是队列，于是一直显示兜底文案「未知曲目」。这里就地刷新队列里的字段。
      for (var q = 0; q < bgm.queue.length; q++) {
        var fresh = bgmEntry(bgm.queue[q].song);
        bgm.queue[q].t = fresh.t;
        bgm.queue[q].c = fresh.c;
        bgm.queue[q].a = fresh.a;
      }
      // 播放单里若存着查不到标题的条目（旧版 localStorage 缓存、已下架的曲目），
      // 直接剔掉并写回，不再以「未知曲目」的样子留在面板里。
      // 只有在元数据确实取到时才清理，否则网络失败会把整张播放单清空。
      if (Object.keys(bgm.meta).length) {
        var before = bgm.list.length;
        bgm.list = bgm.list.filter(function (m) { return !!m.t; });
        if (bgm.list.length !== before) {
          saveBgmList();
          buildQueue();
        }
      }
      var pt = document.getElementById("bgp-title");
      if (pt) pt.textContent = t("bgm.title");
      var ph = document.getElementById("bgp-hint");
      if (ph) ph.textContent = t("bgm.drag");
      var st2 = document.getElementById("sm-title");
      if (st2) st2.textContent = t("share.title");
      var sh2 = document.getElementById("sm-hint");
      if (sh2) sh2.textContent = t("share.hint");
      var dl = document.getElementById("share-dl");
      if (dl) dl.textContent = t("share.save");
      renderBgmList();
      if (!bgm.uiBound) { bindBgmUi(); bgm.uiBound = true; }
      paintBgmActive();
      paintBgmBar();
    });
    // 这里不再预热 assets/player-data.json：它有 180 KB（gzip 91 KB），
    // 以前每个页面一进来就白下一份；而 BGM 的首选音源是 stableUrl
    // （对外播放入口，不依赖它），所以改成真点开播放器 / 真开始放 BGM 时才按需取。
  }

  /* 播放队列逻辑：
     - 首次进入（用户没拖拽过）→ 前 initialCount 首乱序播一轮 → 之后进入吴语歌单部分按顺序循环
     - 用户拖拽后 → 按新顺序，配合当前模式（顺序/逆序/乱序/单曲循环）播放 */
  function bgmCurrent() {
    var cur = bgm.queue[bgm.idx];
    if (cur) {
      // 队列里可能是元数据回来之前的旧副本，按 song 回查一次最新的
      for (var i = 0; i < bgm.list.length; i++) {
        if (bgm.list[i].song === cur.song) return bgm.list[i];
      }
      return cur;
    }
    return bgm.list[0] || null;
  }

  /* 兼容旧引用 */
  function buildBgmQueue() { buildQueue(); }

  function buildQueue() {
    var list = bgm.list;
    if (bgm.userReordered) {
      bgm.queue = list.slice();
      bgm.idx = 0;
      return;
    }
    // 每次进站整单乱序：5 首随机排列，之后按这个顺序依次播完再列表循环
    var q = list.slice();
    for (var i = q.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = q[i]; q[i] = q[j]; q[j] = tmp;
    }
    bgm.queue = q;
    bgm.idx = 0;
    bgm.roundOne = false;
  }

  function bgmAdvance(auto) {
    if (bgm.mode === "loop" && auto) { bgmPlayAt(bgm.idx); return; }
    bgm.idx += 1;
    if (bgm.idx >= bgm.queue.length) bgm.idx = 0;   // 播完最后一首回到列表第一首
    bgmPlayAt(bgm.idx);
  }

  function bgmNext() { bgmAdvance(false); }
  function bgmPrev() {
    bgm.idx -= 1;
    if (bgm.idx < 0) bgm.idx = bgm.queue.length - 1;
    bgmPlayAt(bgm.idx);
  }
  function bgmToggle() {
    var a = bgm.audio;
    if (!a) return;
    /* 手动开关必须「立即」生效。暂停原本走渐弱（bgmFadeTo 用 setInterval 一点点把音量
       降到 0，最后才真正 pause），这几百毫秒里 a.paused 仍然是 false ——
       于是再点一下会被判成「继续播」，图标也不翻，表现就是「点好几次才有反应」。
       这里改成直接 pause/play：状态与图标同步翻转；渐弱只留给自动让位（开弹窗时）。 */
    var audible = !a.paused && !a.muted;      // 真正在出声才算「在播」
    if (audible) {
      try {
        if (bgm.fadeTimer) { clearInterval(bgm.fadeTimer); bgm.fadeTimer = null; }
        a.pause();
        a.volume = Number(bgm.fadeBase) || Number(a.volume) || 0.55;   // 还原音量，续播才有声
      } catch (e) {}
    } else {
      a.muted = false;                        // 静音起播中：先开声，再继续/起播
      bgm.needsUnmute = false;
      if (a.paused) {
        if (!bgm.curUrl) bgmPlayAt(bgm.idx || 0);
        else bgmResumeFade();                 // 手动继续：从原位置渐强
      } else {
        try { a.play(); } catch (e) {}
      }
    }
    paintBgmBar();
  }

  /* BGM 自动播放：不依赖任何网络请求（音源用稳定接口，见 bgmCands）。
     先试「有声自动播」——部分浏览器/站点已授权，这样进页面就有声；
     被拒则退到「静音自动播」（浏览器一律允许），并等首次用户手势开声。
     注意：手势开声不再挑三拣四，任何一次交互都要能让 BGM 出声，
     与内容播放的互斥交给 openModal/closeModal（同一手势内同步执行，不会重叠）。*/
  function tryAutoStart() {
    var a = bgm.audio;
    if (!a) return;
    bgm.needsUnmute = false;
    bgmPlayAt(0);        // 先设音源（稳定接口，不需要任何网络请求）再起播
    var unlock = function (ev) {
      if (!bgm.audio || !bgm.enabled) return;
      var tgt = ev.target;
      // 面板/弹窗自己的按钮（尤其 BGM 面板的播放暂停键）有自己的处理逻辑，这里绝不能先
      // play()：pointerdown 先播一下、click 再读 a.paused 就变成「暂停」，播放键等于没反应。
      if (tgt && tgt.closest && tgt.closest("#bgm-panel,#bgm-dim,#share-modal,#search-pop,#dock,#room,.op-bubble")) return;
      var onContent = tgt && tgt.closest && tgt.closest(
        "[data-play],[data-song],[data-bvid],[data-kind],.modal-mask,#bgm-btn,#dock,#room");
      if (onContent) {
        // 点内容：只确保「静音也在跑」，不抢声道 —— openModal 会在同一手势里暂停它
        if (bgm.audio.paused) bgm.audio.play().catch(function () {});
        return;
      }
      off();
      bgm.needsUnmute = false;
      bgm.audio.muted = false;
      if (bgm.audio.paused) bgmPlayAt(bgm.idx || 0);
      else bgm.audio.play().catch(function () {});
    };
    function off() {
      document.removeEventListener("pointerdown", unlock, true);
      document.removeEventListener("keydown", unlock, true);
      document.removeEventListener("touchstart", unlock, true);
    }
    document.addEventListener("pointerdown", unlock, true);
    document.addEventListener("keydown", unlock, true);
    document.addEventListener("touchstart", unlock, true);
  }


  /* BGM 音源候选链：稳定接口优先（不用等任何 fetch，永不过期）。 */
  function bgmCands(song) {
    var out = [stableUrl(song)], seen = {};
    seen[out[0]] = 1;
    var q = ((AUDIO[song] || {}).q) || {};
    for (var i = 0; i < Q_ORDER.length; i++) {
      var u = q[Q_ORDER[i]];
      if (u && !seen[u]) { seen[u] = 1; out.push(u); }
    }
    return out;
  }

  function bgmPlayAt(i) {
    if (!audioReady) loadAudioData();   // 真放 BGM 时才补签名直链兜底（不阻塞当前这首）
    var cur = bgm.queue[i];
    if (!cur) return;
    bgm.idx = i;
    var a = bgm.audio;
    if (!a) return;
    // 视频弹窗 / 站内播放器（Dock）开着就别抢播（点击竞态）：标记待播，关闭后补
    var mm = document.querySelector(".modal-mask");
    if ((mm && mm.classList.contains("open")) || stationBusy()) { bgm.pendingPlay = true; return; }
    bgm.cands = bgmCands(cur.song);
    bgm.ci = 0;
    if (!bgm.cands.length) { bgmAdvance(true); return; }
    // 音源没变就别重设 src —— 重设会把播放位置清零（这里用自维护变量判断，
    // 不依赖 DOM 属性：src 属性在某些情况下读不到，误判会导致"从头开始播"）
    if (bgm.curUrl !== bgm.cands[0]) {
      bgm.curUrl = bgm.cands[0];
      a.src = bgm.cands[0];
      a.load();
    }
    if (!a.volume) a.volume = Number(bgm.fadeBase) || 0.55;
    bgmTryPlay(a);
    paintBgmActive();
    paintBgmBar();
  }

  /* ---- BGM 淡入淡出：让位给视频/音频时渐弱，回来后渐强并**从暂停位置续播** ---- */
  var BGM_FADE_MS = 420;
  function bgmFadeTo(target, ms, done) {
    var a = bgm.audio;
    if (!a) { if (done) done(); return; }
    if (bgm.fadeTimer) { clearInterval(bgm.fadeTimer); bgm.fadeTimer = null; }
    var from = Number(a.volume) || 0, t0 = Date.now();
    bgm.fadeTimer = setInterval(function () {
      var k = Math.min(1, (Date.now() - t0) / ms);
      a.volume = Math.max(0, Math.min(1, from + (target - from) * k));
      if (k >= 1) {
        clearInterval(bgm.fadeTimer); bgm.fadeTimer = null;
        if (done) done();
      }
    }, 30);
  }
  function bgmPauseFade() {
    var a = bgm.audio;
    if (!a || a.paused) return;
    var vol = Number(a.volume) || 0;
    if (!vol) { try { a.pause(); } catch (e) {} return; }
    bgm.fadeBase = vol;
    bgmFadeTo(0, BGM_FADE_MS, function () {
      try { a.pause(); } catch (e) {}
      a.volume = bgm.fadeBase;          // 还原音量，下次续播从它渐强
    });
  }
  function bgmResumeFade() {
    var a = bgm.audio;
    if (!a) return;
    var vol = Number(bgm.fadeBase) || Number(a.volume) || 0.55;
    var pos = a.currentTime || 0;       // 记住位置：续播绝不能从头开始
    a.volume = 0;
    a.muted = false;
    bgm.needsUnmute = false;
    var pr = a.play();
    if (pr && pr.catch) pr.catch(function () {
      bgm.needsUnmute = true;
      a.muted = true;
      var pr2 = a.play();
      if (pr2 && pr2.catch) pr2.catch(function () {});
    });
    if (isFinite(pos) && pos > 0) { try { a.currentTime = pos; } catch (e) {} }
    bgmFadeTo(vol, BGM_FADE_MS);
  }

  /* 播放 BGM：先试有声（部分浏览器/站点已授权）；被自动播放策略拒绝就退到
     静音起播（浏览器一律允许），并标记 needsUnmute；首次手势或关弹窗时开声。*/
  function bgmTryPlay(a) {
    if (!a) return;
    if (!a.muted) {
      var p = a.play();
      if (p && p.catch) p.catch(function () {
        bgm.needsUnmute = true;
        a.muted = true;
        var p2 = a.play();
        if (p2 && p2.catch) p2.catch(function () { bgm.needsUnmute = true; });
      });
      return;
    }
    var p3 = a.play();
    if (p3 && p3.catch) p3.catch(function () { bgm.needsUnmute = true; });
  }

  /* BGM 音源失败：沿候选链换源；连续多首都失败就停下，不再空转 */
  function bgmOnError() {
    var a = bgm.audio;
    if (!a || !bgm.curUrl) return;
    bgm.ci = (bgm.ci || 0) + 1;
    if (bgm.cands && bgm.ci < bgm.cands.length) {
      a.src = bgm.cands[bgm.ci];
      a.load();
      var pr = a.play();
      if (pr && pr.catch) pr.catch(function () {});
      return;
    }
    bgm.failStreak = (bgm.failStreak || 0) + 1;
    bgm.ci = 0;
    if (bgm.failStreak >= 3) { bgm.failStreak = 0; paintBgmBar(); return; }
    bgmAdvance(true);
  }


  var bgmLastFocus = null;
  function openBgmDrawer() {
    var p = document.getElementById("bgm-panel");
    if (!p) return;
    bgmLastFocus = document.activeElement;
    p.classList.add("open");
    p.setAttribute("aria-hidden", "false");
    var dim = document.getElementById("bgm-dim");
    if (dim) dim.classList.add("open");
    syncOvLock();
    try { bringToFront(p); } catch (e) {}
    var c = document.getElementById("bgm-close");
    if (c) { try { c.focus({ preventScroll: true }); } catch (e) { c.focus(); } }
  }
  function closeBgmDrawer() {
    var p = document.getElementById("bgm-panel");
    if (!p || !p.classList.contains("open")) return;
    p.classList.remove("open");
    p.setAttribute("aria-hidden", "true");
    var dim = document.getElementById("bgm-dim");
    if (dim) dim.classList.remove("open");
    syncOvLock();
    if (bgmLastFocus && bgmLastFocus.focus) { try { bgmLastFocus.focus({ preventScroll: true }); } catch (e) {} }
    bgmLastFocus = null;
  }
  function bindBgmUi() {
    var btn = document.getElementById("bgm-btn");
    if (btn) btn.addEventListener("click", function () {
      var p = document.getElementById("bgm-panel");
      if (!p) return;
      if (p.classList.contains("open")) closeBgmDrawer(); else openBgmDrawer();
    });
    var dim = document.getElementById("bgm-dim");
    if (dim) dim.addEventListener("click", closeBgmDrawer);
    var close = document.getElementById("bgm-close");
    if (close) close.addEventListener("click", closeBgmDrawer);
    var prev = document.getElementById("bgm-prev");
    if (prev) prev.addEventListener("click", bgmPrev);
    var next = document.getElementById("bgm-next");
    if (next) next.addEventListener("click", function () { bgmNext(false); });
    var tg = document.getElementById("bgm-toggle");
    if (tg) tg.addEventListener("click", bgmToggle);
    var md = document.getElementById("bgm-mode");
    if (md) md.addEventListener("click", function () {
      var order = ["shuffle", "order", "reverse", "loop"];
      bgm.mode = order[(order.indexOf(bgm.mode) + 1) % order.length];
      try { localStorage.setItem("sys-bgm-mode", bgm.mode); } catch (e) {}
      buildBgmQueue();
      bgmPlayAt(0);
      paintBgmBar();
    });
    var off = document.getElementById("bgm-off");
    if (off) off.addEventListener("click", function () {
      bgm.enabled = !bgm.enabled;
      try { localStorage.setItem("sys-bgm-off", bgm.enabled ? "0" : "1"); }
      catch (e) {}
      // 这里只记「开关状态」，**不写询问结果** —— 询问结果那一位专属于气泡上的作答。
      // 两者混用会让「点过一次 BGM 开关」永久压掉进站气泡，已经踩过这个坑。
      hideBgmAsk();
      if (bgm.enabled) { bgmPlayAt(bgm.idx || 0); }
      else if (bgm.audio) bgm.audio.pause();
      paintBgmBtn();
    });
    enableBgmDrag();
  }

  function renderBgmList() {
    var ul = document.getElementById("bgm-list");
    if (!ul) return;
    if (!bgm.list.length) {
      ul.innerHTML = '<li class="bgm-empty">' + esc(t("bgm.empty")) + "</li>";
      return;
    }
    ul.innerHTML = bgm.list.map(function (m, i) {
      return '<li data-i="' + i + '">' +
        '<span class="bgm-handle" data-drag>⋮⋮</span>' +
        '<span class="bgm-name">' + esc(m.t || t("bgm.unknown")) + (m.a ? '<em>' + esc(m.a) + "</em>" : "") + "</span>" +
        '<button class="bgm-del" data-del="1" type="button" aria-label="remove">×</button>' +
        "</li>";
    }).join("");
    [].slice.call(ul.querySelectorAll("[data-del]")).forEach(function (b) {
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var li = b.closest("li");
        var i = parseInt(li.getAttribute("data-i"), 10);
        bgm.list.splice(i, 1);
        saveBgmList();
        renderBgmList();
        buildBgmQueue();
        bgmPlayAt(bgm.idx >= bgm.queue.length ? 0 : bgm.idx);
      });
    });
    paintBgmActive();
  }

  function saveBgmList() {
    try { localStorage.setItem("sys-bgm-list", JSON.stringify(bgm.list.map(function (m) { return m.song; }))); }
    catch (e) {}
  }

  /* 指针拖拽排序：桌面与手机都能用（HTML5 draggable 在移动端不工作） */
  function enableBgmDrag() {
    var list = document.getElementById("bgm-list");
    if (!list) return;
    var dragging = null;
    list.addEventListener("pointerdown", function (ev) {
      var h = ev.target.closest("[data-drag]");
      if (!h) return;
      dragging = h.closest("li");
      if (dragging) dragging.classList.add("dragging");
      ev.preventDefault();
    });
    list.addEventListener("pointermove", function (ev) {
      if (!dragging) return;
      var rows = [].slice.call(list.querySelectorAll("li:not(.dragging)"));
      for (var i = 0; i < rows.length; i++) {
        var r = rows[i].getBoundingClientRect();
        if (ev.clientY < r.top + r.height / 2) { list.insertBefore(dragging, rows[i]); return; }
      }
      list.appendChild(dragging);
    });
    ["pointerup", "pointercancel"].forEach(function (evt) {
      list.addEventListener(evt, function () {
        if (!dragging) return;
        dragging.classList.remove("dragging");
        dragging = null;
        // 按 DOM 顺序重排播放单
        var newList = [].slice.call(list.querySelectorAll("li")).map(function (li) {
          return bgm.list[parseInt(li.getAttribute("data-i"), 10)];
        }).filter(Boolean);
        if (newList.length === bgm.list.length) { bgm.list = newList; bgm.userReordered = true; saveBgmList(); renderBgmList(); }
      });
    });
  }

  function paintBgmActive() {
    var ul = document.getElementById("bgm-list");
    if (!ul) return;
    var cur = bgmCurrent();
    [].slice.call(ul.querySelectorAll("li")).forEach(function (li) {
      var i = parseInt(li.getAttribute("data-i"), 10);
      li.classList.toggle("on", !!cur && bgm.list[i] && bgm.list[i].song === cur.song);
    });
    var name = document.getElementById("bgm-now");
    if (name && cur) name.textContent = cur.t || t("bgm.unknown");
    paintBgmBar();
  }

  function paintBgmBar() {
    var a = bgm.audio;
    var fill = document.getElementById("bgm-fill");
    var knob = document.getElementById("bgm-knob");
    var tg = document.getElementById("bgm-toggle");
    var md = document.getElementById("bgm-mode");
    if (md) {
      md.textContent = t("bgm." + bgm.mode);
      md.title = t("bgm.mode") + "：" + t("bgm." + bgm.mode);
    }
    if (tg) tg.innerHTML = a && !a.paused && !a.muted ? icon("pause") : icon("play");
    if (!a || !fill) return;
    var d = a.duration || 0;
    var r = d ? (a.currentTime / d) * 100 : 0;
    fill.style.width = r + "%";
    if (knob) knob.style.left = r + "%";
  }
  function bgmPaintProgress() { paintBgmBar(); }

  function paintBgmBtn() {
    var b = document.getElementById("bgm-btn");
    if (b) {
      b.classList.toggle("off", !bgm.enabled);
    }
    var off = document.getElementById("bgm-off");
    if (off) off.textContent = bgm.enabled ? "⏻" : "⭘";
  }

  // 供播放器弹窗里的“加入 BGM 播放单”调用
  /* ---------------- 进入页面时询问是否播放 BGM ----------------
     放在顶部、文案走当前页面的 i18n（站点语言由 IP/浏览器语言决定，页面已是该语言）。
     点「好的」这一下本身就是用户手势 → 可以立刻有声播放，不必再等下一次点击。*/
  function showBgmAsk() {
    var box = document.getElementById("ask-bgm");
    if (!box) return;
    var tx = document.getElementById("ask-bgm-text");
    if (tx) tx.textContent = t("bgm.ask");
    var yes = document.getElementById("ask-bgm-yes");
    if (yes) {
      yes.textContent = t("bgm.askYes");
      yes.onclick = function () { bgmAnswer(true); };
    }
    var no = document.getElementById("ask-bgm-no");
    if (no) {
      no.textContent = t("bgm.askNo");
      no.onclick = function () { bgmAnswer(false); };
    }
    box.classList.add("open");
    // 15 秒不理会自动收起（不打扰浏览），下次进页面会再问
    clearTimeout(bgm.askTimer);
    bgm.askTimer = setTimeout(function () {
      if (bgm.asked === null) hideBgmAsk();
    }, 15000);
  }

  function hideBgmAsk() {
    var box = document.getElementById("ask-bgm");
    if (box) box.classList.remove("open");
    clearTimeout(bgm.askTimer);
  }

  function bgmAnswer(ok) {
    bgm.asked = ok ? "yes" : "no";
    bgm.askedSession = bgm.asked;
    try { localStorage.setItem("sys-bgm-asked", bgm.asked); } catch (e) {}
    try { sessionStorage.setItem("sys-bgm-asked", bgm.asked); } catch (e) {}   // 本次进站已问过
    try { localStorage.setItem("sys-bgm-off", ok ? "0" : "1"); } catch (e) {}
    hideBgmAsk();
    if (ok) {
      bgm.enabled = true;
      bgm.needsUnmute = false;
      if (bgm.audio) {
        bgm.audio.muted = false;
        bgmPlayAt(bgm.idx || 0);
        var pr = bgm.audio.play();
        if (pr && pr.catch) pr.catch(function () {});
      } else {
        initBgm();
      }
      toast(t("bgm.playing"));
    } else {
      bgm.enabled = false;
      if (bgm.audio) { try { bgm.audio.pause(); } catch (e) {} }
    }
    paintBgmBtn();
    paintBgmBar();
  }

  function bgmAdd(song, btn, info) {
    if (!song) return;
    loadBgmMeta(function () {
      var already = bgm.list.some(function (m) { return m.song === song; });
      if (btn) {
        if (already) {
          btn.textContent = t("bgm.already");
          btn.classList.add("bgm-added");
          btn.disabled = true;
          return;
        }
        btn.textContent = "✓ " + t("bgm.added");
        btn.classList.add("bgm-added");
      }
      if (!already) {
        bgm.list.push(bgmEntry(song, info));
        saveBgmList();
        renderBgmList();
        if (!bgm.audio) initBgm();
        else { buildBgmQueue(); }
        // 顶栏 BGM 按钮脉冲一下，给个反馈
        var bb = document.getElementById("bgm-btn");
        if (bb) {
          bb.classList.add("bgm-pulse");
          setTimeout(function () { bb.classList.remove("bgm-pulse"); }, 1200);
        }
        toast(t("bgm.added"));
      }
      if (btn) setTimeout(function () {
        btn.textContent = t("bgm.add");
        btn.classList.remove("bgm-added");
        btn.disabled = false;
      }, 3000);
    });
  }

  /* ==================== 初始化 ==================== */
  var _lyrRsz = null;
  window.addEventListener("resize", function () {
    if (_lyrRsz) clearTimeout(_lyrRsz);
    _lyrRsz = setTimeout(syncLyrLineH, 160);
  });

  document.addEventListener("DOMContentLoaded", function () {
    // 构建标识：出问题时先确认浏览器跑的是哪一版（缓存排查）
    try {
      document.documentElement.setAttribute("data-build", window.SYS_BUILD || "?");
      if (window.console && console.log) {
        console.log("[雪萤小驿] build=" + (window.SYS_BUILD || "?") +
                    " · 自建播放器=" + (PLAYER_CFG.ownAudio !== false ? "on" : "off"));
      }
    } catch (e) {}
    try { initBgm(); } catch (e) {}
    bindReveal();
    bindFilters();
    bindViewSwitch();
    bindSort();
    bindBubbleRows();
    bindSeries();
    bindStationUi();
    paintTrState();
    paintTtState();
    bindLang();
    bindMobileNav();
    bindFolio();
    bindFooterShare();
    bindSearch();
    bindSearchPalette();
    var shareBoxInit = document.getElementById("share-modal");
    if (shareBoxInit) shareBoxInit.addEventListener("click", function (e) { if (e.target === shareBoxInit) closeShareModal(); });
    var shareXInit = document.getElementById("share-x");
    if (shareXInit) shareXInit.addEventListener("click", closeShareModal);
    bindRise();
    bindTopbar();
    refreshFeatured();
  });

  /* ---------------- 弹窗体验：滚轮、层级、歌词译文 ---------------- */

  /* 歌词定位：自动跟随 + 手动滚动偏移 */
  function applyLyrPos(cur) {
    if (!el || !el.lyrics) return;
    el.lyrics.style.transform =
      "translateY(" + (LYR_MID * LYR_LINE_H - cur * LYR_LINE_H + lyrUserOff) + "px)";
  }

  /* 滑轮在歌词弹窗内滚动歌词本身（原来会把整页带着滚） */
  (function () {
    var box = document.getElementById("lyr-box");
    if (!box) return;
    box.addEventListener("wheel", function (e) {
      if (!lrcLines.length) return;
      e.preventDefault();
      var step = e.deltaY > 0 ? -1 : 1;
      lyrUserOff += step * LYR_LINE_H;
      var hi = LYR_MID * LYR_LINE_H;
      var lo = -(Math.max(0, lrcLines.length - 1 - LYR_MID)) * LYR_LINE_H;
      if (lyrUserOff > hi) lyrUserOff = hi;
      if (lyrUserOff < lo) lyrUserOff = lo;
      applyLyrPos(lastLrcIdx < 0 ? 0 : lastLrcIdx);
      clearTimeout(lyrOffTimer);
      lyrOffTimer = setTimeout(function () {
        lyrUserOff = 0;
        applyLyrPos(lastLrcIdx < 0 ? 0 : lastLrcIdx);
      }, 6000);
    }, { passive: false });
  })();

  /* 点哪个弹窗，哪个在最上层（原来播放器开着时语言菜单会被压住）。
     bringToFront 另供「程序化开窗」使用：分享窗 / BGM 面板的打开点击落在
     窗体外面（分享按钮、BGM 按钮），pointerdown 命中不到窗体本身，
     开窗后要手动置顶，否则播放器开着时它们会被压在下面。 */
  var zTop = 300;
  function bringToFront(node) {
    var cur = node, top = null;
    while (cur && cur !== document.body) {
      var cs = window.getComputedStyle(cur);
      if (cs.position !== "static" && cs.zIndex !== "auto") top = cur;
      cur = cur.parentElement;
    }
    if (top) { zTop += 1; top.style.zIndex = String(zTop); }
  }
  (function () {
    var SEL = "#dock,#room,.op-bubble,#lang-menu,#lang-btn,.lang-btn,#bgm-panel,#bgm-dim,#modal,#search-pop,#share-modal";
    document.addEventListener("pointerdown", function (e) {
      var t0 = e.target;
      if (!t0 || !t0.closest) return;
      var hit = t0.closest(SEL);
      if (!hit) return;
      bringToFront(hit);
    }, true);
  })();

  /* 精选栏：原来的「向下拉可看到前 N 个」提示改成可点击的展开按钮 */
  (function () {
    var btns = document.querySelectorAll("[data-pull-btn]");
    for (var i = 0; i < btns.length; i++) {
      (function (btn) {
        var col = btn.closest(".feat-col") || document;
        var list = col.querySelector(".mini-list.scroll");
        var label = btn.querySelector("[data-pull-label]");
        var text = btn.getAttribute("data-pull-text") || "";
        if (!list) return;
        btn.addEventListener("click", function () {
          var open = list.classList.toggle("pulled");
          if (open) {
            if (!list.getAttribute("data-max")) list.setAttribute("data-max", list.style.maxHeight || "");
            list.style.maxHeight = "none";
            if (label) label.textContent = t("section.allShown");
          } else {
            list.style.maxHeight = list.getAttribute("data-max") || "";
            if (label) label.textContent = text;
          }
        });
      })(btns[i]);
    }
  })();

  /* 歌词译文：按界面语言拉一次（中文站不需要），挂到当前行的 .lyr-tt 上 */
  var ttMap = null, ttLoading = false;
  function lyricLang() {
    var l = (document.documentElement.getAttribute("lang") || "zh-CN").trim();
    return l === "zh" ? "zh-CN" : l;
  }
  function ensureLyricTrans() {
    if (ttMap || ttLoading || !ttOn) return;
    var lang = lyricLang();
    if (lang === "zh-CN") { ttMap = {}; return; }
    ttLoading = true;
    var x = new XMLHttpRequest();
    x.open("GET", (window.SYS_PREFIX || "") + "assets/i18n-lyrics." + lang + ".json", true);
    x.onload = function () {
      ttLoading = false;
      try { ttMap = JSON.parse(x.responseText) || {}; } catch (e) { ttMap = {}; }
      applyLyricTrans();
    };
    x.onerror = function () { ttLoading = false; ttMap = {}; };
    x.send();
  }
  function applyLyricTrans() {
    if (!ttOn || !ttMap || !el || !el.lyrics) return;
    var it = pl && pl[plIdx];
    if (!it) return;
    // 播放列表里的对象字段名不一定和快照一致，统一从候选字段里抽数字 ID
    var cand = [it.song, it.nativeId, it.songId, it.id, (it.extra || {}).songId, it.key];
    var key = "";
    for (var ci = 0; ci < cand.length; ci++) {
      var cv = String(cand[ci] == null ? "" : cand[ci]);
      if (!cv) continue;
      var cm = cv.match(/(\d{5,})/);
      if (cm) { key = cm[1]; break; }
    }
    var m = key ? ttMap[key] : null;
    if (!m) return;
    var nodes = el.lyrics.querySelectorAll(".lyr-line");
    for (var i = 0; i < nodes.length && i < lrcLines.length; i++) {
      var tr = m[lrcLines[i].s];
      if (!tr || nodes[i].querySelector(".lyr-tt")) continue;
      var sp = document.createElement("span");
      sp.className = "lyr-tt";
      sp.textContent = tr;
      nodes[i].appendChild(sp);
    }
  }


})();
