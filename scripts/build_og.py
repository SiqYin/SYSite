"""分享卡片（Open Graph 图）生成。

为每个语言 × 每个页面生成一张 1200×630 的卡片，分享到微信/QQ/Twitter 时能出预览图。
用霞鹜文楷渲染，配色与站点一致；缺 Pillow 或字体时自动跳过，不阻塞构建。
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build_font  # noqa: E402  复用字体解压逻辑，避免两处各写一份

CONFIG = os.path.join(ROOT, "config", "site.json")
OUTDIR = os.path.join(ROOT, "src", "assets", "og")

W, H = 1200, 630
BG = (244, 249, 253)
INK = (26, 42, 58)
DEEP = (15, 47, 71)
BLUE = (36, 114, 168)      # #2472a8 (Batch 11 AA)
BLUE_D = (26, 82, 118)     # #1a5276
BLUE_L = (200, 218, 232)
MUTED = (70, 101, 126)     # #46657e
FAINT = (76, 109, 136)     # #4c6d88
TEAL = (63, 182, 168)

# (页面 key, 标题键, 副标题键)
PAGES = [
    ("index", "site.name", "site.desc"),
    ("videos", "nav.videos", "section.videos.sub"),
    ("music", "nav.music", "section.music.sub"),
    ("articles", "nav.articles", "section.articles.sub"),
    ("projects", "nav.projects", "section.projects.sub"),
    ("about", "about.title", "site.tagline"),
    ("stats", "stats.title", "stats.sub"),
    ("search", "search.title", "search.sub"),
]

LOCALES = [("zh-CN", ""), ("zh-TW", "zh-TW"), ("en", "en"), ("ja", "ja")]


def load(p, d=None):
    if not os.path.exists(p):
        return d
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def fit(draw, text, font_path, size, max_w, min_size=22):
    """自动缩字号直到放下（中文长标题很常见）。"""
    from PIL import ImageFont
    while size > min_size:
        f = ImageFont.truetype(font_path, size)
        box = draw.textbbox((0, 0), text, font=f)
        if box[2] - box[0] <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(font_path, min_size)


def wrap(draw, text, font, max_w, max_lines=2):
    """按词边界折行（拉丁单词/连字符词不断裂；CJK 按字折行）。"""
    import re as _re
    tokens = _re.findall(r"[A-Za-z0-9][A-Za-z0-9'’./+\-]*|\s+|.", text)
    lines, cur = [], ""
    consumed = 0
    for tok in tokens:
        cand = cur + tok
        if not cur and tok.isspace():
            consumed += len(tok)
            continue
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
            consumed += len(tok)
        else:
            if cur:
                lines.append(cur.rstrip())
                cur = ""
                if len(lines) >= max_lines:
                    break
            if tok.isspace():
                consumed += len(tok)
                continue
            if draw.textlength(tok, font=font) <= max_w:
                cur = tok
                consumed += len(tok)
            else:
                # 单个超长词才退回字符切分
                for ch in tok:
                    if draw.textlength(cur + ch, font=font) <= max_w:
                        cur += ch
                        consumed += 1
                    else:
                        if cur:
                            lines.append(cur)
                            cur = ch
                            consumed += 1
                            if len(lines) >= max_lines:
                                break
                        else:
                            lines.append(ch)
                            consumed += 1
                            if len(lines) >= max_lines:
                                break
                if len(lines) >= max_lines:
                    break
    if cur and len(lines) < max_lines:
        lines.append(cur.rstrip())
    if len(lines) == max_lines and consumed < len(text.rstrip()):
        last = lines[-1].rstrip()
        while last and draw.textlength(last + "…", font=font) > max_w:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return lines


def circle_bg(draw, cx, cy, r, color):
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)


def main():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("  ! 未安装 Pillow，跳过分享卡片生成")
        return 0

    cfg = load(CONFIG)
    owner = cfg["site"]["owner"]

    font_ttf, err = build_font.find_ttf(cfg)
    if not font_ttf:
        print("  ! %s，跳过分享卡片生成" % err)
        return 0
    FONT_TTF = font_ttf

    os.makedirs(OUTDIR, exist_ok=True)
    t0 = time.time()
    count = 0

    def dashed_rect(d, x0, y0, x1, y1, color, width=2, dash=12, gap=8):
        # 手绘虚线边框（明信片邮票框）
        x = x0
        while x < x1:
            xe = min(x + dash, x1)
            d.line((x, y0, xe, y0), fill=color, width=width)
            d.line((x, y1, xe, y1), fill=color, width=width)
            x += dash + gap
        y = y0
        while y < y1:
            ye = min(y + dash, y1)
            d.line((x1, y, x1, ye), fill=color, width=width)
            d.line((x0, y, x0, ye), fill=color, width=width)
            y += dash + gap

    for code, _ in LOCALES:
        zh = load(os.path.join(ROOT, "src", "i18n", "zh-CN.json"), {}) or {}
        loc = load(os.path.join(ROOT, "src", "i18n", code + ".json"), {}) or {}
        s = dict(zh)
        s.update({k: v for k, v in loc.items() if not k.startswith(("_", "admin."))})
        brand = s.get("site.name") or owner
        seal = (owner or "雪")[:2]

        for page, tk, sk in PAGES:
            title = s.get(tk) or cfg["site"]["id"]
            sub = s.get(sk) or ""
            im = Image.new("RGB", (W, H), BG)
            d = ImageDraw.Draw(im)

            # 纸白明信片卡 + 细蓝描边 + 左侧原站蓝书脊
            d.rounded_rectangle((30, 30, W - 30, H - 30), radius=28, fill=(255, 255, 255), outline=BLUE_L, width=2)
            d.rounded_rectangle((0, 30, 12, H - 30), radius=6, fill=BLUE)

            # 右侧淡蓝圆环装饰（卡片内，不压字）
            circle_bg(d, W - 150, 172, 186, (236, 245, 252))
            circle_bg(d, W - 236, 86, 86, (225, 239, 250))
            circle_bg(d, W - 112, 300, 34, (210, 231, 246))

            # 左上：蓝印 + 站名
            d.rounded_rectangle((80, 72, 134, 126), radius=9, fill=BLUE)
            d.rounded_rectangle((85, 77, 129, 121), radius=5, outline=(255, 255, 255), width=2)
            f_seal1 = ImageFont.truetype(FONT_TTF, 30)
            d.text((107, 99), seal[0], font=f_seal1, fill=(255, 255, 255), anchor="mm")
            f_brand = fit(d, brand, FONT_TTF, 30, 360, 18)
            d.text((150, 99), brand, font=f_brand, fill=DEEP, anchor="lm")
            f_url = ImageFont.truetype(FONT_TTF, 20)
            d.text((150, 132), cfg["site"]["url"].replace("https://", ""), font=f_url, fill=FAINT, anchor="lm")

            # 右上：页面标签胶囊
            tag = page.upper()
            f_tag = ImageFont.truetype(FONT_TTF, 19)
            tw = d.textlength(tag, font=f_tag)
            tx1 = W - 80
            tx0 = tx1 - tw - 34
            d.rounded_rectangle((tx0, 74, tx1, 112), radius=19, fill=(232, 242, 250))
            d.text(((tx0 + tx1) / 2, 93), tag, font=f_tag, fill=BLUE_D, anchor="mm")

            # 主标题（自动缩字号放下，最长 780px 给右侧装饰留白）
            f_title = fit(d, title, FONT_TTF, 78, 780)
            d.text((80, 172), title, font=f_title, fill=INK)

            # 蓝色短横线 + 萤火青小点
            d.rounded_rectangle((82, 294, 248, 300), radius=3, fill=BLUE)
            circle_bg(d, 264, 297, 5, TEAL)

            # 副标题（最多两行）
            f_page = fit(d, sub, FONT_TTF, 34, 760, 22)
            for i, line in enumerate(wrap(d, sub, f_page, 760, 2)):
                d.text((82, 330 + i * 46), line, font=f_page, fill=MUTED)

            # 左下：作者 + 本地化代码
            f_owner = ImageFont.truetype(FONT_TTF, 30)
            d.text((82, H - 128), owner, font=f_owner, fill=BLUE_D, anchor="lm")
            f_code = ImageFont.truetype(FONT_TTF, 21)
            d.text((82, H - 84), "%s / %s" % (page, code), font=f_code, fill=FAINT, anchor="lm")

            # 右下：明信片邮票框 + 蓝印 + POSTCARD
            sx0, sy0, sx1, sy1 = W - 280, H - 214, W - 74, H - 66
            dashed_rect(d, sx0, sy0, sx1, sy1, BLUE_L, width=3, dash=14, gap=9)
            d.rounded_rectangle((sx0 + 16, sy0 + 18, sx0 + 62, sy0 + 82), radius=7, fill=BLUE)
            d.rounded_rectangle((sx0 + 21, sy0 + 23, sx0 + 57, sy0 + 77), radius=4, outline=(255, 255, 255), width=2)
            f_s2 = ImageFont.truetype(FONT_TTF, 19)
            for i, ch in enumerate(seal[:2]):
                d.text((sx0 + 39, sy0 + 40 + i * 22), ch, font=f_s2, fill=(255, 255, 255), anchor="mm")
            f_pc = ImageFont.truetype(FONT_TTF, 18)
            d.text((sx0 + 78, sy0 + 36), "POSTCARD", font=f_pc, fill=BLUE_D)
            stamp_brand = "SiqYin" if code == "en" else brand
            f_sb = fit(d, stamp_brand, FONT_TTF, 18, 118, 13)
            d.text((sx0 + 78, sy0 + 62), stamp_brand, font=f_sb, fill=FAINT)
            f_no = ImageFont.truetype(FONT_TTF, 22)
            d.text((sx0 + 78, sy0 + 96), "No. %02d" % (count % 8 + 1), font=f_no, fill=BLUE)

            out = os.path.join(OUTDIR, "%s-%s.jpg" % (code, page))
            im.save(out, "JPEG", quality=90, optimize=True)
            count += 1

    total = sum(os.path.getsize(os.path.join(OUTDIR, f)) for f in os.listdir(OUTDIR))
    print("  生成 %d 张分享卡片，共 %.1f MB（平均 %.0f KB），用时 %.1fs"
          % (count, total / 1048576, total / max(count, 1) / 1024, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
