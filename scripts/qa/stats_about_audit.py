#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 7 统计页 + 关于页审计。

用法（仓库根目录）：
  python scripts/qa/stats_about_audit.py --out D:\\...\\截图\\batch7\\data

覆盖：
1) 四语 × 320/390/768/1024/1440：两页 0 横向溢出 / 0 脚本报错 / 结构完整；
2) 数字与 data/snapshot.json 计算一致：概览九格、年度堆叠趋势（视频/歌曲/文章）、平台分布、Top10；
3) 关于页原内容逐字保留（bio / 站名 / 平台名 / handle / 指标 / 概览），蓝印署名存在，平台外链正确；
4) 交互：Top10 mini 点击仍走原播放体系（视频弹窗 / 音频 Dock），关闭卸载/复位；
5) 移动端：3 列概览、图表、关于页平台行/数据概览完整可见。
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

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


def fmt_num(n):
    n = int(n or 0)
    if n >= 100000000:
        return "%.1f亿" % (n / 100000000.0)
    if n >= 10000:
        return "%.1f万" % (n / 10000.0)
    return format(n, ",") if n >= 1000 else str(n)


def epoch(s):
    try:
        return int(datetime.strptime((s or "")[:19], "%Y-%m-%dT%H:%M:%S").timestamp())
    except Exception:
        return 0


def expected_data():
    snap = json.load(open(os.path.join(ROOT, "data", "snapshot.json"), encoding="utf-8"))
    i18n = json.load(open(os.path.join(ROOT, "src", "i18n", "zh-CN.json"), encoding="utf-8"))
    try:
        cur = json.load(open(os.path.join(ROOT, "data", "curated.json"), encoding="utf-8"))
    except Exception:
        cur = {}
    hidden = set(cur.get("hidden") or [])
    items = [i for i in snap["items"] if i["id"] not in hidden]
    videos = [i for i in items if i["type"] == "video"]
    songs = [i for i in items if i["type"] == "audio" and not (i.get("extra") or {}).get("isAlbum")]
    posts = [i for i in items if i["type"] == "post"]
    projects = [i for i in items if i["type"] == "project"]
    lists = [c for c in snap.get("collections") or [] if (c.get("extra") or {}).get("kind") == "article-list"]
    videos_s = sorted(videos, key=lambda i: (((i.get("stats") or {}).get("play") or 0), epoch(i.get("publishedAt"))), reverse=True)
    songs_s = sorted(songs, key=lambda i: (((i.get("stats") or {}).get("comments") or 0), epoch(i.get("publishedAt"))), reverse=True)

    play = sum((v.get("stats") or {}).get("play") or 0 for v in videos)
    cmt = sum((s.get("stats") or {}).get("comments") or 0 for s in songs)
    sec = sum(v.get("durationSec") or 0 for v in videos) + sum(s.get("durationSec") or 0 for s in songs)
    years = sorted({(i.get("publishedAt") or "")[:4] for i in videos + songs + posts if (i.get("publishedAt") or "")[:10]})
    per_year = {}
    for it in videos + songs + posts:
        y = (it.get("publishedAt") or "")[:4]
        if not y:
            continue
        row = per_year.setdefault(y, {"v": 0, "s": 0, "p": 0})
        if it["type"] == "video":
            row["v"] += 1
        elif it["type"] == "audio":
            row["s"] += 1
        elif it["type"] == "post":
            row["p"] += 1
    plats = {}
    for it in snap["items"]:
        if it["id"] in hidden or (it.get("extra") or {}).get("isAlbum"):
            continue
        plats[it["platform"]] = plats.get(it["platform"], 0) + 1
    total_items = len(videos) + len(songs) + len(posts) + len(projects)
    cards = [
        (str(len(videos)), i18n["unit.videos"]),
        (str(len(songs)), i18n["unit.tracks"]),
        (str(len(posts)), i18n["unit.articles"]),
        (str(len(lists)), i18n["unit.collections"]),
        (str(len(projects)), i18n["unit.projects"]),
        (fmt_num(play), i18n["stats.totalPlay"]),
        (fmt_num(cmt), i18n["stats.totalComments"]),
        ("%.0f" % (sec / 3600.0), i18n["stats.hours"]),
        (str(len(years)), i18n["stats.years"]),
    ]
    prof = snap.get("profiles") or {}
    bili, netease, github = prof.get("bilibili") or {}, prof.get("netease") or {}, prof.get("github") or {}
    about_body = (cur.get("about") or {}).get("body") or bili.get("bio") or ""
    return {
        "cards": cards, "trend": [(y, sum(per_year[y].values()), per_year[y]["v"], per_year[y]["s"], per_year[y]["p"])
                                  for y in sorted(per_year, reverse=True)],
        "plats": sorted(plats.items(), key=lambda kv: (-kv[1], kv[0])), "ptot": sum(plats.values()),
        "total_items": total_items, "years": years, "top_v": [v["title"] for v in videos_s[:10]],
        "top_s": [s["title"] for s in songs_s[:10]], "about_body": about_body,
        "about_name": bili.get("name") or "雪螢SiqYin", "site_desc": i18n["site.desc"], "note": i18n["hero.note"],
        "about_stats": [(str(len(videos)), i18n["unit.videos"]), (str(len(lists)), i18n["unit.collections"]),
                        (str(len(posts)), i18n["unit.articles"]), (str(len(songs)), i18n["unit.tracks"]),
                        (str(len(projects)), i18n["unit.projects"])],
        "plat_rows": [
            ("bilibili", "哔哩哔哩", bili.get("url"), bili.get("handle"), fmt_num((bili.get("stats") or {}).get("followers")), i18n["unit.fans"]),
            ("netease", "网易云音乐", netease.get("url"), netease.get("handle"), str(len(songs)), i18n["unit.tracks"]),
            ("github", "GitHub", github.get("url"), github.get("handle"), str(len(projects)), i18n["unit.projects"]),
        ],
        "n_songs": len(songs), "n_projects": len(projects), "n_videos": len(videos), "n_posts": len(posts),
        "n_lists": len(lists), "play": play, "cmt": cmt, "sec": sec,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8788)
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
                            pg.goto(base + pref + "stats.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(250)
                            st = pg.evaluate("""() => ({sw:document.documentElement.scrollWidth, w:innerWidth,
                              cells:document.querySelectorAll('.stat-cell').length, trend:document.querySelectorAll('.stats-trend-block .chart-row').length,
                              plats:document.querySelectorAll('.plat-row').length, topV:document.querySelectorAll('.stats-top-col:nth-child(1) .mini').length,
                              topS:document.querySelectorAll('.stats-top-col:nth-child(2) .mini').length,
                              title:(document.querySelector('.stats-title')||{}).textContent||''})""")
                            if st["sw"] > w + 1 or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "page": "stats", "sw": st["sw"], "errors": errs[:3]})
                            if st["cells"] != 9 or st["trend"] != len(exp["trend"]) or st["plats"] != 3 or st["topV"] != 10 or st["topS"] != 10:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "page": "stats", "info": st})
                            if st["sw"] <= w + 1:
                                shot(pg, "stats.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.stats-charts').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "stats.%s.1440.charts" % loc_code)
                                pg.evaluate("document.querySelector('.stats-top').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "stats.%s.1440.top10" % loc_code)
                            if w == 390 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.stats-charts').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "stats.%s.390.charts" % loc_code)
                                pg.evaluate("document.querySelector('.stats-top').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "stats.%s.390.top10" % loc_code)
                            errs.clear()
                            pg.goto(base + pref + "about.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(250)
                            ab = pg.evaluate("""() => ({sw:document.documentElement.scrollWidth, w:innerWidth,
                              plats:document.querySelectorAll('.plat-row').length, stats:document.querySelectorAll('.about-stat').length,
                              stmt:(document.querySelector('.about-statement')||{}).textContent||'', seal:(document.querySelector('.about-seal')||{}).textContent||'',
                              title:(document.querySelector('.about-title')||{}).textContent||''})""")
                            if ab["sw"] > w + 1 or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "page": "about", "sw": ab["sw"], "errors": errs[:3]})
                            if ab["plats"] != 3 or ab["stats"] != 5 or not ab["stmt"] or not ab["seal"]:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "page": "about", "info": ab})
                            if ab["sw"] <= w + 1:
                                shot(pg, "about.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code == "zh-CN":
                                pg.evaluate("document.querySelector('.about-section').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "about.zh-CN.1440.platforms")
                            if w == 390 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.about-section').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(300)
                                shot(pg, "about.%s.390.platforms" % loc_code)
                        except Exception as exc:
                            issues.append({"kind": "matrix-exc", "locale": loc_code, "w": w, "err": str(exc)[:200]})
                        finally:
                            pg.close()
                            ctx.close()
                checks.append({"check": "matrix-4locales-5widths", "pass": not any(i["kind"] in ("matrix", "structure", "matrix-exc") for i in issues)})

            # ---------- 2) 统计页内容核对 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "stats.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)
            st = pg.evaluate("""() => ({
              cards:[...document.querySelectorAll('.stat-cell')].map(c=>({v:c.querySelector('.stat-big').textContent, k:c.querySelector('.stat-label').textContent})),
              years:(document.querySelector('.stats-years')||{}).textContent||'',
              sub:(document.querySelector('.stats-overview-block .sub')||{}).textContent||'',
              trend:[...document.querySelectorAll('.stats-trend-block .chart-row')].map(r=>({y:r.getAttribute('data-year'),n:+r.getAttribute('data-total'),v:+r.getAttribute('data-video'),s:+r.getAttribute('data-song'),p:+r.getAttribute('data-post'), segs:r.querySelectorAll('.cseg').length, segW:[...r.querySelectorAll('.cseg')].reduce((a,x)=>a+parseFloat(x.style.width||'0'),0), barW:parseFloat((r.querySelector('.chart-bar')||{style:{}}).style.width||'0')})),
              plats:[...document.querySelectorAll('.stats-platform-block .chart-row')].map(r=>({p:r.getAttribute('data-platform'), n:+r.getAttribute('data-count'), barW:parseFloat((r.querySelector('.chart-bar')||{style:{}}).style.width||'0'), label:(r.querySelector('.plat-name')||{}).textContent||''})),
              topV:[...document.querySelectorAll('.stats-top-col:nth-child(1) .mini')].map(m=>({t:m.getAttribute('data-title'), k:m.getAttribute('data-kind')})),
              topS:[...document.querySelectorAll('.stats-top-col:nth-child(2) .mini')].map(m=>({t:m.getAttribute('data-title'), k:m.getAttribute('data-kind')})),
              gridCols:getComputedStyle(document.querySelector('.stats-grid')).gridTemplateColumns.split(' ').length
            })""")
            got_cards = [(c["v"], c["k"]) for c in st["cards"]]
            check("stats-cards-match-snapshot", got_cards == exp["cards"], {"got": got_cards, "exp": exp["cards"]})
            exp_trend = [{"y": y, "n": n, "v": v, "s": s, "p": p} for y, n, v, s, p in exp["trend"]]
            got_trend = [{k: r[k] for k in ("y", "n", "v", "s", "p")} for r in st["trend"]]
            seg_ok = all(abs(r["segW"] - 100) < 0.5 and r["segs"] == sum(1 for x in (r["v"], r["s"], r["p"]) if x > 0) for r in st["trend"])
            bar_peak = max(r["barW"] for r in st["trend"])
            check("stats-trend-match-snapshot", got_trend == exp_trend and seg_ok and abs(bar_peak - 100) < 0.5,
                  {"got": got_trend, "segOk": seg_ok, "peak": bar_peak})
            got_plats = [(r["p"], r["n"]) for r in st["plats"]]
            check("stats-platform-match-snapshot", got_plats == exp["plats"] and sum(r["n"] for r in st["plats"]) == exp["ptot"]
                  and all(r["barW"] > 0 and r["label"] for r in st["plats"]), {"got": got_plats, "labels": [r["label"] for r in st["plats"]]})
            check("stats-top10-match-snapshot", [x["t"] for x in st["topV"]] == exp["top_v"] and [x["t"] for x in st["topS"]] == exp["top_s"]
                  and all(x["k"] == "video" for x in st["topV"]) and all(x["k"] == "audio" for x in st["topS"]),
                  {"v0": st["topV"][0]["t"] if st["topV"] else "", "s0": st["topS"][0]["t"] if st["topS"] else ""})
            check("stats-texts", f"{exp['years'][0]} — {exp['years'][-1]}" in st["years"] and str(exp["total_items"]) in st["sub"] and st["gridCols"] == 3,
                  {"years": st["years"], "sub": st["sub"], "gridCols": st["gridCols"]})
            shot(pg, "interact.stats.overview")

            # Top10 点击：视频走弹窗，音频走 Dock
            pg.locator(".stats-top-col:nth-child(1) .mini").first.click()
            pg.wait_for_timeout(800)
            v1 = pg.evaluate("({modal:document.getElementById('modal').classList.contains('open'), iframe:!!document.querySelector('#m-stage iframe'), title:document.getElementById('m-title').textContent})")
            check("stats-top-video-click", v1["modal"] and v1["iframe"] and v1["title"] == exp["top_v"][0], v1)
            if pg.locator(".modal-close").count():
                pg.locator(".modal-close").first.click()
            pg.wait_for_timeout(250)
            v2 = pg.evaluate("({modal:document.getElementById('modal').classList.contains('open'), iframe:document.querySelectorAll('#m-stage iframe').length})")
            check("stats-top-video-close", (not v2["modal"]) and v2["iframe"] == 0, v2)
            pg.locator(".stats-top-col:nth-child(2) .mini").first.click()
            pg.wait_for_timeout(1900)
            a1 = pg.evaluate("({dock:document.getElementById('dock').classList.contains('open'), title:document.getElementById('dk-title').textContent, modal:document.getElementById('modal').classList.contains('open')})")
            check("stats-top-audio-click", a1["dock"] and a1["title"] == exp["top_s"][0] and not a1["modal"], a1)
            shot(pg, "interact.stats.top10-dock")
            if pg.locator("#dk-close").count():
                pg.locator("#dk-close").click()
            pg.wait_for_timeout(400)
            a2 = pg.evaluate("({dock:document.getElementById('dock').classList.contains('open'), cur:document.querySelectorAll('.mini.is-current').length, title:document.getElementById('dk-title').textContent})")
            check("stats-top-audio-close", not a2["dock"] and a2["title"] == "", a2)

            # ---------- 3) 关于页内容核对 ----------
            pg.goto(base + "about.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)
            ab = pg.evaluate("""() => {
              const prs=[...document.querySelectorAll('.plat-row')];
              return {
                stmt:(document.querySelector('.about-statement')||{}).textContent||'',
                desc:(document.querySelector('.about-desc')||{}).textContent||'',
                seal:(document.querySelector('.about-seal')||{}).textContent||'',
                name:(document.querySelector('.about-sign-name')||{}).textContent||'',
                kicker:(document.querySelector('.about-kicker')||{}).textContent||'',
                plats:prs.map(r=>({p:r.getAttribute('data-platform'), href:r.getAttribute('href'), target:r.getAttribute('target'), rel:r.getAttribute('rel')||'',
                  name:(r.querySelector('.plat-name')||{}).textContent||'', handle:(r.querySelector('.plat-handle')||{}).textContent||'',
                  mv:(r.querySelector('.plat-metric b')||{}).textContent||'', mu:(r.querySelector('.plat-metric span')||{}).textContent||'',
                  img: r.querySelector('.plat-avatar img') ? {complete: r.querySelector('.plat-avatar img').complete, w: r.querySelector('.plat-avatar img').naturalWidth} : null})),
                stats:[...document.querySelectorAll('.about-stat')].map(c=>({v:c.querySelector('b').textContent, k:c.querySelector('span').textContent})),
                note:(document.querySelector('.about-note')||{}).textContent||'',
                sw:document.documentElement.scrollWidth
              };
            }""")
            check("about-original-content", ab["stmt"] == exp["about_body"] and ab["name"] == exp["about_name"] and ab["desc"] == exp["site_desc"]
                  and ab["note"] == exp["note"] and ab["seal"] == exp["about_name"][:2], {"stmtEqual": ab["stmt"] == exp["about_body"], "name": ab["name"], "seal": ab["seal"]})
            exp_rows = exp["plat_rows"]
            got_rows = [(p["p"], p["name"], p["href"], p["handle"], p["mv"], p["mu"]) for p in ab["plats"]]
            check("about-platforms-match", got_rows == exp_rows and all(p["target"] == "_blank" and "noopener" in p["rel"] for p in ab["plats"])
                  and all(p["img"] and p["img"]["complete"] and p["img"]["w"] > 0 for p in ab["plats"]),
                  {"got": got_rows, "imgs": [p["img"] for p in ab["plats"]]})
            got_stats = [(s["v"], s["k"]) for s in ab["stats"]]
            check("about-stats-match-snapshot", got_stats == exp["about_stats"], {"got": got_stats, "exp": exp["about_stats"]})
            pg.locator(".plat-row").first.hover()
            pg.wait_for_timeout(450)
            shot(pg, "interact.about.platform-hover")

            checks.append({"check": "desktop-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # ---------- 3.5) 英文站本地化核对 ----------
            ctx = new_ctx(b, 1440, 900, "en", "en-US")
            pg = ctx.new_page()
            en_errs = []
            attach(pg, en_errs)
            pg.goto(base + "en/stats.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(350)
            enst = pg.evaluate("""() => ({
              bigs: [...document.querySelectorAll('.stat-big')].map(e => e.textContent.trim()),
              plats: [...document.querySelectorAll('.stats-platform-block .plat-name')].map(e => e.textContent.trim())
            })""")
            check("en-stats-fmt-num", all(("万" not in v and "亿" not in v) for v in enst["bigs"]) and any(v.endswith("M") or v.endswith("K") for v in enst["bigs"]), enst["bigs"], "en")
            check("en-stats-platform-names", set(enst["plats"]) == {"Bilibili", "NetEase Cloud Music", "GitHub"}, enst["plats"], "en")
            pg.goto(base + "en/about.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(350)
            enab = pg.evaluate("""() => ({
              plats: [...document.querySelectorAll('.plat-row .plat-name')].map(e => e.textContent.trim()),
              metrics: [...document.querySelectorAll('.plat-row .plat-metric b')].map(e => e.textContent.trim())
            })""")
            check("en-about-platform-names", enab["plats"] == ["Bilibili", "NetEase Cloud Music", "GitHub"], enab["plats"], "en")
            check("en-about-metric-fmt-num", all(("万" not in v and "亿" not in v) for v in enab["metrics"]), enab["metrics"], "en")
            if en_errs:
                issues.append({"kind": "console", "locale": "en", "errors": en_errs[:5]})
            ctx.close()

            # ---------- 4) 移动端专项 ----------
            ctx = new_ctx(b, 390, 844, "zh-CN", "zh-CN", mobile=True)
            pg = ctx.new_page()
            attach(pg, [])
            pg.goto(base + "stats.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(350)
            mst = pg.evaluate("""() => { const cells=[...document.querySelectorAll('.stat-cell')]; return {sw:document.documentElement.scrollWidth,
              gridCols:getComputedStyle(document.querySelector('.stats-grid')).gridTemplateColumns.split(' ').length,
              minCell:Math.min(...cells.map(c=>c.getBoundingClientRect().width)), maxCell:Math.max(...cells.map(c=>c.getBoundingClientRect().width)),
              trendH:document.querySelector('.stats-trend-block').getBoundingClientRect().height,
              topRows:document.querySelectorAll('.stats-rank .mini').length}; }""")
            check("mobile-stats-layout", mst["sw"] <= 391 and mst["gridCols"] == 3 and mst["minCell"] > 80 and mst["trendH"] > 100 and mst["topRows"] == 20, mst)
            pg.goto(base + "about.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(350)
            mab = pg.evaluate("""() => { const prs=[...document.querySelectorAll('.plat-row')]; const sts=[...document.querySelectorAll('.about-stat')]; return {sw:document.documentElement.scrollWidth,
              platW:Math.min(...prs.map(r=>r.getBoundingClientRect().width)), metricVisible:prs.every(r=>{const m=r.querySelector('.plat-metric').getBoundingClientRect(); return m.width>20 && m.height>10;}),
              statsCount:sts.length, statsVisible:sts.every(s=>{const b=s.getBoundingClientRect(); return b.width>40 && b.height>20;}), seal:document.querySelector('.about-seal').getBoundingClientRect().width}; }""")
            check("mobile-about-layout", mab["sw"] <= 391 and mab["platW"] > 300 and mab["metricVisible"] and mab["statsCount"] == 5 and mab["statsVisible"] and mab["seal"] > 20, mab)
            pg.locator(".about-section").first.scroll_into_view_if_needed()
            pg.wait_for_timeout(250)
            shot(pg, "mobile.about.platforms")
            ctx.close()

            b.close()
        report = {"checks": checks, "issues": issues, "shots": shots}
        with open(os.path.join(out, "stats_about_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("stats_about_audit：%d 项检查，%d 问题，%d 张截图 -> %s" % (len(checks), len(issues), len(shots), out))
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
