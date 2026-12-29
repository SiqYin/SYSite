#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 4 音乐页 + 播放体系审计（Dock / 聆听室 / 歌词 / 筛选排序 / 失败降级）。

用法（仓库根目录）：
  python scripts/qa/music_audit.py --out D:\\...\\截图\\batch4\\music

覆盖：
1) 四语 × 320/390/768/1024/1440：音乐页无横向溢出、无脚本报错、结构完整；
2) 桌面交互：播放全部 / 筛选计数与气泡 / 排序 / 列表-按年视图 / Dock 播控 / 歌词跟随 /
   译文开关 / 音质 / 分享 / 加入 BGM / 焦点循环 / Esc / 关闭复位；
3) 移动端：两行 Dock、关闭按钮可见、聆听室可滚动无溢出、横屏可用；
4) 失败态：音源被拦截时 Dock 与聆听室都出现提示，可重试或改用官方播放器；
5) BGM 互斥：起播站内音频暂停 BGM，关闭 Dock 后恢复；
6) prefers-reduced-motion：黑胶与过渡停用。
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
LYRIC_SONG = "2700057164"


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

    def new_ctx(b, w, h, loc_code, pw_loc, mobile=False, reduced=False, bgm_off=True):
        kw = {"viewport": {"width": w, "height": h}, "is_mobile": mobile, "device_scale_factor": 1,
              "locale": pw_loc, "reduced_motion": "reduce" if reduced else "no-preference"}
        ctx = b.new_context(**kw)
        script = "try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');" % loc_code
        if bgm_off:
            script += "sessionStorage.setItem('sys-bgm-asked','no');localStorage.setItem('sys-bgm-asked','no');"
        script += "}catch(e){}"
        ctx.add_init_script(script)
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
        checks.append({"check": name, "pass": bool(cond), "detail": str(detail)[:300], "locale": locale})
        if not cond:
            issues.append({"kind": "check", "check": name, "detail": str(detail)[:300], "locale": locale})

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
                            pg.goto(base + pref + "music.html", wait_until="networkidle", timeout=45000)
                            pg.wait_for_timeout(300)
                            info = pg.evaluate("""() => {
                              const rows = document.querySelectorAll('.track-row');
                              const fr = [...document.querySelectorAll('.music-filters .filter-row')];
                              const now = document.querySelector('.music-now');
                              return {
                                sw: document.documentElement.scrollWidth, w: window.innerWidth,
                                rows: rows.length, filters: fr.length,
                                filterLines: fr.map(r => ({ h: r.clientHeight, sw: r.scrollWidth, cw: r.clientWidth })),
                                segs: document.querySelectorAll('.music-page .seg').length,
                                playAll: !!document.querySelector('[data-play-all]'),
                                sticky: now ? getComputedStyle(now).position : '',
                                title: (document.querySelector('.music-title') || {}).textContent || '',
                                count: (document.getElementById('music-count') || {}).textContent || '',
                                pills: document.querySelectorAll('.music-page .bubble-pill.has-x, .music-page .bubble-pill').length,
                                dockClosed: !document.getElementById('dock').classList.contains('open')
                              };
                            }""")
                            ov = info["sw"] > w + 1
                            if ov or errs:
                                issues.append({"kind": "matrix", "locale": loc_code, "w": w, "overflow": ov,
                                               "sw": info["sw"], "errors": errs[:3]})
                            if info["rows"] != 43 or info["filters"] != 2 or not info["playAll"]:
                                issues.append({"kind": "structure", "locale": loc_code, "w": w, "info": info})
                            # 筛选行必须单行（不允许再出现多行胶囊海）
                            for fr in info["filterLines"]:
                                if fr["h"] > 46:
                                    issues.append({"kind": "filter-multiline", "locale": loc_code, "w": w, "row": fr})
                            if info["sw"] <= w + 1:
                                shot(pg, "music.%s.%d.top" % (loc_code, w))
                            if w == 1440 and loc_code in ("zh-CN", "en"):
                                pg.evaluate("document.querySelector('.music-tools').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(250)
                                shot(pg, "music.%s.1440.list" % loc_code)
                            if w == 390 and loc_code == "zh-CN":
                                pg.evaluate("document.querySelector('.track-list').scrollIntoView({block:'start'})")
                                pg.wait_for_timeout(250)
                                shot(pg, "music.zh-CN.390.list")
                        except Exception as exc:
                            issues.append({"kind": "matrix-exc", "locale": loc_code, "w": w, "err": str(exc)[:200]})
                        finally:
                            pg.close()
                            ctx.close()
                checks.append({"check": "matrix-4locales-5widths", "pass": not any(i["kind"] in ("matrix", "structure", "filter-multiline", "matrix-exc") for i in issues)})

            # ---------- 2) 桌面交互（zh-CN） ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(400)

            def state():
                return pg.evaluate("""() => {
                  const a = document.querySelector('#op audio');
                  const now = document.querySelector('.track-row.is-current');
                  const pill = el => el ? getComputedStyle(el).transform : '';
                  return {
                    dock: document.getElementById('dock').classList.contains('open'),
                    room: document.getElementById('room').classList.contains('open'),
                    title: document.getElementById('dk-title').textContent,
                    nowTitle: document.getElementById('music-now-title').textContent,
                    state: document.getElementById('music-now-state').textContent,
                    curRow: now ? ((now.querySelector('.track-main') || now).getAttribute('data-title') || '') : '',
                    curCount: document.querySelectorAll('.track-row.is-current').length,
                    paused: a ? a.paused : null, src: a ? (a.currentSrc || '') : '',
                    cur: a ? a.currentTime : 0, dur: a ? a.duration : 0, muted: a ? a.muted : null,
                    lrc: document.querySelectorAll('.lyr-line').length,
                    on: (document.querySelector('.lyr-line.on') || {}).textContent || '',
                    count: document.getElementById('music-count').textContent,
                    noTr: document.getElementById('lyr-box').classList.contains('no-tr'),
                    noTt: document.getElementById('lyr-box').classList.contains('no-tt'),
                    toggleLab: document.getElementById('dk-toggle').getAttribute('aria-label'),
                    trStore: localStorage.getItem('sys-lyrics-tr'), ttStore: localStorage.getItem('sys-lyrics-tt'),
                    filtOut: document.querySelectorAll('.track-row.filtered-out').length
                  };
                }""")

            # 播放全部
            first_title = pg.locator(".track-row .track-main").first.get_attribute("data-title")
            pg.locator("[data-play-all]").click()
            pg.wait_for_timeout(2000)
            st = state()
            check("play-all-opens-dock", st["dock"] and st["curRow"] == first_title and not st["paused"], st)
            check("play-all-state-playing", st["toggleLab"] == "暂停" and ("播放" in st["state"] or "正在" in st["state"]), {"lab": st["toggleLab"], "state": st["state"]})
            shot(pg, "interact.dock")
            # 气泡滑行：初始位置
            seg_heats = pg.evaluate("""() => { const s=document.querySelector('.music-toolbar .sortbar .seg'); const p=s.querySelector('.bubble-pill'); return p ? getComputedStyle(p).transform + '|' + p.style.width : ''; }""")
            # 专辑筛选：点第 2 项
            album_pill_before = pg.evaluate("""() => { const r=document.querySelector('.music-filters .filter-row[data-filter="album"]'); const p=r.querySelector('.bubble-pill'); return p ? getComputedStyle(p).transform : ''; }""")
            album_chip = pg.locator('.music-filters .filter-row[data-filter="album"] .chip-btn').nth(1)
            album_val = album_chip.get_attribute("data-value")
            album_chip.click()
            pg.wait_for_timeout(400)
            st_f = state()
            bubble_album = pg.evaluate("""() => { const r=document.querySelector('.music-filters .filter-row[data-filter="album"]'); const p=r.querySelector('.bubble-pill'); return p ? getComputedStyle(p).transform : ''; }""")
            check("album-filter", st_f["filtOut"] > 0 and st_f["count"] != "43 / 43" and bubble_album != album_pill_before, {"val": album_val, "count": st_f["count"], "out": st_f["filtOut"], "pill": bubble_album, "before": album_pill_before})
            pg.locator('.music-filters .filter-row[data-filter="album"] .chip-btn[data-value=""]').click()
            pg.wait_for_timeout(300)
            # 年份筛选 + 计数
            pg.locator('#music .filter-row[data-filter="year"] .chip-btn').nth(1).click()
            pg.wait_for_timeout(350)
            y_st = state()
            y_label = pg.locator('#music .filter-row[data-filter="year"] .chip-btn.on').text_content()
            check("year-filter-count", y_st["filtOut"] > 0 and y_st["count"].endswith("/ 43") and y_label.isdigit(), {"count": y_st["count"], "year": y_label})
            pg.locator('#music .filter-row[data-filter="year"] .chip-btn[data-value=""]').click()
            pg.wait_for_timeout(300)
            # 排序
            first_before = pg.evaluate("document.querySelector('.track-row .track-main').getAttribute('data-title')")
            pg.locator('.music-toolbar .seg-btn[data-set-mode="time"]').click()
            pg.wait_for_timeout(450)
            first_after = pg.evaluate("document.querySelector('.track-row .track-main').getAttribute('data-title')")
            seg_heat_after = pg.evaluate("""() => { const s=document.querySelector('.music-toolbar .sortbar .seg'); const p=s.querySelector('.bubble-pill'); return p ? getComputedStyle(p).transform + '|' + p.style.width : ''; }""")
            dir_label = pg.locator('.music-toolbar .dir-btn [data-dir-label]').text_content()
            check("sort-time", first_before != first_after and "倒序" in dir_label, {"before": first_before, "after": first_after, "dir": dir_label})
            check("sort-bubble-slid", seg_heats != seg_heat_after, {"before": seg_heats, "after": seg_heat_after})
            pg.locator('.music-toolbar .dir-btn').click()
            pg.wait_for_timeout(400)
            dir_label2 = pg.locator('.music-toolbar .dir-btn [data-dir-label]').text_content()
            check("sort-dir-toggle", "正序" in dir_label2, dir_label2)
            pg.locator('.music-toolbar .seg-btn[data-set-mode="heat"]').click()
            pg.wait_for_timeout(350)
            pg.locator('.music-toolbar .dir-btn').click()
            pg.wait_for_timeout(350)
            # 视图：按年
            pg.locator('.music-toolbar .view-switch .seg-btn[data-set-view="timeline"]').click()
            pg.wait_for_timeout(350)
            marks = pg.evaluate("({marks: document.querySelectorAll('.track-list .year-mark').length, tl: document.querySelector('.track-list').classList.contains('timeline')})")
            check("view-timeline", marks["marks"] > 0 and marks["tl"], marks)
            shot(pg, "interact.timeline")
            pg.locator('.music-toolbar .view-switch .seg-btn[data-set-view="grid"]').click()
            pg.wait_for_timeout(300)
            marks2 = pg.evaluate("document.querySelectorAll('.track-list .year-mark').length")
            check("view-list-back", marks2 == 0, marks2)

            # Dock 播控：暂停/继续
            pg.locator("#dk-toggle").click(); pg.wait_for_timeout(350)
            s1 = state()
            pg.locator("#dk-toggle").click(); pg.wait_for_timeout(450)
            s2 = state()
            check("dock-pause-resume", s1["paused"] and not s2["paused"], {"paused": s1["paused"], "resumed": s2["paused"]})
            # 下一首/上一首
            t_before = state()["title"]
            pg.locator("#dk-next").click(); pg.wait_for_timeout(900)
            t_next = state()["title"]
            pg.locator("#dk-prev").click(); pg.wait_for_timeout(900)
            t_back = state()["title"]
            check("dock-next-prev", t_next != t_before and t_back == t_before, {"before": t_before, "next": t_next, "back": t_back})
            # 音量
            pg.locator("#dk-vol").click(); pg.wait_for_timeout(200)
            muted = state()["muted"]
            vol_lab = pg.locator("#dk-vol").get_attribute("aria-label")
            pg.locator("#dk-vol").click(); pg.wait_for_timeout(200)
            check("dock-mute", muted and "取消" in vol_lab, {"muted": muted, "label": vol_lab})
            # 换到有歌词的曲目（译文开关与歌词跟随都依赖歌词）
            pg.locator('.track-row[data-song="%s"] .track-main' % LYRIC_SONG).click()
            pg.wait_for_timeout(1700)
            sl = state()
            check("lyric-song-loaded", sl["lrc"] > 5, {"lrc": sl["lrc"], "title": sl["title"]})
            # 等音频真正开始推进、歌词出现当前行高亮（网络慢时首包可能晚 1–2 秒）
            try:
                pg.wait_for_function("() => !!document.querySelector('.lyr-line.on')", timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(200)
            # 译文开关（字音）；简中站无翻译歌词文件，#dk-tt 应隐藏
            pg.locator("#dk-tr").click(); pg.wait_for_timeout(150)
            tr_off = state()
            pg.locator("#dk-tr").click(); pg.wait_for_timeout(150)
            tt_hidden = pg.evaluate("document.getElementById('dk-tt').classList.contains('is-hidden')")
            check("dock-tr-toggle-and-zh-tt-hidden", tr_off["noTr"] and tr_off["trStore"] == "0" and tt_hidden, {"tr": tr_off["noTr"], "zhTtHidden": tt_hidden})
            # 打开聆听室
            pg.locator("#dk-open").click()
            pg.wait_for_timeout(900)
            room = pg.evaluate("""() => {
              const r = document.getElementById('room'), clip = document.getElementById('lyr-clip').getBoundingClientRect();
              const on = document.querySelector('.lyr-line.on'); const or_ = on ? on.getBoundingClientRect() : null;
              const dk = getComputedStyle(document.getElementById('dock'));
              return { open: r.classList.contains('open'), aria: r.getAttribute('aria-hidden'),
                focus: document.activeElement.id, plays: getComputedStyle(document.querySelector('.room-disc')).animationPlayState,
                onCenter: or_ ? Math.round(or_.top + or_.height / 2) : null, clipCenter: Math.round(clip.top + clip.height / 2),
                lyrBox: document.getElementById('lyr-box').clientHeight, sw: document.documentElement.scrollWidth,
                dockVis: dk.visibility, qBtns: document.querySelectorAll('#op-q .op-q-btn').length,
                cur: document.querySelector('#op audio').currentTime };
            }""")
            check("room-open-focus-lyrics", room["open"] and room["aria"] == "false" and room["focus"] == "room-close"
                  and room["onCenter"] is not None and abs(room["onCenter"] - room["clipCenter"]) <= 24
                  and room["dockVis"] == "hidden" and room["sw"] <= 1441, room)
            shot(pg, "interact.room")
            # 点歌词跳转
            jump = pg.evaluate("""() => {
              const lines = [...document.querySelectorAll('.lyr-line')];
              const on = document.querySelector('.lyr-line.on');
              const idx = lines.indexOf(on);
              const target = lines[Math.min(lines.length - 1, idx + 6)] || lines[0];
              const t = target.querySelector('.lyr-txt') ? target.querySelector('.lyr-txt').textContent : '';
              target.click();
              return { target: t, lines: lines.length };
            }""")
            pg.wait_for_timeout(400)
            cur_after = pg.evaluate("document.querySelector('#op audio').currentTime")
            check("lyric-click-seek", cur_after > 1 and cur_after != room["cur"], {"clicked": jump, "cur": cur_after, "before": room["cur"]})
            # 进度条键盘（聆听室里）
            before = pg.evaluate("document.getElementById('op-seek').getAttribute('aria-valuenow')")
            pg.locator("#op-seek").focus()
            for _ in range(4):
                pg.keyboard.press("ArrowRight")
            pg.wait_for_timeout(400)
            after = pg.evaluate("({now: document.getElementById('op-seek').getAttribute('aria-valuenow'), cur: document.querySelector('#op audio').currentTime})")
            check("seek-keyboard", int(after["now"] or 0) >= 15 and after["cur"] > cur_after + 20, {"before": before, "after": after, "after_lyric_click": cur_after})
            # 聆听室开关（简中站 #op-tt 应隐藏）
            pg.locator("#op-tr").click(); pg.wait_for_timeout(150)
            r_tr = state()["noTr"]
            pg.locator("#op-tr").click(); pg.wait_for_timeout(150)
            r_tt_hidden = pg.evaluate("document.getElementById('op-tt').classList.contains('is-hidden')")
            check("room-tr-toggle-and-zh-tt-hidden", r_tr and r_tt_hidden, {"tr": r_tr, "zhTtHidden": r_tt_hidden})
            # 音质切换
            if room["qBtns"] > 1:
                pg.locator("#op-q .op-q-btn").nth(1).click(); pg.wait_for_timeout(900)
                qs = pg.evaluate("""() => ({op:[...document.querySelectorAll('#op-q .op-q-btn')].map(b=>b.classList.contains('on')),
                  dk:[...document.querySelectorAll('#dk-q .op-q-btn')].map(b=>b.classList.contains('on')),
                  paused: document.querySelector('#op audio').paused})""")
                check("quality-sync", qs["op"] == qs["dk"] and qs["op"][1] and not qs["paused"], qs)
            # 分享（分享窗层级要高于聆听室）
            pg.locator("#room-share").click()
            pg.wait_for_timeout(1800)
            sh = pg.evaluate("""() => { const sm=document.getElementById('share-modal'); return {open: sm.classList.contains('open'), zi: +getComputedStyle(sm).zIndex, rzi: +getComputedStyle(document.getElementById('room')).zIndex, img: (document.getElementById('share-img')||{}).src ? document.getElementById('share-img').src.length : 0}; }""")
            check("room-share-modal", sh["open"] and sh["img"] > 100 and sh["zi"] > sh["rzi"], sh)
            shot(pg, "interact.room-share")
            pg.locator("#share-x").click(); pg.wait_for_timeout(300)
            # 加入 BGM 播放单
            pg.locator("#room-bgm-add").click(); pg.wait_for_timeout(700)
            bgml = pg.evaluate("localStorage.getItem('sys-bgm-list') || ''")
            check("room-bgm-add", LYRIC_SONG in bgml, bgml[:120])
            # 焦点循环
            pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); pg.keyboard.press("Tab")
            in_room = pg.evaluate("document.getElementById('room').contains(document.activeElement)")
            check("room-focus-trap", in_room, in_room)
            # Esc 关闭聆听室回到 Dock；再关闭播放器复位
            pg.keyboard.press("Escape"); pg.wait_for_timeout(350)
            after_esc = pg.evaluate("({room:document.getElementById('room').classList.contains('open'), dockVis:getComputedStyle(document.getElementById('dock')).visibility, focusId:(document.activeElement||{}).id||''})")
            check("room-escape", (not after_esc["room"]) and after_esc["dockVis"] == "visible", after_esc)
            pg.locator("#dk-close").click(); pg.wait_for_timeout(500)
            stopped = state()
            check("station-stop", (not stopped["dock"]) and stopped["curCount"] == 0 and stopped["nowTitle"] != "" and stopped["lrc"] == 0, stopped)
            shot(pg, "interact.stopped")
            checks.append({"check": "desktop-console", "pass": not errs, "detail": errs[:4]})
            if errs:
                issues.append({"kind": "console", "errors": errs[:5]})
            ctx.close()

            # ---------- 3) 移动端（zh-CN / en 快速） ----------
            for loc_code, pref, pw_loc in (("zh-CN", "", "zh-CN"), ("en", "en/", "en-US")):
                ctx = new_ctx(b, 390, 844, loc_code, pw_loc, mobile=True)
                pg = ctx.new_page()
                errs = []
                attach(pg, errs)
                pg.goto(base + pref + "music.html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(350)
                pg.locator('.track-row[data-song="%s"] .track-main' % LYRIC_SONG).scroll_into_view_if_needed()
                pg.locator('.track-row[data-song="%s"] .track-main' % LYRIC_SONG).click()
                pg.wait_for_timeout(1700)
                mob = pg.evaluate("""() => { const d=document.getElementById('dock').getBoundingClientRect(); const b=document.getElementById('dk-close').getBoundingClientRect(); const c=document.getElementById('dk-toggle').getBoundingClientRect(); const m=document.querySelector('.mnav').getBoundingClientRect(); return {dockOpen:document.getElementById('dock').classList.contains('open'), dockH:Math.round(d.height), closeVisible:b.width>0&&b.height>0, closeInView:b.top>=0&&b.bottom<=innerHeight, mainInView:c.width>=34, aboveNav: d.bottom <= m.top + 1, sw:document.documentElement.scrollWidth}; }""")
                check("mobile-dock", mob["dockOpen"] and mob["closeVisible"] and mob["closeInView"] and mob["aboveNav"] and mob["sw"] <= 391, mob, loc_code)
                shot(pg, "mobile.%s.dock" % loc_code)
                pg.locator("#dk-open").click(); pg.wait_for_timeout(900)
                if loc_code == "en":
                    en_tt = pg.evaluate("""() => ({
                      dkHidden: document.getElementById('dk-tt').classList.contains('is-hidden'),
                      opHidden: document.getElementById('op-tt').classList.contains('is-hidden')
                    })""")
                    check("en-tt-visible-before-toggle", (not en_tt["dkHidden"]) and (not en_tt["opHidden"]), en_tt, loc_code)
                    pg.locator("#op-tt").click(); pg.wait_for_timeout(150)
                    tt_off = pg.evaluate("document.getElementById('lyr-box').classList.contains('no-tt')")
                    pg.locator("#op-tt").click(); pg.wait_for_timeout(150)
                    check("en-tt-toggle-works", tt_off, {"noTt": tt_off}, loc_code)
                mroom = pg.evaluate("""() => { const r=document.getElementById('room'); const ctl=document.getElementById('op-toggle').getBoundingClientRect(); const rc=document.getElementById('room-close').getBoundingClientRect(); const sw=document.documentElement.scrollWidth; return {open:r.classList.contains('open'), sw, closeIn: rc.top>=0&&rc.right<=innerWidth, ctlIn: ctl.bottom<=innerHeight&&ctl.top>=0, scrollH: r.querySelector('.op-room').scrollHeight, clientH: r.querySelector('.op-room').clientHeight, lyr:document.querySelectorAll('.lyr-line').length}; }""")
                check("mobile-room", mroom["open"] and mroom["sw"] <= 391 and mroom["closeIn"], mroom, loc_code)
                shot(pg, "mobile.%s.room" % loc_code)
                ctx.close()

            # 横屏矮屏
            ctx = new_ctx(b, 844, 390, "zh-CN", "zh-CN", mobile=True)
            pg = ctx.new_page()
            errs = []
            attach(pg, errs)
            pg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(300)
            pg.locator('.track-row[data-song="%s"] .track-main' % LYRIC_SONG).scroll_into_view_if_needed()
            pg.locator('.track-row[data-song="%s"] .track-main' % LYRIC_SONG).click()
            pg.wait_for_timeout(1600)
            shot(pg, "mobile.landscape.dock")
            pg.locator("#dk-open").click(); pg.wait_for_timeout(800)
            pg.screenshot(path=os.path.join(out, "mobile.landscape.room.jpg"), type="jpeg", quality=78)
            shots.append(os.path.join(out, "mobile.landscape.room.jpg"))
            land = pg.evaluate("({sw:document.documentElement.scrollWidth, room:document.getElementById('room').classList.contains('open')})")
            check("landscape-room", land["room"] and land["sw"] <= 845, land)
            ctx.close()

            # ---------- 3.5) 首页入口：音频走 Dock，视频仍走弹窗 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            hpg = ctx.new_page()
            attach(hpg, [])
            hpg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            hpg.wait_for_timeout(400)
            hpg.locator('.card[data-play][data-kind="audio"]').first.click()
            hpg.wait_for_timeout(1800)
            hs = hpg.evaluate("({dock:document.getElementById('dock').classList.contains('open'), modal:document.getElementById('modal').classList.contains('open'), title:document.getElementById('dk-title').textContent.length>0})")
            check("home-audio-dock", hs["dock"] and not hs["modal"] and hs["title"], hs)
            hpg.locator("#dk-close").click(); hpg.wait_for_timeout(350)
            hpg.locator('.card[data-play][data-kind="video"]').first.click()
            hpg.wait_for_timeout(500)
            hv = hpg.evaluate("({modal:document.getElementById('modal').classList.contains('open'), dock:document.getElementById('dock').classList.contains('open'), foot:document.getElementById('m-foot').textContent.length})")
            check("home-video-modal", hv["modal"] and not hv["dock"] and hv["foot"] > 0, hv)
            if hpg.locator(".modal-close").count():
                hpg.locator(".modal-close").click(); hpg.wait_for_timeout(300)
            ctx.close()

            # ---------- 4) 失败降级 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            page_ctx = ctx.new_page()
            page_ctx.route("**/*.music.126.net/**", lambda route: route.abort())
            page_ctx.route("**/song/media/outer/**", lambda route: route.abort())
            errs = []
            attach(page_ctx, errs)
            page_ctx.goto(base + "music.html", wait_until="domcontentloaded", timeout=45000)
            page_ctx.wait_for_timeout(500)
            page_ctx.locator(".track-row .track-main").first.click()
            page_ctx.wait_for_timeout(4500)
            fb = page_ctx.evaluate("""() => { const dp=document.getElementById('dk-problem'); return {dockOpen:document.getElementById('dock').classList.contains('open'), problemShown: !dp.hidden && dp.textContent.length>0, btns: dp.querySelectorAll('.op-fn-btn').length, roomNote: !!document.querySelector('#op .op-fallback-note')}; }""")
            check("fallback-dock-problem", fb["dockOpen"] and fb["problemShown"] and fb["btns"] >= 2 and fb["roomNote"], fb)
            page_ctx.locator("#dk-open").click()
            page_ctx.wait_for_timeout(700)
            shot(page_ctx, "interact.fallback")
            note_btns = page_ctx.locator("#op .op-fallback-note .op-fn-btn")
            if note_btns.count() >= 2:
                note_btns.nth(1).click()
                page_ctx.wait_for_timeout(600)
            emb = page_ctx.evaluate("!!document.querySelector('#op .op-embed iframe')")
            check("fallback-official-iframe", emb, emb)
            ctx.close()

            # ---------- 5) BGM 互斥 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN", bgm_off=False)
            bpg = ctx.new_page()
            bpg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
            bpg.wait_for_timeout(400)
            if bpg.locator("#ask-bgm.open").count():
                bpg.locator("#ask-bgm-yes").click()
                bpg.wait_for_timeout(900)
            bgm_before = bpg.evaluate("""() => { const as=[...document.querySelectorAll('body > audio')]; const a=as[0]; return a ? {exists:true, paused:a.paused, t:a.currentTime} : {exists:false}; }""")
            bpg.locator('.track-row[data-song="%s"] .track-main' % LYRIC_SONG).click()
            bpg.wait_for_timeout(900)
            bgm_during = bpg.evaluate("""() => { const a=document.querySelector('body > audio'); return a ? {paused:a.paused, vol:a.volume} : null; }""")
            bpg.locator("#dk-close").click()
            bpg.wait_for_timeout(1100)
            bgm_after = bpg.evaluate("""() => { const a=document.querySelector('body > audio'); return a ? {paused:a.paused} : null; }""")
            check("bgm-mutex", bgm_during is not None and (bgm_during["paused"] or not bgm_before.get("paused")) and (bgm_after is not None and not bgm_after["paused"]),
                  {"before": bgm_before, "during": bgm_during, "after": bgm_after})
            ctx.close()

            # ---------- 6) 减动效 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN", reduced=True)
            rpg = ctx.new_page()
            rpg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
            rpg.wait_for_timeout(350)
            rpg.locator(".track-row .track-main").first.click()
            rpg.wait_for_timeout(1400)
            rpg.locator("#dk-open").click()
            rpg.wait_for_timeout(600)
            rm = rpg.evaluate("""() => { const d=document.querySelector('.room-disc'); const r=document.getElementById('room'); const tr=document.querySelector('.lyr-track'); return {discAnim:getComputedStyle(d).animationName, roomTrans:getComputedStyle(r).transitionDuration, lyrTrans:getComputedStyle(tr).transitionDuration, rows:document.querySelectorAll('.track-row.is-current').length}; }""")
            check("reduced-motion", rm["discAnim"] == "none" and (rm["roomTrans"] in ("0s", "0s, 0s") or "0s" in rm["roomTrans"]), rm)
            ctx.close()

            b.close()
        report = {"checks": checks, "issues": issues, "shots": shots}
        with open(os.path.join(out, "music_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("music_audit：%d 项检查，%d 问题，%d 张截图 -> %s" % (len(checks), len(issues), len(shots), out))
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
