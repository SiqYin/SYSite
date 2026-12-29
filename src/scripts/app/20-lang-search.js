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
      menu.removeAttribute("inert");
      menu.setAttribute("aria-hidden", "false");
      btn.setAttribute("aria-expanded", "true");
      requestAnimationFrame(function () { moveBubble(active, true); });
    }
    function closeMenu() {
      if (!menu.classList.contains("open")) return;
      menu.classList.remove("open");
      menu.setAttribute("aria-hidden", "true");
      menu.setAttribute("inert", "");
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
  var closeMobileDrawer = null;
  function bindMobileNav() {
    var more = document.getElementById("mnav-more");
    var drawer = document.getElementById("mdrawer");
    if (!more || !drawer) return;
    var closeBtn = document.getElementById("mdrawer-close");
    var prevFocus = null;
    function openDrawer() {
      prevFocus = document.activeElement;
      drawer.classList.add("open");
      drawer.removeAttribute("inert");
      drawer.setAttribute("aria-hidden", "false");
      more.setAttribute("aria-expanded", "true");
      syncBodyLock();
      if (closeBtn && closeBtn.focus) closeBtn.focus();
    }
    function closeDrawer() {
      if (!drawer.classList.contains("open")) return;
      drawer.classList.remove("open");
      drawer.setAttribute("aria-hidden", "true");
      drawer.setAttribute("inert", "");
      more.setAttribute("aria-expanded", "false");
      syncBodyLock();
      if (prevFocus && prevFocus.focus) prevFocus.focus();
    }
    closeMobileDrawer = closeDrawer;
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
      var nw = tab.offsetWidth, oldW = pill._w || nw, tx = tab.offsetLeft;
      if (!nw) return;
      pill.style.width = nw + "px";
      if (oldW !== nw) {
        pill.style.transition = "none";
        pill.style.transform = "translateX(" + tx + "px) scaleX(" + (oldW / nw) + ")";
        void pill.offsetWidth;
        pill.style.transition = "";
        pill.style.transform = "translateX(" + tx + "px) scaleX(1)";
      } else {
        pill.style.transform = "translateX(" + tx + "px)";
      }
      pill._w = nw;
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
    function step(delta) { go(idx + delta); start(); }
    function stop() { if (timer) { clearInterval(timer); timer = null; } }
    function start() {
      stop();
      if (reducedMotion() || slides.length < 2) return;
      timer = setInterval(function () {
        if (paused || document.hidden || !root.offsetParent) return;
        if (document.querySelector("#modal.open,#room.open,#search-pop.open,#share-modal.open,#bgm-panel.open")) return;
        step(1);
      }, 6000);
    }

    var prev = root.querySelector("[data-folio-prev]");
    var next = root.querySelector("[data-folio-next]");
    if (prev) prev.addEventListener("click", function () { step(-1); });
    if (next) next.addEventListener("click", function () { step(1); });
    for (var k = 0; k < tabs.length; k++) {
      (function (tab, i) {
        tab.addEventListener("click", function () { go(i); start(); });
        tab.addEventListener("keydown", function (e) {
          if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
            e.preventDefault();
            e.stopPropagation();
            var d = e.key === "ArrowRight" ? 1 : -1;
            var ni = (i + d + tabs.length) % tabs.length;
            go(ni);
            start();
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
  function platLabel(pl) {
    if (!pl) return "";
    var k = "platform." + pl;
    var v = t(k);
    return v === k ? pl : v;
  }
  function searchTypeLabel(k) {
    return t({ video: "nav.videos", audio: "nav.music", post: "nav.articles", project: "nav.projects" }[k] || "search.allTypes");
  }
  function searchMark(text, q) {
    var raw = String(text == null ? "" : text);
    var ql = String(q || "").trim();
    if (!ql) return esc(raw);
    var i = raw.toLowerCase().indexOf(ql.toLowerCase());
    if (i < 0) return esc(raw);
    return esc(raw.slice(0, i)) + "<em>" + esc(raw.slice(i, i + ql.length)) + "</em>" + esc(raw.slice(i + ql.length));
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
        ' data-source-label="' + attr(it.l) + '" data-platform="' + attr(platLabel(it.pl)) + '">' +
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
        platform: platLabel(it.pl), cover: it.c });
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
    pop.removeAttribute("inert");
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
    pop.setAttribute("inert", "");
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
      if (!SP.index && !SP.pending) {
        SP.failed = false;
        spRender();
        spLoadIndex().then(function () { if (SP.open) spRender(); }, function () { if (SP.open) spRender(); });
      } else { spRender(); }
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
      var items = pop.querySelectorAll("#sp-results .sp-hit");
      if (e.key === "ArrowDown") { e.preventDefault(); spSetActive(SP.active + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); spSetActive(SP.active - 1); }
      else if (e.key === "Home" && items.length && tgt && tgt.id === "sp-input") { e.preventDefault(); spSetActive(0); }
      else if (e.key === "End" && items.length && tgt && tgt.id === "sp-input") { e.preventDefault(); spSetActive(items.length - 1); }
      else if (e.key === "Enter") {
        if (tgt && tgt.closest && tgt.closest(".sp-more,.sp-close")) return;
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
    var shownLimit = LIMIT;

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
      var showN = Math.min(hit.length, shownLimit);
      var msg = t("search.count").replace("{n}", String(hit.length));
      if (hit.length > showN) {
        msg += " · " + t("search.showing").replace("{shown}", String(showN)).replace("{total}", String(hit.length));
      }
      note.textContent = msg;
      if (!hit.length) { results.innerHTML = '<div class="sres-empty">' + esc(t("search.empty")) + "</div>"; return; }
      var html = hit.slice(0, showN).map(function (it) { return searchResHtml(it, q); }).join("");
      if (hit.length > showN) {
        html += '<div class="more-row"><button class="pill-link ghost" type="button" id="search-more">' +
          esc(t("more.expand")) + ' (' + showN + ' / ' + hit.length + ')</button></div>';
      }
      results.innerHTML = html;
      var sm = document.getElementById("search-more");
      if (sm) sm.addEventListener("click", function () { shownLimit += LIMIT; render(); });
    }
    input.addEventListener("input", function () { state.q = input.value; shownLimit = LIMIT; render(); });
    var rows = page.querySelectorAll(".filter-row");
    for (var i = 0; i < rows.length; i++) {
      (function (row) {
        var kind = row.getAttribute("data-filter");
        row.addEventListener("click", function (e) {
          var btn = e.target.closest(".chip-btn");
          if (!btn) return;
          state[kind] = btn.getAttribute("data-value");
          shownLimit = LIMIT;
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
      brand.addEventListener("click", function (e) { e.preventDefault(); window.scrollTo({ top: 0, behavior: reducedMotion() ? "auto" : "smooth" }); });
    }
  }

  /* ==================== 首页低功耗萤火青粒子 Canvas ====================
     契合「雪萤小驿」意象：桌面 18 粒 / 移动 10 粒；节流 ~30fps；
     页面失焦或 Hero 滚出视口立即暂停 RAF；prefers-reduced-motion 下不启动。 */
  function bindFireflies() {
    var cv = document.getElementById("hero-fireflies");
    if (!cv || reducedMotion()) return;
    var ctx = cv.getContext && cv.getContext("2d");
    if (!ctx) return;
    var hero = cv.parentElement;
    var w = 0, h = 0, dpr = 1;
    var dots = [];
    var raf = 0, active = true, inView = true, lastTs = 0;

    function countForWidth() {
      return window.innerWidth <= 768 ? 10 : 18;
    }
    function seed(n) {
      dots = [];
      for (var i = 0; i < n; i++) {
        var isTeal = i % 3 !== 2;
        dots.push({
          x: Math.random() * (w || 1200),
          y: Math.random() * (h || 600),
          r: 1.6 + Math.random() * 2.6,
          vx: (Math.random() - 0.5) * 0.22,
          vy: -(0.10 + Math.random() * 0.22),
          phase: Math.random() * Math.PI * 2,
          speed: 0.016 + Math.random() * 0.022,
          sway: 0.35 + Math.random() * 0.55,
          color: isTeal ? "63, 182, 168" : "111, 178, 220"
        });
      }
    }
    function resize() {
      var rect = hero ? hero.getBoundingClientRect() : { width: window.innerWidth, height: 520 };
      w = Math.max(240, Math.floor(rect.width));
      h = Math.max(260, Math.floor(rect.height));
      dpr = Math.min(2, window.devicePixelRatio || 1);
      cv.width = Math.floor(w * dpr);
      cv.height = Math.floor(h * dpr);
      cv.style.width = w + "px";
      cv.style.height = h + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      var want = countForWidth();
      if (!dots.length || Math.abs(dots.length - want) > 3) seed(want);
      else {
        for (var i = 0; i < dots.length; i++) {
          if (dots[i].x > w) dots[i].x = Math.random() * w;
          if (dots[i].y > h) dots[i].y = Math.random() * h;
        }
      }
    }
    function tick(ts) {
      if (!active || !inView || document.hidden || reducedMotion()) { raf = 0; return; }
      raf = requestAnimationFrame(tick);
      if (ts - lastTs < 32) return;   // ~30fps 低功耗节流
      lastTs = ts;
      ctx.clearRect(0, 0, w, h);
      for (var i = 0; i < dots.length; i++) {
        var d = dots[i];
        d.phase += d.speed;
        d.x += d.vx + Math.sin(d.phase * 0.8) * 0.16 * d.sway;
        d.y += d.vy;
        if (d.y < -18) { d.y = h + 14; d.x = Math.random() * w; }
        if (d.x < -18) d.x = w + 14;
        if (d.x > w + 18) d.x = -14;
        var alpha = 0.22 + 0.56 * (0.5 + 0.5 * Math.sin(d.phase));
        var gr = d.r * 5.2;
        var grad = ctx.createRadialGradient(d.x, d.y, 0, d.x, d.y, gr);
        grad.addColorStop(0, "rgba(" + d.color + "," + (alpha * 0.82).toFixed(3) + ")");
        grad.addColorStop(0.35, "rgba(" + d.color + "," + (alpha * 0.28).toFixed(3) + ")");
        grad.addColorStop(1, "rgba(" + d.color + ",0)");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(d.x, d.y, gr, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(255,255,255," + (alpha * 0.9).toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(d.x, d.y, Math.max(0.8, d.r * 0.45), 0, Math.PI * 2);
        ctx.fill();
      }
    }
    function syncRun() {
      if (active && inView && !document.hidden && !reducedMotion()) {
        if (!raf) { lastTs = 0; raf = requestAnimationFrame(tick); }
      } else if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    }
    resize();
    syncRun();
    var rTimer = 0;
    window.addEventListener("resize", function () {
      clearTimeout(rTimer);
      rTimer = setTimeout(resize, 180);
    });
    document.addEventListener("visibilitychange", syncRun);
    if ("IntersectionObserver" in window && hero) {
      var io = new IntersectionObserver(function (entries) {
        inView = entries.some(function (en) { return en.isIntersecting; });
        syncRun();
      }, { threshold: 0.02 });
      io.observe(hero);
    }
  }


