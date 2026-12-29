#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 3 首页专项审计：四语 × 五档宽度截图、Hero/LCP、精选展开与排序联动、筛选、Folio 全交互。

用法：
  python scripts/qa/home_audit.py --out "D:\\...\\截图\\batch3\\home"

输出 `home_report.json` 与截图；0 问题返回 0。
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
LOCALES = [("zh-CN", "", "zh-CN"), ("zh-TW", "zh-TW/", "zh-TW"), ("en", "en/", "en-US"), ("ja", "ja/", "ja-JP")]
WIDTHS = [(320, 720), (390, 844), (768, 1024), (1024, 768), (1440, 900)]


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
    ap.add_argument("--port", type=int, default=8774)
    ap.add_argument("--skip-matrix", action="store_true")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    from playwright.sync_api import sync_playwright
    chrome = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    launch = {"headless": True}
    if os.path.exists(chrome):
        launch["executable_path"] = chrome
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(args.port), "--bind", "127.0.0.1", "--directory", DIST],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    issues, checks, shots = [], [], []
    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        base = "http://127.0.0.1:%d/" % args.port

        def new_ctx(b, loc_code, vp=(1440, 900), pw_loc="zh-CN", mobile=False, reduced=None):
            kw = dict(viewport={"width": vp[0], "height": vp[1]}, is_mobile=mobile, device_scale_factor=1, locale=pw_loc)
            if reduced:
                kw["reduced_motion"] = reduced
            ctx = b.new_context(**kw)
            ctx.add_init_script("try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');}catch(e){}" % loc_code)
            return ctx

        def shot(pg, name):
            p = os.path.join(out, name)
            pg.screenshot(path=p, type="jpeg", quality=80)
            shots.append(p)

        with sync_playwright() as p:
            b = p.chromium.launch(**launch)

            # ---------- 1) 四语 × 5 宽度：顶栏/Hero/数字条/目录 截图 + 溢出/控制台 ----------
            if not args.skip_matrix:
                for loc_code, pref, pw_loc in LOCALES:
                    for w, h in WIDTHS:
                        ctx = new_ctx(b, loc_code, (w, h), pw_loc, mobile=(w <= 390))
                        pg = ctx.new_page()
                        errs = []
                        pg.on("console", lambda m: errs.append("console:" + m.text)
                              if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
                        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                        pg.goto(base + pref + "index.html", wait_until="networkidle", timeout=45000)
                        pg.wait_for_timeout(450)
                        if pg.locator("#ask-bgm.open").count():
                            pg.click("#ask-bgm-no")
                            pg.wait_for_timeout(200)
                        shot(pg, "home.%s.%d.top.jpg" % (loc_code, w))
                        info = pg.evaluate("""() => {
                          const q = s => document.querySelector(s);
                          const r = e => { if (!e) return null; const b = e.getBoundingClientRect(); return {x:+b.x.toFixed(1), y:+b.y.toFixed(1), w:+b.width.toFixed(1), h:+b.height.toFixed(1), right:+b.right.toFixed(1)}; };
                          const fig = q('.hero-ed-figure');
                          const res = (performance.getEntriesByType('resource') || []).filter(e => e.name.indexOf('/assets/hero/xueying-final-') >= 0);
                          const imgs = [...document.querySelectorAll('main img')];
                          return {
                            lang: document.documentElement.lang,
                            title: q('.hero-ed-title') ? q('.hero-ed-title').textContent.trim() : '',
                            choices: document.querySelectorAll('.choice-row').length,
                            slides: document.querySelectorAll('[data-folio-slide]').length,
                            featCols: document.querySelectorAll('.feat-col').length,
                            wuyueCols: document.querySelectorAll('.feat-col.is-wuyue').length,
                            chapters: [...document.querySelectorAll('.chapter-no')].map(e => e.textContent.trim()),
                            fig: fig ? {rect: r(fig), nw: fig.naturalWidth, src: fig.currentSrc, eager: fig.getAttribute('loading') || 'eager', prio: fig.getAttribute('fetchpriority')} : null,
                            firefly: (() => { const ff = q('#hero-fireflies'); return ff ? {w: ff.width, h: ff.height, disp: getComputedStyle(ff).display} : null; })(),
                            line: (() => { const l = q('.hero-ed-line'); return l ? {lazy: l.getAttribute('loading'), prio: l.getAttribute('fetchpriority')} : null; })(),
                            heroRes: res.map(e => ({name: e.name.split('/').pop().split('?')[0], bytes: e.transferSize || e.encodedBodySize || 0})),
                            lazyImgs: imgs.filter(i => i.getAttribute('loading') === 'lazy').length,
                            eagerImgs: imgs.filter(i => i.getAttribute('loading') !== 'lazy').map(i => i.className || i.getAttribute('src')).slice(0, 6),
                            sw: document.documentElement.scrollWidth, iw: window.innerWidth, h: document.documentElement.scrollHeight,
                            scrollY: window.scrollY
                          };
                        }""")
                        rec = {"locale": loc_code, "width": w, "info": info, "errors": errs}
                        checks.append({"kind": "matrix", **rec})
                        if info["lang"] != loc_code:
                            issues.append({"kind": "lang-mismatch", "locale": loc_code, "width": w, "got": info["lang"]})
                        if info["sw"] > w + 1:
                            issues.append({"kind": "overflow", "locale": loc_code, "width": w, "sw": info["sw"]})
                        if errs:
                            issues.append({"kind": "console", "locale": loc_code, "width": w, "errors": errs[:3]})
                        if not info["fig"] or not info["fig"]["nw"] or info["fig"]["rect"]["w"] < 120:
                            issues.append({"kind": "hero-figure", "locale": loc_code, "width": w, "fig": info["fig"]})
                        else:
                            fr = info["fig"]["rect"]
                            if fr["x"] < -1 or fr["right"] > w + 1:
                                issues.append({"kind": "hero-figure-clipped", "locale": loc_code, "width": w, "rect": fr})
                        if info["fig"] and info["fig"]["eager"] != "eager" or (info["fig"] and info["fig"]["prio"] != "high"):
                            issues.append({"kind": "hero-priority", "locale": loc_code, "width": w, "fig": info["fig"]})
                        if info["line"] and (info["line"]["lazy"] != "lazy" or info["line"]["prio"] == "high"):
                            issues.append({"kind": "lineart-priority", "locale": loc_code, "width": w, "line": info["line"]})
                        want_wuyue = 2
                        if info["choices"] != 3 or info["slides"] != 3 or info["featCols"] != 6 or info["wuyueCols"] != want_wuyue or info["chapters"] != ["01", "02", "03", "04"]:
                            issues.append({"kind": "structure", "locale": loc_code, "width": w, "choices": info["choices"], "slides": info["slides"], "featCols": info["featCols"], "wuyue": info["wuyueCols"], "chapters": info["chapters"]})
                        if not info["firefly"] or info["firefly"]["disp"] == "none":
                            issues.append({"kind": "firefly-missing", "locale": loc_code, "width": w, "firefly": info["firefly"]})
                        # DPR1 下 hero 传输体积：要求 ≤160KB
                        hb = sum(x["bytes"] for x in info["heroRes"])
                        if w <= 390 and hb > 160000:
                            issues.append({"kind": "hero-bytes", "locale": loc_code, "width": w, "bytes": hb})
                        pg.close()
                        ctx.close()

            # ---------- 2) 关键区块截图（zh-CN / en 桌面 + zh-CN 移动） ----------
            for loc_code, pref, pw_loc, w, h in (("zh-CN", "", "zh-CN", 1440, 900), ("en", "en/", "en-US", 1440, 900), ("zh-CN", "", "zh-CN", 390, 844)):
                ctx = new_ctx(b, loc_code, (w, h), pw_loc, mobile=(w == 390))
                pg = ctx.new_page()
                pg.goto(base + pref + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(400)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(200)
                for sec in ("choices", "featured", "folio", "videos", "projects", "articles"):
                    if not pg.locator("#" + sec).count():
                        continue
                    pg.evaluate("(s)=>{const e=document.getElementById(s); window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 64);}", sec)
                    pg.wait_for_timeout(1100)
                    shot(pg, "section.%s.%d.%s.jpg" % (loc_code, w, sec))
                pg.close()
                ctx.close()

            # ---------- 3) 精选：展开、筛选、排序实时联动、更多按钮 ----------
            ctx = new_ctx(b, "zh-CN")
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(500)
            if pg.locator("#ask-bgm.open").count():
                pg.click("#ask-bgm-no")
                pg.wait_for_timeout(200)
            def mini_first():
                return pg.evaluate("""() => { const c = document.querySelector('.feat-col');
                    const m = c ? c.querySelector('.mini') : null; return {title: m ? (m.querySelector('.mini-title')||{}).textContent : '', count: c ? c.querySelectorAll('.mini').length : 0}; }""")
            try:
                feat0 = pg.evaluate("""() => { const cols=[...document.querySelectorAll('.feat-col')];
                    const lists=[...document.querySelectorAll('.feat-col .mini-list.scroll')];
                    const v = lists[0];
                    return {cols: cols.length,
                      wuyue: document.querySelectorAll('.feat-col.is-wuyue').length,
                      colCounts: cols.map(c => c.querySelectorAll('.mini').length),
                      scrollLists: lists.length, clientH: v ? v.clientHeight : 0, scrollH: v ? v.scrollHeight : 0,
                      maxH: v ? v.style.maxHeight : ''}; }""")
                checks.append({"kind": "featured-initial", "data": feat0})
                if feat0["cols"] != 6 or feat0["wuyue"] != 2 or feat0["colCounts"][0] != 30 or feat0["colCounts"][1] != 30:
                    issues.append({"kind": "featured-counts", "data": feat0})
                if feat0["scrollH"] <= feat0["clientH"]:
                    issues.append({"kind": "featured-not-collapsed", "data": feat0})
                # 展开按钮
                pg.evaluate("document.querySelector('#featured').scrollIntoView({block:'start'})")
                pg.wait_for_timeout(300)
                btn = pg.locator("[data-pull-btn]").first
                btn.click()
                pg.wait_for_timeout(300)
                exp = pg.evaluate("""() => { const v=document.querySelector('.feat-col .mini-list.scroll'); return {pulled: v.classList.contains('pulled'), styleH: v.style.maxHeight, clientH: v.clientHeight, scrollH: v.scrollHeight}; }""")
                checks.append({"kind": "featured-pull", "data": exp})
                if not exp["pulled"] or (exp["clientH"] + 2 < exp["scrollH"] and exp["scrollH"] > 0):
                    issues.append({"kind": "featured-pull-failed", "data": exp})
                # 排序联动：切到投稿时间，检查精选视频栏首项是否跟随变化
                before = mini_first()
                pg.locator('[data-sortbar="videos"] [data-set-mode="time"]').click()
                pg.wait_for_timeout(500)
                after = mini_first()
                top_grid = pg.evaluate("() => { const g=document.querySelector('[data-sortable=\"videos\"]'); const c=[...g.children].find(x=>!x.classList.contains('filtered-out')&&!x.classList.contains('year-mark')); return c ? c.getAttribute('data-title') : ''; }")
                feat_audio = pg.evaluate("""() => { const col=document.querySelectorAll('.feat-col')[1]; if(!col) return {n:0, song:0, qrm:0}; const ms=[...col.querySelectorAll('.mini')]; return {n:ms.length, song:ms.filter(m=>m.getAttribute('data-song')).length, qrm:ms.filter(m=>m.getAttribute('data-qrm')).length}; }""")
                checks.append({"kind": "featured-sort", "before": before, "after": after, "grid_top": top_grid, "feat_audio": feat_audio})
                if before["title"] == after["title"] or after["title"].find(top_grid[:12]) < 0 or after["count"] != 30:
                    issues.append({"kind": "featured-sort-failed", "before": before, "after": after, "grid_top": top_grid})
                if feat_audio["n"] != 30 or feat_audio["song"] != 30 or feat_audio["qrm"] != 30:
                    issues.append({"kind": "featured-audio-attrs", "data": feat_audio})
                # 首页音频卡片封面加载与关闭清理
                pg.locator('.feat-col').nth(1).locator('.mini[data-kind="audio"]').first.click()
                pg.wait_for_timeout(1200)
                dk_art = pg.evaluate("""() => { const im=document.getElementById('dk-art'); return {open:document.getElementById('dock').classList.contains('open'), nw:im?im.naturalWidth:0, src:im?(im.getAttribute('src')||''):''}; }""")
                checks.append({"kind": "home-audio-cover-open", "data": dk_art})
                if not dk_art["open"] or dk_art["nw"] <= 0:
                    issues.append({"kind": "home-audio-cover-missing", "data": dk_art})
                if pg.locator("#dk-close").count():
                    pg.click("#dk-close")
                    pg.wait_for_timeout(400)
                dk_clr = pg.evaluate("() => { const im=document.getElementById('dk-art'); return im ? (im.getAttribute('src') || '') : ''; }")
                checks.append({"kind": "home-audio-cover-clear", "src": dk_clr})
                if dk_clr != "":
                    issues.append({"kind": "home-audio-cover-not-cleared", "src": dk_clr})
                # 筛选年份 2023，检查空态/折叠与精选联动
                pg.locator('#videos .chip-btn[data-value="2023"]').click()
                pg.wait_for_timeout(400)
                filt = pg.evaluate("""() => { const g=document.querySelector('[data-sortable="videos"]'); return {visible: [...g.children].filter(c=>!c.classList.contains('is-hidden')).length, year: document.querySelector('#videos .chip-btn.on') ? document.querySelector('#videos .chip-btn.on').textContent : ''}; }""")
                checks.append({"kind": "filter-2023", "data": filt})
                if filt["visible"] <= 0:
                    issues.append({"kind": "filter-empty-unexpected", "data": filt})
                pg.locator('#videos .chip-btn[data-value=""]').click()
                pg.wait_for_timeout(300)
                # 更多按钮
                more = pg.locator("#videos [data-more-btn]")
                if more.count():
                    before_n = pg.evaluate("() => [...document.querySelector('[data-sortable=\"videos\"]').children].filter(c=>!c.classList.contains('is-hidden')).length")
                    more.click()
                    pg.wait_for_timeout(500)
                    after_n = pg.evaluate("() => [...document.querySelector('[data-sortable=\"videos\"]').children].filter(c=>!c.classList.contains('is-hidden')).length")
                    checks.append({"kind": "more", "before": before_n, "after": after_n})
                    if after_n <= before_n:
                        issues.append({"kind": "more-failed", "before": before_n, "after": after_n})
                else:
                    issues.append({"kind": "more-missing"})
            except Exception as exc:
                issues.append({"kind": "featured-exc", "error": str(exc)})

            # ---------- 4) Folio：按钮 / Tab / 键盘 / 触摸滑动 / 点击播放 / 自动轮播 / 减动效 ----------
            # 独立新页面并先 hover 暂停自动轮播，避免前面精选测试耗时导致 6s 定时器抢跑
            pg.close()
            ctx.close()
            ctx = new_ctx(b, "zh-CN")
            pg = ctx.new_page()
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(450)
            if pg.locator("#ask-bgm.open").count():
                pg.click("#ask-bgm-no")
                pg.wait_for_timeout(200)
            try:
                pg.evaluate("document.getElementById('folio').scrollIntoView({block:'center'})")
                pg.wait_for_timeout(250)
                pg.hover("[data-folio-title]")
                pg.wait_for_timeout(200)
                f0 = pg.evaluate("""() => { const r=document.querySelector('[data-folio]'); const a=r.querySelector('.folio-slide.is-active');
                    const pill=r.querySelector('.folio-pill'), tab=r.querySelector('.folio-tab.is-active');
                    const pr=pill.getBoundingClientRect(), tr=tab.getBoundingClientRect();
                    return {num:r.querySelector('[data-folio-num]').textContent, title:r.querySelector('[data-folio-title]').textContent,
                      active:[...r.querySelectorAll('[data-folio-slide]')].indexOf(a), tab:[...r.querySelectorAll('.folio-tab')].indexOf(tab),
                      pillDx: Math.abs(pr.left-tr.left), pillDw: Math.abs(pr.width-tr.width) }; }""")
                checks.append({"kind": "folio-initial", "data": f0})
                if f0["num"] != "01" or f0["active"] != 0 or f0["tab"] != 0 or f0["pillDx"] > 2 or f0["pillDw"] > 2:
                    issues.append({"kind": "folio-initial-failed", "data": f0})
                shot(pg, "interact.folio.initial.jpg")
                pg.click("[data-folio-next]")
                pg.wait_for_timeout(350)
                f1 = pg.evaluate("""() => ({num:document.querySelector('[data-folio-num]').textContent, title:document.querySelector('[data-folio-title]').textContent, active:[...document.querySelectorAll('[data-folio-slide]')].indexOf(document.querySelector('.folio-slide.is-active')), hidden: document.querySelector('[data-folio-slide].is-active').getAttribute('aria-hidden')})""")
                checks.append({"kind": "folio-next", "data": f1})
                if f1["num"] != "02" or f1["active"] != 1 or f1["hidden"] != "false":
                    issues.append({"kind": "folio-next-failed", "data": f1})
                pg.click("[data-folio-prev]"); pg.wait_for_timeout(300)
                pg.click("[data-folio-go='2']"); pg.wait_for_timeout(300)
                f2 = pg.evaluate("() => document.querySelector('[data-folio-num]').textContent")
                if f2 != "03":
                    issues.append({"kind": "folio-tab-failed", "got": f2})
                # 键盘 ArrowRight 应从 03 回到 01，Tab 状态同步
                pg.locator("[data-folio-go='2']").focus()
                pg.keyboard.press("ArrowRight")
                pg.wait_for_timeout(300)
                f3 = pg.evaluate("""() => ({num:document.querySelector('[data-folio-num]').textContent,
                    sel:document.querySelector('.folio-tab.is-active').getAttribute('aria-selected'),
                    focusTab:[...document.querySelectorAll('.folio-tab')].indexOf(document.activeElement)})""")
                checks.append({"kind": "folio-keyboard", "data": f3})
                if f3["num"] != "01" or f3["sel"] != "true":
                    issues.append({"kind": "folio-keyboard-failed", "data": f3})
                # 触摸滑动（向左滑 → 下一则）
                sw = pg.evaluate("""() => {
                    const stage = document.querySelector('[data-folio-stage]');
                    const ts = new Event('touchstart', {bubbles:true});
                    ts.touches = [{clientX: 600, clientY: 400}]; stage.dispatchEvent(ts);
                    const te = new Event('touchend', {bubbles:true});
                    te.changedTouches = [{clientX: 420, clientY: 405}]; stage.dispatchEvent(te);
                    return true;
                }""")
                pg.wait_for_timeout(400)
                f4 = pg.evaluate("() => document.querySelector('[data-folio-num]').textContent")
                checks.append({"kind": "folio-swipe", "after": f4})
                if f4 != "02":
                    issues.append({"kind": "folio-swipe-failed", "after": f4})
                # 点击当前幻灯片 → 原有 [data-play] 委托：
                # 视频进 #modal；音频在 Batch 4 起走底部 Dock（不再进中央弹窗）
                kind_now = pg.get_attribute(".folio-slide.is-active", "data-kind") or ""
                pg.click(".folio-slide.is-active")
                pg.wait_for_timeout(1200)
                if kind_now == "audio":
                    dock_open = pg.evaluate("() => document.getElementById('dock').classList.contains('open')")
                    modal_open = pg.evaluate("() => document.getElementById('modal').classList.contains('open')")
                    checks.append({"kind": "folio-open-dock", "open": dock_open, "modal": modal_open})
                    if not dock_open or modal_open:
                        issues.append({"kind": "folio-dock-failed", "kind_slide": kind_now})
                    if pg.locator("#dk-close").count():
                        pg.click("#dk-close")
                    pg.wait_for_timeout(400)
                else:
                    modal_open = pg.evaluate("() => document.getElementById('modal').classList.contains('open')")
                    checks.append({"kind": "folio-open-modal", "open": modal_open})
                    if not modal_open:
                        issues.append({"kind": "folio-modal-failed"})
                    pg.keyboard.press("Escape")
                    pg.wait_for_timeout(350)
                    if pg.evaluate("() => document.getElementById('modal').classList.contains('open')"):
                        issues.append({"kind": "folio-modal-close-failed"})
            except Exception as exc:
                issues.append({"kind": "folio-exc", "error": str(exc)})
            if errs:
                real = [e for e in errs if "net::ERR" not in e and "Failed to load resource" not in e]
                if real:
                    issues.append({"kind": "featured-errors", "errors": real[:3]})
            pg.close()
            ctx.close()

            # ---------- 5) Folio 自动轮播 与 减动效暂停 ----------
            for reduced, expect_change in ((None, True), ("reduce", False)):
                ctx = new_ctx(b, "zh-CN", reduced=reduced)
                pg = ctx.new_page()
                pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(500)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no"); pg.wait_for_timeout(200)
                pg.evaluate("window.scrollTo(0,0); document.body.focus && document.body.focus();")
                before = pg.evaluate("() => document.querySelector('[data-folio-num]').textContent")
                pg.wait_for_timeout(6600)
                after = pg.evaluate("() => document.querySelector('[data-folio-num]').textContent")
                changed = before != after
                checks.append({"kind": "folio-auto", "reduced": reduced, "before": before, "after": after, "changed": changed})
                if changed != expect_change:
                    issues.append({"kind": "folio-auto-failed", "reduced": reduced, "before": before, "after": after})
                if reduced == "reduce":
                    ff_disp = pg.evaluate("() => { const el = document.getElementById('hero-fireflies'); return el ? getComputedStyle(el).display : 'missing'; }")
                    checks.append({"kind": "firefly-reduced-hidden", "disp": ff_disp})
                    if ff_disp != "none":
                        issues.append({"kind": "firefly-not-hidden-reduced", "disp": ff_disp})
                pg.close()
                ctx.close()
            b.close()

        report = {"out": out, "shots": len(shots), "issues": issues, "checks": checks}
        rp = os.path.join(out, "home_report.json")
        with open(rp, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("截图 %d 张；问题 %d 项 -> %s" % (len(shots), len(issues), rp))
        for it in issues[:25]:
            print(" !", json.dumps(it, ensure_ascii=False)[:320])
        return 0 if not issues else 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
