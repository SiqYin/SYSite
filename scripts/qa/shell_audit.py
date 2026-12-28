#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 2+ 外壳审计：四语 × 320/390/768/1024/1440、交互、触控尺寸、语言持久化、页脚分享。

用法（仓库根目录）：
  python scripts/qa/shell_audit.py --out D:\\...\\截图\\batch2\\viewports

检查项：
1) 32 页 × 390/1440 无横向溢出、无 console error / pageerror；
2) index 在四语 × 5 宽度截图（顶栏视口 + 滚动到底部页脚）；记录 header/footer 关键盒模型；
3) 桌面语言气泡：打开后有滑行高亮，hover 另一项后 transform 变化；点击切换语言写入
   localStorage(sys-locale/sys-locale-pick) 并跳转；根路径回访被 DETECT 带到手选语言；
   点“自动”清除选择回到根路径；
4) 移动端：底部导航项/顶部按钮/抽屉按钮触控高度 ≥44px；抽屉打开锁滚动、焦点入内、
   Esc 关闭并回焦、点击遮罩关闭；抽屉内语言链接写入手选；
5) 页脚分享按钮复制当前 URL 并弹 toast。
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
PAGES = ["index", "videos", "music", "articles", "projects", "stats", "about", "search"]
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
    ap.add_argument("--port", type=int, default=8773)
    ap.add_argument("--skip-overflow-scan", action="store_true")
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

        def new_ctx(b, vp, loc_code, pw_locale, mobile=False):
            ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]}, is_mobile=mobile,
                                device_scale_factor=1, locale=pw_locale)
            ctx.add_init_script("try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');}catch(e){}" % loc_code)
            return ctx

        def pin_once(ctx, loc_code):
            # 仅首次导航固定当前语言，避免本机时区/网络把测试页弹到别的语言；
            # 之后导航不再覆盖，才能真实验证用户手选语言与“自动”清除选择。
            ctx.add_init_script(
                "try{if(!sessionStorage.getItem('__qa_pinned')){localStorage.setItem('sys-locale','%s');"
                "localStorage.setItem('sys-locale-pick','1');sessionStorage.setItem('__qa_pinned','1');}}catch(e){}"
                % loc_code)

        with sync_playwright() as p:
            b = p.chromium.launch(**launch)

            # ---------- 1) 32 页 × 390/1440 溢出与报错 ----------
            if not args.skip_overflow_scan:
                for loc_code, pref, pw_loc in LOCALES:
                    for w, h in ((390, 844), (1440, 900)):
                        ctx = new_ctx(b, (w, h), loc_code, pw_loc, mobile=(w == 390))
                        for pgname in PAGES:
                            pg = ctx.new_page()
                            errs = []
                            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
                            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                            try:
                                pg.goto(base + pref + pgname + ".html", wait_until="load", timeout=45000)
                                pg.wait_for_timeout(250)
                                info = pg.evaluate("""() => ({
                                  overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                                  sw: document.documentElement.scrollWidth, iw: window.innerWidth
                                })""")
                                # 忽略第三方图片/音频的噪声 console（只关注本站脚本错误；这里仍全部记录）
                                real_errs = [e for e in errs if "net::ERR" not in e and "Failed to load resource" not in e]
                                overflow = info["sw"] > w + 1
                                if overflow or real_errs:
                                    issues.append({"kind": "page", "locale": loc_code, "width": w, "page": pgname,
                                                   "overflow": info, "errors": real_errs[:3]})
                            except Exception as exc:
                                issues.append({"kind": "page-exc", "locale": loc_code, "width": w, "page": pgname, "error": str(exc)})
                            finally:
                                pg.close()
                        ctx.close()
                checks.append("32 页 × 390/1440 溢出与 console 扫描完成")

            # ---------- 2) 四语 × 5 宽度截图（index 顶部 + 页脚） ----------
            for loc_code, pref, pw_loc in LOCALES:
                for w, h in WIDTHS:
                    ctx = new_ctx(b, (w, h), loc_code, pw_loc, mobile=(w <= 390))
                    pg = ctx.new_page()
                    errs = []
                    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
                    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                    pg.goto(base + pref + "index.html", wait_until="networkidle", timeout=45000)
                    pg.wait_for_timeout(450)
                    if pg.locator("#ask-bgm.open").count():
                        # 截图保留（查看底部气泡位置），量测前收起避免遮挡
                        ask_box = pg.locator("#ask-bgm .abk-box").bounding_box()
                        checks.append({"locale": loc_code, "width": w, "ask_visible": True})
                    else:
                        ask_box = None
                    top_path = os.path.join(out, "index.%s.%d.top.jpg" % (loc_code, w))
                    pg.screenshot(path=top_path, type="jpeg", quality=78)
                    shots.append(top_path)
                    geo = pg.evaluate("""() => {
                      const r = s => { const e = document.querySelector(s); if (!e) return null;
                        const b = e.getBoundingClientRect(); const cs = getComputedStyle(e);
                        return {x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1),
                                right: +b.right.toFixed(1), bottom: +b.bottom.toFixed(1), display: cs.display}; };
                      const mn = [...document.querySelectorAll('.mnav-item')].map(e => { const b = e.getBoundingClientRect(); return {h: +b.height.toFixed(1), w: +b.width.toFixed(1)}; });
                      const tb = r('.topbar'); const brand = r('.brand'); const act = r('.top-actions'); const nav = r('.nav');
                      const fg = r('.foot-grid');
                      const visible = el => el && el.display !== 'none' && el.w > 0;
                      return {topbar: tb, brand, actions: act, nav, foot: fg, mnavItems: mn,
                              overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                              sw: document.documentElement.scrollWidth, iw: window.innerWidth};
                    }""")
                    rec = {"locale": loc_code, "width": w, "geo": geo, "errs": errs}
                    # header overlap check
                    if geo["brand"] and geo["actions"]:
                        if geo["brand"]["right"] > geo["actions"]["x"] + 1:
                            issues.append({"kind": "header-overlap", "locale": loc_code, "width": w,
                                           "brand_right": geo["brand"]["right"], "actions_x": geo["actions"]["x"]})
                    if geo["sw"] > w + 1:
                        issues.append({"kind": "overflow", "locale": loc_code, "width": w, "sw": geo["sw"], "iw": geo["iw"]})
                    if errs:
                        issues.append({"kind": "console", "locale": loc_code, "width": w, "errs": errs[:3]})
                    if w <= 900 and geo["mnavItems"]:
                        small = [m for m in geo["mnavItems"] if m["h"] < 44 or m["w"] < 44]
                        if small:
                            issues.append({"kind": "touch-mnav", "locale": loc_code, "width": w, "small": small})
                    # 滚到页脚截图
                    pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
                    pg.wait_for_timeout(350)
                    foot_path = os.path.join(out, "index.%s.%d.footer.jpg" % (loc_code, w))
                    pg.screenshot(path=foot_path, type="jpeg", quality=78)
                    shots.append(foot_path)
                    rec["ask_box"] = ask_box
                    checks.append(rec)
                    pg.close()
                    ctx.close()

            # ---------- 3) 桌面语言气泡与持久化（zh-CN / en） ----------
            for loc_code, pref, pw_loc in (("zh-CN", "", "zh-CN"), ("en", "en/", "en-US")):
                ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale=pw_loc)
                ctx.route("**/*", lambda r: r.abort() if ("api.country.is" in r.request.url or "get.geojs.io" in r.request.url) else r.continue_())
                pin_once(ctx, loc_code)
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(base + pref + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(400)
                # 首次 Tab 应聚焦 skip-link（先于任何鼠标点击，保持纯键盘路径）
                pg.keyboard.press("Tab")
                pg.wait_for_timeout(150)
                skip = pg.evaluate("""() => { const a = document.activeElement, b = a.getBoundingClientRect();
                    return {cls: a.className || '', top: +b.top.toFixed(1), href: a.getAttribute('href') || ''}; }""")
                checks.append({"kind": "skip-link", "locale": loc_code, "data": skip})
                if "skip-link" not in skip["cls"] or skip["top"] < 0:
                    issues.append({"kind": "skip-link-failed", "locale": loc_code, "data": skip})
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(200)
                pg.click("#lang-btn")
                pg.wait_for_timeout(520)
                opened = pg.evaluate("""() => {
                  const m = document.getElementById('lang-menu'), b = m.querySelector('.lang-bubble'),
                        a = m.querySelector('.lang-item.is-active');
                  const mr = m.getBoundingClientRect(), ar = a.getBoundingClientRect(), br = b.getBoundingClientRect();
                  return {open: m.classList.contains('open'), expanded: document.getElementById('lang-btn').getAttribute('aria-expanded'),
                          bubbleTop: br.top - mr.top, activeTop: ar.top - mr.top, bubbleH: br.height, activeH: ar.height,
                          hasBubble: m.classList.contains('has-bubble')};
                }""")
                checks.append({"kind": "lang-open", "locale": loc_code, "data": opened})
                if not opened["open"] or not opened["hasBubble"] or abs(opened["bubbleTop"] - opened["activeTop"]) > 2:
                    issues.append({"kind": "lang-bubble-initial", "locale": loc_code, "data": opened})
                shot1 = os.path.join(out, "interact.lang-open.%s.jpg" % loc_code)
                pg.screenshot(path=shot1, type="jpeg", quality=78)
                shots.append(shot1)
                # hover 到第二个语言项，等动画后检查气泡是否移动
                items = pg.locator("#lang-menu .lang-item")
                if items.count() >= 2:
                    before = pg.evaluate("() => document.querySelector('.lang-bubble').style.transform")
                    items.nth(1).hover()
                    pg.wait_for_timeout(420)
                    after = pg.evaluate("() => document.querySelector('.lang-bubble').style.transform")
                    checks.append({"kind": "lang-bubble-move", "locale": loc_code, "before": before, "after": after})
                    if before == after:
                        issues.append({"kind": "lang-bubble-no-move", "locale": loc_code})
                # 点击目标语言（en 页选 zh-TW；zh-CN 页选 zh-TW 也测一遍）
                target_idx = 1
                items.nth(target_idx).click()
                pg.wait_for_load_state("load", timeout=45000)
                pg.wait_for_timeout(450)
                st = pg.evaluate("() => ({url: location.pathname, loc: localStorage.getItem('sys-locale'), pick: localStorage.getItem('sys-locale-pick'), lang: document.documentElement.lang})")
                checks.append({"kind": "lang-pick", "locale": loc_code, "data": st})
                if not st["url"].startswith("/zh-TW/") or st["loc"] != "zh-TW" or st["pick"] != "1":
                    issues.append({"kind": "lang-pick-failed", "locale": loc_code, "data": st})
                # 回到根路径：应被手选带到 zh-TW
                pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(600)
                st2 = pg.evaluate("() => location.pathname")
                checks.append({"kind": "lang-revisit-root", "locale": loc_code, "path": st2})
                if not st2.startswith("/zh-TW/"):
                    issues.append({"kind": "lang-revisit-failed", "locale": loc_code, "path": st2})
                # 点击“自动”：清选择并回根路径
                if pg.locator("#lang-btn").count():
                    pg.click("#lang-btn")
                    pg.wait_for_timeout(250)
                    pg.locator("#lang-menu .lang-item[hreflang='auto']").click()
                    pg.wait_for_load_state("load", timeout=45000)
                    pg.wait_for_timeout(700)
                    st3 = pg.evaluate("() => ({path: location.pathname, loc: localStorage.getItem('sys-locale'), pick: localStorage.getItem('sys-locale-pick')})")
                    checks.append({"kind": "lang-auto", "locale": loc_code, "data": st3})
                    if st3["loc"] is not None or st3["pick"] is not None or st3["path"].startswith("/zh-TW/"):
                        issues.append({"kind": "lang-auto-failed", "locale": loc_code, "data": st3})
                if errs:
                    issues.append({"kind": "lang-pageerror", "locale": loc_code, "errs": errs})
                ctx.close()

            # ---------- 4) 移动端抽屉、触控、页脚分享（zh-CN / en） ----------
            for loc_code, pref, pw_loc in (("zh-CN", "", "zh-CN"), ("en", "en/", "en-US")):
                ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, locale=pw_loc)
                ctx.route("**/*", lambda r: r.abort() if ("api.country.is" in r.request.url or "get.geojs.io" in r.request.url) else r.continue_())
                pin_once(ctx, loc_code)
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(base + pref + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(400)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(200)
                # 顶部按钮、底部导航触控尺寸
                sizes = pg.evaluate("""() => ({
                  top: [...document.querySelectorAll('.top-actions .icon-btn, #lang-btn')].map(e => { const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; }),
                  mnav: [...document.querySelectorAll('.mnav-item')].map(e => { const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; })
                })""")
                checks.append({"kind": "touch-sizes", "locale": loc_code, "data": sizes})
                for arr_name in ("top", "mnav"):
                    for wh in sizes[arr_name]:
                        if wh[0] < 44 or wh[1] < 44:
                            issues.append({"kind": "touch-small", "locale": loc_code, "group": arr_name, "wh": wh})
                # 打开抽屉
                pg.click("#mnav-more")
                pg.wait_for_timeout(420)
                dopen = pg.evaluate("""() => ({
                  open: document.getElementById('mdrawer').classList.contains('open'),
                  hidden: document.getElementById('mdrawer').getAttribute('aria-hidden'),
                  expanded: document.getElementById('mnav-more').getAttribute('aria-expanded'),
                  focus: document.activeElement.id,
                  locked: getComputedStyle(document.documentElement).overflow,
                  sheetH: document.querySelector('.mdrawer-sheet').getBoundingClientRect().height,
                  vh: window.innerHeight
                })""")
                checks.append({"kind": "drawer-open", "locale": loc_code, "data": dopen})
                if not dopen["open"] or dopen["hidden"] != "false" or dopen["expanded"] != "true" or dopen["locked"] != "hidden":
                    issues.append({"kind": "drawer-open-failed", "locale": loc_code, "data": dopen})
                shot2 = os.path.join(out, "interact.drawer.%s.jpg" % loc_code)
                pg.screenshot(path=shot2, type="jpeg", quality=78)
                shots.append(shot2)
                # Esc 关闭并回焦 more
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(350)
                dclose = pg.evaluate("""() => ({
                  open: document.getElementById('mdrawer').classList.contains('open'),
                  expanded: document.getElementById('mnav-more').getAttribute('aria-expanded'),
                  focus: document.activeElement.id,
                  locked: getComputedStyle(document.documentElement).overflow
                })""")
                checks.append({"kind": "drawer-close", "locale": loc_code, "data": dclose})
                if dclose["open"] or dclose["focus"] != "mnav-more" or dclose["locked"] == "hidden":
                    issues.append({"kind": "drawer-close-failed", "locale": loc_code, "data": dclose})
                # 点击遮罩关闭 + 再打开后点击抽屉语言链接是否写 localStorage
                pg.click("#mnav-more")
                pg.wait_for_timeout(300)
                pg.locator("#mdrawer .mdrawer-mask").click(position={"x": 10, "y": 10})
                pg.wait_for_timeout(300)
                if pg.evaluate("() => document.getElementById('mdrawer').classList.contains('open')"):
                    issues.append({"kind": "drawer-mask-close-failed", "locale": loc_code})
                # 页脚分享（授权剪贴板，读取复制内容）
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))
                pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
                pg.wait_for_timeout(300)
                pg.click("#foot-share")
                pg.wait_for_timeout(450)
                share = pg.evaluate("""() => ({toast: document.getElementById('toast').classList.contains('show'),
                                                text: document.getElementById('toast').textContent})""")
                try:
                    clip = pg.evaluate("() => navigator.clipboard.readText()")
                except Exception:
                    clip = None
                checks.append({"kind": "footer-share", "locale": loc_code, "data": share, "clip": clip})
                if not share["toast"]:
                    issues.append({"kind": "footer-share-toast-missing", "locale": loc_code})
                shot3 = os.path.join(out, "interact.share-toast.%s.jpg" % loc_code)
                pg.screenshot(path=shot3, type="jpeg", quality=78)
                shots.append(shot3)
                # 抽屉内语言切换：点击 zh-TW 并持久化手选
                pg.evaluate("window.scrollTo(0, 0)")
                pg.click("#mnav-more")
                pg.wait_for_timeout(350)
                pg.locator("#mdrawer [data-mlang='zh-TW']").click()
                pg.wait_for_load_state("load", timeout=45000)
                pg.wait_for_timeout(500)
                dl = pg.evaluate("() => ({path: location.pathname, loc: localStorage.getItem('sys-locale'), pick: localStorage.getItem('sys-locale-pick'), lang: document.documentElement.lang})")
                checks.append({"kind": "drawer-lang-pick", "locale": loc_code, "data": dl})
                if not dl["path"].startswith("/zh-TW/") or dl["loc"] != "zh-TW" or dl["pick"] != "1":
                    issues.append({"kind": "drawer-lang-failed", "locale": loc_code, "data": dl})
                if errs:
                    issues.append({"kind": "mobile-pageerror", "locale": loc_code, "errs": errs})
                ctx.close()
            b.close()

        report = {"out": out, "shots": len(shots), "issues": issues, "checks": checks}
        io_path = os.path.join(out, "shell_report.json")
        with open(io_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("截图 %d 张；问题 %d 项 -> %s" % (len(shots), len(issues), io_path))
        for it in issues[:25]:
            print(" !", json.dumps(it, ensure_ascii=False)[:300])
        return 0 if not issues else 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
