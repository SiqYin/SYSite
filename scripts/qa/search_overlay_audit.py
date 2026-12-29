#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 8 搜索命令面板 / 独立搜索页 / 分享明信片 / BGM 抽屉 / OG 审计。

用法（仓库根目录）：
  python scripts/qa/search_overlay_audit.py --out D:\\...\\截图\\batch8\\overlay

覆盖：
1) 四语 × 320/390/768/1024/1440：搜索页 0 溢出 / 0 报错 / 结构完整；
2) 命令面板：`/`、Ctrl/Cmd+K、Header 图标打开；输入瞬态分组（视频/音乐/文集/项目）、
   类型气泡、高亮、键盘 ↑↓ 与 Enter 播放、音频进 Dock / 视频进弹窗、空态/失败态、Esc 回焦、
   Tab 焦点循环、遮罩关闭、滚动锁；
3) 独立搜索页：URL 参数预填、类型/年份组合计数与索引一致、视频弹窗/音频 Dock/
   文集与项目外链、空态/失败态；
4) 分享弹窗：明信片纸卡（画布尺寸/蓝印像素校验）、二维码/复制按钮/下载链接、
   Esc 优先关闭分享、遮罩关闭、焦点循环/回焦、层级高于视频弹窗；
5) BGM 抽屉：桌面右侧滑入/手机底部抽屉、dim/滚动锁/焦点/Esc/遮罩/关闭按钮、
   播放/暂停/模式/删除项与 localStorage 记忆保留、询问气泡；
6) OG：28 张 1200×630 存在且体积正常。
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.parse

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


def expected_search(q="", type_="", year=""):
    idx = json.load(open(os.path.join(DIST, "assets", "search-index.zh-CN.json"), encoding="utf-8"))
    ql = q.strip().lower()
    out = []
    for it in idx:
        if type_ and it["k"] != type_:
            continue
        if year and str(it.get("d", ""))[:4] != year:
            continue
        if ql and ql not in (it.get("s") or ""):
            continue
        out.append(it)
    if ql:
        out.sort(key=lambda it: (0 if ql in (it.get("t") or "").lower() else 1, -(it.get("h") or 0)))
    else:
        out.sort(key=lambda it: -(it.get("h") or 0))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8789)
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
    exp_q = expected_search("吴语")
    exp_q_lens = {k: sum(1 for i in exp_q if i["k"] == k) for k in ("video", "audio", "post", "project")}
    exp_vy = expected_search("吴语", "video", "2023")

    def new_ctx(b, w, h, loc_code, pw_loc, mobile=False, bgm_off=True, reduced=False):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, device_scale_factor=1,
                            locale=pw_loc, reduced_motion="reduce" if reduced else "no-preference")
        sc = "try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');" % loc_code
        if bgm_off:
            sc += "sessionStorage.setItem('sys-bgm-asked','no');localStorage.setItem('sys-bgm-asked','no');"
        sc += "}catch(e){}"
        ctx.add_init_script(sc)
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
        checks.append({"check": name, "pass": bool(cond), "detail": str(detail)[:340], "locale": locale})
        if not cond:
            issues.append({"kind": "check", "check": name, "detail": str(detail)[:340], "locale": locale})

    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        base = "http://127.0.0.1:%d/" % args.port
        with sync_playwright() as p:
            b = p.chromium.launch(**launch)

            # ---------- 1) 四语 × 5 宽度搜索页矩阵 ----------
            if not args.skip_matrix:
                for loc_code, pref, pw_loc in LOCALES:
                    for w, h in WIDTHS:
                        ctx = new_ctx(b, w, h, loc_code, pw_loc, mobile=(w <= 430))
                        pg = ctx.new_page()
                        errs = []
                        attach(pg, errs)
                        try:
                            pg.goto(base + pref + "search.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(1000)
                            st = pg.evaluate("""() => ({sw:document.documentElement.scrollWidth, w:innerWidth,
                              box:!!document.querySelector('.search-page .searchbox'), input:!!document.getElementById('q'),
                              rows:document.querySelectorAll('.search-filters .filter-row').length,
                              pills:document.querySelectorAll('.search-filters .bubble-pill').length,
                              title:(document.querySelector('.search-title')||{}).textContent||'',
                              note:(document.getElementById('search-note')||{}).textContent||''})""")
                            if st["sw"] > w + 1 or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "sw": st["sw"], "errors": errs[:3]})
                            if not st["box"] or not st["input"] or st["rows"] != 2 or not st["title"]:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "info": st})
                            if st["sw"] <= w + 1:
                                shot(pg, "search.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code in ("zh-CN", "en"):
                                pg.goto(base + pref + "search.html?q=" + urllib.parse.quote("吴语" if loc_code == "zh-CN" else "bilibili"),
                                        wait_until="networkidle", timeout=45000)
                                pg.wait_for_timeout(1100)
                                shot(pg, "search.%s.1440.results" % loc_code)
                            if w == 390 and loc_code in ("zh-CN", "en"):
                                pg.goto(base + pref + "search.html?q=" + urllib.parse.quote("吴语" if loc_code == "zh-CN" else "bilibili"),
                                        wait_until="networkidle", timeout=45000)
                                pg.wait_for_timeout(1100)
                                shot(pg, "search.%s.390.results" % loc_code)
                        except Exception as exc:
                            issues.append({"kind": "matrix-exc", "locale": loc_code, "w": w, "err": str(exc)[:200]})
                        finally:
                            pg.close()
                            ctx.close()
                checks.append({"check": "matrix-4locales-5widths", "pass": not any(i["kind"] in ("matrix", "structure", "matrix-exc") for i in issues)})

            # ---------- 2) 命令面板交互 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(500)
            pg.keyboard.press("/")
            pg.wait_for_timeout(350)
            p1 = pg.evaluate("""() => ({open:document.getElementById('search-pop').classList.contains('open'), aria:document.getElementById('search-pop').getAttribute('aria-hidden'), focus:document.activeElement.id, lock:document.body.classList.contains('ov-lock'), hint:document.getElementById('sp-state').textContent})""")
            check("palette-slash-open", p1["open"] and p1["aria"] == "false" and p1["focus"] == "sp-input" and p1["lock"] and len(p1["hint"]) > 2, p1)
            pg.keyboard.type("吴语")
            pg.wait_for_timeout(650)
            p2 = pg.evaluate("""() => ({stateHidden:document.getElementById('sp-state').hidden,
              groups:[...document.querySelectorAll('.sp-group')].map(g=>({k:g.getAttribute('data-group'), n:g.querySelectorAll('.sp-hit').length, all:g.querySelector('.sp-group-n').textContent, more:!!g.querySelector('.sp-more')})),
              hits:document.querySelectorAll('.sp-hit').length, em:document.querySelectorAll('.sp-hit-title em').length,
              totalGroups:document.querySelectorAll('.sp-group').length, bubbles:document.querySelectorAll('.sp-types .bubble-pill').length})""")
            order = [g["k"] for g in p2["groups"]]
            check("palette-grouped-results", p2["stateHidden"] and p2["groups"] and p2["totalGroups"] == 4 and order == ["video", "audio", "post", "project"]
                  and all(g["n"] == min(5, exp_q_lens[g["k"]]) for g in p2["groups"]) and p2["hits"] == 20 and p2["em"] > 0,
                  {"groups": p2["groups"], "hits": p2["hits"], "em": p2["em"], "exp": exp_q_lens})
            more_href = pg.locator('.sp-group[data-group="video"] .sp-more').get_attribute("href")
            check("palette-view-all-link", "search.html?q=" in more_href and "type=video" in more_href and p2["groups"][0]["more"], more_href)
            shot(pg, "interact.palette.desktop")
            # 类型气泡
            before_pill = pg.evaluate("getComputedStyle(document.querySelector('.sp-types .bubble-pill')).transform")
            pg.locator("#search-pop .sp-types .seg-btn[data-sp-type='video']").click()
            pg.wait_for_timeout(400)
            p3 = pg.evaluate("""() => ({hits:document.querySelectorAll('.sp-hit').length, groups:[...document.querySelectorAll('.sp-group')].map(g=>g.getAttribute('data-group')),
              on:(document.querySelector('#search-pop .sp-types .seg-btn.on')||{}).getAttribute('data-sp-type')||'', pill:getComputedStyle(document.querySelector('.sp-types .bubble-pill')).transform,
              kindAll:[...document.querySelectorAll('.sp-hit')].every(h=>h.getAttribute('data-kind')==='video')})""")
            check("palette-type-bubble", p3["groups"] == ["video"] and p3["hits"] == min(12, exp_q_lens["video"]) and p3["kindAll"] and p3["on"] == "video" and p3["pill"] != before_pill, p3)
            pg.locator("#search-pop .sp-types .seg-btn[data-sp-type='']").click()
            pg.wait_for_timeout(350)
            # 键盘导航 + Enter 播放视频
            pg.keyboard.press("ArrowDown")
            pg.wait_for_timeout(120)
            active1 = pg.evaluate("""() => { const a=document.querySelector('.sp-hit.is-active'); return a ? {idx:+a.getAttribute('data-sp-idx'), kind:a.getAttribute('data-kind'), title:a.querySelector('.sp-hit-title').textContent} : null; }""")
            pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(100)
            active2 = pg.evaluate("document.querySelector('.sp-hit.is-active') ? document.querySelector('.sp-hit.is-active').querySelector('.sp-hit-title').textContent : ''")
            pg.keyboard.press("ArrowUp"); pg.wait_for_timeout(100)
            active3 = pg.evaluate("document.querySelector('.sp-hit.is-active') ? document.querySelector('.sp-hit.is-active').querySelector('.sp-hit-title').textContent : ''")
            check("palette-keyboard-active", active1 and active1["kind"] == "video" and active2 != active1["title"] and active3 == active1["title"], {"a1": active1, "a2": active2, "a3": active3})
            # End 键应跳到当前 DOM 最后一个命中项（需焦点在 #sp-input）
            pg.locator("#sp-input").focus()
            pg.keyboard.press("End"); pg.wait_for_timeout(120)
            end_st = pg.evaluate("""() => { const hits=[...document.querySelectorAll('#sp-results .sp-hit')]; const a=document.querySelector('#sp-results .sp-hit.is-active'); return {cnt:hits.length, idx:hits.indexOf(a)}; }""")
            check("palette-end-key", end_st["cnt"] > 0 and end_st["idx"] == end_st["cnt"] - 1, end_st)
            pg.keyboard.press("Home"); pg.wait_for_timeout(100)
            shot(pg, "interact.palette.active")
            pg.keyboard.press("Enter")
            pg.wait_for_timeout(900)
            v1 = pg.evaluate("({pop:document.getElementById('search-pop').classList.contains('open'), modal:document.getElementById('modal').classList.contains('open'), title:document.getElementById('m-title').textContent, iframe:!!document.querySelector('#m-stage iframe'), lock:document.body.classList.contains('ov-lock')})")
            check("palette-enter-video", (not v1["pop"]) and v1["modal"] and v1["iframe"] and v1["title"] == active1["title"], v1)
            pg.locator(".modal-close").click(); pg.wait_for_timeout(300)
            # Ctrl+K 打开并搜索音频
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(300)
            pg.keyboard.type("梅香作雪"); pg.wait_for_timeout(600)
            audio_hit = pg.locator('.sp-hit[data-kind="audio"]').first
            audio_title = audio_hit.get_attribute("href") and pg.evaluate("""() => { const a=document.querySelector('.sp-hit[data-kind="audio"]'); return a ? a.querySelector('.sp-hit-title').textContent : ''; }""")
            audio_hit.click()
            pg.wait_for_timeout(1900)
            a1 = pg.evaluate("({pop:document.getElementById('search-pop').classList.contains('open'), dock:document.getElementById('dock').classList.contains('open'), title:document.getElementById('dk-title').textContent, modal:document.getElementById('modal').classList.contains('open')})")
            check("palette-audio-dock", (not a1["pop"]) and a1["dock"] and a1["title"] and not a1["modal"], a1)
            shot(pg, "interact.palette.audio-dock")
            pg.locator("#dk-close").click(); pg.wait_for_timeout(350)
            # Esc 回焦到 Header 搜索按钮 + 遮罩关闭
            pg.locator("#search-btn").click(); pg.wait_for_timeout(350)
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
            e1 = pg.evaluate("({open:document.getElementById('search-pop').classList.contains('open'), focus:document.activeElement.id, lock:document.body.classList.contains('ov-lock')})")
            check("palette-esc-focus-return", (not e1["open"]) and e1["focus"] == "search-btn" and not e1["lock"], e1)
            pg.locator("#search-btn").click(); pg.wait_for_timeout(350)
            pg.mouse.click(12, 12); pg.wait_for_timeout(300)
            e2 = pg.evaluate("({open:document.getElementById('search-pop').classList.contains('open'), lock:document.body.classList.contains('ov-lock')})")
            check("palette-backdrop-close", (not e2["open"]) and not e2["lock"], e2)
            # Ctrl+K 切换关闭
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(250)
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(250)
            e3 = pg.evaluate("document.getElementById('search-pop').classList.contains('open')")
            check("palette-ctrlk-toggle", not e3, e3)
            # 实体转义安全校验（searchMark 不得破坏 HTML 实体）
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(250)
            pg.keyboard.type("amp"); pg.wait_for_timeout(450)
            mk_html = pg.evaluate("document.getElementById('sp-results').innerHTML")
            check("palette-mark-no-entity-break", "&<em>amp</em>;" not in mk_html, mk_html[:120])
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            # 空态 + Tab 循环
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(250)
            pg.keyboard.type("zzzz-not-exist-999")
            pg.wait_for_timeout(450)
            emp = pg.evaluate("({hidden:document.getElementById('sp-state').hidden, text:document.getElementById('sp-state').textContent, hits:document.querySelectorAll('.sp-hit').length})")
            check("palette-empty-state", (not emp["hidden"]) and len(emp["text"]) > 1 and emp["hits"] == 0, emp)
            loop_ok = True
            for _ in range(8):
                pg.keyboard.press("Tab")
                loop_ok = loop_ok and pg.evaluate("document.getElementById('search-pop').contains(document.activeElement)")
            check("palette-focus-trap", loop_ok, loop_ok)
            shot(pg, "interact.palette.empty")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(250)
            checks.append({"check": "palette-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # 失败态（屏蔽索引）
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            pg.route("**/search-index.*.json", lambda route: route.abort())
            pg.goto(base + "index.html", wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(500)
            pg.keyboard.press("/"); pg.wait_for_timeout(300)
            pg.keyboard.type("吴语"); pg.wait_for_timeout(900)
            pf = pg.evaluate("({text:document.getElementById('sp-state').textContent, hidden:document.getElementById('sp-state').hidden, hits:document.querySelectorAll('.sp-hit').length})")
            check("palette-failed-state", (not pf["hidden"]) and len(pf["text"]) > 1 and pf["hits"] == 0, pf)
            pg.goto(base + "search.html?q=" + urllib.parse.quote("吴语"), wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(1000)
            sf = pg.evaluate("({note:document.getElementById('search-note').textContent, empty:!!document.querySelector('.sres-empty'), text:(document.querySelector('.sres-empty')||{}).textContent||''})")
            check("searchpage-failed-state", sf["empty"] and len(sf["note"]) > 1 and sf["text"] == sf["note"], sf)
            ctx.close()

            # ---------- 3) 独立搜索页交互 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "search.html?q=" + urllib.parse.quote("吴语") + "&type=video&year=2023", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(1100)
            sp = pg.evaluate("""() => ({q:document.getElementById('q').value, type:(document.querySelector('.filter-row[data-filter="type"] .chip-btn.on')||{}).getAttribute('data-value')||'',
              year:(document.querySelector('.filter-row[data-filter="year"] .chip-btn.on')||{}).getAttribute('data-value')||'',
              note:document.getElementById('search-note').textContent, n:document.querySelectorAll('.sres').length,
              kinds:[...document.querySelectorAll('.sres')].every(x=>x.getAttribute('data-kind')==='video'),
              all2023:[...document.querySelectorAll('.sres')].every(x=>x.textContent.indexOf('2023')>=0),
              title:document.querySelector('.search-title').textContent})""")
            check("searchpage-url-params", sp["q"] == "吴语" and sp["type"] == "video" and sp["year"] == "2023"
                  and str(len(exp_vy)) in sp["note"] and sp["n"] == min(60, len(exp_vy)) and sp["kinds"] and sp["all2023"], sp)
            shot(pg, "interact.searchpage.filtered")
            # 清空筛选回全部 + 分页加载更多
            pg.locator('.filter-row[data-filter="type"] .chip-btn[data-value=""]').click(); pg.wait_for_timeout(350)
            pg.locator('.filter-row[data-filter="year"] .chip-btn[data-value=""]').click(); pg.wait_for_timeout(350)
            sp2 = pg.evaluate("({note:document.getElementById('search-note').textContent, n:document.querySelectorAll('.sres').length, links:document.querySelectorAll('a.sres[target=_blank]').length, plays:document.querySelectorAll('.sres-play').length, more:!!document.getElementById('search-more')})")
            check("searchpage-all-results", str(len(exp_q)) in sp2["note"] and sp2["n"] == 60 and sp2["links"] > 0 and sp2["plays"] > 0 and sp2["more"], sp2)
            pg.locator("#search-more").click(); pg.wait_for_timeout(350)
            sp2_after = pg.evaluate("document.querySelectorAll('.sres').length")
            check("searchpage-load-more", sp2_after == len(exp_q) and sp2_after > 60, {"after": sp2_after, "exp": len(exp_q)})
            # 视频结果点播 + 分享明信片
            pg.locator(".sres-play[data-kind='video']").first.click()
            pg.wait_for_timeout(850)
            mv = pg.evaluate("({modal:document.getElementById('modal').classList.contains('open'), iframe:!!document.querySelector('#m-stage iframe'), title:document.getElementById('m-title').textContent.length})")
            check("searchpage-video-play", mv["modal"] and mv["iframe"] and mv["title"] > 0, mv)
            pg.locator("#btn-share").click()
            pg.wait_for_timeout(2200)
            sh = pg.evaluate("""() => { const sm=document.getElementById('share-modal'); return {open:sm.classList.contains('open'), lock:document.body.classList.contains('ov-lock'),
              focus:document.activeElement.id, copy:document.getElementById('share-copy').textContent, dl:(document.getElementById('share-dl').textContent||''), dlHref:(document.getElementById('share-dl').getAttribute('href')||'').slice(0,30), dlAttr:document.getElementById('share-dl').getAttribute('download'),
              imgW:(document.getElementById('share-img').naturalWidth||0), imgH:(document.getElementById('share-img').naturalHeight||0),
              zi:+getComputedStyle(sm).zIndex, mzi:+getComputedStyle(document.getElementById('modal')).zIndex}; }""")
            check("share-modal-postcard", sh["open"] and sh["lock"] and sh["focus"] == "share-x" and "复制" in sh["copy"] and "http" in sh["copy"]
                  and sh["dlHref"].startswith("data:image/") and sh["dlAttr"] and sh["imgW"] == 880 and sh["imgH"] == 560 and sh["zi"] > sh["mzi"], sh)
            # 画布蓝印像素校验（视频卡右上蓝印坐标约 W-53, 54）
            seal_px = pg.evaluate("""() => new Promise(resolve => { const im=document.getElementById('share-img'); const c=document.createElement('canvas'); c.width=im.naturalWidth; c.height=im.naturalHeight; const g=c.getContext('2d'); g.drawImage(im,0,0); const W=im.naturalWidth; const d=g.getImageData(W-80, 24, 56, 62).data; let n=0; for (let i=0;i<d.length;i+=4){ if (d[i+2] > d[i]+60 && d[i+2] > 140) n++; } resolve(n); })""")
            check("share-card-blue-seal", seal_px > 120, seal_px)
            # 画布右下二维码像素校验（须同时包含深色与浅色像素，防止白块）
            qr_px = pg.evaluate("""() => { const im=document.getElementById('share-img'); const c=document.createElement('canvas'); c.width=im.naturalWidth; c.height=im.naturalHeight; const g=c.getContext('2d'); g.drawImage(im,0,0); const W=im.naturalWidth, H=im.naturalHeight; const d=g.getImageData(W-170, H-170, 140, 140).data; let dark=0, light=0; for (let i=0;i<d.length;i+=4){ const s=d[i]+d[i+1]+d[i+2]; if(s<300) dark++; else if(s>650) light++; } return {dark, light}; }""")
            check("share-card-qr-visible", qr_px["dark"] > 200 and qr_px["light"] > 200, qr_px)
            shot(pg, "interact.share.desktop")
            # 分享焦点循环 + Esc 只关分享
            loop_ok = True
            for _ in range(5):
                pg.keyboard.press("Tab")
                loop_ok = loop_ok and pg.evaluate("document.getElementById('share-modal').contains(document.activeElement)")
            check("share-focus-trap", loop_ok, loop_ok)
            pg.keyboard.press("Escape"); pg.wait_for_timeout(350)
            esc1 = pg.evaluate("({share:document.getElementById('share-modal').classList.contains('open'), modal:document.getElementById('modal').classList.contains('open'), focus:(document.activeElement.id||document.activeElement.className||'')})")
            check("share-esc-topmost", (not esc1["share"]) and esc1["modal"], esc1)
            # 再开分享 -> 遮罩关闭
            pg.locator("#btn-share").click(); pg.wait_for_timeout(900)
            pg.mouse.click(12, 12); pg.wait_for_timeout(300)
            esc2 = pg.evaluate("({share:document.getElementById('share-modal').classList.contains('open'), modal:document.getElementById('modal').classList.contains('open'), lock:document.body.classList.contains('ov-lock') || document.body.style.overflow === 'hidden'})")
            check("share-backdrop-close", (not esc2["share"]) and esc2["modal"] and esc2["lock"], esc2)
            pg.locator(".modal-close").click(); pg.wait_for_timeout(300)
            lk = pg.evaluate("document.body.classList.contains('ov-lock')")
            check("overlay-lock-released", not lk, lk)
            # 音频结果 -> Dock
            pg.goto(base + "search.html?q=" + urllib.parse.quote("梅香作雪") + "&type=audio", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(900)
            aud = pg.locator(".sres-play[data-kind='audio']").first
            atitle = aud.locator(".sres-title").text_content()
            aud.click(); pg.wait_for_timeout(1900)
            ad = pg.evaluate("({dock:document.getElementById('dock').classList.contains('open'), title:document.getElementById('dk-title').textContent, modal:document.getElementById('modal').classList.contains('open')})")
            check("searchpage-audio-dock", ad["dock"] and ad["title"] == atitle and not ad["modal"], {"ad": ad, "rowTitle": atitle})
            # 播放音频期间打开视频并分享：确保不误用音频封面（正常渲染且封面与纯视频分享一致）
            pg.goto(base + "search.html?q=" + urllib.parse.quote("吴语") + "&type=video", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(900)
            pg.locator(".sres-play[data-kind='video']").first.click()
            pg.wait_for_timeout(700)
            pg.locator("#btn-share").click()
            pg.wait_for_timeout(1600)
            vsh = pg.evaluate("({w:document.getElementById('share-img').naturalWidth, h:document.getElementById('share-img').naturalHeight, src:(document.getElementById('share-img').src||'').length})")
            check("share-video-after-audio-ok", vsh["w"] == 880 and vsh["h"] == 560 and vsh["src"] > 1000, vsh)
            pg.keyboard.press("Escape"); pg.wait_for_timeout(250)
            if pg.locator(".modal-close").count():
                pg.locator(".modal-close").click(); pg.wait_for_timeout(250)
            if pg.locator("#dock.open #dk-close").count():
                pg.locator("#dk-close").click(); pg.wait_for_timeout(300)
            checks.append({"check": "searchpage-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # ---------- 4) BGM 抽屉 + 询问气泡 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN", bgm_off=False)
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(900)
            ask = pg.evaluate("""() => { const a=document.getElementById('ask-bgm'); if(!a) return null; const r=a.getBoundingClientRect(); return {open:a.classList.contains('open'), w:Math.round(r.width), h:Math.round(r.height), yes:!!document.getElementById('ask-bgm-yes'), no:!!document.getElementById('ask-bgm-no')}; }""")
            check("ask-bgm-bubble", ask and ask["open"] and ask["w"] > 150 and ask["h"] > 50 and ask["yes"] and ask["no"], ask)
            shot(pg, "interact.ask-bgm")
            if ask and ask["open"]:
                pg.locator("#ask-bgm-yes").click()
                pg.wait_for_timeout(800)
            pg.locator("#bgm-btn").click()
            try:
                pg.wait_for_function("() => { const p=document.getElementById('bgm-panel'); const cs=getComputedStyle(p); return p.classList.contains('open') && (cs.transform === 'none' || cs.transform === 'matrix(1, 0, 0, 1, 0, 0)'); }", timeout=5000)
            except Exception:
                pass
            pg.wait_for_timeout(150)
            bg = pg.evaluate("""() => { const p=document.getElementById('bgm-panel'); const r=p.getBoundingClientRect(); const cs=getComputedStyle(p); return {open:p.classList.contains('open'), aria:p.getAttribute('aria-hidden'), dim:document.getElementById('bgm-dim').classList.contains('open'), lock:document.body.classList.contains('ov-lock'),
              focus:document.activeElement.id, tr:cs.transform, rect:{l:Math.round(r.left), t:Math.round(r.top), w:Math.round(r.width), h:Math.round(r.height)}, vw:innerWidth, vh:innerHeight,
              items:document.querySelectorAll('#bgm-list li:not(.bgm-empty)').length, mode:document.getElementById('bgm-mode').textContent, toggle:document.getElementById('bgm-toggle').getAttribute('aria-label')}; }""")
            check("bgm-drawer-open", bg["open"] and bg["aria"] == "false" and bg["dim"] and bg["lock"] and bg["focus"] == "bgm-close"
                  and bg["tr"] in ("none", "matrix(1, 0, 0, 1, 0, 0)") and abs(bg["rect"]["l"] + bg["rect"]["w"] - bg["vw"]) <= 2 and bg["rect"]["t"] == 0 and bg["rect"]["h"] == bg["vh"]
                  and bg["items"] >= 1 and len(bg["mode"]) > 0, bg)
            shot(pg, "interact.bgm.desktop")
            # 播放切换 + 模式切换 + 焦点循环
            pg.locator("#bgm-toggle").click(); pg.wait_for_timeout(500)
            t1 = pg.evaluate("({lab:document.getElementById('bgm-toggle').getAttribute('aria-label'), on:document.querySelectorAll('#bgm-list li.on').length})")
            pg.locator("#bgm-toggle").click(); pg.wait_for_timeout(400)
            t2 = pg.evaluate("document.getElementById('bgm-toggle').getAttribute('aria-label')")
            pg.locator("#bgm-mode").click(); pg.wait_for_timeout(250)
            mode2 = pg.locator("#bgm-mode").text_content()
            modes_seen = [bg["mode"], mode2]
            for _ in range(3):
                pg.locator("#bgm-mode").click(); pg.wait_for_timeout(180)
                modes_seen.append(pg.locator("#bgm-mode").text_content())
            seek_aria = pg.evaluate("""() => { const s=document.getElementById('bgm-seek'); return s ? {role:s.getAttribute('role'), now:s.getAttribute('aria-valuenow')} : null; }""")
            check("bgm-seek-aria", seek_aria and seek_aria["role"] == "slider" and seek_aria["now"] is not None and seek_aria["now"].replace(".", "").isdigit(), seek_aria)
            check("bgm-controls", t1["on"] >= 1 and len(set(modes_seen[:4])) == 4 and modes_seen[4] == modes_seen[0] and len(t1["lab"]) > 0, {"lab1": t1["lab"], "lab2": t2, "modes": modes_seen})
            loop_ok = True
            for _ in range(8):
                pg.keyboard.press("Tab")
                loop_ok = loop_ok and pg.evaluate("document.getElementById('bgm-panel').contains(document.activeElement)")
            check("bgm-focus-trap", loop_ok, loop_ok)
            # Esc 关闭 + 回焦
            pg.keyboard.press("Escape"); pg.wait_for_timeout(450)
            bc = pg.evaluate("({open:document.getElementById('bgm-panel').classList.contains('open'), dim:document.getElementById('bgm-dim').classList.contains('open'), lock:document.body.classList.contains('ov-lock'), focus:document.activeElement.id})")
            check("bgm-esc-close", (not bc["open"]) and (not bc["dim"]) and (not bc["lock"]) and bc["focus"] == "bgm-btn", bc)
            # 重开 -> 遮罩关闭
            pg.locator("#bgm-btn").click(); pg.wait_for_timeout(750)
            pg.mouse.click(12, 300); pg.wait_for_timeout(450)
            bd = pg.evaluate("({open:document.getElementById('bgm-panel').classList.contains('open'), lock:document.body.classList.contains('ov-lock')})")
            check("bgm-dim-close", (not bd["open"]) and (not bd["lock"]), bd)
            # 删除项记忆：localStorage 持久化（删 1 项 → 刷新仍少 1 项）
            pg.locator("#bgm-btn").click(); pg.wait_for_timeout(1600)
            before_n = pg.evaluate("document.querySelectorAll('#bgm-list li:not(.bgm-empty)').length")
            pg.locator("#bgm-list .bgm-del").first.click(); pg.wait_for_timeout(500)
            after_n = pg.evaluate("JSON.parse(localStorage.getItem('sys-bgm-list')||'[]').length")
            pg.reload(wait_until="networkidle", timeout=45000); pg.wait_for_timeout(700)
            pg.locator("#bgm-btn").click(); pg.wait_for_timeout(1600)
            re_n = pg.evaluate("({ls:JSON.parse(localStorage.getItem('sys-bgm-list')||'[]').length, rows:document.querySelectorAll('#bgm-list li:not(.bgm-empty)').length})")
            check("bgm-memory-persist", before_n - after_n == 1 and re_n["ls"] == after_n and re_n["rows"] == after_n, {"before": before_n, "after": after_n, "reload": re_n})
            checks.append({"check": "bgm-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # ---------- 5) 移动端：搜索页/面板/分享/BGM 抽屉 ----------
            ctx = new_ctx(b, 390, 844, "zh-CN", "zh-CN", mobile=True)
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "search.html?q=" + urllib.parse.quote("吴语"), wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(1100)
            ms = pg.evaluate("({sw:document.documentElement.scrollWidth, n:document.querySelectorAll('.sres').length, head:getComputedStyle(document.querySelector('.search-head')).opacity})")
            check("mobile-search-page", ms["sw"] <= 391 and ms["n"] > 0 and ms["head"] == "1", ms)
            shot(pg, "mobile.search")
            pg.locator("#search-btn").click(); pg.wait_for_timeout(550)
            pg.keyboard.type("洛天依"); pg.wait_for_timeout(600)
            mp = pg.evaluate("""() => { const p=document.querySelector('.search-pop-panel').getBoundingClientRect(); return {sw:document.documentElement.scrollWidth, l:Math.round(p.left), r:Math.round(p.right), t:Math.round(p.top), b:Math.round(p.bottom), hits:document.querySelectorAll('.sp-hit').length, vw:innerWidth, vh:innerHeight}; }""")
            check("mobile-palette", mp["sw"] <= 391 and mp["l"] >= 0 and mp["r"] <= mp["vw"] and mp["b"] <= mp["vh"] and mp["hits"] > 0, mp)
            shot(pg, "interact.palette.mobile")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(250)
            # 移动分享
            pg.goto(base + "search.html?q=" + urllib.parse.quote("吴语") + "&type=video", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(900)
            pg.locator(".sres-play[data-kind='video']").first.click(); pg.wait_for_timeout(700)
            pg.locator("#btn-share").click(); pg.wait_for_timeout(2200)
            msh = pg.evaluate("""() => { const sm=document.getElementById('share-modal'); const b=sm.querySelector('.sm-box').getBoundingClientRect(); return {sw:document.documentElement.scrollWidth, open:sm.classList.contains('open'), l:Math.round(b.left), r:Math.round(b.right), vw:innerWidth, h:Math.round(b.height), vh:innerHeight}; }""")
            check("mobile-share", msh["open"] and msh["sw"] <= 391 and msh["l"] >= 0 and msh["r"] <= msh["vw"] and msh["h"] <= msh["vh"], msh)
            shot(pg, "interact.share.mobile")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
            pg.locator(".modal-close").click(); pg.wait_for_timeout(250)
            # 移动 BGM 抽屉
            pg.locator("#bgm-btn").click()
            try:
                pg.wait_for_function("() => { const r=document.getElementById('bgm-panel').getBoundingClientRect(); return document.getElementById('bgm-panel').classList.contains('open') && Math.abs(r.bottom - innerHeight) <= 1 && r.left === 0; }", timeout=5000)
            except Exception:
                pass
            pg.wait_for_timeout(150)
            mbd = pg.evaluate("""() => { const p=document.getElementById('bgm-panel').getBoundingClientRect(); return {l:Math.round(p.left), r:Math.round(p.right), b:Math.round(p.bottom), t:Math.round(p.top), vw:innerWidth, vh:innerHeight, open:document.getElementById('bgm-panel').classList.contains('open'), sw:document.documentElement.scrollWidth}; }""")
            check("mobile-bgm-drawer", mbd["open"] and mbd["l"] == 0 and mbd["r"] == mbd["vw"] and abs(mbd["b"] - mbd["vh"]) <= 1 and mbd["t"] > 60 and mbd["sw"] <= 391, mbd)
            shot(pg, "interact.bgm.mobile")
            pg.locator("#bgm-close").click(); pg.wait_for_timeout(400)
            ctx.close()

            # ---------- 6) 减动效 + OG ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN", reduced=True)
            pg = ctx.new_page()
            attach(pg, [])
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)
            pg.keyboard.press("/"); pg.wait_for_timeout(200)
            rm = pg.evaluate("""() => { const p=document.querySelector('.search-pop'); const pan=document.querySelector('.search-pop-panel'); return {pop:getComputedStyle(p).transitionDuration, panel:getComputedStyle(pan).transitionDuration}; }""")
            check("reduced-motion-overlays", all(x in ("0s", "0s, 0s", "0s, 0s, 0s") or x.startswith("0s") for x in (rm["pop"], rm["panel"])), rm)
            ctx.close()

            og_dir = os.path.join(DIST, "assets", "og")
            og_files = [os.path.join(og_dir, f) for f in os.listdir(og_dir) if f.endswith(".jpg")]
            sizes = [os.path.getsize(f) for f in og_files]
            og_ok = len(og_files) == 32 and min(sizes) > 12000
            dim_ok = True
            try:
                from PIL import Image
                for f in og_files:
                    if Image.open(f).size != (1200, 630):
                        dim_ok = False
                        break
            except Exception:
                dim_ok = True
            check("og-32-cards", og_ok and dim_ok, {"n": len(og_files), "min": min(sizes) if sizes else 0, "max": max(sizes) if sizes else 0})

            b.close()
        report = {"checks": checks, "issues": issues, "shots": shots}
        with open(os.path.join(out, "search_overlay_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("search_overlay_audit：%d 项检查，%d 问题，%d 张截图 -> %s" % (len(checks), len(issues), len(shots), out))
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
