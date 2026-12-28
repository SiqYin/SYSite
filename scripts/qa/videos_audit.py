#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 5 视频页 + 视频弹窗审计。

用法（仓库根目录）：
  python scripts/qa/videos_audit.py --out D:\\...\\截图\\batch5\\videos

覆盖：
1) 四语 × 320/390/768/1024/1440：视频页无横向溢出、无脚本报错、结构（101 卡 / 2 系列 / 单行筛选 / 置顶徽标）；
2) 系列 spotlight 联动筛选、年份+合集组合计数、空态、展开更多 24→36、排序 + FLIP、时间轴年份分隔；
3) 视频弹窗：iframe 懒挂载、参数保持（hideCoverInfo/danmaku/high_quality/autoplay）、焦点入关闭按钮、
   Tab 焦点循环、分享卡层级、外链、关闭/Esc/遮罩后 iframe 立即卸载并回焦；
4) 移动端：底部详情 sheet、320/390 无溢出、横屏可滚动；缺失 embed 的 noEmbed 提示；
5) 置顶徽标在 1 套与模拟 3 套下的边界与溢出。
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
    ap.add_argument("--port", type=int, default=8786)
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

    def new_ctx(b, w, h, loc_code, pw_loc, mobile=False):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, device_scale_factor=1, locale=pw_loc)
        ctx.add_init_script("try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');"
                            "sessionStorage.setItem('sys-bgm-asked','no');localStorage.setItem('sys-bgm-asked','no');}catch(e){}" % loc_code)
        return ctx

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
            # 外域 iframe（B 站官方播放器）自己的控制台报错不算本站脚本错误
            if u and "127.0.0.1" not in u:
                return
            errs.append("console:" + txt)

        pg.on("console", on_c)

    def shot(pg, name, full=False):
        path = os.path.join(out, name + ".jpg")
        pg.screenshot(path=path, full_page=full, type="jpeg", quality=78)
        shots.append(path)

    def check(name, cond, detail="", locale=""):
        checks.append({"check": name, "pass": bool(cond), "detail": str(detail)[:320], "locale": locale})
        if not cond:
            issues.append({"kind": "check", "check": name, "detail": str(detail)[:320], "locale": locale})

    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        base = "http://127.0.0.1:%d/" % args.port
        with sync_playwright() as p:
            b = p.chromium.launch(**launch)

            # ---------- 1) 四语 × 5 宽度矩阵 ----------
            if not args.skip_matrix:
                for loc_code, pref, pw_loc in LOCALES:
                    for w, h in WIDTHS:
                        ctx = new_ctx(b, w, h, loc_code, pw_loc, mobile=(w <= 430))
                        pg = ctx.new_page()
                        errs = []
                        attach(pg, errs)
                        try:
                            pg.goto(base + pref + "videos.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(300)
                            info = pg.evaluate("""() => {
                              const rows = [...document.querySelectorAll('.videos-filters .filter-row')];
                              const pin = document.querySelector('.vcard.is-pinned');
                              const pc = pin ? pin.querySelector('.vcard-cover').getBoundingClientRect() : null;
                              const pb = pin ? pin.querySelector('.vcard-pin').getBoundingClientRect() : null;
                              return {
                                sw: document.documentElement.scrollWidth, w: innerWidth,
                                cards: document.querySelectorAll('.vcard').length,
                                visible: document.querySelectorAll('.vcard:not(.is-hidden)').length,
                                series: document.querySelectorAll('.series-card').length,
                                pinned: document.querySelectorAll('.vcard.is-pinned').length,
                                pinText: pin ? pin.querySelector('.vcard-pin').textContent : '',
                                pinInside: !!(pc && pb && pb.left >= pc.left - 1 && pb.right <= pc.right + 1 && pb.top >= pc.top - 1),
                                filters: rows.length,
                                rowLines: rows.map(r => r.clientHeight),
                                segs: document.querySelectorAll('.videos-page .seg').length,
                                title: (document.querySelector('.videos-title') || {}).textContent || '',
                                count: (document.getElementById('videos-count') || {}).textContent || '',
                                more: !!document.querySelector('[data-more-btn]')
                              };
                            }""")
                            if info["sw"] > w + 1 or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "overflow": info["sw"] > w + 1,
                                               "sw": info["sw"], "errors": errs[:3]})
                            if info["cards"] != 101 or info["series"] != 2 or info["filters"] != 2 or not info["more"]:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "info": info})
                            if any(hh > 46 for hh in info["rowLines"]):
                                issues.append({"kind": "filter-multiline", "locale": loc_code, "w": w, "rows": info["rowLines"]})
                            if info["pinned"] != 1 or not info["pinInside"]:
                                issues.append({"kind": "pinned", "locale": loc_code, "w": w, "info": info})
                            if info["sw"] <= w + 1:
                                shot(pg, "videos.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.videos-tools').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(250)
                                shot(pg, "videos.%s.1440.grid" % loc_code)
                            if w == 390 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.grid.vgrid').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(250)
                                shot(pg, "videos.%s.390.grid" % loc_code)
                        except Exception as exc:
                            issues.append({"kind": "matrix-exc", "locale": loc_code, "w": w, "err": str(exc)[:200]})
                        finally:
                            pg.close()
                            ctx.close()
                checks.append({"check": "matrix-4locales-5widths", "pass": not any(i["kind"] in ("matrix", "structure", "filter-multiline", "matrix-exc", "pinned") for i in issues)})

            # ---------- 2) 桌面交互（zh-CN） ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "videos.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)

            def snap():
                return pg.evaluate("""() => {
                  const rows = {}; document.querySelectorAll('.videos-filters .filter-row').forEach(r => {
                    const on = r.querySelector('.chip-btn.on'); rows[r.getAttribute('data-filter')] = on ? on.getAttribute('data-value') : '';
                  });
                  return {
                    filters: rows, count: document.getElementById('videos-count').textContent,
                    out: document.querySelectorAll('.vcard.filtered-out').length,
                    hidden: document.querySelectorAll('.vcard.is-hidden').length,
                    visible: document.querySelectorAll('.vcard:not(.is-hidden)').length,
                    empty: !document.querySelector('[data-empty-for="videos"]').classList.contains('is-hidden'),
                    first: (document.querySelector('.vcard:not(.is-hidden)') || {}).getAttribute ? document.querySelector('.vcard:not(.is-hidden)').getAttribute('data-title') : '',
                    pressed: [...document.querySelectorAll('.series-card')].map(c => c.getAttribute('data-series-filter') + ':' + c.getAttribute('aria-pressed')),
                    marks: document.querySelectorAll('#videos .grid .year-mark').length
                  };
                }""")

            # 系列 spotlight 联动
            pg.locator('.series-card[data-series-filter="吴越春秋"]').click()
            pg.wait_for_timeout(600)
            s1 = snap()
            check("series-filter-wuyue", s1["filters"]["coll"] == "吴越春秋" and s1["count"].startswith("26 / 101")
                  and s1["out"] == 75 and s1["visible"] == 24 and "吴越春秋:true" in s1["pressed"], s1)
            pg.locator('.series-card[data-series-filter="日月长明"]').click()
            pg.wait_for_timeout(500)
            s2 = snap()
            check("series-filter-riyue", s2["filters"]["coll"] == "日月长明" and s2["count"].startswith("2 / 101")
                  and s2["out"] == 99 and s2["visible"] == 2 and "日月长明:true" in s2["pressed"], s2)
            pg.locator('.videos-filters .filter-row[data-filter="coll"] .chip-btn[data-value=""]').click()
            pg.wait_for_timeout(400)
            s3 = snap()
            check("series-filter-reset", s3["filters"]["coll"] == "" and s3["count"].startswith("101 / 101") and s3["out"] == 0, s3)

            # 年份 + 合集组合计数（2023 + 吴越春秋 = 10）
            pg.locator('.videos-filters .filter-row[data-filter="year"] .chip-btn[data-value="2023"]').click()
            pg.wait_for_timeout(300)
            pg.locator('.videos-filters .filter-row[data-filter="coll"] .chip-btn[data-value="吴越春秋"]').click()
            pg.wait_for_timeout(400)
            s4 = snap()
            check("combo-count-2023-wuyue", s4["count"].startswith("10 / 101") and s4["out"] == 91 and s4["visible"] == 10
                  and s4["filters"]["year"] == "2023" and s4["filters"]["coll"] == "吴越春秋", s4)
            shot(pg, "interact.filtered")

            # 空态：2021 + 日月长明 = 0
            pg.locator('.videos-filters .filter-row[data-filter="coll"] .chip-btn[data-value="日月长明"]').click()
            pg.wait_for_timeout(250)
            pg.locator('.videos-filters .filter-row[data-filter="year"] .chip-btn[data-value="2021"]').click()
            pg.wait_for_timeout(400)
            s5 = snap()
            more_disabled = pg.evaluate("document.querySelector('[data-more-btn]').disabled")
            check("empty-state", s5["count"].startswith("0 / 101") and s5["visible"] == 0 and s5["empty"] and more_disabled, {"snap": s5, "moreDisabled": more_disabled})
            shot(pg, "interact.empty")
            # 复位
            pg.locator('.videos-filters .filter-row[data-filter="coll"] .chip-btn[data-value=""]').click()
            pg.wait_for_timeout(200)
            pg.locator('.videos-filters .filter-row[data-filter="year"] .chip-btn[data-value=""]').click()
            pg.wait_for_timeout(350)
            s6 = snap()
            check("filter-reset-all", s6["count"].startswith("101 / 101") and s6["out"] == 0 and not s6["empty"], s6)

            # 展开更多 24 → 36
            pg.locator("[data-more-btn]").click()
            pg.wait_for_timeout(650)
            more1 = pg.evaluate("document.querySelectorAll('.vcard:not(.is-hidden)').length")
            check("more-reveal-36", more1 == 36, more1)
            shot(pg, "interact.revealed")

            # 排序：时间 + 方向（FLIP / 顺序变化）
            first_heat = snap()["first"]
            pg.locator('.videos-toolbar .seg-btn[data-set-mode="time"]').click()
            pg.wait_for_timeout(650)
            s7 = snap()
            check("sort-time", s7["first"] != first_heat, {"before": first_heat, "after": s7["first"]})
            dir_label = pg.locator('.videos-toolbar .dir-btn [data-dir-label]').text_content()
            pg.locator('.videos-toolbar .dir-btn').click()
            pg.wait_for_timeout(650)
            dir_label2 = pg.locator('.videos-toolbar .dir-btn [data-dir-label]').text_content()
            s8 = snap()
            check("sort-dir-toggle", "倒序" in dir_label and "正序" in dir_label2 and s8["first"] != s7["first"], {"d1": dir_label, "d2": dir_label2})
            pg.locator('.videos-toolbar .seg-btn[data-set-mode="heat"]').click()
            pg.wait_for_timeout(500)
            pg.locator('.videos-toolbar .dir-btn').click()
            pg.wait_for_timeout(500)

            # 视图：时间轴
            pg.locator('.videos-toolbar .view-switch .seg-btn[data-set-view="timeline"]').click()
            pg.wait_for_timeout(450)
            s9 = snap()
            tl_class = pg.evaluate("document.querySelector('.grid.vgrid').classList.contains('timeline')")
            mark_txt = pg.evaluate("[...document.querySelectorAll('.grid.vgrid .year-mark .ym-num')].map(e => e.textContent)")
            sort_now = pg.evaluate("document.querySelector('[data-sortbar=\"videos\"]').getAttribute('data-mode')")
            check("view-timeline-marks", len(mark_txt) >= 2 and len(mark_txt) == len(set(mark_txt)) and tl_class and sort_now == "time",
                  {"marks": mark_txt, "class": tl_class, "sort": sort_now})
            pg.locator('.grid.vgrid .year-mark').first.scroll_into_view_if_needed()
            pg.wait_for_timeout(250)
            shot(pg, "interact.timeline")
            pg.locator('.videos-toolbar .view-switch .seg-btn[data-set-view="grid"]').click()
            pg.wait_for_timeout(350)
            s10 = snap()
            check("view-grid-back", s10["marks"] == 0, s10["marks"])

            # 置顶 3 套模拟：给前 3 张卡片补置顶徽标，检查不溢出、不越出封面
            pin3 = pg.evaluate("""() => {
              const cards = [...document.querySelectorAll('.vcard:not(.is-hidden)')].slice(0, 3);
              cards.forEach(c => {
                let b = c.querySelector('.vcard-badges');
                if (!b) { b = document.createElement('span'); b.className = 'vcard-badges'; c.querySelector('.vcard-cover').appendChild(b); }
                if (!b.querySelector('.vcard-pin')) { const s=document.createElement('span'); s.className='vcard-pin'; s.textContent='置顶'; b.insertBefore(s, b.firstChild); }
              });
              const ok = cards.every(c => {
                const cr = c.querySelector('.vcard-cover').getBoundingClientRect();
                return [...c.querySelectorAll('.vcard-badges > span')].every(x => { const r=x.getBoundingClientRect(); return r.left >= cr.left-1 && r.right <= cr.right+1 && r.top >= cr.top-1; });
              });
              return { ok, sw: document.documentElement.scrollWidth, pins: document.querySelectorAll('.vcard-pin').length };
            }""")
            check("pinned-three-fit", pin3["ok"] and pin3["sw"] <= 1441 and pin3["pins"] >= 3, pin3)

            # ---------- 3) 弹窗交互 ----------
            pg.reload(wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)
            pg.locator(".vcard:not(.is-hidden)").first.hover()
            pg.wait_for_timeout(450)
            shot(pg, "interact.hover")
            first = pg.locator(".vcard:not(.is-hidden)").first
            first_title = first.get_attribute("data-title")
            first_src = first.get_attribute("data-source")
            first.click()
            pg.wait_for_timeout(1000)
            m1 = pg.evaluate("""() => {
              const m = document.getElementById('modal'), ifr = m.querySelector('#m-stage iframe'), d = m.querySelector('.modal').getBoundingClientRect();
              return { open: m.classList.contains('open'), focus: document.activeElement.className,
                title: document.getElementById('m-title').textContent, meta: document.getElementById('m-meta').textContent,
                kicker: (m.querySelector('.modal-kicker') || {}).textContent || '',
                iframes: m.querySelectorAll('#m-stage iframe').length, src: ifr ? ifr.src : '',
                poster: !!m.querySelector('.vstage-poster'), loading: !!m.querySelector('.vstage-load'),
                link: (m.querySelector('.pill-link.primary') || {}).href || '', linkTarget: (m.querySelector('.pill-link.primary') || {}).target || '',
                shareBtn: !!document.getElementById('btn-share'),
                rect: { t: Math.round(d.top), b: Math.round(d.bottom), l: Math.round(d.left), r: Math.round(d.right) },
                vh: innerHeight, vw: innerWidth, sw: document.documentElement.scrollWidth };
            }""")
            params_ok = all(x in m1["src"] for x in ("player.bilibili.com", "hideCoverInfo=1", "danmaku=0", "high_quality=1", "autoplay=0"))
            check("modal-open-iframe", m1["open"] and m1["iframes"] == 1 and params_ok and m1["poster"] and m1["loading"]
                  and m1["title"] == first_title and m1["kicker"] != "" and m1["link"] == first_src and m1["linkTarget"] == "_blank"
                  and m1["focus"] == "modal-close" and m1["sw"] <= 1441, m1)
            check("modal-centered-desktop", abs(m1["rect"]["l"] + m1["rect"]["r"] - m1["vw"]) <= 3 and m1["rect"]["t"] < m1["rect"]["b"] and m1["rect"]["t"] > 10, m1["rect"])
            shot(pg, "interact.modal")

            # 焦点循环
            inside = True
            for _ in range(6):
                pg.keyboard.press("Tab")
                inside = inside and pg.evaluate("document.getElementById('modal').contains(document.activeElement)")
            pg.keyboard.press("Shift+Tab")
            inside = inside and pg.evaluate("document.getElementById('modal').contains(document.activeElement)")
            check("modal-focus-trap", inside, inside)

            # 分享卡（层级高于弹窗）
            pg.locator("#btn-share").click()
            pg.wait_for_timeout(1800)
            sh = pg.evaluate("""() => { const sm=document.getElementById('share-modal'); const m=document.getElementById('modal'); return {open:sm.classList.contains('open'), zi:+getComputedStyle(sm).zIndex, mzi:+getComputedStyle(m).zIndex, img:(document.getElementById('share-img')||{}).src ? document.getElementById('share-img').src.length : 0, modalStill:m.classList.contains('open')}; }""")
            check("modal-share", sh["open"] and sh["img"] > 100 and sh["zi"] >= sh["mzi"] and sh["modalStill"], sh)
            shot(pg, "interact.modal-share")
            pg.locator("#share-x").click()
            pg.wait_for_timeout(300)

            # 关闭按钮：iframe 立即卸载 + 焦点归还
            pg.locator(".modal-close").click()
            pg.wait_for_timeout(120)
            c1 = pg.evaluate("({open:document.getElementById('modal').classList.contains('open'), iframes:document.querySelectorAll('#m-stage iframe').length, focus:document.activeElement.className, html:document.getElementById('m-stage').innerHTML.length})")
            check("modal-close-unmount", (not c1["open"]) and c1["iframes"] == 0 and c1["html"] == 0 and "vcard" in c1["focus"], c1)

            # Esc 关闭
            pg.locator(".vcard:not(.is-hidden)").nth(1).click()
            pg.wait_for_timeout(500)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(120)
            c2 = pg.evaluate("({open:document.getElementById('modal').classList.contains('open'), iframes:document.querySelectorAll('#m-stage iframe').length, focus:document.activeElement.className})")
            check("modal-escape-unmount", (not c2["open"]) and c2["iframes"] == 0 and "vcard" in c2["focus"], c2)

            # 遮罩点击关闭
            pg.locator(".vcard:not(.is-hidden)").nth(2).click()
            pg.wait_for_timeout(500)
            pg.mouse.click(12, 12)
            pg.wait_for_timeout(150)
            c3 = pg.evaluate("({open:document.getElementById('modal').classList.contains('open'), iframes:document.querySelectorAll('#m-stage iframe').length})")
            check("modal-mask-close", (not c3["open"]) and c3["iframes"] == 0, c3)

            # 缺失 embed 的 noEmbed 提示
            noemb = pg.evaluate("""() => { const c=document.querySelector('.vcard:not(.is-hidden)'); c.setAttribute('data-embed',''); c.click(); return true; }""")
            pg.wait_for_timeout(450)
            ne = pg.evaluate("({text:document.querySelector('#m-stage .loading-note') ? document.querySelector('#m-stage .loading-note').textContent : '', iframes:document.querySelectorAll('#m-stage iframe').length})")
            check("modal-noembed", len(ne["text"]) > 4 and ne["iframes"] == 0, ne)
            pg.locator(".modal-close").click(); pg.wait_for_timeout(250)

            checks.append({"check": "desktop-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # ---------- 4) 移动端弹窗 ----------
            for loc_code, pref, pw_loc in (("zh-CN", "", "zh-CN"), ("en", "en/", "en-US")):
                ctx = new_ctx(b, 390, 844, loc_code, pw_loc, mobile=True)
                pg = ctx.new_page()
                errs = []
                attach(pg, errs)
                pg.goto(base + pref + "videos.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(350)
                pg.locator(".vcard:not(.is-hidden)").first.click()
                pg.wait_for_timeout(900)
                mm = pg.evaluate("""() => { const m=document.getElementById('modal'); const d=m.querySelector('.modal'); const r=d.getBoundingClientRect(); const cb=m.querySelector('.modal-close').getBoundingClientRect(); const ft=m.querySelector('.modal-foot').getBoundingClientRect(); return {open:m.classList.contains('open'), iframes:m.querySelectorAll('iframe').length, sheet: Math.round(r.width)===innerWidth && Math.abs(r.bottom-innerHeight)<=1 && r.top>40, closeSize: Math.round(cb.width)>=40, footVisible: ft.top < innerHeight, scrollable: d.scrollHeight >= d.clientHeight, sw:document.documentElement.scrollWidth, focused:document.activeElement.className}; }""")
                check("mobile-sheet", mm["open"] and mm["iframes"] == 1 and mm["sheet"] and mm["closeSize"] and mm["footVisible"] and mm["sw"] <= 391, mm, loc_code)
                shot(pg, "mobile.%s.modal" % loc_code)
                pg.locator(".modal-close").click()
                pg.wait_for_timeout(150)
                cc = pg.evaluate("({open:document.getElementById('modal').classList.contains('open'), iframes:document.querySelectorAll('#m-stage iframe').length})")
                check("mobile-modal-close", (not cc["open"]) and cc["iframes"] == 0, cc, loc_code)
                ctx.close()

            # 横屏矮屏
            ctx = new_ctx(b, 844, 390, "zh-CN", "zh-CN", mobile=True)
            pg = ctx.new_page()
            attach(pg, [])
            pg.goto(base + "videos.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(300)
            pg.locator(".vcard:not(.is-hidden)").first.click()
            pg.wait_for_timeout(700)
            ls = pg.evaluate("""() => { const d=document.querySelector('#modal .modal'); const r=d.getBoundingClientRect(); return {open:document.getElementById('modal').classList.contains('open'), sw:document.documentElement.scrollWidth, scrollable: d.scrollHeight > d.clientHeight, h: Math.round(r.height), vh: innerHeight, closeIn: (()=>{const c=document.querySelector('.modal-close').getBoundingClientRect(); return c.top>=0 && c.right<=innerWidth;})()}; }""")
            check("landscape-modal", ls["open"] and ls["sw"] <= 845 and ls["closeIn"], ls)
            pg.screenshot(path=os.path.join(out, "mobile.landscape.modal.jpg"), type="jpeg", quality=78)
            shots.append(os.path.join(out, "mobile.landscape.modal.jpg"))
            ctx.close()

            b.close()
        report = {"checks": checks, "issues": issues, "shots": shots}
        with open(os.path.join(out, "videos_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("videos_audit：%d 项检查，%d 问题，%d 张截图 -> %s" % (len(checks), len(issues), len(shots), out))
        for c in checks:
            if not c["pass"]:
                print(" FAIL", c["check"], c.get("locale", ""), c.get("detail", ""))
        for it in issues[:20]:
            print(" !", it)
        return 0 if not issues else 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
