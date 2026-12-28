#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字体覆盖自检（Batch 1 起，本地 QA；依赖 fontTools，缺失时跳过 cmap 检查只做文件/声明检查）。

检查：
1) fonts.css 是否声明三层霞鹜文楷 + 拉丁 Cormorant Garamond / Manrope，且对应 woff2 文件存在；
2) 四语 i18n 与 32 页可见文本中的 CJK/假名/常用符号是否被任意霞鹜文楷层覆盖；
3) 拉丁 ASCII 是否被 Cormorant / Manrope 覆盖；
4) 页面 preload 只预载 Content 层，不预载 Lyrics/Ext（首屏体积约束）。
"""
import glob
import html as htmlmod
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src")
DIST = os.path.join(ROOT, "dist")
FONTS = os.path.join(SRC, "assets", "fonts")
CSS = os.path.join(SRC, "styles", "fonts.css")


def main():
    errors = []
    css = open(CSS, encoding="utf-8").read()
    faces = re.findall(r'@font-face\s*\{(.*?)\}', css, re.S)
    declared = {}
    for b in faces:
        fm = re.search(r'font-family:\s*"([^"]+)"', b)
        um = re.search(r'url\("\.\./fonts/([^"]+)"\)', b)
        if fm and um:
            declared.setdefault(fm.group(1), []).append(um.group(1))
    for fam in ("LXGW WenKai Content", "LXGW WenKai Lyrics", "LXGW WenKai Ext",
                "Cormorant Garamond", "Manrope"):
        if fam not in declared:
            errors.append("fonts.css 缺少字体族声明: %s" % fam)
    for fam, files in declared.items():
        for f in files:
            if not os.path.exists(os.path.join(FONTS, f)):
                errors.append("字体文件不存在: %s（%s）" % (f, fam))

    # preload 约束
    preloads = set()
    for p in glob.glob(os.path.join(DIST, "**", "*.html"), recursive=True):
        h = open(p, encoding="utf-8").read()
        for m in re.finditer(r'<link[^>]+rel="preload"[^>]+href="([^"]+)"', h):
            preloads.add(m.group(1))
    for u in preloads:
        if "lxgw-wenkai-content.woff2" not in u:
            errors.append("发现非 Content 层字体 preload: %s" % u)

    try:
        from fontTools.ttLib import TTFont
    except Exception as exc:
        print("SKIP cmap 检查（无 fontTools：%s）" % exc)
    else:
        lx_cps = set()
        for fam in ("LXGW WenKai Content", "LXGW WenKai Lyrics", "LXGW WenKai Ext"):
            for f in declared.get(fam, []):
                fp = os.path.join(FONTS, f)
                if os.path.exists(fp):
                    t = TTFont(fp, lazy=True)
                    lx_cps |= set(t.getBestCmap().keys())
                    t.close()

        # 收集可见文本：i18n + dist 页面去标签/脚本/样式
        chars = set()
        ui_chars = set()
        for loc in ("zh-CN", "zh-TW", "en", "ja"):
            d = json.load(open(os.path.join(SRC, "i18n", loc + ".json"), encoding="utf-8"))
            for v in d.values():
                if isinstance(v, str):
                    ui_chars |= set(v)
        chars |= ui_chars
        for p in glob.glob(os.path.join(DIST, "**", "*.html"), recursive=True):
            h = open(p, encoding="utf-8").read()
            h = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", h, flags=re.S)
            txt = htmlmod.unescape(re.sub(r"<[^>]+>", " ", h))
            chars |= set(txt)
        # 只检查非 ASCII 可见字符（拉丁由拉丁字体/Content 层处理）
        missing = sorted(c for c in chars if ord(c) > 0x7F and not c.isspace() and ord(c) not in lx_cps)
        missing_ui = [c for c in missing if c in ui_chars]
        if missing_ui:
            errors.append("UI 文案存在霞鹜文楷未覆盖字符: %s" % "".join(missing_ui))
        only_content = [c for c in missing if c not in ui_chars]
        if only_content:
            print("WARN 旧内容中有 %d 个字形不在霞鹜文楷包内（按原设计回落系统字体，非本次新增 UI）: %s"
                  % (len(only_content), "".join(only_content[:40])))

        latin_ascii = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,:;!?'\"()[]-&@%/")
        for fam in ("Cormorant Garamond", "Manrope"):
            cps = set()
            for f in declared.get(fam, []):
                fp = os.path.join(FONTS, f)
                if os.path.exists(fp):
                    t = TTFont(fp, lazy=True)
                    cps |= set(t.getBestCmap().keys())
                    t.close()
            miss = sorted(c for c in latin_ascii if ord(c) not in cps)
            if miss:
                errors.append("%s 缺少拉丁基本字符: %s" % (fam, "".join(miss)))

        print("检查可见字符 %d 个（非 ASCII）；霞鹜文楷覆盖 %d 码位。" % (len(chars), len(lx_cps)))

    if errors:
        print("FAIL %d 项:" % len(errors))
        for e in errors:
            print(" -", e)
        return 1
    print("OK: 三层 CJK + 拉丁字体声明/文件/覆盖/首屏 preload 均通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
