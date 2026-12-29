"""静态站点渲染层。

只读取 data/snapshot.json（统一内容模型）与 src/ 下的模板资源，
不直接接触任何平台接口 —— 这样新增平台时前端一行都不用改。

页面（每种语言各一套，共 4 套）：
    index.html     首页（精选 + 各区块预览）
    videos.html    全部视频（带排序）
    music.html     全部音乐（带排序）
    articles.html  文集与全部文章
    projects.html  开源项目（按更新时间倒序）
    about.html     关于
    search.html    站内搜索（构建期生成索引，运行时本地过滤）

排序默认：热度倒序。视频热度取播放量，音乐热度取评论数（理由见 adapter_netease.py）。

用法：
    python scripts/build_site.py [--serve] [--clean]
"""

import argparse
import copy
import base64
import calendar
import html
import glob
import hashlib
import json
import os
import re
import shutil
import sys
import time
from urllib.parse import quote

try:
    import segno
except ImportError:
    segno = None

try:
    import qrcode
except ImportError:
    qrcode = None


def qr_matrix_b64(url):
    """把二维码点阵压成 base64（首字节是边长，其后每行 0/1 按位打包）。

    前端拿到后直接按模块画方块 —— 不请求图片、不看 HTTP 缓存、不受网络影响，
    也就不可能再出现「分享卡二维码加载不出来」。
    同一份链接与 write_qr 用同样的 version/纠错级，点阵一致。
    """
    if not url:
        return ""
    m = None
    if segno is not None:
        try:
            m = [list(r) for r in segno.make(url, error="m", version=4).matrix]
        except Exception:  # noqa: BLE001
            m = [list(r) for r in segno.make(url, error="m").matrix]
    elif qrcode is not None:
        q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                          version=4, border=0)
        q.add_data(url)
        q.make(fit=True)
        m = q.get_matrix()
    if not m:
        return ""
    side = len(m)
    bits = [1 if v else 0 for row in m for v in row]
    while len(bits) % 8:
        bits.append(0)
    out = bytearray([side])
    for i in range(0, len(bits), 8):
        b = 0
        for k in range(8):
            b = (b << 1) | bits[i + k]
        out.append(b)
    return base64.b64encode(bytes(out)).decode("ascii")


def write_qr(url, path):
    """生成二维码 PNG。

    统一 33 模块（version 4）+ border 4 + scale 4 = **恰好 164×164**，
    与分享卡里的绘制尺寸完全相等 —— 前端可以 1:1 贴上去，每个模块整 4px，
    不做任何缩放插值（1 bit 点阵一旦被非整数倍缩放就会糊成灰块，
    看起来像「二维码没加载出来」）。
    优先 segno；没有就退回 qrcode + Pillow。超长链接退回自动选版。
    """
    if segno is not None:
        try:
            q = segno.make(url, error="m", version=4)
        except Exception:  # noqa: BLE001  —— 链接超出 v4 容量时自动选版
            q = segno.make(url, error="m")
        q.save(path, scale=4, border=4)
        return
    if qrcode is not None:
        q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                          version=4, box_size=4, border=4)
        q.add_data(url)
        q.make(fit=True)
        q.make_image(fill_color="black", back_color="white").convert("1").save(path)
        return
    raise RuntimeError("no qr backend")

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
DIST = os.path.join(ROOT, "dist")
SRC = os.path.join(ROOT, "src")

SNAPSHOT = os.path.join(ROOT, "data", "snapshot.json")
I18N_CACHE = os.path.join(ROOT, "data", "i18n-cache.json")
CURATED = os.path.join(ROOT, "data", "curated.json")
CONFIG = os.path.join(ROOT, "config", "site.json")

LOCALES = [
    ("zh-CN", "简体中文", ""),
    ("zh-TW", "繁體中文", "zh-TW"),
    ("en", "English", "en"),
    ("ja", "日本語", "ja"),
]

PLATFORM_LABEL = {"bilibili": "哔哩哔哩", "netease": "网易云音乐", "github": "GitHub"}
PLATFORM_SHORT = {"bilibili": "B站", "netease": "网易云", "github": "GitHub"}

NAV = [
    ("index", "nav.home"),
    ("videos", "nav.videos"),
    ("music", "nav.music"),
    ("articles", "nav.articles"),
    ("projects", "nav.projects"),
    ("stats", "nav.stats"),
    ("about", "nav.about"),
]
PAGES = [p for p, _ in NAV] + ["search"]


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def load_json(p, default=None):
    if not os.path.exists(p):
        return default
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def clean_dir(path):
    """整目录清空（仅 --clean 时使用）。

    本机沙箱会把逐个 unlink 改写成回收站操作，删 300+ 文件要上百秒，
    所以默认构建不清空 dist，只原地覆盖。
    """
    if not os.path.isdir(path):
        return
    for dp, dns, fns in os.walk(path, topdown=False):
        for f in fns:
            try:
                os.unlink(os.path.join(dp, f))
            except OSError:
                pass
        for d in dns:
            try:
                os.rmdir(os.path.join(dp, d))
            except OSError:
                pass


def to_epoch(iso):
    if not iso:
        return 0
    s = str(iso)
    for fmt, ln in (("%Y-%m-%dT%H:%M:%SZ", 20), ("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%d", 10)):
        try:
            return calendar.timegm(time.strptime(s[:ln], fmt))
        except (ValueError, TypeError):
            continue
    digits = re.sub(r"\D", "", s)[:14]
    if len(digits) >= 8:
        try:
            return calendar.timegm(time.strptime(digits[:14].ljust(14, "0"), "%Y%m%d%H%M%S"))
        except ValueError:
            pass
    return 0


def fmt_date(iso):
    return str(iso)[:10].replace("/", "-") if iso else ""


def fmt_duration(sec):
    try:
        sec = int(sec or 0)
    except (TypeError, ValueError):
        return ""
    if sec <= 0:
        return ""
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def fmt_num(n, locale="zh-CN"):
    try:
        n = int(n or 0)
    except (TypeError, ValueError):
        return ""
    if locale == "en":
        if n >= 1000000:
            v = "%.2f" % (n / 1000000.0)
            v = v.rstrip("0").rstrip(".")
            return v + "M"
        if n >= 10000:
            v = "%.1f" % (n / 1000.0)
            v = v.rstrip("0").rstrip(".")
            return v + "K"
        return format(n, ",") if n >= 1000 else str(n)
    if locale == "zh-TW":
        if n >= 100000000:
            return "%.1f億" % (n / 100000000.0)
        if n >= 10000:
            return "%.1f萬" % (n / 10000.0)
        return format(n, ",") if n >= 1000 else str(n)
    if locale == "ja":
        if n >= 100000000:
            return "%.1f億" % (n / 100000000.0)
        if n >= 10000:
            return "%.1f万" % (n / 10000.0)
        return format(n, ",") if n >= 1000 else str(n)
    if n >= 100000000:
        return "%.1f亿" % (n / 100000000.0)
    if n >= 10000:
        return "%.1f万" % (n / 10000.0)
    return format(n, ",") if n >= 1000 else str(n)


def bili_embed(bvid, cid=None):
    """B 站官方播放器嵌入地址。

    hideCoverInfo=1 会隐藏封面信息浮层（标题/UP 主那一条），
    这样我们自己在外层加标题栏就不会和它打架。
    注意：官方播放器**不支持 postMessage、也没有隐藏品牌 logo 的参数**，
    中间那套播放控件没法替换，只能在外层做遮罩（见 player.videoMasks 配置）。
    """
    q = ("bvid=%s&page=1&high_quality=1&danmaku=0&autoplay=0&muted=0"
         "&hideCoverInfo=1&as_wide=1" % quote(str(bvid)))
    if cid:
        q += "&cid=%s" % quote(str(cid))
    return "https://player.bilibili.com/player.html?" + q


