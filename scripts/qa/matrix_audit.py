#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 10 四语 × 多端专项审计（矩阵 / 组件一致性 / 触摸横屏 / 安全区）。

用法（仓库根目录）：
  python scripts/qa/matrix_audit.py --out D:\\...\\截图\\batch10 --shots

覆盖：
1) 8 页 × 4 语 × 8 宽度（320/360/390/430/768/1024/1280/1440）：横向溢出、文字裁切、
   按钮裁切/异常换行、控制台报错；可选保存各新断点截图；
2) 跨语言组件高度一致：顶栏/导航/底栏/气泡筛选行/分段控件/工具条/搜索框/统计网格；
3) 播放器 Dock、视频弹窗、聆听室在四语下的尺寸与布局一致性；
4) 横屏矮屏（844×390、667×375、932×430）：页面与 Dock/聆听室/弹窗/BGM/移动抽屉可用、
   无横向溢出、关键按钮可触达；
5) 触摸端 hover 不粘、viewport-fit=cover 与安全区声明、44px 触控尺寸抽查。
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIST = os.path.join(ROOT, "dist")
PAGES = ["index", "videos", "music", "articles", "projects", "stats", "about", "search"]
LOCALES = [("zh-CN", "", "zh-CN"), ("zh-TW", "zh-TW/", "zh-TW"), ("en", "en/", "en-US"), ("ja", "ja/", "ja-JP")]
# 宽度 -> (高度, 是否移动端触控)
WIDTHS = [
    (320, 720, True), (360, 780, True), (390, 844, True), (430, 900, True),
    (768, 1024, False), (1024, 768, False), (1280, 800, False), (1440, 900, False),
]
LANDSCAPES = [(844, 390), (667, 375), (932, 430)]

AUDIT_JS = r"""() => {
  const W = window.innerWidth;
  const q = (s) => document.querySelector(s);
  const sel = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    const c = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
    if (c.length) s += '.' + c.join('.');
    return s;
  };
  const hiddenBox = (el) => !!el.closest(
    '.skip-link,.icon-sprite,.sr-only,#modal:not(.open),#search-pop:not(.open),#share-modal:not(.open),' +
    '#bgm-panel:not(.open),.bgm-dim:not(.open),.mdrawer:not(.open),.lang-menu:not(.open),.ask-bgm:not(.open)');
  const vis = (el) => {
    if (hiddenBox(el)) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };
  const out = {
    sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight, W,
    bodyClass: document.body.className, overflow: document.documentElement.scrollWidth > W + 1,
    overflowEls: [], clips: [], wraps: [], btnClips: [],
  };

  // 1) 横向溢出：找出真正把文档撑宽且未被父级滚动/裁切容器包住的元素
  if (out.overflow) {
    const skipTag = new Set(['SCRIPT','STYLE','LINK','META','TITLE','PATH','DEFS','SYMBOL','USE','G','CLIPPATH','BR','HR']);
    for (const el of document.querySelectorAll('body *')) {
      if (skipTag.has(el.tagName) || !vis(el)) continue;
      let clipped = false, a = el.parentElement;
      while (a && a !== document.body) {
        const acs = getComputedStyle(a);
        if (['hidden','clip','auto','scroll'].includes(acs.overflowX)) { clipped = true; break; }
        a = a.parentElement;
      }
      if (clipped) continue;
      const r = el.getBoundingClientRect();
      if (r.right > W + 1.5 || r.left < -1.5) {
        out.overflowEls.push({el: sel(el), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width)});
        if (out.overflowEls.length >= 12) break;
      }
    }
  }

  // 2) 文字裁切：有直接文本且 overflow hidden/clip，且不是有意的 ellipsis / line-clamp
  const skipClipTag = new Set(['SCRIPT','STYLE','SVG','PATH','IMG','BR','HR','INPUT','TEXTAREA','SELECT','VIDEO','IFRAME','CANVAS']);
  for (const el of document.querySelectorAll('body *')) {
    if (skipClipTag.has(el.tagName) || !vis(el)) continue;
    let hasText = false;
    for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim()) { hasText = true; break; }
    if (!hasText) continue;
    const cs = getComputedStyle(el);
    const lc = cs.getPropertyValue('-webkit-line-clamp');
    if (lc && lc !== 'none') continue;
    const ell = cs.textOverflow === 'ellipsis';
    const sw = el.scrollWidth, cw = el.clientWidth, sh = el.scrollHeight, ch = el.clientHeight;
    const txt = (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 36);
    if (['hidden','clip'].includes(cs.overflowX) && !ell && sw > cw + 2 && cw > 0) {
      out.clips.push({kind: 'h', el: sel(el), text: txt, sw, cw, w: Math.round(el.getBoundingClientRect().width)});
    }
    if (['hidden','clip'].includes(cs.overflowY) && sh > ch + 2 && ch > 0) {
      out.clips.push({kind: 'v', el: sel(el), text: txt, sh, ch});
    }
    if (out.clips.length >= 14) break;
  }

  // 3) 按钮/控件：裁切 + 异常换行（排除卡片/列表行等多行容器）
  const controls = [...document.querySelectorAll(
    'button, a.pill-link, a.hero-btn, a.abk-btn, a.icon-btn, .chip-btn, .seg-btn, .lang-btn, .lang-item, .mlang, ' +
    '.more, .nav a, .mnav a, .mnav-item, .music-playall, .folio-arrow, .folio-tab, .dir-btn, .foot-share, .modal-close, .sm-x'
  )];
  const exclude = '.vcard,.post,.post-row,.mini,.mini-more,.jcard,.plat-row,.track-row,.series-card,.folio-slide,' +
                  '#share-copy,.searchbox,.sp-hit,.sres,.sres-play,.crumb,.mdrawer-link';
  for (const el of controls) {
    if (el.matches(exclude) || el.closest(exclude) || !vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    const txt = (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 34);
    if (!txt) continue;
    if (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2) {
      out.btnClips.push({el: sel(el), text: txt, sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight});
    }
    const cs = getComputedStyle(el);
    if (cs.whiteSpace === 'nowrap') continue;
    const tops = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      if (!n.textContent.trim()) continue;
      const rg = document.createRange();
      rg.selectNodeContents(n);
      for (const tr of rg.getClientRects()) {
        if (tr.width < 1 || tr.height < 1) continue;
        if (!tops.some(t => Math.abs(t - tr.top) < 3)) tops.push(tr.top);
      }
    }
    if (tops.length > 1 && el.matches('button, .chip-btn, .seg-btn, .lang-btn, .pill-link, .more, .nav a, .mnav a, .mnav-item, .music-playall, .icon-btn, .lang-item, .mlang')) {
      out.wraps.push({el: sel(el), text: txt, lines: tops.length, h: Math.round(r.height)});
    }
  }
  out.clips = out.clips.slice(0, 14);
  out.wraps = out.wraps.slice(0, 14);
  out.btnClips = out.btnClips.slice(0, 14);
  return out;
}"""

METRICS_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const h = (el) => el ? Math.round(el.getBoundingClientRect().height * 10) / 10 : null;
  const vis = (el) => !!el && getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().width > 0;
  return {
    topbarIn: h(q('.topbar-in')),
    brand: h(q('.brand')),
    langBtn: h(q('.lang-btn')),
    nav: vis(q('.nav')) ? h(q('.nav')) : null,
    mnav: vis(q('.mnav')) ? h(q('.mnav')) : null,
    mnavItem: vis(q('.mnav-item')) ? h(q('.mnav-item')) : null,
    footer: h(q('.footer')),
    filterRows: [...document.querySelectorAll('.filter-row')].filter(vis).map(el => ({
      key: el.getAttribute('data-filter') || '', h: h(el)
    })),
    segs: [...document.querySelectorAll('.seg')].filter(vis).map(el => ({
      key: el.id || (typeof el.className === 'string' ? el.className.split(/\s+/).filter(Boolean).slice(0, 2).join('.') : ''), h: h(el)
    })),
    musicTools: h(q('.music-tools')),
    videoToolbar: h(q('.videos-toolbar')),
    seriesSpot: h(q('.series-spotlight')),
    videosFilters: h(q('.videos-filters')),
    searchbox: h(q('.searchbox')),
    searchFilters: h(q('.search-filters')),
    statsGrid: h(q('.stats-grid')),
    statCell: vis(q('.stat-cell')) ? h(q('.stat-cell')) : null,
    aboutHero: h(q('.about-hero')),
    platRow: vis(q('.plat-row')) ? h(q('.plat-row')) : null,
    journalCard: vis(q('.jcard')) ? h(q('.jcard')) : null,
    postRow: vis(q('.post-row')) ? h(q('.post-row')) : null,
    prow: vis(q('.prow')) ? h(q('.prow')) : null,
    hero: h(q('.hero-ed')),
    cards: document.querySelectorAll('.card').length,
    links: document.querySelectorAll('a').length,
  };
}"""

DOCK_JS = r"""() => {
  const d = document.getElementById('dock');
  const r = d ? d.getBoundingClientRect() : null;
  const m = document.querySelector('.mnav');
  const mr = m && getComputedStyle(m).display !== 'none' ? m.getBoundingClientRect() : null;
  const c = document.getElementById('dk-close');
  const cr = c ? c.getBoundingClientRect() : null;
  const t = document.getElementById('dk-title');
  const cs = t ? getComputedStyle(t) : null;
  return {
    open: !!(d && d.classList.contains('open')),
    h: r ? Math.round(r.height * 10) / 10 : null,
    w: r ? Math.round(r.width * 10) / 10 : null,
    top: r ? Math.round(r.top) : null, bottom: r ? Math.round(r.bottom) : null,
    inView: !!(r && r.top >= -1 && r.bottom <= innerHeight + 1),
    aboveNav: !mr || !r || r.bottom <= mr.top + 1,
    closeIn: !!(cr && cr.width > 0 && cr.height > 0 && cr.left >= 0 && cr.right <= innerWidth + 1 && cr.top >= 0 && cr.bottom <= innerHeight + 1),
    titleH: t ? Math.round(t.getBoundingClientRect().height * 10) / 10 : null,
    titleWrap: cs ? cs.whiteSpace : '',
    sw: document.documentElement.scrollWidth, W: innerWidth,
  };
}"""

MODAL_JS = r"""() => {
  const m = document.getElementById('modal');
  const box = m ? m.querySelector('.modal') : null;
  const head = m ? m.querySelector('.modal-head') : null;
  const foot = m ? m.querySelector('.modal-foot') : null;
  const close = m ? m.querySelector('.modal-close') : null;
  const r = box ? box.getBoundingClientRect() : null;
  const cr = close ? close.getBoundingClientRect() : null;
  const fr = foot ? foot.getBoundingClientRect() : null;
  const cs = box ? getComputedStyle(box) : null;
  return {
    open: !!(m && m.classList.contains('open')),
    h: r ? Math.round(r.height * 10) / 10 : null,
    w: r ? Math.round(r.width * 10) / 10 : null,
    top: r ? Math.round(r.top) : null, bottom: r ? Math.round(r.bottom) : null,
    headH: head ? Math.round(head.getBoundingClientRect().height * 10) / 10 : null,
    footH: foot ? Math.round(foot.getBoundingClientRect().height * 10) / 10 : null,
    footBottom: fr ? Math.round(fr.bottom) : null,
    closeIn: !!(cr && cr.width > 0 && cr.height > 0 && cr.left >= 0 && cr.right <= innerWidth + 1 && cr.top >= 0 && cr.bottom <= innerHeight + 1),
    scrollable: !!(cs && ['auto','scroll'].includes(cs.overflowY) && box.scrollHeight > box.clientHeight + 1),
    sw: box ? box.scrollWidth : null, cw: box ? box.clientWidth : null,
    docSw: document.documentElement.scrollWidth, W: innerWidth,
  };
}"""

ROOM_JS = r"""() => {
  const r = document.getElementById('room');
  const op = r ? r.querySelector('.op-room') : null;
  const c = document.getElementById('room-close');
  const cr = c ? c.getBoundingClientRect() : null;
  const opcs = op ? getComputedStyle(op) : null;
  return {
    open: !!(r && r.classList.contains('open')),
    closeIn: !!(cr && cr.width > 0 && cr.height > 0 && cr.left >= 0 && cr.right <= innerWidth + 1 && cr.top >= 0 && cr.bottom <= innerHeight + 1),
    opScrollH: op ? op.scrollHeight : null, opClientH: op ? op.clientHeight : null,
    opOverflowY: opcs ? opcs.overflowY : '',
    docSw: document.documentElement.scrollWidth, W: innerWidth,
  };
}"""

SAFE_JS = r"""() => {
  const vp = document.querySelector('meta[name=viewport]');
  const css = [...document.styleSheets].flatMap(s => { try { return [...s.cssRules].map(r => r.cssText); } catch (e) { return []; } }).join('\n');
  const small = [];
  const primary = 'button.icon-btn, .lang-btn, .mnav-item, .modal-close, .sm-x, .room-close, #bgm-close, .mdrawer-x, .pill-link, .folio-arrow, .folio-tab, .foot-share';
  for (const el of document.querySelectorAll(primary)) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (el.closest('#modal:not(.open),#share-modal:not(.open),#room:not(.open),#bgm-panel:not(.open),.mdrawer:not(.open),#dock:not(.open),.ask-bgm:not(.open)')) continue;
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0 && (r.width < 43.5 || r.height < 43.5)) {
      small.push({el: (el.id ? '#' + el.id : el.className.split(' ')[0]), w: Math.round(r.width), h: Math.round(r.height)});
    }
  }
  return {
    viewport: vp ? vp.getAttribute('content') : '',
    hasCover: !!(vp && /viewport-fit\s*=\s*cover/i.test(vp.getAttribute('content') || '')),
    hasSafeBottom: /env\(safe-area-inset-bottom/.test(css),
    hasSafeLR: /env\(safe-area-inset-(left|right)/.test(css),
    smallTap: small.slice(0, 12),
  };
}"""


def wait_server(port, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=1)
            return True
        except Exception:
            time.sleep(0.2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--locales", default=",".join(x[0] for x in LOCALES))
    ap.add_argument("--pages", default=",".join(PAGES))
    ap.add_argument("--widths", default=",".join(str(w[0]) for w in WIDTHS))
    ap.add_argument("--shots", action="store_true", help="保存新断点页面截图")
    ap.add_argument("--skip-touch", action="store_true")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    locs = [x for x in LOCALES if x[0] in set(args.locales.split(","))]
    pages = [x.strip() for x in args.pages.split(",") if x.strip()]
    want_w = {int(x) for x in args.widths.split(",") if x.strip()}
    widths = [w for w in WIDTHS if w[0] in want_w]
    from playwright.sync_api import sync_playwright
    chrome = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    launch = {"headless": True}
    if os.path.exists(chrome):
        launch["executable_path"] = chrome
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(args.port), "--bind", "127.0.0.1", "--directory", DIST],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    issues, consistency, shots = [], [], []
    metrics = {}
    comp = {}

    def issue(kind, **kw):
        kw["kind"] = kind
        issues.append(kw)

    def attach(pg, errs):
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))

        def on_c(m):
            if m.type != "error":
                return
            txt = m.text or ""
            if "Failed to load resource" in txt or "net::ERR" in txt:
                return
            try:
                u = (m.location or {}).get("url", "")
            except Exception:
                u = ""
            if u and "127.0.0.1" not in u:
                return
            errs.append("console:" + txt)

        pg.on("console", on_c)

    def new_ctx(b, w, h, loc_code, pw_loc, mobile=False, touch=False, reduced=False):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=touch or mobile,
                            device_scale_factor=1, locale=pw_loc,
                            reduced_motion="reduce" if reduced else "no-preference")
        sc = "try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');" % loc_code
        sc += "sessionStorage.setItem('sys-bgm-asked','no');localStorage.setItem('sys-bgm-asked','no');}catch(e){}"
        ctx.add_init_script(sc)
        return ctx

    def shot(pg, name):
        path = os.path.join(out, name + ".jpg")
        pg.screenshot(path=path, type="jpeg", quality=76)
        shots.append(path)

    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        base = "http://127.0.0.1:%d/" % args.port
        with sync_playwright() as p:
            b = p.chromium.launch(**launch)

            # ---------- 1) 全量矩阵 ----------
            for w, h, mobile in widths:
                for loc_code, pref, pw_loc in locs:
                    ctx = new_ctx(b, w, h, loc_code, pw_loc, mobile=mobile)
                    pg = ctx.new_page()
                    errs = []
                    attach(pg, errs)
                    for page in pages:
                        try:
                            pg.goto(base + pref + page + ".html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(320)
                            info = pg.evaluate(AUDIT_JS)
                            metrics[(w, loc_code, page)] = pg.evaluate(METRICS_JS)
                            if info["overflow"]:
                                issue("overflow", w=w, loc=loc_code, page=page, sw=info["sw"],
                                      els=info["overflowEls"][:5])
                            for c in info["clips"]:
                                issue("clip", w=w, loc=loc_code, page=page, **c)
                            for c in info["btnClips"]:
                                issue("btnClip", w=w, loc=loc_code, page=page, **c)
                            for c in info["wraps"]:
                                issue("btnWrap", w=w, loc=loc_code, page=page, **c)
                            if errs:
                                issue("jsError", w=w, loc=loc_code, page=page, errors=errs[:3])
                                errs.clear()
                            # 新断点截图（390 / 1440 已有 Batch9 截图，不重复）
                            if args.shots and w not in (390, 1440):
                                shot(pg, "%d.%s.%s" % (w, loc_code, page))
                        except Exception as exc:
                            issue("load", w=w, loc=loc_code, page=page, error=str(exc)[:200])
                    ctx.close()
                print("  matrix width %d done (%d issues)" % (w, len(issues)), flush=True)

            # ---------- 2) 跨语言组件高度一致性 ----------
            STRICT_SINGLE = ["topbarIn", "brand", "langBtn", "nav", "mnav", "mnavItem",
                             "musicTools", "videoToolbar", "seriesSpot", "videosFilters",
                             "searchbox", "searchFilters", "statsGrid", "statCell", "platRow"]
            for w, h, mobile in widths:
                if len(locs) < 2:
                    break
                for page in pages:
                    rows = [(lc, metrics.get((w, lc, page))) for lc, _, _ in locs]
                    rows = [(lc, m) for lc, m in rows if m]
                    if len(rows) < 2:
                        continue
                    for key in STRICT_SINGLE:
                        vals = [(lc, m.get(key)) for lc, m in rows if m.get(key) is not None]
                        if len(vals) < 2:
                            continue
                        lo = min(v for _, v in vals)
                        hi = max(v for _, v in vals)
                        if hi - lo > 2.0:
                            consistency.append({"scope": "metric", "w": w, "page": page, "key": key,
                                                "min": lo, "max": hi, "vals": vals})
                    # 气泡筛选行
                    by_key = {}
                    for lc, m in rows:
                        for fr in m.get("filterRows") or []:
                            by_key.setdefault(fr["key"], {})[lc] = fr["h"]
                    for fk, d in by_key.items():
                        if len(d) >= 2 and max(d.values()) - min(d.values()) > 2.0:
                            consistency.append({"scope": "filterRow", "w": w, "page": page, "key": fk,
                                                "vals": d})
                    # 分段切换（.seg）
                    seg_by = {}
                    for lc, m in rows:
                        for sg in m.get("segs") or []:
                            seg_by.setdefault(sg["key"], {})[lc] = sg["h"]
                    for sk, d in seg_by.items():
                        if len(d) >= 2 and max(d.values()) - min(d.values()) > 2.0:
                            consistency.append({"scope": "seg", "w": w, "page": page, "key": sk, "vals": d})

            # ---------- 3) Dock / 弹窗 / 聆听室跨语言一致性 ----------
            for w, h, mobile in [(390, 844, True), (768, 1024, False), (1024, 768, False), (1440, 900, False)]:
                if w not in want_w and want_w != {x[0] for x in WIDTHS}:
                    continue
                for loc_code, pref, pw_loc in locs:
                    ctx = new_ctx(b, w, h, loc_code, pw_loc, mobile=mobile)
                    pg = ctx.new_page()
                    errs = []
                    attach(pg, errs)
                    # Dock
                    try:
                        pg.goto(base + pref + "music.html", wait_until="networkidle", timeout=45000)
                        pg.wait_for_timeout(300)
                        pg.locator("[data-play-all]").click()
                        pg.wait_for_timeout(700)
                        d = pg.evaluate(DOCK_JS)
                        d["loc"] = loc_code
                        comp.setdefault("dock", {}).setdefault(w, {})[loc_code] = d
                        if not (d["open"] and d["inView"] and d["aboveNav"] and d["closeIn"] and d["sw"] <= w + 1):
                            issue("dock", w=w, loc=loc_code, **d)
                        if args.shots:
                            shot(pg, "dock.%d.%s" % (w, loc_code))
                        # 聆听室
                        pg.locator("#dk-open").click()
                        pg.wait_for_timeout(700)
                        rm = pg.evaluate(ROOM_JS)
                        rm["loc"] = loc_code
                        comp.setdefault("room", {}).setdefault(w, {})[loc_code] = rm
                        if not (rm["open"] and rm["closeIn"] and rm["docSw"] <= w + 1):
                            issue("room", w=w, loc=loc_code, **rm)
                        if args.shots:
                            shot(pg, "room.%d.%s" % (w, loc_code))
                    except Exception as exc:
                        issue("dockLoad", w=w, loc=loc_code, error=str(exc)[:200])
                    finally:
                        pg.close()
                    # 弹窗
                    pg = ctx.new_page()
                    errs = []
                    attach(pg, errs)
                    try:
                        pg.goto(base + pref + "videos.html", wait_until="networkidle", timeout=45000)
                        pg.wait_for_timeout(300)
                        pg.locator("[data-play][data-kind='video']").first.click()
                        pg.wait_for_timeout(500)
                        md = pg.evaluate(MODAL_JS)
                        md["loc"] = loc_code
                        comp.setdefault("modal", {}).setdefault(w, {})[loc_code] = md
                        if not (md["open"] and md["closeIn"] and md["sw"] <= md["cw"] + 1 and md["docSw"] <= w + 1):
                            issue("modal", w=w, loc=loc_code, **md)
                        if args.shots:
                            shot(pg, "modal.%d.%s" % (w, loc_code))
                    except Exception as exc:
                        issue("modalLoad", w=w, loc=loc_code, error=str(exc)[:200])
                    finally:
                        pg.close()
                    ctx.close()
            for scope, tol in (("dock", 2.0), ("modal", 4.0)):
                for w, byloc in comp.get(scope, {}).items():
                    for key in ("h", "headH", "footH", "titleH", "closeIn"):
                        vals = [(lc, d.get(key)) for lc, d in byloc.items()
                                if isinstance(d.get(key), (int, float))]
                        if len(vals) >= 2 and max(v for _, v in vals) - min(v for _, v in vals) > tol:
                            consistency.append({"scope": scope, "w": w, "key": key, "vals": vals})

            # ---------- 4) 触摸/横屏/矮屏 + 安全区 + hover ----------
            if not args.skip_touch:
                # 安全区静态抽查（桌面 zh-CN）
                ctx = new_ctx(b, 390, 844, "zh-CN", "zh-CN", mobile=True)
                pg = ctx.new_page()
                pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(250)
                safe = pg.evaluate(SAFE_JS)
                if not safe["hasCover"]:
                    issue("safeArea", kind_detail="viewport 缺 viewport-fit=cover", **{"viewport": safe["viewport"]})
                if not safe["hasSafeBottom"]:
                    issue("safeArea", kind_detail="缺 env(safe-area-inset-bottom)")
                if not safe["hasSafeLR"]:
                    issue("safeArea", kind_detail="缺 env(safe-area-inset-left/right)")
                if safe["smallTap"]:
                    issue("tapSize", detail=safe["smallTap"][:8])
                # hover 不粘：触摸点按列表行后点空白，变换应复位
                try:
                    pg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
                    pg.wait_for_timeout(250)
                    row = pg.locator(".track-row").first
                    box = row.bounding_box()
                    if box:
                        pg.touchscreen.tap(box["x"] + box["width"] * 0.6, box["y"] + box["height"] / 2)
                        pg.wait_for_timeout(400)
                        t1 = row.evaluate("el => getComputedStyle(el).transform")
                        # 点按非链接的页面标题区域，避免误触面包屑导航导致跳页
                        tb = pg.locator(".music-title").bounding_box()
                        if tb:
                            pg.touchscreen.tap(tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2)
                        pg.wait_for_timeout(400)
                        t2 = row.evaluate("el => getComputedStyle(el).transform")
                        hover = pg.evaluate("matchMedia('(hover: hover)').matches")
                        comp["hover"] = {"hoverCapable": hover, "afterTap": t1, "afterBlank": t2}
                        # 触屏上点按后不应长期保留 hover 位移（transform 应为 none 或 translateX(0)）
                        stuck = t1 not in ("none", "matrix(1, 0, 0, 1, 0, 0)")
                        if hover and stuck:
                            issue("hoverSticky", afterTap=t1)
                except Exception as exc:
                    issue("hoverLoad", error=str(exc)[:160])
                ctx.close()

                # 横屏矮屏页面巡检
                for w, h in LANDSCAPES:
                    for loc_code, pref, pw_loc in locs:
                        ctx = new_ctx(b, w, h, loc_code, pw_loc, mobile=True)
                        pg = ctx.new_page()
                        errs = []
                        attach(pg, errs)
                        for page in pages:
                            try:
                                pg.goto(base + pref + page + ".html", wait_until="networkidle", timeout=45000)
                                pg.wait_for_timeout(250)
                                info = pg.evaluate(AUDIT_JS)
                                if info["overflow"]:
                                    issue("landscapeOverflow", w=w, h=h, loc=loc_code, page=page,
                                          sw=info["sw"], els=info["overflowEls"][:4])
                                for c in info["clips"]:
                                    issue("landscapeClip", w=w, h=h, loc=loc_code, page=page, **c)
                                if errs:
                                    issue("landscapeError", w=w, h=h, loc=loc_code, page=page, errors=errs[:2])
                                    errs.clear()
                            except Exception as exc:
                                issue("landscapeLoad", w=w, h=h, loc=loc_code, page=page, error=str(exc)[:160])
                        # 关键交互在横屏下的可用性（仅 zh-CN / en 降噪）
                        if loc_code in ("zh-CN", "en"):
                            try:
                                pg.goto(base + pref + "music.html", wait_until="networkidle", timeout=45000)
                                pg.wait_for_timeout(250)
                                pg.locator("[data-play-all]").click()
                                pg.wait_for_timeout(600)
                                d = pg.evaluate(DOCK_JS)
                                if not (d["open"] and d["inView"] and d["aboveNav"] and d["closeIn"]):
                                    issue("landscapeDock", w=w, h=h, loc=loc_code, **d)
                                pg.locator("#dk-open").click()
                                pg.wait_for_timeout(600)
                                rm = pg.evaluate(ROOM_JS)
                                if not (rm["open"] and rm["closeIn"] and rm["docSw"] <= w + 1):
                                    issue("landscapeRoom", w=w, h=h, loc=loc_code, **rm)
                                if args.shots:
                                    shot(pg, "landscape-room.%dx%d.%s" % (w, h, loc_code))
                                pg.keyboard.press("Escape")
                                pg.wait_for_timeout(350)
                                # BGM 抽屉
                                pg.locator("#bgm-btn").click()
                                pg.wait_for_timeout(500)
                                bg = pg.evaluate("""() => {
                                  const p = document.getElementById('bgm-panel'); if (!p) return {open:false};
                                  const r = p.getBoundingClientRect(); const list = document.getElementById('bgm-list');
                                  const lr = list ? list.getBoundingClientRect() : null;
                                  return {open:p.classList.contains('open'), top:Math.round(r.top), bottom:Math.round(r.bottom),
                                    inView:r.top>=-1&&r.bottom<=innerHeight+1, sw:document.documentElement.scrollWidth,
                                    listScrollable: list ? list.scrollHeight > list.clientHeight + 1 : false};
                                }""")
                                if not (bg["open"] and bg["inView"] and bg["sw"] <= w + 1):
                                    issue("landscapeBgm", w=w, h=h, loc=loc_code, **bg)
                                if args.shots:
                                    shot(pg, "landscape-bgm.%dx%d.%s" % (w, h, loc_code))
                                pg.keyboard.press("Escape")
                                pg.wait_for_timeout(300)
                                # 移动抽屉
                                if pg.locator("#mnav-more").is_visible():
                                    pg.locator("#mnav-more").click()
                                    pg.wait_for_timeout(450)
                                    mdr = pg.evaluate("""() => {
                                      const d=document.getElementById('mdrawer'); const sh=d?d.querySelector('.mdrawer-sheet'):null;
                                      if(!d||!sh) return {open:false};
                                      const r=sh.getBoundingClientRect(); const cs=getComputedStyle(sh);
                                      return {open:d.classList.contains('open'), top:Math.round(r.top), bottom:Math.round(r.bottom),
                                        inView:r.top>=-1&&r.bottom<=innerHeight+1, oy:cs.overflowY,
                                        scrollable:sh.scrollHeight>sh.clientHeight+1, sw:document.documentElement.scrollWidth};
                                    }""")
                                    if not (mdr["open"] and mdr["inView"] and mdr["sw"] <= w + 1):
                                        issue("landscapeDrawer", w=w, h=h, loc=loc_code, **mdr)
                                    if args.shots:
                                        shot(pg, "landscape-drawer.%dx%d.%s" % (w, h, loc_code))
                            except Exception as exc:
                                issue("landscapeInteract", w=w, h=h, loc=loc_code, error=str(exc)[:180])
                        ctx.close()
            b.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()

    report = {
        "issues": issues, "consistency": consistency,
        "metrics": {"%d|%s|%s" % k: v for k, v in metrics.items()},
        "components": comp, "shots": shots,
    }
    with open(os.path.join(out, "matrix_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("matrix_audit: %d issues, %d consistency diffs, %d shots"
          % (len(issues), len(consistency), len(shots)))
    from collections import Counter
    print("  issues:", dict(Counter(x["kind"] for x in issues)))
    print("  consistency:", dict(Counter((x["scope"], x["key"]) for x in consistency)))
    for x in issues[:25]:
        print("  !", x)
    for x in consistency[:15]:
        print("  ~", x)
    return 0 if not issues and not consistency else 1


if __name__ == "__main__":
    sys.exit(main())
