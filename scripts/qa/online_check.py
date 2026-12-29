#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""线上部署验证（GitHub Pages）：四语页面/资源 200、OG、控制台报错、移动端截图。

用法：
  python scripts/qa/online_check.py --out D:\\...\\截图\\batch12\\online --shots
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_DEFAULT = "https://siqyin.github.io/SYSite/"
PAGES = ["index", "videos", "music", "articles", "projects", "stats", "about", "search"]
LOCALES = [("zh-CN", "", "zh-CN"), ("zh-TW", "zh-TW/", "zh-TW"), ("en", "en/", "en-US"), ("ja", "ja/", "ja-JP")]


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "SYSite-Online-Check/1.0", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(), dict(r.headers)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--base", default=BASE_DEFAULT)
    ap.add_argument("--shots", action="store_true")
    ap.add_argument("--skip-browser", action="store_true")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    base = args.base if args.base.endswith("/") else args.base + "/"
    checks, issues, shots = [], [], []
    stamp = str(int(time.time()))

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:240]})
        if not ok:
            issues.append({"name": name, "detail": str(detail)[:300]})

    # ---------- 静态资源/页面状态 ----------
    htmls = {}
    for loc, pref, _ in LOCALES:
        for page in PAGES:
            url = base + pref + page + ".html?cb=" + stamp
            try:
                st, body, hdrs = fetch(url)
                htmls[(loc, page)] = body.decode("utf-8", "replace")
                check("page %s/%s" % (loc, page), st == 200 and len(body) > 8000, "status=%s bytes=%d" % (st, len(body)))
            except Exception as exc:
                check("page %s/%s" % (loc, page), False, str(exc)[:160])
        # 首页关键资源 & OG
        h = htmls.get((loc, "index"), "")
        if h:
            check("lang %s" % loc, ('lang="%s"' % loc) in h)
            bm = re.search(r'window\.SYS_BUILD="([^"]+)"', h)
            check("build-hash %s" % loc, bool(bm and not bm.group(1).endswith("-1")), bm.group(1) if bm else "missing")
            fcols = len(re.findall(r'<div class="feat-col[^"]*"', h))
            check("feat-cols %s" % loc, fcols == 6, "count=%d" % fcols)
            if loc == "en":
                check("no-cn-footer en", "B站" not in h and "网易云" not in h and "万 total" not in h)
                ev = htmls.get((loc, "videos"), "")
                if ev:
                    check("no-cn-wan en/videos", "万 views" not in ev)
                es = htmls.get((loc, "stats"), "")
                if es:
                    check("no-cn-plat en/stats", "哔哩哔哩" not in es and "网易云音乐" not in es and "万" not in es)
            for pat, label in [(r'assets/css/main\.css\?v=[0-9a-f]+', "main.css"),
                               (r'assets/js/app\.js\?v=[0-9a-f]+', "app.js"),
                               (r'assets/fonts/lxgw-wenkai-content\.woff2\?v=[0-9a-f]+', "content font")]:
                m = re.search(pat, h)
                if not m:
                    check("asset %s/%s" % (loc, label), False, "not found in html")
                    continue
                try:
                    st, b, hd = fetch(base + m.group(0))
                    check("asset %s/%s" % (loc, label), st == 200 and len(b) > 5000, "status=%s bytes=%d" % (st, len(b)))
                except Exception as exc:
                    check("asset %s/%s" % (loc, label), False, str(exc)[:160])
            m = re.search(r'<meta property="og:image" content="([^"]+)"', h)
            if not m:
                check("og %s" % loc, False, "og:image missing")
            else:
                og = m.group(1)
                try:
                    st, b, hd = fetch(og + "?cb=" + stamp)
                    check("og %s" % loc, st == 200 and len(b) > 15000 and og.startswith("https://"),
                          "status=%s bytes=%d url=%s" % (st, len(b), og))
                except Exception as exc:
                    check("og %s" % loc, False, str(exc)[:160])
        # 各页 title/desc/canonical 基本检查
        for page in ("music", "videos", "search"):
            hh = htmls.get((loc, page), "")
            if hh:
                check("meta %s/%s" % (loc, page), bool(re.search(r"<title>[^<]+</title>", hh)) and 'rel="canonical"' in hh)

    # ---------- 浏览器实测（控制台/溢出/截图） ----------
    if not args.skip_browser:
        try:
            from playwright.sync_api import sync_playwright
            chrome = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
            launch = {"headless": True}
            if os.path.exists(chrome):
                launch["executable_path"] = chrome
            with sync_playwright() as p:
                b = p.chromium.launch(**launch)
                for loc, pref, pw in LOCALES:
                    for tag, w, h, mobile in [("desktop", 1440, 900, False), ("mobile", 390, 844, True)]:
                        if tag == "mobile" and loc not in ("zh-CN", "en", "ja", "zh-TW"):
                            continue
                        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                                            device_scale_factor=1, locale=pw)
                        ctx.add_init_script("try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');"
                                            "sessionStorage.setItem('sys-bgm-asked','no');localStorage.setItem('sys-bgm-asked','no');}catch(e){}" % loc)
                        pg = ctx.new_page()
                        errs = []

                        def on_console(m):
                            if m.type != "error":
                                return
                            txt = m.text or ""
                            loc_url = ""
                            try:
                                loc_url = (m.location or {}).get("url") or ""
                            except Exception:
                                pass
                            # 仅过滤外域 CDN 资源噪声；本站域名任何 4xx/5xx 一律视为真实错误
                            is_external = any(h in loc_url for h in ("hdslb.com", "126.net", "bilibili.com", "geojs.io", "country.is"))
                            if is_external and ("Failed to load resource" in txt or "net::ERR" in txt):
                                return
                            errs.append((txt + (" @" + loc_url if loc_url else ""))[:200])

                        pg.on("console", on_console)
                        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)[:160]))
                        pages = ["index", "music", "videos", "search"] if tag == "desktop" else ["index", "music"]
                        for page in pages:
                            try:
                                pg.goto(base + pref + page + ".html?cb=" + stamp, wait_until="networkidle", timeout=45000)
                                pg.wait_for_timeout(450)
                                info = pg.evaluate("({sw:document.documentElement.scrollWidth,w:innerWidth,title:document.title})")
                                check("browser %s/%s/%s" % (tag, loc, page),
                                      info["sw"] <= w + 1 and not errs,
                                      "overflow=%s errs=%s" % (info["sw"] > w + 1, errs[:2]))
                                if args.shots and ((tag == "desktop" and page == "index") or (tag == "mobile" and page == "index")):
                                    path = os.path.join(out, "%s.%s.%s.jpg" % (tag, loc, page))
                                    pg.screenshot(path=path, type="jpeg", quality=78)
                                    shots.append(path)
                            except Exception as exc:
                                check("browser %s/%s/%s" % (tag, loc, page), False, str(exc)[:160])
                        ctx.close()
                b.close()
        except Exception as exc:
            check("browser-suite", False, "playwright unavailable/error: %s" % str(exc)[:160])

    report = {"base": base, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": checks,
              "issues": issues, "shots": shots}
    with open(os.path.join(out, "online_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("online_check: %d checks, %d issues, %d shots" % (len(checks), len(issues), len(shots)))
    for x in issues[:20]:
        print("  !", x)
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
