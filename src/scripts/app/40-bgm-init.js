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
    try {
      var m = localStorage.getItem("sys-bgm-mode");
      if (m && ["order", "reverse", "shuffle", "loop"].indexOf(m) >= 0) bgm.mode = m;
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
  function buildBgmQueue(keepSong) { buildQueue(keepSong); }

  function buildQueue(keepSong) {
    var list = bgm.list;
    var q;
    if (bgm.mode === "reverse") {
      q = list.slice().reverse();
    } else if (bgm.mode === "shuffle") {
      q = list.slice();
      for (var i = q.length - 1; i > 0; i--) {
        var j = Math.floor(Math.random() * (i + 1));
        var tmp = q[i]; q[i] = q[j]; q[j] = tmp;
      }
    } else {
      // order / loop：严格保持播放单顺序
      q = list.slice();
    }
    bgm.queue = q;
    var newIdx = 0;
    if (keepSong) {
      for (var k = 0; k < q.length; k++) {
        if (q[k].song === keepSong) { newIdx = k; break; }
      }
    }
    bgm.idx = newIdx;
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
    p.removeAttribute("inert");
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
    p.setAttribute("inert", "");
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
    var seek = document.getElementById("bgm-seek");
    if (seek) bindSeek(seek, function (ratio) {
      var a = bgm.audio;
      if (a && isFinite(a.duration) && a.duration > 0) a.currentTime = a.duration * ratio;
    }, t("player.seek"));
    var md = document.getElementById("bgm-mode");
    if (md) md.addEventListener("click", function () {
      var order = ["shuffle", "order", "reverse", "loop"];
      var cur = bgmCurrent();
      bgm.mode = order[(order.indexOf(bgm.mode) + 1) % order.length];
      try { localStorage.setItem("sys-bgm-mode", bgm.mode); } catch (e) {}
      buildBgmQueue(cur ? cur.song : "");
      paintBgmActive();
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
        '<span class="bgm-handle" data-drag aria-hidden="true">⋮⋮</span>' +
        '<span class="bgm-name">' + esc(m.t || t("bgm.unknown")) + (m.a ? '<em>' + esc(m.a) + "</em>" : "") + "</span>" +
        '<button class="bgm-del" data-del="1" type="button" aria-label="' + attr(t("bgm.remove")) + '">×</button>' +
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
        // 按 DOM 顺序重排播放单并立即同步队列（保持当前正在播放的曲目）
        var cur = bgmCurrent();
        var newList = [].slice.call(list.querySelectorAll("li")).map(function (li) {
          return bgm.list[parseInt(li.getAttribute("data-i"), 10)];
        }).filter(Boolean);
        if (newList.length === bgm.list.length) {
          bgm.list = newList;
          saveBgmList();
          buildQueue(cur ? cur.song : "");
          renderBgmList();
          paintBgmActive();
        }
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
      md.title = t("bgm.mode") + (window.SYS_LOCALE === "en" ? ": " : "：") + t("bgm." + bgm.mode);
    }
    if (tg) tg.innerHTML = a && !a.paused && !a.muted ? icon("pause") : icon("play");
    if (!a || !fill) return;
    var d = a.duration || 0;
    var ratio = d ? (a.currentTime / d) : 0;
    paintBar(fill, knob, document.getElementById("bgm-seek"), ratio);
  }
  function bgmPaintProgress() { paintBgmBar(); }

  function paintBgmBtn() {
    var b = document.getElementById("bgm-btn");
    if (b) {
      b.classList.toggle("off", !bgm.enabled);
    }
    var off = document.getElementById("bgm-off");
    if (off) {
      // 保留模板内的统一 SVG sprite（#i-power），用类名与 ARIA 表达开关状态
      if (!off.querySelector("svg")) {
        off.innerHTML = '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-power"></use></svg>';
      }
      off.classList.toggle("is-off", !bgm.enabled);
      off.setAttribute("aria-pressed", bgm.enabled ? "true" : "false");
      var lab = t(bgm.enabled ? "bgm.powerOff" : "bgm.powerOn");
      off.title = lab;
      off.setAttribute("aria-label", lab);
    }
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
    box.removeAttribute("inert");
    box.setAttribute("aria-hidden", "false");
    box.classList.add("open");
    // 15 秒不理会自动收起（不打扰浏览），下次进页面会再问
    clearTimeout(bgm.askTimer);
    bgm.askTimer = setTimeout(function () {
      if (bgm.asked === null) hideBgmAsk();
    }, 15000);
  }

  function hideBgmAsk() {
    var box = document.getElementById("ask-bgm");
    if (box) {
      var ae = document.activeElement;
      if (ae && box.contains(ae) && ae.blur) { try { ae.blur(); } catch (e) {} }
      box.classList.remove("open");
      box.setAttribute("aria-hidden", "true");
      box.setAttribute("inert", "");
    }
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
        btn.textContent = t("bgm.already");
        btn.classList.add("bgm-added");
        btn.disabled = true;
      }
      if (!already) {
        bgm.list.push(bgmEntry(song, info));
        saveBgmList();
        renderBgmList();
        if (!bgm.audio) initBgm();
        else { var cur = bgmCurrent(); buildBgmQueue(cur ? cur.song : ""); }
        // 顶栏 BGM 按钮脉冲一下，给个反馈
        var bb = document.getElementById("bgm-btn");
        if (bb) {
          bb.classList.add("bgm-pulse");
          setTimeout(function () { bb.classList.remove("bgm-pulse"); }, 1200);
        }
        toast(t("bgm.added"));
      }
    });
  }

  /* ==================== 初始化 ==================== */
  var _lyrRsz = null;
  window.addEventListener("resize", function () {
    if (_lyrRsz) clearTimeout(_lyrRsz);
    _lyrRsz = setTimeout(function () {
      syncLyrLineH();
      syncProgress();
      paintVol();
      paintBgmBar();
    }, 160);
  });

  document.addEventListener("DOMContentLoaded", function () {
    // 构建标识：出问题时先确认浏览器跑的是哪一版（缓存排查）
    try {
      document.documentElement.setAttribute("data-build", window.SYS_BUILD || "?");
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
    if (typeof bindFireflies === "function") bindFireflies();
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
      var cur = lastLrcIdx < 0 ? 0 : lastLrcIdx;
      lyrUserOff += step * LYR_LINE_H;
      // 基于当前行 cur 计算完整上下边界：允许滚回第 0 行或滚到末行
      var hi = cur * LYR_LINE_H;
      var lo = -(Math.max(0, lrcLines.length - 1 - cur)) * LYR_LINE_H;
      if (lyrUserOff > hi) lyrUserOff = hi;
      if (lyrUserOff < lo) lyrUserOff = lo;
      applyLyrPos(cur);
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
  var Z_MAX = 389;   // 始终低于 --z-toast: 400
  function resetZTop() {
    zTop = 300;
    var nodes = document.querySelectorAll("#dock,#room,.op-bubble,#lang-menu,#lang-btn,.lang-btn,#bgm-panel,#bgm-dim,#modal,#search-pop,#share-modal");
    for (var i = 0; i < nodes.length; i++) nodes[i].style.zIndex = "";
  }
  function bringToFront(node) {
    var cur = node, top = null;
    while (cur && cur !== document.body) {
      var cs = window.getComputedStyle(cur);
      if (cs.position !== "static" && cs.zIndex !== "auto") top = cur;
      cur = cur.parentElement;
    }
    if (top) {
      zTop = Math.min(Z_MAX, zTop + 1);
      top.style.zIndex = String(zTop);
      // BGM 抽屉置顶时，遮罩始终保持在其正下方 1 层
      if (top.id === "bgm-panel") {
        var dim = document.getElementById("bgm-dim");
        if (dim) dim.style.zIndex = String(zTop - 1);
      }
    }
  }
  (function () {
    var SEL = "#dock,#room,.op-bubble,#lang-menu,#lang-btn,.lang-btn,#bgm-panel,#modal,#search-pop,#share-modal";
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
    if (!ttOn || !ttMap || !el || !el.lyrics) { paintTtState(); return; }
    var it = pl && pl[plIdx];
    if (!it) { paintTtState(); return; }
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
    if (!m) { paintTtState(); return; }
    var nodes = el.lyrics.querySelectorAll(".lyr-line");
    for (var i = 0; i < nodes.length && i < lrcLines.length; i++) {
      var tr = m[lrcLines[i].s];
      if (!tr || nodes[i].querySelector(".lyr-tt")) continue;
      var sp = document.createElement("span");
      sp.className = "lyr-tt";
      sp.textContent = tr;
      nodes[i].appendChild(sp);
    }
    paintTtState();
  }
