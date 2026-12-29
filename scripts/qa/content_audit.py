#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 6 文集页 + 项目页审计。

用法（仓库根目录）：
  python scripts/qa/content_audit.py --out D:\\...\\截图\\batch6\\content

覆盖：
1) 四语 × 320/390/768/1024/1440：文集页与项目页均无横向溢出、无脚本报错；
   文集 = 4 栏目卡 + 65 目录行（初始 24 可见 + 展开按钮）；项目 = 6 精选 + 38 目录行；
2) 内容一致性：目录顺序/标题/链接与 data/snapshot.json 计算一致；合集数、篇数、项目数、置顶数；
3) 精选项目视觉加权（pinOrder 0→5 顺序不变）且首页精选项目顺序同步；
4) 交互：文集展开更多 24→36、外链 target/rel、hover 态；项目外链/无嵌套 a/移动端语言·Star·日期完整；
5) 移动端截图与两页 4 语断点矩阵截图。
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


def expected_data():
    snap = json.load(open(os.path.join(ROOT, "data", "snapshot.json"), encoding="utf-8"))
    try:
        cur = json.load(open(os.path.join(ROOT, "data", "curated.json"), encoding="utf-8"))
    except Exception:
        cur = {}
    hidden = set(cur.get("hidden") or [])
    items = [i for i in snap["items"] if i["id"] not in hidden]
    posts = sorted([i for i in items if i["type"] == "post"], key=lambda i: i.get("publishedAt") or "", reverse=True)
    projs = [i for i in items if i["type"] == "project"]
    projs_sorted = sorted(projs, key=lambda i: i.get("publishedAt") or "", reverse=True)
    pins = [p for p in projs if p.get("pinned")]

    def rank(p):
        v = (p.get("extra") or {}).get("pinOrder")
        return (999 if v is None else int(v), p.get("publishedAt") or "")

    pins_sorted = sorted(pins, key=rank)
    lists = [c for c in snap.get("collections") or [] if (c.get("extra") or {}).get("kind") == "article-list"]
    return {
        "post_titles": [p["title"] for p in posts],
        "post_urls": [p["url"] for p in posts],
        "post_count": len(posts),
        "journal_count": len(lists),
        "proj_titles": [p["title"] for p in projs_sorted],
        "proj_urls": [p["url"] for p in projs_sorted],
        "proj_count": len(projs),
        "pin_titles": [p["title"] for p in pins_sorted],
        "pin_orders": [str((p.get("extra") or {}).get("pinOrder")) for p in pins_sorted],
        "pin_count": len(pins_sorted),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--skip-matrix", action="store_true")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    exp = expected_data()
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
        pg.on("console", lambda m: errs.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text and "net::ERR" not in m.text else None)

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
                            pg.goto(base + pref + "articles.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(250)
                            a = pg.evaluate("""() => ({sw:document.documentElement.scrollWidth, w:innerWidth,
                              jcards:document.querySelectorAll('.jcard').length,
                              rows:document.querySelectorAll('.post-row').length,
                              vis:document.querySelectorAll('.post-row:not(.is-hidden)').length,
                              more:!!document.querySelector('[data-more-btn]'),
                              title:(document.querySelector('.articles-title')||{}).textContent||'',
                              facts:(document.querySelector('.articles-facts')||{}).textContent||''})""")
                            if a["sw"] > w + 1 or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "page": "articles",
                                               "sw": a["sw"], "errors": errs[:3]})
                            if a["jcards"] != exp["journal_count"] or a["rows"] != exp["post_count"] or not a["more"]:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "page": "articles", "info": a})
                            if a["sw"] <= w + 1:
                                shot(pg, "articles.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.writings-block').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "articles.%s.1440.list" % loc_code)
                            if w == 390 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.writings-block').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "articles.%s.390.list" % loc_code)
                            errs.clear()
                            pg.goto(base + pref + "projects.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(250)
                            pr = pg.evaluate("""() => ({sw:document.documentElement.scrollWidth, w:innerWidth,
                              pins:document.querySelectorAll('.prow-list.is-pinned-list .prow').length,
                              all:document.querySelectorAll('.all-block .prow').length,
                              pinOrders:[...document.querySelectorAll('.prow-list.is-pinned-list .prow')].map(e=>e.getAttribute('data-pin-order')),
                              title:(document.querySelector('.projects-title')||{}).textContent||'',
                              facts:(document.querySelector('.projects-facts')||{}).textContent||'',
                              icons:document.querySelectorAll('.prow-icon svg').length})""")
                            if pr["sw"] > w + 1 or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "page": "projects",
                                               "sw": pr["sw"], "errors": errs[:3]})
                            if pr["pins"] != exp["pin_count"] or pr["all"] != exp["proj_count"] or pr["pinOrders"] != exp["pin_orders"]:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "page": "projects", "info": pr})
                            if pr["sw"] <= w + 1:
                                shot(pg, "projects.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.all-block').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "projects.%s.1440.list" % loc_code)
                            if w == 390 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.all-block').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "projects.%s.390.list" % loc_code)
                        except Exception as exc:
                            issues.append({"kind": "matrix-exc", "locale": loc_code, "w": w, "err": str(exc)[:200]})
                        finally:
                            pg.close()
                            ctx.close()
                checks.append({"check": "matrix-4locales-5widths", "pass": not any(i["kind"] in ("matrix", "structure", "matrix-exc") for i in issues)})

            # ---------- 2) 文集页交互 + 内容核对（zh-CN） ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "articles.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)
            arts = pg.evaluate("""() => ({
              titles:[...document.querySelectorAll('.post-row .post-title')].map(e=>e.textContent),
              urls:[...document.querySelectorAll('.post-row')].map(e=>e.getAttribute('href')),
              targets:[...document.querySelectorAll('.post-row')].map(e=>e.getAttribute('target') + '|' + (e.getAttribute('rel')||'')),
              jurls:[...document.querySelectorAll('.jcard')].map(e=>e.getAttribute('href')),
              jtargets:[...document.querySelectorAll('.jcard')].map(e=>e.getAttribute('target') + '|' + (e.getAttribute('rel')||'')),
              jnums:[...document.querySelectorAll('.jcard .jcard-vol')].map(e=>e.textContent),
              facts:(document.querySelector('.articles-facts')||{}).textContent.replace(/\\s+/g,' '),
              covers:[...document.querySelectorAll('.post-row .post-cover img')].length,
              excerpts:[...document.querySelectorAll('.post-row .post-excerpt')].map(e=>e.textContent.length),
              kickers:[...document.querySelectorAll('.post-row .post-kicker')].map(e=>e.textContent)
            })""")
            check("articles-content-match", arts["titles"] == exp["post_titles"] and arts["urls"] == exp["post_urls"]
                  and all(x == "_blank|noopener noreferrer" for x in arts["targets"]) and len(arts["jurls"]) == exp["journal_count"]
                  and all(x == "_blank|noopener noreferrer" for x in arts["jtargets"]), {"n": len(arts["titles"]), "j": len(arts["jurls"]), "facts": arts["facts"]})
            check("articles-facts-journal", str(exp["post_count"]) in arts["facts"] and str(exp["journal_count"]) in arts["facts"]
                  and all(x.startswith("VOL. 0") for x in arts["jnums"]) and len(arts["jnums"]) == exp["journal_count"], arts["jnums"])
            check("articles-excerpts-covers", arts["covers"] >= exp["post_count"] - 1 and all(n > 10 for n in arts["excerpts"][:10]) and len(arts["kickers"]) > 0, {"covers": arts["covers"], "ex": arts["excerpts"][:5]})

            # 展开更多 24 → 36
            vis0 = pg.evaluate("document.querySelectorAll('.post-row:not(.is-hidden)').length")
            pg.locator("[data-more-btn]").click()
            pg.wait_for_timeout(700)
            vis1 = pg.evaluate("document.querySelectorAll('.post-row:not(.is-hidden)').length")
            check("articles-more-24-36", vis0 == 24 and vis1 == 36, {"before": vis0, "after": vis1})
            shot(pg, "interact.articles-more")
            pg.locator(".post-row").nth(0).hover()
            pg.wait_for_timeout(450)
            shot(pg, "interact.articles-hover")

            # ---------- 3) 项目页交互 + 内容核对（zh-CN） ----------
            pg.goto(base + "projects.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)
            prj = pg.evaluate("""() => ({
              pinNames:[...document.querySelectorAll('.prow-list.is-pinned-list .prow .prow-name')].map(e=>e.textContent),
              allNames:[...document.querySelectorAll('.all-block .prow .prow-name')].map(e=>e.textContent),
              allUrls:[...document.querySelectorAll('.all-block .prow')].map(e=>e.getAttribute('href')),
              badTargets:[...document.querySelectorAll('.prow')].filter(e => e.getAttribute('target') !== '_blank' || (e.getAttribute('rel')||'').indexOf('noopener') < 0).length,
              nestedA:document.querySelectorAll('.prow a').length,
              pinBadges:document.querySelectorAll('.prow-list.is-pinned-list .prow .prow-badge').length,
              allPinBadges:document.querySelectorAll('.all-block .prow .prow-badge').length,
              featureStyles:[...document.querySelectorAll('.prow-list.is-pinned-list .prow')].map(e=>getComputedStyle(e).boxShadow.indexOf('inset') >= 0),
              facts:(document.querySelector('.projects-facts')||{}).textContent.replace(/\\s+/g,' '),
              icons:[...new Set([...document.querySelectorAll('.prow-icon use')].map(u=>u.getAttribute('href')))]
            })""")
            check("projects-content-match", prj["pinNames"] == exp["pin_titles"] and prj["allNames"] == exp["proj_titles"]
                  and prj["allUrls"] == exp["proj_urls"] and prj["badTargets"] == 0 and prj["nestedA"] == 0,
                  {"pins": prj["pinNames"], "n_all": len(prj["allNames"]), "bad": prj["badTargets"], "nested": prj["nestedA"]})
            check("projects-pinned-weight", prj["pinBadges"] == exp["pin_count"] and prj["allPinBadges"] == exp["pin_count"]
                  and all(prj["featureStyles"]), {"pins": prj["pinBadges"], "dir": prj["allPinBadges"], "style": prj["featureStyles"]})
            check("projects-facts-icons", str(exp["proj_count"]) in prj["facts"] and str(exp["pin_count"]) in prj["facts"]
                  and len(prj["icons"]) >= 4, {"facts": prj["facts"], "icons": prj["icons"]})
            pg.locator(".prow-list.is-pinned-list .prow").first.hover()
            pg.wait_for_timeout(450)
            shot(pg, "interact.projects-hover")
            pg.locator(".all-block .prow").first.scroll_into_view_if_needed()
            pg.locator(".all-block .prow").first.hover()
            pg.wait_for_timeout(350)
            shot(pg, "interact.projects-list-hover")

            # 首页精选项目顺序同步（pinOrder 0→5，修掉 0 被当 999 的旧偏差）
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(450)
            home_pins = pg.evaluate("[...document.querySelectorAll('.feat-col.is-projects .mini-title')].map(e=>e.textContent.replace(/^\\d+/, '').trim())")
            check("home-featured-project-order", home_pins[:len(exp["pin_titles"])] == exp["pin_titles"], {"home": home_pins, "exp": exp["pin_titles"]})

            checks.append({"check": "desktop-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # ---------- 4) 移动端信息完整 ----------
            ctx = new_ctx(b, 390, 844, "zh-CN", "zh-CN", mobile=True)
            pg = ctx.new_page()
            attach(pg, [])
            pg.goto(base + "projects.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(350)
            mob = pg.evaluate("""() => {
              const check = sel => { const r = document.querySelector(sel); if (!r) return null; const b = r.getBoundingClientRect(); return {w:Math.round(b.width), h:Math.round(b.height)}; };
              return {pin:check('.prow-list.is-pinned-list .prow'), pinMeta:check('.all-block .prow .prow-meta'),
                lang:check('.all-block .prow .prow-lang'), stars:check('.all-block .prow .prow-stars'), date:check('.all-block .prow .prow-date'),
                desc:check('.all-block .prow .prow-desc'), sw:document.documentElement.scrollWidth};
            }""")
            ok_m = mob["pin"] and mob["pin"]["w"] > 300 and mob["pin"]["h"] > 80 and mob["pinMeta"] and mob["pinMeta"]["h"] > 10 and mob["lang"] and mob["lang"]["w"] > 10 and mob["stars"] and mob["date"] and mob["desc"] and mob["desc"]["h"] > 10 and mob["sw"] <= 391
            check("mobile-projects-info-complete", ok_m, mob)
            shot(pg, "mobile.projects.pinned")
            pg.goto(base + "articles.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(350)
            pg.locator(".post-row").first.scroll_into_view_if_needed()
            pg.wait_for_timeout(300)
            shot(pg, "mobile.articles.list")
            am = pg.evaluate("""() => { const r=document.querySelector('.post-row'); const b=r.getBoundingClientRect(); const c=r.querySelector('.post-cover').getBoundingClientRect(); return {sw:document.documentElement.scrollWidth, w:Math.round(b.width), coverW:Math.round(c.width), title:(r.querySelector('.post-title')||{}).textContent||''}; }""")
            check("mobile-articles-single-column", am["sw"] <= 391 and am["w"] > 300 and am["coverW"] > 300, am)
            ctx.close()

            b.close()
        report = {"checks": checks, "issues": issues, "shots": shots}
        with open(os.path.join(out, "content_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("content_audit：%d 项检查，%d 问题，%d 张截图 -> %s" % (len(checks), len(issues), len(shots), out))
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
