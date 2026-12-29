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
    var tokens = String(text || "").match(/[A-Za-z0-9][A-Za-z0-9'’./+]*|\s+|./g) || [];
    var out = [], cur = "";
    for (var i = 0; i < tokens.length; i++) {
      var tok = tokens[i];
      if (!cur && /^\s+$/.test(tok)) continue;
      var test = cur + tok;
      if (g.measureText(test).width <= maxW) {
        cur = test;
        continue;
      }
      if (cur) {
        var trimmed = cur.replace(/\s+$/, "");
        // 避免上一行末尾孤立挂着短连字符
        if (/[-–—]$/.test(trimmed) && trimmed.length <= 2) {
          out.push(trimmed);
          cur = "";
        } else {
          out.push(trimmed);
          cur = "";
        }
      }
      if (/^\s+$/.test(tok)) continue;
      if (g.measureText(tok).width <= maxW) {
        cur = tok;
      } else {
        for (var j = 0; j < tok.length; j++) {
          var ch = tok[j];
          if (cur && g.measureText(cur + ch).width > maxW) {
            out.push(cur);
            cur = ch;
          } else {
            cur += ch;
          }
        }
      }
    }
    if (cur.replace(/\s+$/, "")) out.push(cur.replace(/\s+$/, ""));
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
    g.strokeStyle = "rgba(36,114,168,0.22)"; g.lineWidth = 2;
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
    coverGrd.addColorStop(0, "#2472a8");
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
      g.fillStyle = "#46657e";
      g.font = "400 " + L.subSize + "px " + FONT;
      g.fillText([item.album, item.platform].filter(Boolean).join(" · "), titleX, L.subY);

      // 蓝印：原朱红印章位置按配色要求改原站蓝（Batch 11 AA）
      (function () {
        var sw = 46, sh = 56, sx = W - 30 - sw, sy = 26;
        g.save();
        g.fillStyle = "#2472a8";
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
      g.fillStyle = "#46657e";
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

    // 封面：优先复用弹窗里已加载好的那张图（仅当音频且 src 匹配当前曲目封面时）；否则加载；再不行/超时就保留占位
    var ready = loadedCoverImg(item);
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
  /* 已经加载完成的封面图（仅当类型与封面地址严格匹配时复用，避免视频分享串台成上一首歌曲封面） */
  function loadedCoverImg(item) {
    if (!item || !item.cover) return null;
    var want = assetUrl(item.cover);
    var cands = [];
    if (item.kind === "audio") cands.push(document.getElementById("op-art"));
    else if (mStage) cands.push(mStage.querySelector("img"));
    for (var i = 0; i < cands.length; i++) {
      var im = cands[i];
      if (!im || !im.complete || im.naturalWidth <= 0) continue;
      var cur = im.getAttribute("src") || "";
      if (cur && assetUrl(cur) === want) return im;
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
    if (typeof syncBodyLock === "function") { syncBodyLock(); return; }
    var any = document.querySelector("#share-modal.open,#search-pop.open,#bgm-panel.open");
    if (any) document.body.classList.add("ov-lock"); else document.body.classList.remove("ov-lock");
  }
  function closeShareModal() {
    var box = document.getElementById("share-modal");
    if (!box || !box.classList.contains("open")) return;
    box.classList.remove("open");
    box.setAttribute("aria-hidden", "true");
    box.setAttribute("inert", "");
    var lo = document.getElementById("share-load");
    if (lo) lo.classList.remove("on");
    syncOvLock();
    if (shareLastFocus && shareLastFocus.focus) { try { shareLastFocus.focus({ preventScroll: true }); } catch (e) {} }
    shareLastFocus = null;
  }

  function showShareModal(dataUrl, item) {
    var box = document.getElementById("share-modal");
    if (!box) return;
    // 仅在由关闭态首次打开时记录焦点，防止异步补画二维码时把 shareLastFocus 覆写成 #share-x
    if (!box.classList.contains("open")) shareLastFocus = document.activeElement;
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
    box.removeAttribute("inert");
    box.setAttribute("aria-hidden", "false");
    syncOvLock();
    setTimeout(function () {
      var x = document.getElementById("share-x");
      if (x) { try { x.focus({ preventScroll: true }); } catch (e) {} }
    }, 40);
  }

