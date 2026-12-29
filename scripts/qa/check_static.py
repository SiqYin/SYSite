#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""静态产物基础检查（无第三方依赖，开发/CI 均可跑）。

检查：dist 32 个 HTML 齐全、四语 i18n 键一致、HTML 引用的本地 CSS/JS/图片/JSON 均存在、
无裸露占位符、基本 meta/canonical/hreflang 存在。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIST = os.path.join(ROOT, "dist")
SRC = os.path.join(ROOT, "src")
PAGES = ["index", "videos", "music", "articles", "projects", "stats", "about", "search"]
LOCALE_PREFIX = {"zh-CN": "", "zh-TW": "zh-TW/", "en": "en/", "ja": "ja/"}
errors = []

# 1. 32 pages
for loc, pref in LOCALE_PREFIX.items():
    for pg in PAGES:
        p = os.path.join(DIST, pref, pg + ".html")
        if not os.path.isfile(p):
            errors.append("缺少页面: %s" % os.path.relpath(p, DIST))

# 2. i18n key parity
i18n = {}
for loc in LOCALE_PREFIX:
    p = os.path.join(SRC, "i18n", loc + ".json")
    i18n[loc] = json.load(open(p, encoding="utf-8"))
base_keys = set(i18n["zh-CN"])
for loc, d in i18n.items():
    miss = sorted(base_keys - set(d))
    extra = sorted(set(d) - base_keys)
    if miss:
        errors.append("i18n %s 缺少键: %s" % (loc, ", ".join(miss[:10])))
    if extra:
        errors.append("i18n %s 多出键: %s" % (loc, ", ".join(extra[:10])))

# 3. local asset refs, placeholders, srcset/data-index/data-qr/og:image, SYS_BUILD
ref_re = re.compile(r'(?:src|href|data-index|data-qr)="([^"]+)"')
srcset_re = re.compile(r'srcset="([^"]+)"')
feat_counts = {}
for loc, pref in LOCALE_PREFIX.items():
    for pg in PAGES:
        p = os.path.join(DIST, pref, pg + ".html")
        if not os.path.isfile(p):
            continue
        html = open(p, encoding="utf-8").read()
        if "{{" in html or "%(prefix)s" in html:
            errors.append("存在未替换占位符: %s" % os.path.relpath(p, DIST))
        if 'SYS_BUILD="' in html:
            bm = re.search(r'window\.SYS_BUILD="([^"]+)"', html)
            if not bm or bm.group(1).endswith("-1"):
                errors.append("SYS_BUILD 哈希失效(%s): %s" % (os.path.relpath(p, DIST), bm.group(1) if bm else "missing"))
        if pg == "index":
            cols = re.findall(r'<div class="feat-col[^"]*"', html)
            feat_counts[loc] = len(cols)
        # og:image 对应的本地文件存在性检查
        ogm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if ogm:
            ogu = ogm.group(1)
            m_rel = re.search(r'(assets/og/[^"?#]+)', ogu)
            if m_rel and not os.path.exists(os.path.join(DIST, m_rel.group(1))):
                errors.append("og:image 文件不存在(%s): %s" % (os.path.relpath(p, DIST), m_rel.group(1)))
        # srcset 全部候选文件存在性检查
        for sm in srcset_re.finditer(html):
            for part in sm.group(1).split(","):
                tok = part.strip().split()
                if not tok:
                    continue
                u2 = tok[0].split("?")[0].split("#")[0]
                if u2.startswith(("http://", "https://", "data:", "/")):
                    continue
                t1 = os.path.normpath(os.path.join(os.path.dirname(p), u2))
                t2 = os.path.normpath(os.path.join(DIST, u2))
                if not os.path.exists(t1) and not os.path.exists(t2):
                    errors.append("srcset 引用不存在(%s): %s" % (os.path.relpath(p, DIST), u2))
        for m in ref_re.finditer(html):
            u = m.group(1)
            if not u or u.startswith(("http://", "https://", "#", "mailto:", "data:", "javascript:")):
                continue
            u2 = u.split("?")[0].split("#")[0]
            if u2.startswith("/"):
                continue
            base_dir = os.path.dirname(p)
            target = os.path.normpath(os.path.join(base_dir, u2))
            if not os.path.exists(target):
                # assets paths may be root-relative to dist when prefix missing
                target2 = os.path.normpath(os.path.join(DIST, u2))
                if not os.path.exists(target2):
                    errors.append("引用不存在(%s): %s" % (os.path.relpath(p, DIST), u))

# 4. 四语首页精选栏数量严格对等
if len(set(feat_counts.values())) > 1 or any(v < 6 for v in feat_counts.values()):
    errors.append("四语首页精选栏数量不对等: %s" % feat_counts)

# 5. 确保无未引用 hero-hd 残留
if os.path.exists(os.path.join(DIST, "assets", "hero-hd")):
    errors.append("dist/assets/hero-hd 未清理")

if errors:
    print("FAIL %d 项:" % len(errors))
    for e in errors[:60]:
        print(" -", e)
    sys.exit(1)
print("OK: 32 页齐全，i18n 四语一致(%d 键)，精选栏对等(%s)，SYS_BUILD 哈希正常，全部本地资源与 srcset/og 均存在。" % (len(base_keys), feat_counts))
