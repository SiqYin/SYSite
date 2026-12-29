#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地视觉/回归截图脚本（开发用，不随 dist 发布）。

用法（在仓库根目录）：
  python scripts/qa/screens.py --out ../_shots
  python scripts/qa/screens.py --out ../_shots --pages index,music --locales zh-CN,en
  python scripts/qa/screens.py --out ../_shots --full

依赖：playwright（不在 requirements.txt 里，本地 QA 环境安装即可）。
脚本会自动启动 dist/ 的本地静态服务，逐页抓取 console error、pageerror、
横向溢出，并输出 report.json；所有页面失败都会体现在 summary 中。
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
LOCALES = ["zh-CN", "zh-TW", "en", "ja"]
LOCALE_PREFIX = {"zh-CN": "", "zh-TW": "zh-TW/", "en": "en/", "ja": "ja/"}
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "mobile": {"width": 390, "height": 844}}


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
    ap.add_argument("--out", default=os.path.join(ROOT, "_shots"))
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--pages", default=",".join(PAGES))
    ap.add_argument("--locales", default=",".join(LOCALES))
    ap.add_argument("--viewports", default="desktop,mobile")
    ap.add_argument("--full", action="store_true", help="整页截图")
    ap.add_argument("--marker", default="", help="文件名前缀（如 baseline / b1）")
    args = ap.parse_args()
    pages = [p.strip() for p in args.pages.split(",") if p.strip()]
    locales = [l.strip() for l in args.locales.split(",") if l.strip()]
    viewports = [v.strip() for v in args.viewports.split(",") if v.strip()]
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        sys.exit("需要本地安装 playwright：%s" % exc)
    chrome = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    launch = {"headless": True}
    if os.path.exists(chrome):
        launch["executable_path"] = chrome
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(args.port), "--bind", "127.0.0.1", "--directory", DIST],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        report = []
        with sync_playwright() as p:
            b = p.chromium.launch(**launch)
            PW_LOCALE = {"zh-CN": "zh-CN", "zh-TW": "zh-TW", "en": "en-US", "ja": "ja-JP"}
            for vp_name in viewports:
                vp = VIEWPORTS[vp_name]
                for loc in locales:
                    ctx = b.new_context(viewport=vp, is_mobile=(vp_name == "mobile"), device_scale_factor=1,
                                        locale=PW_LOCALE.get(loc, "en-US"))
                    ctx.add_init_script("try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');}catch(e){}" % loc)
                    for page in pages:
                        url = "http://127.0.0.1:%d/%s%s.html" % (args.port, LOCALE_PREFIX[loc], page)
                        pg = ctx.new_page()
                        errs = []
                        pg.on("console", lambda m: errs.append("console:" + m.text)
                              if m.type == "error" and "Failed to load resource" not in m.text and "net::ERR" not in m.text else None)
                        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                        try:
                            pg.goto(url, wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(450)
                            info = pg.evaluate("""() => ({
                              title: document.title,
                              lang: document.documentElement.lang || '',
                              scrollWidth: document.documentElement.scrollWidth,
                              innerWidth: window.innerWidth,
                              scrollHeight: document.documentElement.scrollHeight,
                              overflow: document.documentElement.scrollWidth > window.innerWidth + 1
                            })""")
                            name = "%s%s.%s.%s.jpg" % ((args.marker + ".") if args.marker else "", vp_name, loc, page)
                            path = os.path.join(out, name)
                            pg.screenshot(path=path, full_page=args.full, type="jpeg", quality=78)
                            report.append({"vp": vp_name, "locale": loc, "page": page, "ok": True,
                                           "errors": errs, "overflow": info["overflow"], "info": info, "shot": path})
                        except Exception as exc:
                            report.append({"vp": vp_name, "locale": loc, "page": page, "ok": False, "errors": errs + [str(exc)]})
                        finally:
                            pg.close()
                    ctx.close()
            b.close()
        with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        bad = [r for r in report if not r.get("ok") or r.get("errors") or r.get("overflow")]
        print("共 %d 张，问题 %d 张" % (len(report), len(bad)))
        for r in bad[:20]:
            print(" !", r.get("vp"), r.get("locale"), r.get("page"), "overflow=", r.get("overflow"), r.get("errors")[:2])
        return 0 if not bad else 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
