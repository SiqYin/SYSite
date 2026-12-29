#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch 11 可访问性 / 动效 / 性能审计。

用法（仓库根目录）：
  python scripts/qa/a11y_perf_audit.py --out D:\\...\\截图\\batch11 --shots

覆盖：
1) 四语 × 8 页 DOM/语义审计：lang/title/description/h1/标题层级、图片 alt、
   链接/按钮可访问名称、表单标签、重复 id、aria 引用、aria-hidden 内可聚焦、装饰 svg；
2) 文本对比度（WCAG AA：普通 4.5 / 大字 3.0），按真实合成背景计算；
3) 键盘：skip-link 首 Tab 可见并跳主内容；各页 Tab 焦点可见性抽查；
4) prefers-reduced-motion：页面可见元素 0 残留动画/长过渡；打开弹层/Dock 后同样；
5) 性能：首屏资源体积与请求、字体只加载 Content（CJK）、hero 尺寸/格式、懒加载、
   预加载清单、无第三方追踪脚本；CSS 动画/过渡属性静态检查。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIST = os.path.join(ROOT, "dist")
PAGES = ["index", "videos", "music", "articles", "projects", "stats", "about", "search"]
LOCALES = [("zh-CN", "", "zh-CN"), ("zh-TW", "zh-TW/", "zh-TW"), ("en", "en/", "en-US"), ("ja", "ja/", "ja-JP")]

A11Y_JS = r"""() => {
  const W = window.innerWidth;
  const sel = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    const c = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
    if (c.length) s += '.' + c.join('.');
    return s;
  };
  const hiddenOverlay = (el) => !!el.closest(
    '#modal:not(.open),#search-pop:not(.open),#share-modal:not(.open),#bgm-panel:not(.open),.bgm-dim:not(.open),.mdrawer:not(.open),.lang-menu:not(.open),.ask-bgm:not(.open),#dock:not(.open),#room:not(.open)');
  const vis = (el) => {
    if (hiddenOverlay(el)) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };
  const accName = (el) => {
    const aria = el.getAttribute('aria-label');
    if (aria && aria.trim()) return aria.trim();
    const lb = el.getAttribute('aria-labelledby');
    if (lb && lb.split(/\s+/).some(id => document.getElementById(id))) return 'labelledby';
    const txt = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
    if (txt) return txt;
    const img = el.querySelector('img[alt]');
    if (img && img.alt.trim()) return img.alt.trim();
    const t = el.getAttribute('title');
    return (t || '').trim();
  };
  const out = {
    lang: document.documentElement.lang || '',
    title: (document.title || '').trim(),
    desc: ((document.querySelector('meta[name=description]') || {}).content || '').trim(),
    canonical: !!document.querySelector('link[rel=canonical]'),
    h1: [...document.querySelectorAll('h1')].map(h => (h.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 50)),
    headingJumps: [],
    missingAlt: [], emptyLinks: [], emptyButtons: [], unlabeledInputs: [],
    duplicateIds: [], badAriaRefs: [], hiddenFocus: [], svgNoHidden: [], positiveTab: [],
    landmarks: {header: !!document.querySelector('header'), nav: document.querySelectorAll('nav').length,
                main: !!document.querySelector('main'), footer: !!document.querySelector('footer'),
                skip: !!document.querySelector('.skip-link[href="#main"]'), mainId: !!document.getElementById('main')},
    contrast: [], textCount: 0,
  };
  // 标题层级
  const hs = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis).map(h => ({level: +h.tagName[1], text: (h.innerText||'').replace(/\s+/g,' ').trim().slice(0, 30)}));
  let prev = 0;
  for (const h of hs) {
    if (prev && h.level > prev + 1) out.headingJumps.push(prev + '→' + h.level + ' ' + h.text);
    prev = h.level;
  }
  // alt / svg
  for (const img of document.querySelectorAll('img')) {
    if (hiddenOverlay(img)) continue;
    if (!img.hasAttribute('alt')) out.missingAlt.push(sel(img) + ' src=' + (img.getAttribute('src') || '').slice(0, 50));
  }
  for (const svg of document.querySelectorAll('svg')) {
    if (hiddenOverlay(svg)) continue;
    if (svg.closest('[aria-hidden="true"]')) continue;
    if (!svg.hasAttribute('aria-hidden') && !svg.hasAttribute('role') && !svg.querySelector('title') && !svg.getAttribute('aria-label')) {
      out.svgNoHidden.push(sel(svg));
    }
  }
  // 链接 / 按钮 / 表单
  for (const a of document.querySelectorAll('a[href]')) {
    if (!vis(a)) continue;
    if (!accName(a)) out.emptyLinks.push(sel(a) + ' href=' + (a.getAttribute('href') || '').slice(0, 30));
  }
  for (const b of document.querySelectorAll('button, [role="button"]')) {
    if (!vis(b)) continue;
    if (!accName(b)) out.emptyButtons.push(sel(b));
    if (b.getAttribute('tabindex') && parseInt(b.getAttribute('tabindex'), 10) > 0) out.positiveTab.push(sel(b));
  }
  for (const inp of document.querySelectorAll('input:not([type="hidden"]), select, textarea')) {
    if (!vis(inp)) continue;
    const id = inp.id;
    const lab = (id && document.querySelector('label[for="' + CSS.escape(id) + '"]')) || inp.closest('label') ||
                (inp.getAttribute('aria-label') || '').trim() ||
                (inp.getAttribute('aria-labelledby') && inp.getAttribute('aria-labelledby').split(/\s+/).some(x => document.getElementById(x)));
    if (!lab) out.unlabeledInputs.push(sel(inp) + ' type=' + (inp.getAttribute('type') || inp.tagName));
  }
  // id 重复 / aria 引用
  const idMap = {};
  for (const el of document.querySelectorAll('[id]')) (idMap[el.id] = idMap[el.id] || []).push(el);
  for (const [id, arr] of Object.entries(idMap)) if (arr.length > 1) out.duplicateIds.push(id + '×' + arr.length);
  for (const el of document.querySelectorAll('[aria-labelledby],[aria-controls],[aria-describedby],[aria-owns]')) {
    for (const attr of ['aria-labelledby', 'aria-controls', 'aria-describedby', 'aria-owns']) {
      const v = el.getAttribute(attr);
      if (!v) continue;
      for (const id of v.split(/\s+/).filter(Boolean)) if (!document.getElementById(id)) out.badAriaRefs.push(sel(el) + ' ' + attr + '=' + id);
    }
  }
  // aria-hidden 内可聚焦
  for (const el of document.querySelectorAll('[aria-hidden="true"]')) {
    if (el.hasAttribute('inert')) continue;
    for (const f of el.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')) {
      if (f.tabIndex >= 0 && !f.closest('[inert]')) out.hiddenFocus.push(sel(f) + ' in ' + sel(el));
    }
  }
  out.closedOverlayBad = [];
  for (const sel2 of ['#mdrawer', '#dock', '#room', '#modal', '#search-pop', '#share-modal', '#bgm-panel', '#lang-menu', '#ask-bgm']) {
    const el = document.querySelector(sel2);
    if (!el) continue;
    if (!el.classList.contains('open') && (!el.hasAttribute('inert') || el.getAttribute('aria-hidden') !== 'true')) {
      out.closedOverlayBad.push(sel2);
    }
  }
  // 嵌套交互元素检测（role="button" / button / a 内不应再嵌套交互后代）
  out.nestedInteractive = [];
  for (const el of document.querySelectorAll('[role="button"] a[href], [role="button"] button, button a[href], a[href] button')) {
    if (!hiddenOverlay(el)) out.nestedInteractive.push(sel(el));
  }
  // 同页多个 <nav> 不得共用同一 aria-label
  out.duplicateNavLabels = [];
  const navLabels = {};
  for (const nv of document.querySelectorAll('nav')) {
    const lbl = (nv.getAttribute('aria-label') || '').trim();
    if (!lbl) continue;
    navLabels[lbl] = (navLabels[lbl] || 0) + 1;
  }
  for (const [lbl, cnt] of Object.entries(navLabels)) {
    if (cnt > 1) out.duplicateNavLabels.push(lbl + '×' + cnt);
  }
  // 对比度
  const parse = (s) => {
    const m = (s || '').match(/rgba?\(([^)]+)\)/);
    if (!m) return {r: 0, g: 0, b: 0, a: 0};
    const p = m[1].split(/[,/ ]+/).filter(Boolean).map(Number);
    return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
  };
  const over = (f, b) => ({r: f.r * f.a + b.r * (1 - f.a), g: f.g * f.a + b.g * (1 - f.a), b: f.b * f.a + b.b * (1 - f.a), a: 1});
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); };
    return .2126 * f(c.r) + .7152 * f(c.g) + .0722 * f(c.b);
  };
  const ratio = (a, b) => { const l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + .05) / (Math.min(l1, l2) + .05); };
  const effBg = (el) => {
    if (el.matches('.chip-btn.on, .seg-btn.on')) {
      const host = el.closest('.has-bubble');
      const pill = host && host.querySelector('.bubble-pill');
      if (pill) {
        const pbg = parse(getComputedStyle(pill).backgroundColor);
        if (pbg.a > 0.5) return pbg;
      }
    }
    if (el.matches('.folio-tab.is-active')) {
      const pill = el.closest('.folio-tabs') && el.closest('.folio-tabs').querySelector('.folio-pill');
      if (pill) {
        const pbg = parse(getComputedStyle(pill).backgroundColor);
        if (pbg.a > 0.5) return pbg;
      }
    }
    const layers = [];
    let n = el;
    while (n && n.nodeType === 1) {
      const cs = getComputedStyle(n);
      const bg = parse(cs.backgroundColor);
      if (bg.a > 0.01) {
        layers.push(bg);
        if (bg.a >= 0.999) break;
      } else if (cs.backgroundImage && cs.backgroundImage.indexOf('gradient') !== -1) {
        const gm = cs.backgroundImage.match(/rgba?\([^)]+\)/);
        if (gm) {
          const gbg = parse(gm[0]);
          if (gbg.a > 0.5) { layers.push(gbg); break; }
        }
      }
      n = n.parentElement;
    }
    let col = {r: 244, g: 249, b: 253, a: 1};
    for (let i = layers.length - 1; i >= 0; i--) col = over(layers[i], col);
    return col;
  };
  const skipTag = new Set(['SCRIPT','STYLE','SVG','PATH','NOSCRIPT','OPTION']);
  for (const el of document.querySelectorAll('body *')) {
    if (skipTag.has(el.tagName) || !vis(el)) continue;
    let hasText = false;
    for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim()) { hasText = true; break; }
    if (!hasText) continue;
    if (el.closest('.skip-link')) continue;
    const cs = getComputedStyle(el);
    const fgRaw = parse(cs.color);
    if (fgRaw.a < 0.05) continue;
    const bg = effBg(el);
    const fg = over(fgRaw, bg);
    const cr = ratio(fg, bg);
    const fs = parseFloat(cs.fontSize);
    const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const need = large ? 3.0 : 4.5;
    out.textCount++;
    if (cr + 0.02 < need) {
      out.contrast.push({
        el: sel(el), text: (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 34),
        color: cs.color, bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`,
        ratio: Math.round(cr * 100) / 100, need, fs: Math.round(fs * 10) / 10, fw,
      });
    }
  }
  out.contrast = out.contrast.slice(0, 40);
  return out;
}"""

PERF_JS = r"""() => {
  const res = performance.getEntriesByType('resource').map(r => ({
    name: r.name.replace(location.origin + '/', ''), init: r.initiatorType,
    size: Math.round(r.transferSize || r.encodedBodySize || 0),
    decoded: Math.round(r.decodedBodySize || 0),
  }));
  const nav = performance.getEntriesByType('navigation')[0];
  const imgs = [...document.querySelectorAll('img')].map(i => ({
    src: (i.currentSrc || i.src || '').split('/').slice(-1)[0],
    loading: i.getAttribute('loading') || '', fp: i.getAttribute('fetchpriority') || '',
    w: i.naturalWidth, h: i.naturalHeight,
    shown: i.getBoundingClientRect().top < innerHeight * 1.2,
    cls: (i.className || '').slice(0, 40),
  }));
  const preloads = [...document.querySelectorAll('link[rel=preload]')].map(l => l.getAttribute('href') || '');
  const scripts = [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src') || '');
  return {
    resources: res,
    html: nav ? Math.round(nav.transferSize || nav.encodedBodySize || 0) : 0,
    imgs, preloads, scripts,
    resourceCount: res.length,
    thirdParty: res.filter(r => !r.name.match(/^assets\//) && !r.name.startsWith(location.host) && r.name.startsWith('http')),
    fontResources: res.filter(r => /\.(woff2?|ttf|otf)(\?|$)/i.test(r.name)),
    css: res.filter(r => /\.css/i.test(r.name)),
    js: res.filter(r => /\.js/i.test(r.name)),
    imgResources: res.filter(r => /\.(webp|png|jpe?g|avif|svg)(\?|$)/i.test(r.name)),
  };
}"""

REDUCED_JS = r"""() => {
  const bad = [];
  const vis = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  for (const el of document.querySelectorAll('body *')) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    const ad = cs.animationDuration.split(',').map(x => parseFloat(x) || 0);
    const an = cs.animationName;
    if (an && an !== 'none' && ad.some(d => d > 0.05)) {
      bad.push({kind: 'animation', el: el.tagName.toLowerCase() + '.' + (el.className || ''), name: an, dur: cs.animationDuration});
    }
    const td = cs.transitionDuration.split(',').map(x => parseFloat(x) || 0);
    if (td.some(d => d > 0.05)) {
      bad.push({kind: 'transition', el: el.tagName.toLowerCase() + '.' + (el.className || ''), prop: cs.transitionProperty, dur: cs.transitionDuration});
    }
    if (bad.length >= 20) break;
  }
  return bad;
}"""


def wait_server(port, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=1)
            return True
        except Exception:
            time.sleep(0.2)
    return False


def static_animation_audit():
    css_dir = os.path.join(ROOT, "src", "styles")
    non_visual = {"transform", "opacity"}
    layout_props = ("width", "height", "top", "left", "right", "bottom", "margin", "padding", "inset", "grid", "flex", "font-size", "max-height", "min-height")
    keyframes_bad, transitions_bad = [], []
    for fn in sorted(os.listdir(css_dir)):
        if not fn.endswith(".css"):
            continue
        raw = open(os.path.join(css_dir, fn), encoding="utf-8").read()
        # 去掉注释，按 @keyframes 提取
        txt = re.sub(r"/\*[\s\S]*?\*/", "", raw)
        for m in re.finditer(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", txt):
            name, body = m.group(1), m.group(2)
            props = set()
            for pm in re.finditer(r"([a-z-]+)\s*:", body):
                props.add(pm.group(1))
            bad = sorted(p for p in props if p not in non_visual)
            if bad:
                keyframes_bad.append({"file": fn, "name": name, "props": bad})
        # 过渡：跳过 prefers-reduced-motion 块（简单删除）
        cleaned = re.sub(r"@media\s*\(prefers-reduced-motion:[^)]*\)\s*\{[\s\S]*?\n\}", "", txt)
        for tm in re.finditer(r"transition(?:-property)?\s*:\s*([^;}]+)", cleaned):
            val = tm.group(1).strip()
            if val.startswith("none"):
                continue
            for part in val.split(","):
                prop = part.strip().split()[0] if part.strip() else ""
                if not prop or prop in ("all",):
                    if prop == "all":
                        transitions_bad.append({"file": fn, "prop": val[:60]})
                    continue
                if any(prop == lp or prop.startswith(lp + "-") for lp in layout_props):
                    transitions_bad.append({"file": fn, "prop": val[:80]})
                    break
    # JS 高频进度/音量条布局属性扫描（禁止再用 .style.width / .style.left）
    js_dir = os.path.join(ROOT, "src", "scripts", "app")
    if os.path.isdir(js_dir):
        for fn in sorted(os.listdir(js_dir)):
            if not fn.endswith(".js"):
                continue
            raw = open(os.path.join(js_dir, fn), encoding="utf-8").read()
            for m in re.finditer(r"\b(fill|knob|volfill|volknob)\b[^\n;]*\.style\.(width|left)\s*=", raw):
                transitions_bad.append({"file": "app/" + fn, "prop": m.group(0)[:80]})
    return keyframes_bad, transitions_bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--shots", action="store_true")
    ap.add_argument("--skip-perf", action="store_true")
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
    issues, a11y_report, perf_report, reduced_report, key_bad, trans_bad = [], {}, {}, {}, [], []
    shots = []

    def new_ctx(b, w, h, loc, pw, mobile=False, reduced=False):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile,
                            device_scale_factor=1, locale=pw,
                            reduced_motion="reduce" if reduced else "no-preference")
        sc = "try{localStorage.setItem('sys-locale','%s');localStorage.setItem('sys-locale-pick','1');" % loc
        sc += "sessionStorage.setItem('sys-bgm-asked','no');localStorage.setItem('sys-bgm-asked','no');}catch(e){}"
        ctx.add_init_script(sc)
        return ctx

    try:
        if not wait_server(args.port):
            sys.exit("本地服务启动失败")
        base = "http://127.0.0.1:%d/" % args.port
        with sync_playwright() as p:
            b = p.chromium.launch(**launch)

            # ---------- 1) 四语 × 8 页 DOM/语义/对比度 ----------
            for loc, pref, pw in LOCALES:
                ctx = new_ctx(b, 1440, 900, loc, pw)
                pg = ctx.new_page()
                for page in PAGES:
                    pg.goto(base + pref + page + ".html", wait_until="networkidle", timeout=45000)
                    pg.wait_for_timeout(280)
                    r = pg.evaluate(A11Y_JS)
                    key = loc + "|" + page
                    a11y_report[key] = r
                    for field in ("missingAlt", "emptyLinks", "emptyButtons", "unlabeledInputs",
                                  "duplicateIds", "badAriaRefs", "hiddenFocus", "svgNoHidden",
                                  "positiveTab", "headingJumps", "closedOverlayBad",
                                  "nestedInteractive", "duplicateNavLabels"):
                        if r.get(field):
                            issues.append({"kind": "a11y-" + field, "loc": loc, "page": page, "items": r[field][:6]})
                    if not r["title"] or not r["desc"] or not r["canonical"]:
                        issues.append({"kind": "a11y-meta", "loc": loc, "page": page,
                                       "title": r["title"], "desc": bool(r["desc"]), "canonical": r["canonical"]})
                    if len(r["h1"]) != 1:
                        issues.append({"kind": "a11y-h1", "loc": loc, "page": page, "h1": r["h1"]})
                    lm = r["landmarks"]
                    if not (lm["header"] and lm["main"] and lm["footer"] and lm["skip"] and lm["mainId"]):
                        issues.append({"kind": "a11y-landmark", "loc": loc, "page": page, "lm": lm})
                    # 对比度：只记录去重后的样式组合
                    for c in r["contrast"]:
                        issues.append({"kind": "contrast", "loc": loc, "page": page, **c})
                ctx.close()
            print("  a11y pages done (%d issues)" % len(issues), flush=True)
            if args.shots:
                ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
                pg = ctx.new_page()
                for page in ("index", "stats", "about"):
                    pg.goto(base + page + ".html", wait_until="networkidle", timeout=45000)
                    pg.wait_for_timeout(280)
                    path = os.path.join(out, "contrast-" + page + ".jpg")
                    pg.screenshot(path=path, type="jpeg", quality=78)
                    shots.append(path)
                ctx.close()

            # ---------- 1.5) 首次访问 #ask-bgm 打开态无障碍/对比度 ----------
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, is_mobile=False, has_touch=False,
                                device_scale_factor=1, locale="zh-CN")
            ctx.add_init_script("try{localStorage.setItem('sys-locale','zh-CN');localStorage.setItem('sys-locale-pick','1');}catch(e){}")
            pg = ctx.new_page()
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(900)
            ask_open = pg.evaluate("""() => { const a=document.getElementById('ask-bgm'); if(!a) return null; return {open:a.classList.contains('open'), aria:a.getAttribute('aria-hidden'), inert:a.hasAttribute('inert'), vis:getComputedStyle(a).visibility}; }""")
            if not ask_open or not ask_open["open"] or ask_open["aria"] != "false" or ask_open["inert"] or ask_open["vis"] != "visible":
                issues.append({"kind": "ask-bgm-open-state", "data": ask_open})
            else:
                ar = pg.evaluate(A11Y_JS)
                for c in ar["contrast"]:
                    issues.append({"kind": "contrast-ask-bgm", "loc": "zh-CN", "page": "index-ask-bgm", **c})
            ctx.close()

            # ---------- 2) 键盘 skip-link / 焦点可见 ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN")
            pg = ctx.new_page()
            pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(200)
            pg.keyboard.press("Tab")
            pg.wait_for_timeout(280)
            sk = pg.evaluate("""() => {
              const el = document.activeElement; const r = el ? el.getBoundingClientRect() : null;
              const cs = el ? getComputedStyle(el) : null;
              return {cls: el ? el.className : '', id: el ? el.id : '', top: r ? Math.round(r.top) : -999,
                visible: !!(r && r.top >= 0 && r.bottom <= innerHeight), outline: cs ? cs.outlineStyle + ' ' + cs.outlineWidth : ''};
            }""")
            if not (sk["cls"] and "skip-link" in sk["cls"] and sk["visible"]):
                issues.append({"kind": "keyboard-skip", **sk})
            if args.shots:
                path = os.path.join(out, "keyboard-skip.jpg")
                pg.screenshot(path=path, type="jpeg", quality=78)
                shots.append(path)
            pg.keyboard.press("Enter")
            pg.wait_for_timeout(300)
            after = pg.evaluate("({hash: location.hash, active: (document.activeElement || {}).id || document.activeElement.tagName})")
            if after["hash"] != "#main":
                issues.append({"kind": "keyboard-skip-target", **after})
            focus_fail = []
            for page in ["index", "music", "videos", "articles", "projects", "stats", "about", "search"]:
                pg.goto(base + page + ".html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(200)
                seen = 0
                for _ in range(28):
                    pg.keyboard.press("Tab")
                    info = pg.evaluate("""() => {
                      const el = document.activeElement;
                      if (!el || el === document.body) return null;
                      const cs = getComputedStyle(el);
                      const r = el.getBoundingClientRect();
                      const hiddenHost = el.closest('#modal:not(.open),#search-pop:not(.open),#share-modal:not(.open),#bgm-panel:not(.open),.mdrawer:not(.open),.lang-menu:not(.open),#dock:not(.open),#room:not(.open),[inert]');
                      const outline = cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2;
                      const shadow = cs.boxShadow && cs.boxShadow !== 'none';
                      // 特例：封面按钮/进度条通过子元素显示焦点态
                      const childFocus = !!el.querySelector('.music-now-play, .play-hint, .op-track');
                      const box = el.closest('.searchbox');
                      const parentFocus = !!(box && box.matches(':focus-within') && getComputedStyle(box).boxShadow !== 'none');
                      const visible = !hiddenHost && r.width > 0 && r.height > 0 && cs.visibility !== 'hidden';
                      return {el: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '.' + (el.className || '').split(' ')[0]),
                              outline, shadow, childFocus, parentFocus, fv: el.matches(':focus-visible'), visible};
                    }""")
                    if not info:
                        continue
                    seen += 1
                    if not info.get("visible") or not (info["outline"] or info["shadow"] or info["childFocus"] or info.get("parentFocus")):
                        focus_fail.append({"page": page, **info})
                    if seen >= 18:
                        break
            if focus_fail:
                issues.append({"kind": "focus-visible", "items": focus_fail[:12]})
            ctx.close()

            # ---------- 3) reduced-motion ----------
            ctx = new_ctx(b, 1440, 900, "zh-CN", "zh-CN", reduced=True)
            pg = ctx.new_page()
            for page in PAGES:
                pg.goto(base + page + ".html", wait_until="networkidle", timeout=45000)
                pg.wait_for_timeout(200)
                bad = pg.evaluate(REDUCED_JS)
                if bad:
                    reduced_report[page] = bad
                    issues.append({"kind": "reduced-motion", "page": page, "items": bad[:5]})
            # 打开弹层后检查
            pg.goto(base + "music.html", wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(250)
            pg.locator("[data-play-all]").click()
            pg.wait_for_timeout(450)
            bad = pg.evaluate(REDUCED_JS)
            if bad:
                reduced_report["dock"] = bad
                issues.append({"kind": "reduced-motion", "page": "dock", "items": bad[:5]})
            pg.locator("#dk-open").click()
            pg.wait_for_timeout(500)
            bad = pg.evaluate(REDUCED_JS)
            if bad:
                reduced_report["room"] = bad
                issues.append({"kind": "reduced-motion", "page": "room", "items": bad[:5]})
            if args.shots:
                path = os.path.join(out, "reduced-room.jpg")
                pg.screenshot(path=path, type="jpeg", quality=78)
                shots.append(path)
            ctx.close()
            key_bad, trans_bad = static_animation_audit()
            if key_bad:
                issues.append({"kind": "keyframes-layout", "items": key_bad})
            if trans_bad:
                issues.append({"kind": "transition-layout", "items": trans_bad})
            print("  keyboard/reduced/motion done (%d issues)" % len(issues), flush=True)

            # ---------- 4) 性能 ----------
            if not args.skip_perf:
                for tag, w, h, mobile in [("desktop", 1440, 900, False), ("mobile", 390, 844, True)]:
                    ctx = new_ctx(b, w, h, "zh-CN", "zh-CN", mobile=mobile)
                    pg = ctx.new_page()
                    pg.goto(base + "index.html", wait_until="networkidle", timeout=45000)
                    pg.wait_for_timeout(600)
                    perf = pg.evaluate(PERF_JS)
                    perf_report[tag] = perf
                    fonts = [f["name"] for f in perf["fontResources"]]
                    if any("lyrics" in f or "ext-" in f for f in fonts):
                        issues.append({"kind": "perf-font-layer", "tag": tag, "fonts": fonts})
                    if not any("lxgw-wenkai-content.woff2" in f for f in fonts):
                        issues.append({"kind": "perf-font-content-missing", "tag": tag, "fonts": fonts})
                    if perf["thirdParty"]:
                        issues.append({"kind": "perf-third-party", "tag": tag, "hosts": perf["thirdParty"][:5]})
                    if len(perf["preloads"]) > 1 or any("content.woff2" not in x for x in perf["preloads"]):
                        issues.append({"kind": "perf-preload", "tag": tag, "preloads": perf["preloads"]})
                    if not perf["scripts"] or any(s.startswith("http") for s in perf["scripts"]):
                        issues.append({"kind": "perf-scripts", "tag": tag, "scripts": perf["scripts"]})
                    big_imgs = [i for i in perf["imgResources"] if i["size"] > 400 * 1024]
                    if big_imgs:
                        issues.append({"kind": "perf-big-img", "tag": tag, "imgs": big_imgs[:5]})
                    if args.shots:
                        path = os.path.join(out, "perf-index-%s.jpg" % tag)
                        pg.screenshot(path=path, type="jpeg", quality=78)
                        shots.append(path)
                    ctx.close()
                print("  perf done (%d issues)" % len(issues), flush=True)
            b.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()

    report = {"issues": issues, "a11y": a11y_report, "perf": perf_report,
              "reduced": reduced_report, "keyframes_layout": key_bad, "transitions_layout": trans_bad,
              "shots": shots}
    with open(os.path.join(out, "a11y_perf_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    from collections import Counter
    print("a11y_perf_audit: %d issues, %d shots" % (len(issues), len(shots)))
    print("  issues:", dict(Counter(x["kind"] for x in issues)))
    # 对比度聚合打印
    by_el = {}
    for x in issues:
        if x["kind"] == "contrast":
            k = (x["el"], x["color"], x["bg"], x["ratio"], x["need"])
            by_el[k] = by_el.get(k, 0) + 1
    if by_el:
        print("  contrast combinations:")
        for k, n in sorted(by_el.items(), key=lambda kv: -kv[1])[:25]:
            print("   ", n, k)
    for x in issues[:30]:
        if x["kind"] != "contrast":
            print("  !", x)
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
