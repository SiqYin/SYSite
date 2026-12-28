#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交互态基线/回归截图（BGM 询问、音频弹窗+歌词、分享卡、BGM 面板、视频弹窗、搜索结果）。

用法（在仓库根目录）：
  python scripts/qa/states.py --out ../_shots/states --marker baseline

依赖本地 playwright 与 Chrome；自动起本地服务，不修改 dist。
"""
import argparse
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIST = os.path.join(ROOT, "dist")
LOCALE = {"zh-CN": "", "zh-TW": "zh-TW/", "en": "en/", "ja": "ja/"}
PW_LOCALE = {"zh-CN": "zh-CN", "zh-TW": "zh-TW", "en": "en-US", "ja": "ja-JP"}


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
    ap.add_argument("--port", type=int, default=8772)
    ap.add_argument("--locales", default="zh-CN,en")
    ap.add_argument("--marker", default="state")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    locales = [x.strip() for x in args.locales.split(",") if x.strip()]
    from playwright.sync_api import sync_playwright
    chrome = os.environ.get("CHROME_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    launch = {"headless": True}
    if os.path.exists(chrome):
        launch["executable_path"] = chrome
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(args.port), "--bind", "127.0.0.1", "--directory", DIST],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    results = []

    def shot(pg, loc, vp, name, full=False):
        path = os.path.join(out, "%s.%s.%s.%s.jpg" % (args.marker, vp, loc, name))
        pg.screenshot(path=path, full_page=full, type="jpeg", quality=78)
        results.append({"vp": vp, "locale": loc, "state": name, "shot": path})

    def open_ctx(b, vp, loc, mobile=False):
        ctx = b.new_context(viewport=vp, is_mobile=mobile, device_scale_factor=1, locale=PW_LOCALE.get(loc, "en-US"))
        ctx.add_init_script("try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');}catch(e){}" % loc)
        return ctx

    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        with sync_playwright() as p:
            b = p.chromium.launch(**launch)
            for loc in locales:
                pref = LOCALE[loc]
                base = "http://127.0.0.1:%d/%s" % (args.port, pref)
                # 桌面
                ctx = open_ctx(b, {"width": 1440, "height": 900}, loc)
                pg = ctx.new_page()
                pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(600)
                if pg.locator("#ask-bgm.open").count():
                    shot(pg, loc, "desktop", "index.bgm-ask")
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(350)
                pg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(500)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(300)
                pg.locator('[data-play][data-kind="audio"]').first.click()
                pg.wait_for_timeout(1800)
                shot(pg, loc, "desktop", "music.player")
                # 打开全屏聆听室（Batch 4：Dock → 聆听室，不再使用旧左右双浮层）
                if pg.locator("#dk-open").count():
                    pg.click("#dk-open")
                    pg.wait_for_timeout(900)
                    shot(pg, loc, "desktop", "music.room")
                    if pg.locator("#room-share").count():
                        pg.click("#room-share")
                        pg.wait_for_timeout(1800)
                        shot(pg, loc, "desktop", "music.room-share")
                        if pg.locator("#share-x").count():
                            pg.click("#share-x")
                            pg.wait_for_timeout(250)
                    pg.keyboard.press("Escape")
                    pg.wait_for_timeout(350)
                if pg.locator("#dk-close").count():
                    pg.click("#dk-close")
                    pg.wait_for_timeout(350)
                if pg.locator("#bgm-btn").count():
                    pg.click("#bgm-btn")
                    pg.wait_for_timeout(500)
                    shot(pg, loc, "desktop", "music.bgm-panel")
                    if pg.locator("#bgm-close").count():
                        pg.click("#bgm-close")
                        pg.wait_for_timeout(200)
                pg.goto(base + "videos.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(400)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(300)
                pg.locator('[data-play][data-kind="video"]').first.click()
                pg.wait_for_timeout(1500)
                shot(pg, loc, "desktop", "videos.modal")
                if pg.locator(".modal-close").count():
                    pg.locator(".modal-close").first.click()
                    pg.wait_for_timeout(250)
                pg.goto(base + "search.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(400)
                if pg.locator("#q").count():
                    pg.fill("#q", "雪" if loc in ("zh-CN", "zh-TW", "ja") else "xue")
                    pg.wait_for_timeout(700)
                    shot(pg, loc, "desktop", "search.results")
                ctx.close()
                # 移动端：播放器、视频弹窗
                ctx = open_ctx(b, {"width": 390, "height": 844}, loc, mobile=True)
                pg = ctx.new_page()
                pg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(450)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(300)
                pg.locator('[data-play][data-kind="audio"]').first.click()
                pg.wait_for_timeout(1800)
                shot(pg, loc, "mobile", "music.player")
                if pg.locator("#dk-open").count():
                    pg.click("#dk-open")
                    pg.wait_for_timeout(900)
                    shot(pg, loc, "mobile", "music.room")
                pg.goto(base + "videos.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(400)
                if pg.locator("#ask-bgm.open").count():
                    pg.click("#ask-bgm-no")
                    pg.wait_for_timeout(300)
                pg.locator('[data-play][data-kind="video"]').first.click()
                pg.wait_for_timeout(1500)
                shot(pg, loc, "mobile", "videos.modal")
                ctx.close()
            b.close()
        print("交互态截图 %d 张 -> %s" % (len(results), out))
        return 0
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
