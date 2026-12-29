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
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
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
    var nw = active.offsetWidth, oldW = pill._w || nw;
    if (snap) pill.style.transition = "none";
    pill.style.width = nw + "px";
    pill.style.height = active.offsetHeight + "px";
    var base = "translate(" + active.offsetLeft + "px," + active.offsetTop + "px)";
    if (!snap && oldW && oldW !== nw) {
      pill.style.transition = "none";
      pill.style.transform = base + " scaleX(" + (oldW / nw) + ")";
      void pill.offsetWidth;
      pill.style.transition = "";
      pill.style.transform = base + " scaleX(1)";
    } else {
      pill.style.transform = base;
    }
    pill._w = nw;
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
    var song = card.getAttribute("data-song") || "";
    var qr = card.getAttribute("data-qr") || "";
    var qrm = card.getAttribute("data-qrm") || "";
    return '<button class="mini" type="button" data-play="1" data-kind="' + attr(kind) + '"' +
           (song ? ' data-song="' + attr(song) + '"' : "") +
           (qr ? ' data-qr="' + attr(qr) + '"' : "") +
           (qrm ? ' data-qrm="' + attr(qrm) + '"' : "") +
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

