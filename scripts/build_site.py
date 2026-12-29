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
import time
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

HERE = os.path.dirname(os.path.abspath(__file__))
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


def fmt_num(n):
    try:
        n = int(n or 0)
    except (TypeError, ValueError):
        return ""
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


class Builder:
    def __init__(self, locale, shared):
        self.locale = locale
        self.cfg = shared["cfg"]
        self.snap = shared["snap"]
        self.curated = shared["curated"]
        self.all_i18n = shared["i18n"]
        self.zh = self.all_i18n["zh-CN"]
        self.strings = dict(self.zh)
        self.strings.update({k: v for k, v in (self.all_i18n.get(locale) or {}).items()
                             if not k.startswith("_")})
        self.sub = dict((c, s) for c, _, s in LOCALES)[locale]
        self.prefix = "" if locale == "zh-CN" else "../"
        self.items = self.snap.get("items") or []
        self.collections = self.snap.get("collections") or []
        self.profiles = self.snap.get("profiles") or {}
        self.hidden = set(self.curated.get("hidden") or [])
        self._d = None

    def t(self, key):
        return self.strings.get(key) or self.zh.get(key) or key

    # ---------- 数据 ----------
    def data(self):
        if self._d is not None:
            return self._d
        items = [i for i in self.items if i["id"] not in self.hidden]
        videos = [i for i in items if i["type"] == "video"]
        songs = [i for i in items if i["type"] == "audio" and not (i.get("extra") or {}).get("isAlbum")]
        posts = [i for i in items if i["type"] == "post"]
        projects = [i for i in items if i["type"] == "project"]

        heat = lambda i: ((i.get("stats") or {}).get("comments") if i["type"] == "audio"  # noqa: E731
                          else (i.get("stats") or {}).get("play")) or 0
        videos.sort(key=lambda i: (heat(i), to_epoch(i.get("publishedAt"))), reverse=True)
        songs.sort(key=lambda i: (heat(i), to_epoch(i.get("publishedAt"))), reverse=True)
        projects.sort(key=lambda i: (i.get("publishedAt") or ""), reverse=True)
        posts.sort(key=lambda i: (i.get("publishedAt") or ""), reverse=True)

        featured_projects = [p for p in projects if p.get("pinned")]
        for fid in self.curated.get("featured") or []:
            for it in projects:
                if it["id"] == fid and it not in featured_projects:
                    featured_projects.append(it)

        article_lists = [c for c in self.collections if (c.get("extra") or {}).get("kind") == "article-list"]
        self._d = {
            "videos": videos, "songs": songs, "posts": posts, "projects": projects,
            "articleLists": article_lists, "featuredProjects": featured_projects,
            "topVideos": videos[:3], "topSongs": songs[:3], "heat": heat,
        }
        return self._d

    # ---------- 片段 ----------
    def media_card(self, it, square=False, delay=0, badge=None, sub=None, reveal=True):
        st = it.get("stats") or {}
        kind = "audio" if it["type"] == "audio" else "video"
        heat = st.get("comments") if kind == "audio" else st.get("play")
        bits = []
        if heat:
            bits.append("%s %s" % (fmt_num(heat),
                                   self.t("meta.comments") if kind == "audio" else self.t("meta.play")))
        d = fmt_date(it.get("publishedAt"))
        if d:
            bits.append(d)
        meta = " · ".join(bits)
        dur = fmt_duration(it.get("durationSec"))
        cover = it.get("cover")
        year = fmt_date(it.get("publishedAt"))[:4]
        cls = "card rise" if reveal else "card"
        img = ('<img src="%s%s" alt="%s" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover), esc(it["title"])) if cover else "")
        badge_html = '<span class="badge">%s</span>' % esc(badge) if badge else ""
        dur_html = '<span class="dur">%s</span>' % esc(dur) if (dur and not square) else ""
        sub_html = '<div class="card-sub">%s</div>' % esc(sub) if sub else ""
        if kind == "audio":
            embed = (it.get("embed") or {}).get("src", "")
            song_id = str((it.get("embed") or {}).get("songId") or "")
            f_attrs = ' data-f-year="%s" data-f-album="%s" data-song="%s"' % (
                esc(year), esc(sub or ""), esc(song_id))
        else:
            embed = bili_embed((it.get("embed") or {}).get("bvid") or it["nativeId"],
                               (it.get("embed") or {}).get("cid"))
            f_attrs = ' data-f-year="%s" data-f-coll="%s"' % (esc(year), esc("|".join(it.get("collections") or [])))
        qr = "assets/qr/" + self.qr_name(it)
        qrm = qr_matrix_b64(it.get("url") or "")
        return (
            '<article class="%s" data-delay="%d" data-play="1" data-kind="%s" tabindex="0" role="button" '
            'data-ts="%d" data-heat="%d" data-qr="%s" data-qrm="%s"%s '
            'data-title="%s" data-meta="%s" data-embed="%s" data-source="%s" '
            'data-source-label="%s" data-platform="%s">'
            '<div class="card-cover%s">%s%s%s'
            '<span class="play-hint"><span class="ring">'
            '<svg class="ic ic-fill" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-play"></use></svg></span></span></div>'
            '<div class="card-body"><h3 class="card-title">%s</h3>%s'
            '<div class="card-meta"><span>%s</span></div></div></article>'
        ) % (cls, delay, kind, to_epoch(it.get("publishedAt")), int(heat or 0), esc(qr), esc(qrm), f_attrs,
             esc(it["title"]), esc(meta), esc(embed), esc(it["url"]),
             esc(self.t("player.openSourceAudio" if kind == "audio" else "player.openSource")),
             PLATFORM_LABEL.get(it["platform"], ""),
             " square" if square else "", img, badge_html, dur_html,
             esc(it["title"]), sub_html, esc(meta))

    def qr_name(self, it):
        """二维码文件名，与构建期生成的 PNG 保持一致。"""
        import re as _re
        return "%s-%s.png" % (it["platform"], _re.sub(r"[^A-Za-z0-9_.-]", "_", str(it["nativeId"]))[:60])

    def mini(self, it, rank):
        kind = "audio" if it["type"] == "audio" else "video"
        st = it.get("stats") or {}
        heat = st.get("comments") if kind == "audio" else st.get("play")
        bits = []
        if heat:
            bits.append("%s %s" % (fmt_num(heat),
                                   self.t("meta.comments") if kind == "audio" else self.t("meta.play")))
        d = fmt_date(it.get("publishedAt"))
        if d:
            bits.append(d)
        cover = it.get("cover")
        thumb = ('<span class="mini-thumb%s">%s</span>'
                 % (" sq" if kind == "audio" else "",
                    '<img src="%s%s" alt="" loading="lazy" decoding="async">' % (self.prefix, esc(cover))
                    if cover else ""))
        cls = "" if rank == 1 else (" r2" if rank == 2 else " r3")
        song_attr = ''
        if kind == "audio":
            sid = str((it.get("embed") or {}).get("songId") or "")
            song_attr = ' data-song="%s"' % esc(sid)
        embed = ((it.get("embed") or {}).get("src", "") if kind == "audio"
                 else bili_embed((it.get("embed") or {}).get("bvid") or it["nativeId"],
                                 (it.get("embed") or {}).get("cid")))
        qr = "assets/qr/" + self.qr_name(it)
        qrm = qr_matrix_b64(it.get("url") or "")
        return (
            '<button class="mini" type="button" data-play="1" data-kind="%s" data-qr="%s" data-qrm="%s"%s '
            'data-title="%s" data-meta="%s" data-embed="%s" data-source="%s" '
            'data-source-label="%s" data-platform="%s">%s'
            '<span class="mini-body"><span class="mini-title"><span class="mini-rank%s">%d</span>%s</span>'
            '<span class="mini-meta">%s</span></span></button>'
          ) % (kind, esc(qr), esc(qrm), song_attr, esc(it["title"]), esc(" · ".join(bits)), esc(embed), esc(it["url"]),
               esc(self.t("player.openSourceAudio" if kind == "audio" else "player.openSource")),
               PLATFORM_LABEL.get(it["platform"], ""), thumb, cls, rank, esc(it["title"]),
               esc(" · ".join(bits)))

    def project_card(self, it, badge=None, delay=0):
        lang = (it.get("tags") or [None])[0]
        stars = (it.get("stats") or {}).get("stars") or 0
        bits = []
        if lang:
            bits.append('<span class="lang-dot"></span>%s' % esc(lang))
        if stars:
            bits.append("★ %s" % fmt_num(stars))
        d = fmt_date(it.get("publishedAt"))
        if d:
            bits.append(d)
        badge_html = '<span class="chip pin">%s</span>' % esc(badge) if badge else ""
        return ('<a class="card repo-card rise" data-delay="%d" href="%s" target="_blank" '
                'rel="noopener noreferrer"><div class="rname">%s</div>'
                '<div class="rdesc">%s</div><div class="rmeta">%s</div>%s</a>'
                ) % (delay, esc(it["url"]), esc(it["title"]), esc(it.get("description") or ""),
                     "".join("<span>%s</span>" % b for b in bits), badge_html)

    def post_row(self, it, delay=0):
        st = it.get("stats") or {}
        ex = it.get("extra") or {}
        bits = []
        if st.get("view"):
            bits.append("%s %s" % (fmt_num(st["view"]), self.t("meta.view")))
        if st.get("like"):
            bits.append("%s %s" % (fmt_num(st["like"]), self.t("meta.like")))
        if ex.get("words"):
            bits.append("%s %s" % (ex["words"], self.t("meta.words")))
        d = fmt_date(it.get("publishedAt"))
        if d:
            bits.append(d)
        cols = it.get("collections") or []
        chip = '<span class="chip">%s</span>' % esc(cols[0]) if cols else ""
        return ('<a class="post rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer">'
                '<p class="ptxt">%s</p><div class="pmeta">%s%s</div></a>'
                ) % (delay, esc(it["url"]), esc(it["title"]), chip,
                     "".join("<span>%s</span>" % esc(b) for b in bits))

    def collection_card(self, c, delay=0):
        ex = c.get("extra") or {}
        cover = c.get("cover")
        img = ('<img src="%s%s" alt="%s" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover), esc(c["title"])) if cover else "")
        bits = ["%s %s" % (c.get("itemCount"), self.t("meta.pieces"))]
        if ex.get("words"):
            bits.append("%s %s" % (ex["words"], self.t("meta.words")))
        if ex.get("read"):
            bits.append("%s %s" % (fmt_num(ex["read"]), self.t("meta.view")))
        return ('<a class="card rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer">'
                '<div class="card-cover square">%s<span class="badge">%s</span></div>'
                '<div class="card-body"><h3 class="card-title">%s</h3>'
                '<div class="card-meta"><span>%s</span></div></div></a>'
                ) % (delay, esc(c["url"]), img, esc(self.t("card.collection")), esc(c["title"]),
                     esc(" · ".join(bits)))

    def sortbar(self, target):
        """排序控件。默认热度倒序（最火在上），与页面初始渲染顺序一致。
        热度放在左边，因为它是默认排序依据。"""
        return ('<div class="sortbar" data-sortbar="%s" data-mode="heat" data-dir="desc">'
                '<div class="seg">'
                '<button class="seg-btn" type="button" data-set-mode="heat" aria-pressed="false">%s</button>'
                '<button class="seg-btn" type="button" data-set-mode="time" aria-pressed="false">%s</button></div>'
                '<button class="dir-btn" type="button" data-toggle-dir data-dir="desc">'
                '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-down"></use></svg>'
                '<span data-dir-label>%s</span></button></div>'
                ) % (target, esc(self.t("sort.heat")), esc(self.t("sort.time")), esc(self.t("sort.desc")))

    def view_switch(self):
        """网格 / 时间轴切换。时间轴的年份分隔条由前端按当前顺序插入。"""
        return ('<div class="seg view-switch" data-view-switch>'
                '<button class="seg-btn on" type="button" data-set-view="grid" aria-pressed="true">%s</button>'
                '<button class="seg-btn" type="button" data-set-view="timeline" aria-pressed="false">%s</button></div>'
                ) % (esc(self.t("view.grid")), esc(self.t("view.timeline")))

    def filter_row(self, name, options, label_key=None):
        """一行筛选按钮。name 同时决定卡片上的 data-f-<name> 属性名。"""
        chips = []
        for i, (val, label) in enumerate(options):
            chips.append('<button class="chip-btn%s" type="button" data-value="%s" aria-pressed="%s">%s</button>'
                         % (" on" if i == 0 else "", esc(val),
                            "true" if i == 0 else "false", esc(label)))
        return ('<div class="filter-row" data-filter="%s"><span class="filter-label">%s</span>%s</div>'
                % (esc(name), esc(self.t(label_key or ("filter.%s" % name))), "".join(chips)))

    # ---- 筛选项来源 ----
    def year_options(self, items):
        years = sorted({fmt_date(i.get("publishedAt"))[:4] for i in items
                        if fmt_date(i.get("publishedAt"))}, reverse=True)
        return [("", self.t("filter.all"))] + [(y, y) for y in years]

    def coll_options(self, items):
        names = []
        for i in items:
            for c in i.get("collections") or []:
                if c and c not in names:
                    names.append(c)
        opts = [("", self.t("filter.all"))] + [(n, n) for n in names]
        if any(not (i.get("collections") or []) for i in items):
            opts.append(("__none__", self.t("filter.other")))
        return opts

    def album_options(self, items):
        names = []
        for i in items:
            a = (i.get("extra") or {}).get("album")
            if a and a not in names:
                names.append(a)
        opts = [("", self.t("filter.all"))] + [(n, n) for n in names]
        return opts

    def more_button(self, show, total):
        """就地展开更多（不跳页）。用次要样式，和下面的跳转按钮区分开。"""
        if total <= show:
            return ""
        return ('<div class="more-row"><button class="pill-link ghost" data-more-btn="%d">'
                '<span data-more-label>%s</span>'
                '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-chevron-down"></use></svg>'
                "</button></div>") % (show, esc(self.t("more.expand")))

    def more_link(self, page):
        """跳转到该内容的独立页面。文案带上下文的宾语，避免和上面的展开按钮混淆。"""
        return ('<div class="more-row more-goto">'
                '<a class="pill-link primary arrow" href="%s">%s'
                '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-right"></use></svg>'
                "</a></div>") % (self.url(page), esc(self.t("more.all.%s" % page)))

    def section(self, key, cards, cls="", sub="", reveal=0, right="", sortable="",
                filters="", filterable="", tail="", chapter=""):
        anchor = key
        head = ('<div class="section-head">%s<h2>%s</h2>%s%s</div>'
                % ('<span class="chapter-no" aria-hidden="true">%s</span>' % esc(chapter) if chapter else "",
                   esc(self.t("section.%s" % key)),
                   '<span class="sub">%s</span>' % esc(sub) if sub else "", right))
        attr = ""
        if reveal:
            attr += ' data-reveal="%d"' % reveal
        if sortable:
            attr += ' data-sortable="%s"' % sortable
        if filterable:
            attr += ' data-filterable="%s"' % filterable
        empty = ('<p class="filter-empty is-hidden" data-empty-for="%s">%s</p>'
                 % (esc(filterable), esc(self.t("filter.none")))) if filterable else ""
        return ('<section class="section" id="%s"><div class="wrap">%s%s'
                '<div class="grid %s"%s>%s</div>%s%s%s</div></section>'
                % (anchor, head, filters, cls, attr, "".join(cards),
                   self.more_button(reveal, len(cards)) if reveal else "", empty, tail))

    # ---------- 页面外壳 ----------
    def url(self, page):
        """首页在根目录（zh-CN）或各自语言目录下，所以指向首页要用目录路径而非空串。"""
        if page == "index":
            return self.prefix or "./"
        return self.prefix + page + ".html"

    @staticmethod
    def locale_url(prefix, sub, page):
        base = prefix + (sub + "/" if sub else "")
        if page == "index":
            return base or "./"
        return base + page + ".html"

    def shell(self, page, title, body, head_extra=""):
        lang_codes = {"zh-CN": "ZH-CN", "zh-TW": "ZH-TW", "en": "EN", "ja": "JA"}
        OG_LOCALE = {"zh-CN": "zh_CN", "zh-TW": "zh_TW", "en": "en_US", "ja": "ja_JP"}

        def nav_link(pg, key):
            on = pg == page
            return ('<a href="%s"%s%s>%s</a>'
                    % (self.url(pg), ' class="on"' if on else "",
                       ' aria-current="page"' if on else "", esc(self.t(key))))

        nav = "".join(nav_link(pg, key) for pg, key in NAV)

        # 语言菜单（桌面下拉气泡 + 移动抽屉语言胶囊）；hreflang 仍供 DETECT_SCRIPT 与用户手选逻辑使用
        lang_items, mlang_items = [], []
        for code, label, sub in LOCALES:
            href = self.locale_url(self.prefix, sub, page)
            active = code == self.locale
            cls = " is-active" if active else ""
            cur = ' aria-current="true"' if active else ""
            tag = lang_codes.get(code, code)
            lang_items.append(
                '<a class="lang-item%s" href="%s" hreflang="%s" role="menuitem"%s>'
                '<span class="lang-name">%s</span><em class="tag">%s</em></a>'
                % (cls, esc(href), code, cur, esc(label), tag))
            mlang_items.append(
                '<a class="mlang%s" href="%s" hreflang="%s" data-mlang="%s"%s>'
                '<span>%s</span><em class="tag">%s</em></a>'
                % (cls, esc(href), code, code, cur, esc(label), tag))
        lang_items.append(
            '<a class="lang-item" href="#" hreflang="auto" role="menuitem" title="%s">'
            '<span class="lang-name">%s</span><em class="tag">AUTO</em></a>'
            % (esc(self.t("lang.autoTip")), esc(self.t("lang.auto"))))
        mlang_items.append(
            '<a class="mlang" href="#" hreflang="auto" data-mlang="auto" title="%s">'
            '<span>%s</span><em class="tag">AUTO</em></a>'
            % (esc(self.t("lang.autoTip")), esc(self.t("lang.auto"))))

        # 移动端底部导航（首页/视频/音乐/项目/更多）
        mnav = []
        for pg, key, ic in (("index", "nav.home", "i-home"), ("videos", "nav.videos", "i-play"),
                            ("music", "nav.music", "i-music"), ("projects", "nav.projects", "i-grid")):
            on = pg == page
            mnav.append(
                '<a class="mnav-item%s" href="%s"%s>'
                '<svg class="ic ic-line%s" viewBox="0 0 24 24" aria-hidden="true"><use href="#%s"></use></svg>'
                '<span>%s</span></a>'
                % (" on" if on else "", self.url(pg), ' aria-current="page"' if on else "",
                   " thin" if ic == "i-music" else "", ic, esc(self.t(key))))
        more_on = page in ("articles", "stats", "about", "search")
        mnav.append(
            '<button class="mnav-item%s" id="mnav-more" type="button" aria-expanded="false" '
            'aria-controls="mdrawer" aria-label="%s">'
            '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-menu"></use></svg>'
            '<span>%s</span></button>'
            % (" on" if more_on else "", esc(self.t("a11y.menu")), esc(self.t("nav.more"))))

        draw_links = []
        for idx, pg in enumerate(("articles", "stats", "about", "search")):
            on = pg == page
            draw_links.append(
                '<a class="mdrawer-link%s" href="%s"%s><span class="mnum">%02d</span>'
                '<span class="mlabel">%s</span></a>'
                % (" on" if on else "", self.url(pg), ' aria-current="page"' if on else "",
                   idx + 1, esc(self.t("nav.%s" % pg))))

        status = []
        for p2, st in (self.snap.get("platformStatus") or {}).items():
            cls = "pstat" if st.get("ok") else "pstat stale"
            status.append('<span class="%s"><i></i>%s %s · %s</span>'
                          % (cls, esc(PLATFORM_SHORT.get(p2, p2)),
                             esc(self.t("status.ok") if st.get("ok") else self.t("status.stale")),
                             esc(str(st.get("itemCount")))))

        # 分享卡片与规范链接：og:image 必须是绝对地址，所以要用 site.url
        base = (self.cfg["site"].get("url") or "").rstrip("/")
        og_page = page if page in ("index", "videos", "music", "articles", "projects", "about", "stats") else "index"
        # 注意：分享卡片与封面一样放在共享的 assets/og 下（不随语言复制），所以 URL 不带语言子目录
        og_rel = "assets/og/%s-%s.jpg" % (self.locale, og_page)
        og_url = ("%s/%s" % (base, og_rel)) if base else og_rel
        page_path = "" if page == "index" else page + ".html"
        canon = ("%s/%s%s" % (base, (self.sub + "/") if self.sub else "", page_path)) if base else ""
        alts = ""
        if base:
            for code, _, sub in LOCALES:
                alts += ('<link rel="alternate" hreflang="%s" href="%s/%s%s">'
                         % (code, base, (sub + "/") if sub else "", page_path))
            alts += '<link rel="alternate" hreflang="x-default" href="%s/%s">' % (base, page_path)
        og_alts = "".join('<meta property="og:locale:alternate" content="%s">\n' % OG_LOCALE.get(code, "zh_CN")
                          for code, _, _ in LOCALES if code != self.locale)

        # 首访语言自动判断：只注入到「根路径」（简中首页），避免用户手动进入某语言页后被弹走
        detect = ""
        ld = self.cfg.get("localeDetect") or {}
        if ld.get("enable") and self.locale == "zh-CN" and page == "index":
            # 注意：<script> 里不能用 HTML 转义，必须用 JSON 编码保证是合法 JS 字面量
            js = lambda v: json.dumps(v, ensure_ascii=False).replace("<", "\\u003c")  # noqa: E731
            detect = DETECT_SCRIPT % {
                "regions": js(ld.get("regions") or {}),
                "geoip": js(ld.get("geoipEndpoint") or ""),
                "default": js(self.cfg["site"]["defaultLocale"]),
            }

        # 播放器配置
        pl = self.cfg.get("player") or {}
        player_cfg = json.dumps({"ownAudio": bool(pl.get("ownAudio", True))},
                                ensure_ascii=False, separators=(",", ":"))
        # 歌词字体是可选的：这几首歌的歌词里吴语方言字、拼音标注很多，
        # 用霞鹜文楷单独切一份要 600KB 左右（只在点开播放器时才下载）。
        # 关掉就把歌词回落到主字体 + 系统字体，省掉这个按需体积。
        if not pl.get("lyricFont", True):
            head_extra = ('<style>.op-lyrics,.op-line,.op-txt,.op-tr{font-family:var(--font)!important}</style>'
                          + head_extra)

        import hashlib as _h
        _js_path = os.path.join(SRC, "scripts", "app.js")
        asset_v = _h.sha256(open(_js_path, "rb").read()).hexdigest()[:10] if os.path.exists(_js_path) else "1"
        # 构建标识：前端会把它挂到 <html data-build> 并打进 console，便于确认浏览器跑的是哪一版
        build_id = time.strftime("%m%d-%H%M") + "-" + asset_v

        # 首屏字体 preload：只预载 Content 层（Lyrics/Ext 仍由 unicode-range 按需下载）
        font_preload = ""
        _cf = os.path.join(SRC, "assets", "fonts", "lxgw-wenkai-content.woff2")
        if os.path.exists(_cf):
            _fv = _h.sha256(open(_cf, "rb").read()).hexdigest()[:10]
            font_preload = ('<link rel="preload" href="%sassets/fonts/lxgw-wenkai-content.woff2?v=%s" '
                            'as="font" type="font/woff2" crossorigin>') % (self.prefix, _fv)

        brand_raw = self.t("site.name")
        brand_sub = ('<span class="brand-sub" lang="en" aria-hidden="true">XUEYING STATION</span>'
                     if brand_raw == "雪螢ノ駅"
                     else '<span class="brand-sub" lang="ja" aria-hidden="true">雪螢ノ駅</span>')
        year_now = time.strftime("%Y")

        return SHELL % {
            "font_preload": font_preload, "icon_sprite": icon_sprite(),
            "lang": esc(self.locale), "prefix": self.prefix, "title": esc(title),
            "asset_v": asset_v, "build_id": build_id,
            "desc": esc(self.t("site.desc")), "brand": esc(brand_raw), "brand_sub": brand_sub,
            "tagline": esc(self.t("site.tagline")),
            "nav": nav, "lang_btn": esc(self.t("lang.current")),
            "lang_menu": "".join(lang_items), "search_url": self.url("search"),
            "home": self.url("index"), "body": body, "detect": detect,
            "head_extra": head_extra,
            "og_url": esc(og_url), "canonical": esc(canon), "alt_links": alts,
            "og_locale": OG_LOCALE.get(self.locale, "zh_CN"), "og_alt_links": og_alts,
            "site_url": esc(base), "locale": esc(self.locale), "page_key": esc(page),
            "player_cfg": player_cfg,
            "bgm_wu": json.dumps([i["nativeId"].replace("song", "") for i in self.wuyue_music_items(20)], ensure_ascii=False),
            "footer_copyright": esc(self.t("footer.copyright").replace("{year}", year_now)),
            "footer_updated_label": esc(self.t("footer.updated")),
            "footer_updated_val": esc(fmt_date(self.snap.get("generatedAt"))),
            "footer_status_label": esc(self.t("footer.status")),
            "footer_note": esc(self.t("footer.generated") + " · build " + build_id),
            "footer_status": "".join(status),
            "footer_share": esc(self.t("footer.share")),
            "search_label": esc(self.t("nav.search")), "bgm_label": esc(self.t("bgm.label")),
            "bgm_prev": esc(self.t("bgm.prev")), "bgm_play": esc(self.t("bgm.play")),
            "bgm_next": esc(self.t("bgm.next")), "bgm_mode": esc(self.t("bgm.mode")),
            "lang_label": esc(self.t("lang.label")),
            "a11y_skip": esc(self.t("a11y.skip")), "a11y_menu": esc(self.t("a11y.menu")),
            "a11y_close": esc(self.t("a11y.close")),
            "mnav": "".join(mnav), "mlang": "".join(mlang_items), "draw_links": "".join(draw_links),
            "player_shell": self.player_shell(),
            "search_shell": self.search_shell(),
            "seal": esc((self.cfg["site"].get("owner") or "雪螢")[:2]),
            "search_hint": esc(self.t("search.triggerHint")),
            "body_class": ("home-page" if page == "index" else
                           ("music-page" if page == "music" else
                            ("videos-page" if page == "videos" else
                             ("articles-page" if page == "articles" else
                              ("projects-page" if page == "projects" else
                               ("stats-page" if page == "stats" else
                                ("about-page" if page == "about" else
                                 ("search-page" if page == "search" else "")))))))),
            "i18n_json": json.dumps({self.locale: self.strings}, ensure_ascii=False,
                                    separators=(",", ":")),
        }


    # ---------- 各页正文 ----------
    def hero(self):
        bili, github, netease = (self.profiles.get(k) or {} for k in ("bilibili", "github", "netease"))
        name = bili.get("name") or github.get("name") or self.cfg["site"]["owner"]
        bio = self.curated.get("intro") or bili.get("bio") or ""
        links = []
        if bili.get("url"):
            links.append('<a class="hero-btn primary" href="%s" target="_blank" rel="noopener noreferrer">%s'
                         '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-right"></use></svg></a>'
                         % (esc(bili["url"]), esc(self.t("hero.enter"))))
        if netease.get("url"):
            links.append('<a class="hero-btn" href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                         % (esc(netease["url"]), esc(self.t("hero.music"))))
        if github.get("url"):
            links.append('<a class="hero-btn" href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                         % (esc(github["url"]), esc(self.t("hero.github"))))
        year_now = time.strftime("%Y")
        srcset = ", ".join("%sassets/hero/xueying-final-%d.webp %dw" % (self.prefix, n, n)
                           for n in (768, 1024, 1536, 2048))
        return ('<section class="hero-ed" id="top">'
                '<div class="wrap hero-ed-grid">'
                '<div class="hero-ed-copy">'
                '<div class="hero-eyebrow"><span class="eyebrow">雪螢ノ駅 · VOL. %s</span><span class="hero-rule"></span></div>'
                '<h1 class="hero-ed-title">%s</h1>'
                '<p class="hero-ed-tagline">%s</p>'
                '<p class="hero-ed-bio">%s</p>'
                '<div class="hero-ed-actions">%s</div>'
                '</div>'
                '<div class="hero-ed-art">'
                '<img class="hero-ed-line" src="%sassets/hero/xueying-lineart-1024.webp" alt="" aria-hidden="true" loading="lazy" decoding="async">'
                '<img class="hero-ed-figure" src="%sassets/hero/xueying-final-1024.webp" srcset="%s" '
                'sizes="(max-width: 900px) 84vw, (max-width: 1280px) 44vw, 560px" width="1024" height="1024" '
                'alt="%s" fetchpriority="high" decoding="async">'
                '<span class="hero-ed-seal" aria-hidden="true">雪螢</span>'
                '<span class="hero-ed-year" aria-hidden="true">%s</span>'
                '</div>'
                '</div></section>'
                ) % (year_now, esc(name), esc(self.t("site.tagline")), esc(bio), "".join(links),
                     self.prefix, self.prefix, esc(srcset), esc(self.t("home.artAlt")), year_now)

    def stats_band(self):
        """首页数字条：从简历卡移出，改为克制的数字带（粉丝/投稿/音乐/项目/总播放）。"""
        d = self.data()
        bili = self.profiles.get("bilibili") or {}
        items = []
        followers = (bili.get("stats") or {}).get("followers")
        if followers:
            items.append((fmt_num(followers), self.t("unit.fans")))
        total_play = sum((v.get("stats") or {}).get("play") or 0 for v in d["videos"])
        items += [
            (str(len(d["videos"])), self.t("unit.videos")),
            (str(len(d["songs"])), self.t("unit.tracks")),
            (str(len(d["projects"])), self.t("unit.projects")),
            (fmt_num(total_play), self.t("stats.totalPlay")),
        ]
        html = "".join('<div class="stat-ed"><span class="stat-ed-v num">%s</span>'
                       '<span class="stat-ed-k">%s</span></div>' % (esc(v), esc(k)) for v, k in items)
        note = self.t("hero.note") if "hero.note" in self.strings else ""
        note_html = '<p class="stats-note">%s</p>' % esc(note) if note else ""
        return ('<section class="stats-band" aria-label="%s"><div class="wrap"><div class="stats-band-in rise">'
                '<div class="stats-ed-grid">%s</div>%s</div></div></section>'
                % (esc(self.t("stats.overview")), html, note_html))

    def choices_block(self):
        """首页目录：编辑式三行入口（听音乐 / 看视频 / GitHub）。"""
        d = self.data()
        bili, github = (self.profiles.get(k) or {} for k in ("bilibili", "github"))
        rows = [
            (self.url("music"), self.t("nav.music"), self.t("section.music.sub"),
             "%d %s" % (len(d["songs"]), self.t("unit.tracks")), ""),
            (self.url("videos"), self.t("nav.videos"), self.t("section.videos.sub"),
             "%d %s" % (len(d["videos"]), self.t("unit.videos")), ""),
        ]
        if github.get("url"):
            rows.append((github["url"], "GitHub", self.t("home.choice.ghDesc"),
                         "%d %s" % (len(d["projects"]), self.t("unit.projects")),
                         ' target="_blank" rel="noopener noreferrer"'))
        elif bili.get("url"):
            rows.append((bili["url"], "Bilibili", self.t("site.tagline"),
                         "%d %s" % (len(d["videos"]), self.t("unit.videos")),
                         ' target="_blank" rel="noopener noreferrer"'))
        row_html = []
        for i, (href, title, desc, meta, ext) in enumerate(rows):
            row_html.append(
                '<a class="choice-row rise" data-delay="%d" href="%s"%s>'
                '<span class="choice-no num" aria-hidden="true">%02d</span>'
                '<span class="choice-text"><span class="choice-title">%s</span>'
                '<span class="choice-desc">%s</span></span>'
                '<span class="choice-meta">%s</span>'
                '<span class="choice-arrow" aria-hidden="true">'
                '<svg class="ic ic-line" viewBox="0 0 24 24"><use href="#i-arrow-right"></use></svg></span>'
                '</a>' % (i * 65, esc(href), ext, i + 1, esc(title), esc(desc), esc(meta)))
        return ('<section class="section-ed choices" id="choices"><div class="wrap">'
                '<div class="ed-head"><span class="eyebrow">CHOICES</span><h2>%s</h2>'
                '<span class="ed-head-sub">%s</span></div>'
                '<div class="choice-list">%s</div></div></section>'
                % (esc(self.t("home.choices")), esc(self.t("home.choicesSub")), "".join(row_html)))

    def _folio_payload(self, it, kind):
        """Folio 卡片复用与 mini 相同的数据属性，点击后走原有全局 [data-play] 播放委托。"""
        st = it.get("stats") or {}
        heat = st.get("comments") if kind == "audio" else st.get("play")
        bits = []
        if heat:
            bits.append("%s %s" % (fmt_num(heat),
                                   self.t("meta.comments") if kind == "audio" else self.t("meta.play")))
        dd = fmt_date(it.get("publishedAt"))
        if dd:
            bits.append(dd)
        meta = " · ".join(bits)
        song_attr = ""
        if kind == "audio":
            sid = str((it.get("embed") or {}).get("songId") or "")
            song_attr = ' data-song="%s"' % esc(sid)
            embed = (it.get("embed") or {}).get("src", "")
        else:
            embed = bili_embed((it.get("embed") or {}).get("bvid") or it["nativeId"],
                               (it.get("embed") or {}).get("cid"))
        qr = "assets/qr/" + self.qr_name(it)
        qrm = qr_matrix_b64(it.get("url") or "")
        return meta, song_attr, embed, qr, qrm

    def _folio_slide(self, it, kind, idx, active):
        meta, song_attr, embed, qr, qrm = self._folio_payload(it, kind)
        cover = it.get("cover")
        img = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover)) if cover else "")
        tag = self.t("nav.music") if kind == "audio" else self.t("nav.videos")
        return ('<button class="folio-slide%s" id="folio-slide-%d" type="button" data-folio-slide '
                'data-play="1" data-kind="%s" data-qr="%s" data-qrm="%s"%s data-title="%s" data-meta="%s" '
                'data-embed="%s" data-source="%s" data-source-label="%s" data-platform="%s" '
                'aria-label="%s" tabindex="%s">'
                '%s<span class="folio-slide-tag"><span class="folio-slide-no num">%02d</span>'
                '<span>%s</span></span></button>'
                ) % (" is-active" if active else "", idx, kind, esc(qr), esc(qrm), song_attr,
                     esc(it["title"]), esc(meta), esc(embed), esc(it["url"]),
                     esc(self.t("player.openSourceAudio" if kind == "audio" else "player.openSource")),
                     PLATFORM_LABEL.get(it["platform"], ""), esc(it["title"]),
                     "0" if active else "-1", img, idx + 1, esc(tag))

    def folio_block(self):
        """Folio 胶囊切换器：三则代表作（视频 / 音乐 / 吴语），编号 01—03 + 封面 + 标题。"""
        d = self.data()
        picks, used = [], set()

        def add(it, kind):
            if it and it.get("id") not in used:
                picks.append((it, kind))
                used.add(it.get("id"))
            return len(picks) >= 3

        vids, songs = d["videos"], d["songs"]
        if vids:
            add(vids[0], "video")
        if len(picks) < 3 and songs:
            add(songs[0], "audio")
        wu, _ = self.wuyue_items(3)
        if len(picks) < 3:
            for x in wu:
                if add(x, "video"):
                    break
        if len(picks) < 3:
            for x in vids[1:]:
                if add(x, "video"):
                    break
        if len(picks) < 3:
            for x in songs[1:]:
                if add(x, "audio"):
                    break
        if not picks:
            return ""
        slides = "".join(self._folio_slide(it, kind, i, i == 0)
                         for i, (it, kind) in enumerate(picks))
        tabs = "".join(
            '<button class="folio-tab%s" type="button" role="tab" data-folio-go="%d" '
            'aria-controls="folio-slide-%d" aria-selected="%s" tabindex="%s">%02d</button>'
            % (" is-active" if i == 0 else "", i, i, "true" if i == 0 else "false",
               "0" if i == 0 else "-1", i + 1)
            for i in range(len(picks)))
        first_meta, _, _, _, _ = self._folio_payload(picks[0][0], picks[0][1])
        return ('<section class="section-ed folio" id="folio" data-folio '
                'aria-roledescription="carousel" aria-label="%s"><div class="wrap folio-grid">'
                '<div class="folio-stage" data-folio-stage><div class="folio-slides">%s</div></div>'
                '<div class="folio-copy rise">'
                '<div class="folio-meta"><span class="eyebrow">FOLIO</span>'
                '<span class="folio-section-label">%s</span>'
                '<span class="folio-count"><span class="folio-num num" data-folio-num>01</span>'
                '<span class="folio-total">/ %02d</span></span></div>'
                '<h2 class="folio-title" data-folio-title>%s</h2>'
                '<p class="folio-sub" data-folio-meta>%s</p>'
                '<div class="folio-ctrl">'
                '<button class="folio-arrow" type="button" data-folio-prev aria-label="%s">'
                '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-left"></use></svg></button>'
                '<div class="folio-tabs" role="tablist" aria-label="%s">'
                '<span class="folio-pill" aria-hidden="true"></span>%s</div>'
                '<button class="folio-arrow" type="button" data-folio-next aria-label="%s">'
                '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-right"></use></svg></button>'
                '</div></div></div></section>'
                ) % (esc(self.t("home.folio")), slides, esc(self.t("home.folio")),
                     len(picks), esc(picks[0][0]["title"]), esc(first_meta),
                     esc(self.t("home.folio.prev")), esc(self.t("home.folio")),
                     tabs, esc(self.t("home.folio.next")))

    def wuyue_items(self, limit):
        """精选吴语视频：标题含「吴语」的全部投稿 ∪ 指定合集内的全部视频，按播放量从高到低。

        两条规则取并集、重叠只算一次：
          1) 本站投稿里标题含「吴语」/「吳語」的 —— 新投稿标题里写了「吴语」就自动进榜，
             不必记得手动加进合集；
          2) config/site.json 的 featured.wuSource（默认「吴越春秋」）合集内的 —— 人工策展，
             标题没写「吴语」的也能收进来。
        想换成别的合集或别人账号的合集，改配置即可，不用动代码。
        """
        name = (self.cfg.get("featured") or {}).get("wuSource") or "吴越春秋"
        vids = self.data()["videos"]
        index = {i["id"]: i for i in vids}
        picked = {}
        # 规则一：本站投稿里标题含「吴语」（含繁体「吳語」）的全部视频
        for v in vids:
            t = v.get("title") or ""
            if "吴语" in t or "吳語" in t:
                picked[v["id"]] = v
        # 规则二：featured.wuSource 指定的视频合集（默认「吴越春秋」）内的全部视频，
        #         作为人工策展的补充 —— 标题没写「吴语」但已归入合集的也收。
        season = None
        for c in self.collections:
            if (c.get("extra") or {}).get("kind") != "season":
                continue
            if (c.get("title") or "").strip() != name:
                continue
            season = c
            for i in (c.get("memberIds") or []):
                if i in index:
                    picked[i] = index[i]
            break
        items = list(picked.values())      # 两条规则取并集，重叠的只算一次
        items.sort(key=lambda i: ((i.get("stats") or {}).get("play") or 0), reverse=True)
        return items[:limit], season

    def feat_col(self, title, minis, source_key=None, href=None, sub=None, scroll=True,
                 hint=None, variant="", delay=0):
        """精选区的一栏。

        scroll=True  → 可向下拉的榜单（默认露 initialItems 条，最多 maxItems 条），
                       带「向下拉」提示，跟随排序的栏还要带 data-top3 让前端实时刷新。
        scroll=False → 固定内容，不滚动、不加下拉提示。
        hint         → 覆盖默认的下拉提示文案（例如列表不足 maxItems 时报实际数目）。
        """
        cfg = self.cfg.get("featured") or {}
        limit = int(cfg.get("maxItems") or 20)
        show = int(cfg.get("initialItems") or 3)
        head_extra = ('<a class="mini-more" href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                      % (esc(href), esc(self.t("section.more")))) if href else ""
        attr = (' data-top3="%s" data-top3-limit="%d"' % (source_key, limit)) if source_key else ""
        if scroll:
            max_h = show * 68 + (show - 1) * 10 + 2
            pull_txt = esc(hint or self.t("feat.pull").replace("{n}", str(limit)))
            body = ('<div class="mini-list scroll"%s data-pull-max="%d" style="max-height:%dpx">%s</div>'
                    '<div class="more-row more-pull"><button class="pill-link ghost" type="button" '
                    'data-pull-btn data-pull-text="%s">'
                    '<span data-pull-label>%s</span>'
                    '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-chevron-down"></use></svg>'
                    '</button></div>'
                    % (attr, max_h, max_h, "".join(minis), pull_txt, pull_txt))
        else:
            body = '<div class="mini-list">%s</div>' % "".join(minis)
        seal = '<span class="feat-seal" aria-hidden="true">吳</span>' if variant == "is-wuyue" else ""
        return ('<div class="feat-col %s rise" data-delay="%d"><div class="subsection-head">%s<h3>%s</h3>'
                '<span class="sub">%s</span>%s</div>%s</div>'
                ) % (variant, delay, seal, esc(title), esc(sub or self.t("feat.top20")), head_extra, body)

    def wuyue_music_items(self, limit=20):
        """精选吴语音乐：站内所有标题含「吴语 / 吳語」的音乐，按投稿时间倒序，取前 limit 条。

        随构建自动刷新（新收录的吴语音乐会自动进榜；榜单来自快照，所以每次重建都会重算。
        """
        keys = ("吴语", "吳語")
        items = []
        for i in self.data()["songs"]:
            hay = " ".join([(i.get("title") or ""), " ".join(i.get("tags") or []),
                            ((i.get("extra") or {}).get("album") or "")
                            ])
            if any(k in hay for k in keys):
                items.append(i)
        items.sort(key=lambda i: (i.get("publishedAt") or ""), reverse=True)
        return items[:limit]

    def fixed_project_items(self):
        """精选项目栏：与 GitHub 主页钉选的仓库联动（按钉选顺序展示）。

        pinned 数据来自采集期对 GitHub 主页 HTML 的解析（见 adapter_github.py），
        在 GitHub 上调整钉选后重跑采集即可同步，不用改配置。
        快照里没有 pinned 数据时，回落到 config 的 fixedProjects 人工清单。
        """
        pins = [p for p in self.data()["projects"] if p.get("pinned")]
        def _pin_rank(p):
            v = (p.get("extra") or {}).get("pinOrder")
            return (999 if v is None else int(v), p.get("publishedAt") or "")
        pins.sort(key=_pin_rank)
        if pins:
            return pins
        names = (self.cfg.get("featured") or {}).get("fixedProjects") or []
        if not names:
            return []
        index = {}
        for it in self.data()["projects"]:
            full = (it.get("extra") or {}).get("fullName") or it["title"]
            index[full] = it
        out, miss = [], []
        for n in names:
            if n in index:
                out.append(index[n])
            else:
                miss.append(n)
        if miss:
            print("    ! 精选项目里这几个仓库没在快照中找到：%s" % ", ".join(miss))
        return out

    def mini_project(self, it):
        """项目用竖排小卡片：没有封面图，就用名字 + 描述 + 语言/星标/更新时间。"""
        ex = it.get("extra") or {}
        lang = (it.get("tags") or [None])[0]
        stars = (it.get("stats") or {}).get("stars") or 0
        bits = []
        if lang:
            bits.append(lang)
        bits.append("★ %s" % fmt_num(stars))
        d = fmt_date(it.get("publishedAt"))
        if d:
            bits.append(d)
        return ('<a class="mini mini-plain" href="%s" target="_blank" rel="noopener noreferrer">'
                '<span class="mini-body"><span class="mini-title">%s</span>'
                '<span class="mini-meta">%s</span>'
                '%s</span></a>'
                ) % (esc(it["url"]), esc(it["title"]), esc(" · ".join(bits)),
                     ('<span class="mini-desc">%s</span>' % esc(it.get("description") or ""))
                     if it.get("description") else "")

    def multilang_items(self, limit):
        """精选多语言视频：标题含「多语」，或标题里出现 4 种以上语言名的投稿。

        「三种以上（不含三种）」按 4 种算；语言名清单与阈值放在 config 的
        featured.multiLangNames / featured.multiLangMin 里，随时可以加词。
        同一段文字里嵌套的名字（如「中古汉语」里的「汉语」）只算一种，避免重复计数。
        """
        cfg = self.cfg.get("featured") or {}
        names = cfg.get("multiLangNames") or []
        need = int(cfg.get("multiLangMin") or 4)
        out = []
        for v in (self.data().get("videos") or []):
            t = v.get("title") or ""
            if "多语" in t:
                out.append(v)
                continue
            hit = set(n for n in names if n in t)
            hit = set(n for n in hit if not any(n != o and n in o for o in hit))
            if len(hit) >= need:
                out.append(v)
        out.sort(key=lambda i: ((i.get("stats") or {}).get("play") or 0), reverse=True)
        return out[:limit]

    def featured_block(self):
        """首页精选：精选视频 / 精选音乐 / 精选吴语视频 / 精选吴语音乐 / 精选项目，
        除人工兜底外一律默认收合（露 initialItems 条，向下拉看更多）。

        跟随排序的那两栏，服务端只渲染 initialItems 条做首屏与无 JS 兜底，
        剩下的由前端按当前排序补齐到 maxItems（见 app.js 的 refreshTop3）。
        """
        d = self.data()
        cfg = self.cfg.get("featured") or {}
        limit = int(cfg.get("maxItems") or 20)
        show = int(cfg.get("initialItems") or 3)
        cols = []

        if d["videos"]:
            cols.append(self.feat_col(
                self.t("pin.videos"),
                [self.mini(v, i + 1) for i, v in enumerate(d["videos"][:limit])],
                source_key="videos", delay=0))
        if d["songs"]:
            cols.append(self.feat_col(
                self.t("pin.music"),
                [self.mini(s, i + 1) for i, s in enumerate(d["songs"][:limit])],
                source_key="songs", delay=60))

        wu, wc = self.wuyue_items(limit)
        if wu:
            cols.append(self.feat_col(
                self.t("pin.wuyue"),
                [self.mini(v, i + 1) for i, v in enumerate(wu)],
                href=(wc or {}).get("url"),
                sub="%s · %s" % (self.t("meta.play"), self.t("feat.top20")),
                variant="is-wuyue", delay=min(len(cols), 4) * 55))

        wm = self.wuyue_music_items(limit)
        if wm:
            cols.append(self.feat_col(
                self.t("featured.wuyue_music"),
                [self.mini(m, i + 1) for i, m in enumerate(wm)],
                sub=self.t("feat.latest"),
                variant="is-wuyue", delay=min(len(cols), 4) * 55))

        ml = self.multilang_items(limit)
        if ml:
            cols.append(self.feat_col(
                self.t("pin.multilang"),
                [self.mini(v, i + 1) for i, v in enumerate(ml)],
                sub="%s · %s" % (self.t("meta.play"), self.t("feat.top20")),
                variant="is-multilang", delay=min(len(cols), 4) * 55))

        fixed = self.fixed_project_items()
        if fixed:
            cols.append(self.feat_col(
                self.t("pin.projects"),
                [self.mini_project(p) for p in fixed],
                sub=self.t("feat.pinned"),
                hint=self.t("feat.pullAll").replace("{n}", str(len(fixed))),
                variant="is-projects", delay=min(len(cols), 4) * 55))

        if not cols:
            return ""
        return ('<section class="section-ed featured" id="featured"><div class="wrap">'
                '<div class="ed-head"><span class="eyebrow">FEATURED</span><h2>%s</h2><span class="ed-head-sub">%s</span></div>'
                '<div class="featured-grid">%s</div></div></section>'
                % (esc(self.t("section.featured")), esc(self.t("section.featured.sub")),
                   "".join(cols)))

    def home_body(self):
        d = self.data()
        sec = [self.hero(), self.stats_band(), self.choices_block()]
        f = self.featured_block()
        if f:
            sec.append(f)
        sec.append(self.folio_block())

        # 预览列表放 24 条（首屏只露 12 条），这样精选栏的「前 20 名」在首页也能取满
        sec.append(self.section("videos",
                                [self.media_card(v, delay=min(i, 8) * 45) for i, v in enumerate(d["videos"][:24])],
                                cls="videos", sub="%d %s" % (len(d["videos"]), self.t("unit.videos")),
                                reveal=12, right=self.view_switch() + self.sortbar("videos"),
                                sortable="videos", filterable="videos", chapter="01",
                                filters=self.filter_row("year", self.year_options(d["videos"])),
                                tail=self.more_link("videos")))

        sec.append(self.section("music",
                                [self.media_card(s, square=True, delay=min(i, 8) * 45,
                                                 sub=(s.get("extra") or {}).get("album"))
                                 for i, s in enumerate(d["songs"][:24])],
                                cls="music", sub="%d %s" % (len(d["songs"]), self.t("unit.tracks")),
                                reveal=12, right=self.sortbar("songs"), sortable="songs",
                                filterable="songs", chapter="02",
                                filters=self.filter_row("album", self.album_options(d["songs"])),
                                tail=self.more_link("music")))

        sec.append(self.section("projects",
                                [self.project_card(p, delay=min(i, 6) * 50) for i, p in enumerate(d["projects"])],
                                cls="repos", sub="%d %s" % (len(d["projects"]), self.t("unit.projects")),
                                chapter="03"))

        if d["articleLists"]:
            sec.append(self.section("articles",
                                    [self.collection_card(c, delay=min(i, 6) * 50)
                                     for i, c in enumerate(d["articleLists"])],
                                    cls="albums", chapter="04",
                                    sub="%d %s · %d %s" % (len(d["articleLists"]), self.t("unit.collections"),
                                                           len(d["posts"]), self.t("unit.articles")),
                                    tail='<div class="subsection-head" style="margin-top:32px"><h3>%s</h3>'
                                         '<span class="sub">%d %s</span></div>'
                                         '<div class="posts" data-reveal="8">%s</div>%s'
                                         % (esc(self.t("section.articles")), len(d["posts"]),
                                            esc(self.t("unit.articles")),
                                            "".join(self.post_row(p, delay=min(i, 6) * 40)
                                                    for i, p in enumerate(d["posts"][:8])),
                                            self.more_link("articles"))))
        return "\n".join(sec)

    # ---------- 音乐页（Batch 4：两栏目录 + 底部 Dock + 全屏聆听室） ----------
    def track_row(self, it, idx):
        """音乐页列表行：编号 / 封面 / 标题 / 专辑 / 时长 / 外链；保留卡片全部播放载荷与筛选排序属性。"""
        st = it.get("stats") or {}
        ex = it.get("extra") or {}
        heat = st.get("comments") or 0
        bits = []
        if heat:
            bits.append("%s %s" % (fmt_num(heat), self.t("meta.comments")))
        dd = fmt_date(it.get("publishedAt"))
        if dd:
            bits.append(dd)
        meta = " · ".join(bits)
        year = fmt_date(it.get("publishedAt"))[:4]
        album = ex.get("album") or ""
        dur = fmt_duration(it.get("durationSec"))
        cover = it.get("cover")
        img = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover)) if cover else "")
        song_id = str((it.get("embed") or {}).get("songId") or "")
        embed = (it.get("embed") or {}).get("src", "")
        qr = "assets/qr/" + self.qr_name(it)
        qrm = qr_matrix_b64(it.get("url") or "")
        plat = PLATFORM_LABEL.get(it["platform"], "")
        label = self.t("player.openSourceAudio")
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        dur_html = '<span class="track-dur num">%s</span>' % esc(dur) if dur else '<span class="track-dur"></span>'
        album_html = '<span class="track-album card-sub">%s</span>' % esc(album) if album else '<span class="track-album card-sub"></span>'
        return (
            '<article class="track-row" data-play="1" data-kind="audio" tabindex="0" role="button" '
            'data-ts="%d" data-heat="%d" data-qr="%s" data-qrm="%s" data-f-year="%s" data-f-album="%s" '
            'data-song="%s" data-title="%s" data-meta="%s" data-embed="%s" data-source="%s" '
            'data-source-label="%s" data-platform="%s">'
            '<span class="track-no num" aria-hidden="true"><span class="track-idx">%s</span>'
            '<span class="track-eq" aria-hidden="true"><i></i><i></i><i></i></span></span>'
            '<span class="card-cover track-cover">%s'
            '<span class="track-play" aria-hidden="true">'
            '<svg class="ic ic-fill" viewBox="0 0 24 24"><use href="#i-play"></use></svg></span></span>'
            '<span class="track-body"><span class="track-title">%s</span>%s</span>'
            '%s'
            '<a class="track-ext" href="%s" target="_blank" rel="noopener noreferrer" '
            'aria-label="%s：%s" title="%s">'
            '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-external"></use></svg></a>'
            '</article>'
        ) % (to_epoch(it.get("publishedAt")), int(heat or 0), esc(qr), esc(qrm), esc(year), esc(album),
             esc(song_id), esc(it["title"]), esc(meta), esc(embed), esc(it["url"]), esc(label), esc(plat),
             no, img, esc(it["title"]), album_html, dur_html, esc(it["url"]), esc(label), esc(it["title"]),
             esc(label))

    # ---------- 视频页（Batch 5：页头 + 系列合集 spotlight + 重设计卡片 + 网格/时间轴） ----------
    def video_card(self, it, idx, delay=0):
        """视频页卡片：16:9 封面（序号/合集/置顶/时长）+ 标题 + 播放/日期；保留全部 [data-play] 与筛选排序钩子。"""
        st = it.get("stats") or {}
        heat = st.get("play") or 0
        dd = fmt_date(it.get("publishedAt"))
        title = it.get("title") or ""
        cover = it.get("cover")
        dur = fmt_duration(it.get("durationSec"))
        year = dd[:4]
        colls = it.get("collections") or []
        coll = colls[0] if colls else ""
        embed = bili_embed((it.get("embed") or {}).get("bvid") or it["nativeId"],
                           (it.get("embed") or {}).get("cid"))
        qr = "assets/qr/" + self.qr_name(it)
        qrm = qr_matrix_b64(it.get("url") or "")
        plat = PLATFORM_LABEL.get(it["platform"], "")
        label = self.t("player.openSource")
        bits = []
        if heat:
            bits.append("%s %s" % (fmt_num(heat), self.t("meta.play")))
        if dd:
            bits.append(dd)
        meta = " · ".join(bits)
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        badges = []
        if it.get("pinned"):
            badges.append('<span class="vcard-pin">%s</span>' % esc(self.t("videos.pinned")))
        if coll:
            badges.append('<span class="vcard-coll">%s</span>' % esc(coll))
        badge_html = ('<span class="vcard-badges">%s</span>' % "".join(badges)) if badges else ""
        img = ('<img src="%s%s" alt="%s" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover), esc(title)) if cover else "")
        dur_html = '<span class="dur num">%s</span>' % esc(dur) if dur else ""
        play_bits = []
        if heat:
            play_bits.append('<span class="vcard-play"><svg class="ic ic-fill ic-sm" viewBox="0 0 24 24" aria-hidden="true">'
                             '<use href="#i-play"></use></svg>%s %s</span>'
                             % (fmt_num(heat), esc(self.t("meta.play"))))
        if dd:
            play_bits.append('<span class="vcard-date num">%s</span>' % esc(dd))
        meta_html = '<span class="vcard-dot" aria-hidden="true"></span>'.join(play_bits)
        return (
            '<article class="vcard rise%s" data-delay="%d" data-play="1" data-kind="video" tabindex="0" role="button" '
            'data-ts="%d" data-heat="%d" data-qr="%s" data-qrm="%s" data-f-year="%s" data-f-coll="%s" '
            'data-title="%s" data-meta="%s" data-embed="%s" data-source="%s" '
            'data-source-label="%s" data-platform="%s">'
            '<div class="card-cover vcard-cover">%s'
            '<span class="vcard-no num" aria-hidden="true">%s</span>%s%s'
            '<span class="play-hint" aria-hidden="true"><span class="ring">'
            '<svg class="ic ic-fill" viewBox="0 0 24 24"><use href="#i-play"></use></svg></span></span>'
            '</div>'
            '<div class="card-body vcard-body"><h3 class="card-title vcard-title">%s</h3>'
            '<div class="card-meta vcard-meta">%s</div></div>'
            '</article>'
        ) % ((" is-pinned" if it.get("pinned") else ""), delay,
             to_epoch(it.get("publishedAt")), int(heat or 0), esc(qr), esc(qrm), esc(year),
             esc("|".join(colls)), esc(title), esc(meta), esc(embed), esc(it["url"]), esc(label), esc(plat),
             img, no, badge_html, dur_html, esc(title), meta_html)

    def videos_body(self):
        """视频页：编辑式页头 + 系列合集 spotlight + 单行气泡筛选 + 排序/视图 + 重新设计的 16:9 卡片网格。"""
        d = self.data()
        vids = d["videos"]
        n = len(vids)
        total_play = sum((v.get("stats") or {}).get("play") or 0 for v in vids)
        total_sec = sum((v.get("durationSec") or 0) for v in vids)
        years = sorted({fmt_date(v.get("publishedAt"))[:4] for v in vids if fmt_date(v.get("publishedAt"))})
        yr = ("%s — %s" % (years[0], years[-1])) if len(years) > 1 else (years[0] if years else "")
        used = set()
        for v in vids:
            for c in v.get("collections") or []:
                used.add(c)
        series = [c for c in self.collections
                  if ((c.get("titleSrc") or c.get("title")) in used)]
        facts = [
            (str(n), self.t("unit.videos")),
            (fmt_num(total_play), self.t("stats.totalPlay")),
            ("%.1f" % (total_sec / 3600.0), self.t("stats.hours")),
            (str(len(series)), self.t("filter.collection")),
        ]
        fact_html = "".join('<span class="videos-fact"><b class="num">%s</b><span>%s</span></span>'
                            % (esc(v), esc(k)) for v, k in facts)
        series_cards = []
        for i, c in enumerate(series):
            src = c.get("titleSrc") or c.get("title") or ""
            disp = c.get("title") or src
            cover = c.get("cover") or ""
            cnt = sum(1 for v in vids if src in (v.get("collections") or [])) or (c.get("itemCount") or 0)
            desc = c.get("description") or self.t("section.videos.sub")
            simg = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
                    % (self.prefix, esc(cover)) if cover else "")
            series_cards.append(
                '<button class="series-card rise" type="button" data-series-filter="%s" '
                'aria-pressed="false" data-delay="%d">'
                '<span class="series-cover">%s<span class="series-count"><b class="num">%d</b> %s</span></span>'
                '<span class="series-body"><span class="series-kicker">SERIES %02d</span>'
                '<span class="series-title">%s</span>'
                '<span class="series-desc">%s</span>'
                '<span class="series-cta">%s'
                '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-right"></use></svg>'
                '</span></span></button>'
                % (esc(src), i * 70, simg, cnt, esc(self.t("unit.videos")), i + 1, esc(disp),
                   esc(desc), esc(self.t("videos.seriesFilter"))))
        series_html = ""
        if series_cards:
            series_html = (
                '<div class="series-spotlight">'
                '<div class="series-head"><span class="eyebrow">SERIES</span><h2>%s</h2>'
                '<span class="series-hint">%s</span></div>'
                '<div class="series-grid">%s</div></div>'
                % (esc(self.t("videos.series")), esc(self.t("videos.seriesHint")), "".join(series_cards)))
        cards = "".join(self.video_card(v, i, delay=min(i, 10) * 26) for i, v in enumerate(vids))
        filters = (self.filter_row("year", self.year_options(vids))
                   + self.filter_row("coll", self.coll_options(vids), label_key="filter.collection"))
        return (
            '<section class="section videos-sec" id="videos"><div class="wrap">'
            '<a class="crumb videos-crumb" href="%s">← %s</a>'
            '<header class="videos-head rise">'
            '<div class="videos-head-top"><span class="eyebrow">VIDEO ARCHIVE</span>'
            '<span class="videos-years num">%s</span></div>'
            '<h1 class="videos-title">%s</h1>'
            '<p class="videos-tagline">%s</p>'
            '<div class="videos-facts">%s</div>'
            '</header>'
            '%s'
            '<div class="videos-tools">'
            '<div class="videos-filters">%s</div>'
            '<div class="videos-toolbar">%s%s'
            '<span class="videos-countline"><span id="videos-count" class="num" data-count-for="videos" '
            'data-total="%d">%d / %d</span><span>%s</span></span>'
            '</div></div>'
            '<div class="grid videos vgrid" data-sortable="videos" data-filterable="videos" data-reveal="24">%s</div>'
            '%s'
            '<p class="filter-empty is-hidden" data-empty-for="videos">%s</p>'
            '</div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(yr), esc(self.t("nav.videos")),
             esc(self.t("section.videos.sub")), fact_html, series_html, filters,
             self.sortbar("videos"), self.view_switch(), n, n, n, esc(self.t("unit.videos")),
             cards, self.more_button(24, n), esc(self.t("filter.none")))

    def music_body(self):
        """音乐页：左 sticky 大封面/当前曲目信息，右标题/统计/播放全部/筛选排序/列表行。"""
        d = self.data()
        songs = d["songs"]
        n = len(songs)
        total_sec = sum((s.get("durationSec") or 0) for s in songs)
        albums = []
        for s in songs:
            a = (s.get("extra") or {}).get("album")
            if a and a not in albums:
                albums.append(a)
        years = sorted({fmt_date(s.get("publishedAt"))[:4] for s in songs if fmt_date(s.get("publishedAt"))})
        yr = ("%s — %s" % (years[0], years[-1])) if len(years) > 1 else (years[0] if years else "")
        first = songs[0] if songs else None
        fex = (first.get("extra") or {}) if first else {}
        fcover = (first.get("cover") or "") if first else ""
        fsub = " · ".join([x for x in [fex.get("album") or "",
                                       PLATFORM_LABEL.get(first["platform"], "") if first else ""] if x])
        now_cover = ('<img id="music-now-art" src="%s%s" alt="" decoding="async">'
                     % (self.prefix, esc(fcover)) if fcover else '<img id="music-now-art" alt="" decoding="async">')
        facts = []
        facts.append('<span class="music-fact"><b class="num">%d</b><span>%s</span></span>'
                     % (n, esc(self.t("unit.tracks"))))
        facts.append('<span class="music-fact"><b class="num">%.1f</b><span>%s</span></span>'
                     % (total_sec / 3600.0, esc(self.t("stats.hours"))))
        if albums:
            facts.append('<span class="music-fact"><b class="num">%d</b><span>%s</span></span>'
                         % (len(albums), esc(self.t("filter.album"))))
        rows = "".join(self.track_row(s, i) for i, s in enumerate(songs))
        filters = (self.filter_row("year", self.year_options(songs))
                   + self.filter_row("album", self.album_options(songs)))
        view = ('<div class="seg view-switch" data-view-switch>'
                '<button class="seg-btn on" type="button" data-set-view="grid" aria-pressed="true">%s</button>'
                '<button class="seg-btn" type="button" data-set-view="timeline" aria-pressed="false">%s</button></div>'
                % (esc(self.t("music.list")), esc(self.t("music.byYear"))))
        return (
            '<section class="section music-sec" id="music"><div class="wrap">'
            '<a class="crumb music-crumb" href="%s">← %s</a>'
            '<div class="music-layout">'
            '<aside class="music-now rise" id="music-now" aria-label="%s">'
            '<div class="music-now-artwrap"><span class="music-now-disc" aria-hidden="true"></span>'
            '<button class="music-now-cover" id="music-now-open" type="button" aria-label="%s" title="%s">%s'
            '<span class="music-now-play" aria-hidden="true">'
            '<svg class="ic ic-fill" viewBox="0 0 24 24"><use href="#i-play"></use></svg></span></button></div>'
            '<div class="music-now-info">'
            '<span class="eyebrow">NOW PLAYING</span>'
            '<h2 class="music-now-title" id="music-now-title">%s</h2>'
            '<p class="music-now-sub" id="music-now-sub">%s</p>'
            '<div class="music-now-status"><span class="music-now-dot" aria-hidden="true"></span>'
            '<span id="music-now-state">%s</span></div>'
            '<div class="music-now-bar" aria-hidden="true"><span id="music-now-fill"></span></div>'
            '</div>'
            '<div class="music-facts">%s</div>'
            '</aside>'
            '<div class="music-main">'
            '<header class="music-head rise">'
            '<div class="music-head-top"><span class="eyebrow">DISCOGRAPHY</span>'
            '<span class="music-years num">%s</span></div>'
            '<h1 class="music-title">%s</h1>'
            '<p class="music-tagline">%s</p>'
            '<div class="music-head-row">'
            '<button class="music-playall" type="button" data-play-all>'
            '<svg class="ic ic-fill" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-play"></use></svg>'
            '<span>%s</span></button>'
            '<span class="music-countline"><span id="music-count" class="num" data-count-for="songs" '
            'data-total="%d">%d / %d</span><span>%s</span></span>'
            '</div></header>'
            '<div class="music-tools"><div class="music-filters">%s</div>'
            '<div class="music-toolbar">%s%s</div></div>'
            '<div class="track-list" data-sortable="songs" data-filterable="songs">%s</div>'
            '<p class="filter-empty is-hidden" data-empty-for="songs">%s</p>'
            '</div></div></div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(self.t("music.nowPlaying")),
             esc(self.t("music.openRoom")), esc(self.t("music.openRoom")), now_cover,
             esc(first["title"] if first else ""), esc(fsub), esc(self.t("music.idle")), "".join(facts),
             esc(yr), esc(self.t("nav.music")), esc(self.t("section.music.sub")),
             esc(self.t("music.playAll")), n, n, n, esc(self.t("unit.tracks")),
             filters, view, self.sortbar("songs"), rows, esc(self.t("filter.none")))

    def player_shell(self):
        """底部 Dock 播放器 + 全屏聆听室的静态外壳（所有播放器/歌词钩子常驻 DOM，无需动态注入）。"""
        def ic(name, cls="ic ic-fill"):
            return '<svg class="%s" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-%s"></use></svg>' % (cls, name)
        check = ('<span class="op-check"><svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true">'
                 '<use href="#i-check"></use></svg></span>')
        brand = esc(self.t("site.name"))
        return (
            '<!-- 底部 Dock 播放器：点击音频后从下方滑入；移动端两行紧凑；展开进入聆听室。 -->\n'
            '<aside class="dock" id="dock" role="region" aria-label="%(player_label)s" aria-hidden="true">\n'
            '  <div class="dock-problem" id="dk-problem" hidden></div>\n'
            '  <div class="dock-in">\n'
            '    <button class="dock-info" id="dk-open" type="button" aria-label="%(open_room)s" title="%(open_room)s">\n'
            '      <span class="dock-art"><img id="dk-art" alt="" decoding="async"></span>\n'
            '      <span class="dock-meta"><span class="dock-title" id="dk-title"></span>'
            '<span class="dock-sub" id="dk-sub"></span></span>\n'
            '      <span class="dock-up" aria-hidden="true">%(ic_up)s</span>\n'
            '    </button>\n'
            '    <div class="dock-ctl">\n'
            '      <button class="op-btn dock-btn" id="dk-prev" type="button" aria-label="%(prev)s" title="%(prev)s">%(ic_prev)s</button>\n'
            '      <button class="op-btn main dock-btn-main" id="dk-toggle" type="button" aria-label="%(play)s" title="%(play)s">%(ic_play)s</button>\n'
            '      <button class="op-btn dock-btn" id="dk-next" type="button" aria-label="%(next)s" title="%(next)s">%(ic_next)s</button>\n'
            '      <button class="op-btn dock-btn dock-close" id="dk-close" type="button" aria-label="%(close)s" title="%(close)s">%(ic_close)s</button>\n'
            '    </div>\n'
            '    <div class="dock-progress">\n'
            '      <span class="dock-time num" id="dk-cur">0:00</span>\n'
            '      <span class="op-seek dock-seek" id="dk-seek" role="slider" tabindex="0" aria-label="%(seek)s" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">'
            '<span class="op-track"><span class="op-fill" id="dk-fill"></span></span><span class="op-knob" id="dk-knob"></span></span>\n'
            '      <span class="dock-time num" id="dk-dur">0:00</span>\n'
            '    </div>\n'
            '    <div class="dock-extras">\n'
            '      <button class="op-tr-toggle dock-tr" id="dk-tr" type="button" aria-pressed="true" title="%(tr_hint)s"><span>%(tr)s</span>%(check)s</button>\n'
            '      <button class="op-tr-toggle dock-tr" id="dk-tt" type="button" aria-pressed="true" title="%(tt_label)s"><span>%(tt)s</span>%(check)s</button>\n'
            '      <span class="op-q dock-q" id="dk-q"></span>\n'
            '    </div>\n'
            '    <div class="dock-side">\n'
            '      <button class="op-btn dock-btn" id="dk-vol" type="button" aria-label="%(mute)s" title="%(mute)s">%(ic_vol)s</button>\n'
            '      <span class="op-seek op-vol dock-vol" id="dk-volbar" role="slider" tabindex="0" aria-label="%(volslider)s" aria-valuemin="0" aria-valuemax="100" aria-valuenow="90">'
            '<span class="op-track"><span class="op-fill" id="dk-volfill"></span></span><span class="op-knob" id="dk-volknob"></span></span>\n'
            '    </div>\n'
            '  </div>\n'
            '</aside>\n\n'
            '<!-- 全屏聆听室：模糊封面氛围 + 黑胶大封面 + 居中歌词 + 控制/译文/音质/分享。 -->\n'
            '<div class="room" id="room" role="dialog" aria-modal="true" aria-label="%(room_label)s" aria-hidden="true">\n'
            '  <div class="op-bubble op-room" id="op">\n'
            '    <div class="op-bg" id="op-bg"></div><div class="op-scrim"></div>\n'
            '    <div class="room-head">\n'
            '      <span class="room-eyebrow"><span class="eyebrow">NOW PLAYING</span><span class="room-brand">%(brand)s</span></span>\n'
            '      <button class="room-close" id="room-close" type="button" aria-label="%(close)s" title="%(close)s">%(ic_close)s</button>\n'
            '    </div>\n'
            '    <div class="room-body">\n'
            '      <div class="room-left">\n'
            '        <div class="room-art-wrap"><span class="room-disc" aria-hidden="true"></span>'
            '<span class="op-art room-art"><img id="op-art" alt="" decoding="async"></span></div>\n'
            '        <div class="room-meta"><h2 class="op-title" id="op-title"></h2><p class="op-sub" id="op-sub"></p></div>\n'
            '        <div class="room-foot" id="room-foot"></div>\n'
            '      </div>\n'
            '      <div class="room-right">\n'
            '        <div class="lyr-box" id="lyr-box"><div class="lyr-clip" id="lyr-clip"><div class="lyr-track" id="lyr-track"></div></div></div>\n'
            '        <div class="room-extras">\n'
            '          <button class="op-tr-toggle" id="op-tr" type="button" aria-pressed="true" title="%(tr_hint)s"><span>%(tr)s</span>%(check)s</button>\n'
            '          <button class="op-tr-toggle" id="op-tt" type="button" aria-pressed="true" title="%(tt_label)s"><span>%(tt)s</span>%(check)s</button>\n'
            '          <span class="op-q" id="op-q"></span>\n'
            '        </div>\n'
            '        <div class="room-progress">\n'
            '          <span class="op-time num" id="op-cur">0:00</span>\n'
            '          <span class="op-seek" id="op-seek" role="slider" tabindex="0" aria-label="%(seek)s" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">'
            '<span class="op-track"><span class="op-fill" id="op-fill"></span></span><span class="op-knob" id="op-knob"></span></span>\n'
            '          <span class="op-time num" id="op-dur">0:00</span>\n'
            '        </div>\n'
            '        <div class="room-ctrls">\n'
            '          <button class="op-btn" id="op-prev" type="button" aria-label="%(prev)s" title="%(prev)s">%(ic_prev)s</button>\n'
            '          <button class="op-btn main" id="op-toggle" type="button" aria-label="%(play)s" title="%(play)s">%(ic_play)s</button>\n'
            '          <button class="op-btn" id="op-next" type="button" aria-label="%(next)s" title="%(next)s">%(ic_next)s</button>\n'
            '          <span class="room-vol"><button class="op-btn" id="op-vol" type="button" aria-label="%(mute)s" title="%(mute)s">%(ic_vol)s</button>'
            '<span class="op-seek op-vol" id="op-volbar" role="slider" tabindex="0" aria-label="%(volslider)s" aria-valuemin="0" aria-valuemax="100" aria-valuenow="90">'
            '<span class="op-track"><span class="op-fill" id="op-volfill"></span></span><span class="op-knob" id="op-volknob"></span></span></span>\n'
            '        </div>\n'
            '      </div>\n'
            '    </div>\n'
            '  </div>\n'
            '</div>'
        ) % {
            "player_label": esc(self.t("player.label")), "open_room": esc(self.t("music.openRoom")),
            "prev": esc(self.t("player.prev")), "next": esc(self.t("player.next")),
            "play": esc(self.t("bgm.play")), "seek": esc(self.t("player.seek")),
            "tr": esc(self.t("player.translation")), "tr_hint": esc(self.t("player.trHint")),
            "tt": esc(self.t("player.lyricTrans")), "tt_label": esc(self.t("player.lyricTrans")),
            "mute": esc(self.t("player.mute")), "volslider": esc(self.t("player.volumeSlider")),
            "close": esc(self.t("a11y.close")), "room_label": esc(self.t("music.room")),
            "brand": brand, "check": check,
            "ic_up": ic("chevron-up", "ic ic-line"), "ic_prev": ic("prev"), "ic_play": ic("play"),
            "ic_next": ic("next"), "ic_vol": ic("volume"), "ic_close": ic("close", "ic ic-line"),
        }

    # ---------- 文集页 + 项目页（Batch 6） ----------
    def brief(self, text, limit=112):
        """摘要压缩：折叠空白并按字数截断，保留原文内容不改写。"""
        s = " ".join((text or "").split())
        if len(s) <= limit:
            return s
        return s[:limit].rstrip() + "…"

    def project_icon(self, it):
        """按项目用途选一个线性图标（键盘/词典/字形/网页/代码），纯装饰。"""
        blob = " ".join([
            it.get("title") or "", it.get("description") or "",
            " ".join((it.get("extra") or {}).get("topics") or []),
        ]).lower()
        for word in ("输入法", "keyboard", "rime", "fcitx", "仓输入", "input method", "ime ",
                     "小鹤", "双拼", "输入方案", "拼音输入", "iris"):
            if word in blob:
                return "keyboard"
        for word in ("proxy", "bridge", "patcher", "diagram", "gram", "client", "asr",
                     "桌面客户端", "客户端", "grammar"):
            if word in blob:
                return "code"
        for word in ("词典", "辞典", "字典", "translate", "翻译", "translator", "dictionary"):
            if word in blob:
                return "book"
        for word in ("opencc", "字表", "汉字", "漢字", "正字", "字形", "字体", "font",
                     "汉字方案", "简化字", "二简字"):
            if word in blob:
                return "type"
        for word in ("查询", "查詢", "韵图", "韻圖", "网页", "網站", "网站", "转写", "轉寫",
                     "转换", "轉換", "converter", "transliter", "lookup", "website", "site"):
            if word in blob:
                return "globe"
        return "code"

    def project_row(self, it, idx, delay=0, featured=False):
        """项目目录行：编号 / 线性图标 / 名称 / 描述 / 语言·Star·日期 / 外链；featured 用于精选加权。"""
        ex = it.get("extra") or {}
        lang = (it.get("tags") or [None])[0]
        stars = (it.get("stats") or {}).get("stars")
        dd = fmt_date(it.get("publishedAt"))
        title = it.get("title") or ""
        bits = []
        if lang:
            bits.append('<span class="prow-lang"><i class="lang-dot" aria-hidden="true"></i>%s</span>' % esc(lang))
        bits.append('<span class="prow-stars"><span aria-hidden="true">★</span> %s</span>'
                    % fmt_num(stars or 0))
        if dd:
            bits.append('<span class="prow-date num">%s</span>' % esc(dd))
        badge = ('<span class="prow-badge">%s</span>' % esc(self.t("projects.pinned"))) if it.get("pinned") else ""
        cls = "prow rise" + (" prow-feature" if featured else "") + (" is-pinned" if it.get("pinned") else "")
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        return (
            '<a class="%s" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer" '
            'data-pinned="%s"%s aria-label="%s：%s">'
            '<span class="prow-no num" aria-hidden="true">%s</span>'
            '<span class="prow-icon" aria-hidden="true">'
            '<svg class="ic ic-line" viewBox="0 0 24 24"><use href="#i-%s"></use></svg></span>'
            '<span class="prow-main"><span class="prow-head"><span class="prow-name">%s</span>%s</span>'
            '<span class="prow-desc">%s</span>'
            '<span class="prow-meta">%s</span></span>'
            '<span class="prow-link" aria-hidden="true">'
            '<svg class="ic ic-line" viewBox="0 0 24 24"><use href="#i-external"></use></svg></span>'
            '</a>'
        ) % (cls, delay, esc(it["url"]), "1" if it.get("pinned") else "0",
             (' data-pin-order="%s"' % esc(str(ex.get("pinOrder")))) if featured and ex.get("pinOrder") is not None else "",
             esc(self.t("projects.link")), esc(title), no, self.project_icon(it),
             esc(title), badge, esc(it.get("description") or ""), "".join(bits))

    def projects_body(self):
        d = self.data()
        projects = d["projects"]
        pins = self.fixed_project_items()
        stars = sum(((p.get("stats") or {}).get("stars") or 0) for p in projects)
        langs = []
        for p in projects:
            lg = (p.get("tags") or [None])[0]
            if lg and lg not in langs:
                langs.append(lg)
        facts = [
            (str(len(projects)), self.t("unit.projects")),
            (str(len(pins)), self.t("projects.pinned")),
            (fmt_num(stars), self.t("projects.stars")),
            (str(len(langs)), self.t("projects.languages")),
        ]
        fact_html = "".join('<span class="projects-fact"><b class="num">%s</b><span>%s</span></span>'
                            % (esc(v), esc(k)) for v, k in facts)
        pin_rows = "".join(self.project_row(p, i, delay=min(i, 6) * 40, featured=True)
                           for i, p in enumerate(pins))
        all_rows = "".join(self.project_row(p, i, delay=min(i, 8) * 24)
                           for i, p in enumerate(projects))
        pin_block = ""
        if pins:
            pin_block = (
                '<div class="pinned-block">'
                '<div class="ed-subhead"><span class="eyebrow">PINNED</span>'
                '<h2>%s</h2><span class="sub">%d %s</span></div>'
                '<div class="prow-list is-pinned-list">%s</div></div>'
                % (esc(self.t("pin.projects")), len(pins), esc(self.t("unit.projects")), pin_rows))
        return (
            '<section class="section projects-sec" id="projects"><div class="wrap">'
            '<a class="crumb projects-crumb" href="%s">← %s</a>'
            '<header class="projects-head rise">'
            '<div class="projects-head-top"><span class="eyebrow">OPEN SOURCE</span>'
            '<span class="projects-years num">GitHub</span></div>'
            '<h1 class="projects-title">%s</h1>'
            '<p class="projects-tagline">%s</p>'
            '<div class="projects-facts">%s</div>'
            '</header>'
            '%s'
            '<div class="all-block">'
            '<div class="ed-subhead"><span class="eyebrow">REPOSITORIES</span>'
            '<h2>%s</h2><span class="sub">%d %s</span></div>'
            '<div class="prow-list">%s</div></div>'
            '</div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(self.t("nav.projects")),
             esc(self.t("section.projects.sub")), fact_html, pin_block,
             esc(self.t("section.projects")), len(projects), esc(self.t("unit.projects")), all_rows)

    def journal_card(self, c, idx, delay=0):
        """文集栏目卡（对应原 articleLists）：封面 + VOL 编号 + 标题 + 篇数/字数/阅读 + 阅读全文。"""
        ex = c.get("extra") or {}
        cover = c.get("cover")
        img = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover)) if cover else "")
        bits = ["%s %s" % (c.get("itemCount") or 0, self.t("meta.pieces"))]
        if ex.get("words"):
            bits.append("%s %s" % (fmt_num(ex["words"]), self.t("meta.words")))
        if ex.get("read"):
            bits.append("%s %s" % (fmt_num(ex["read"]), self.t("meta.view")))
        return (
            '<a class="jcard rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer">'
            '<span class="jcard-cover">%s<span class="jcard-vol num">VOL. %02d</span>'
            '<span class="jcard-kind">%s</span></span>'
            '<span class="jcard-body"><span class="jcard-title">%s</span>'
            '<span class="jcard-meta">%s</span>'
            '<span class="jcard-more">%s'
            '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-arrow-right"></use></svg>'
            '</span></span></a>'
        ) % (delay, esc(c["url"]), img, idx + 1, esc(self.t("card.collection")), esc(c["title"]),
             "".join("<span>%s</span>" % esc(b) for b in bits), esc(self.t("articles.read")))

    def article_row(self, it, idx, delay=0):
        """文集杂志目录行：编号 / 日期 / 栏目·标题·摘要·阅读数据 / 封面 / 箭头。"""
        st = it.get("stats") or {}
        ex = it.get("extra") or {}
        dd = fmt_date(it.get("publishedAt"))
        year = dd[:4] if dd else ""
        md = dd[5:] if dd else ""
        bits = []
        if ex.get("words"):
            bits.append("%s %s" % (ex["words"], self.t("meta.words")))
        if st.get("view"):
            bits.append("%s %s" % (fmt_num(st["view"]), self.t("meta.view")))
        if st.get("like"):
            bits.append("%s %s" % (fmt_num(st["like"]), self.t("meta.like")))
        cols = it.get("collections") or []
        kicker = '<span class="post-kicker">%s</span>' % esc(cols[0]) if cols else ""
        cover = it.get("cover")
        img = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover)) if cover else "")
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        return (
            '<a class="post-row rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer" '
            'aria-label="%s：%s">'
            '<span class="post-no num" aria-hidden="true">%s</span>'
            '<span class="post-date num"><b>%s</b><span>%s</span></span>'
            '<span class="post-main">%s<span class="post-title">%s</span>'
            '<span class="post-excerpt">%s</span>'
            '<span class="post-meta">%s</span></span>'
            '<span class="post-cover">%s</span>'
            '<span class="post-arrow" aria-hidden="true">'
            '<svg class="ic ic-line" viewBox="0 0 24 24"><use href="#i-arrow-right"></use></svg></span>'
            '</a>'
        ) % (delay, esc(it["url"]), esc(self.t("articles.read")), esc(it["title"]), no,
             esc(year), esc(md), kicker, esc(it["title"]),
             esc(self.brief(it.get("description"), 112)), esc(" · ".join(bits)), img)

    def articles_body(self):
        d = self.data()
        posts = d["posts"]
        lists = d["articleLists"]
        words = sum(((p.get("extra") or {}).get("words") or 0) for p in posts)
        views = sum(((p.get("stats") or {}).get("view") or 0) for p in posts)
        years = sorted({fmt_date(p.get("publishedAt"))[:4] for p in posts if fmt_date(p.get("publishedAt"))})
        yr = ("%s — %s" % (years[0], years[-1])) if len(years) > 1 else (years[0] if years else "")
        facts = [
            (str(len(posts)), self.t("unit.articles")),
            (fmt_num(words), self.t("meta.words")),
            (fmt_num(views), self.t("meta.view")),
            (str(len(lists)), self.t("unit.collections")),
        ]
        fact_html = "".join('<span class="articles-fact"><b class="num">%s</b><span>%s</span></span>'
                            % (esc(v), esc(k)) for v, k in facts)
        cols_html = ""
        if lists:
            cols_html = (
                '<div class="journal-block" id="articles">'
                '<div class="ed-subhead"><span class="eyebrow">COLUMNS</span>'
                '<h2>%s</h2><span class="sub">%d %s</span></div>'
                '<div class="journal-grid">%s</div></div>'
                % (esc(self.t("articles.columns")), len(lists), esc(self.t("unit.collections")),
                   "".join(self.journal_card(c, i, delay=min(i, 6) * 45) for i, c in enumerate(lists))))
        rows = "".join(self.article_row(p, i, delay=min(i, 8) * 30) for i, p in enumerate(posts))
        return (
            '<section class="section articles-sec" id="posts"><div class="wrap">'
            '<a class="crumb articles-crumb" href="%s">← %s</a>'
            '<header class="articles-head rise">'
            '<div class="articles-head-top"><span class="eyebrow">JOURNAL</span>'
            '<span class="articles-years num">%s</span></div>'
            '<h1 class="articles-title">%s</h1>'
            '<p class="articles-tagline">%s</p>'
            '<div class="articles-facts">%s</div>'
            '</header>'
            '%s'
            '<div class="writings-block">'
            '<div class="ed-subhead"><span class="eyebrow">WRITINGS</span>'
            '<h2>%s</h2><span class="sub">%d %s</span></div>'
            '<div class="post-list" data-reveal="24">%s</div>%s</div>'
            '</div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(yr), esc(self.t("nav.articles")),
             esc(self.t("section.articles.sub")), fact_html, cols_html,
             esc(self.t("articles.all")), len(posts), esc(self.t("unit.articles")),
             rows, self.more_button(24, len(posts)))

    def search_shell(self):
        """全局搜索命令面板（Header 图标 / `/` / Ctrl K 触发）；结果瞬态分组、类型气泡、键盘导航。"""
        types = [("", self.t("filter.all")), ("video", self.t("nav.videos")), ("audio", self.t("nav.music")),
                 ("post", self.t("nav.articles")), ("project", self.t("nav.projects"))]
        chips = "".join(
            '<button class="seg-btn%s" type="button" data-sp-type="%s" aria-pressed="%s">%s</button>'
            % (" on" if not v else "", esc(v), "true" if not v else "false", esc(label)) for v, label in types)
        return (
            '<div class="search-pop" id="search-pop" role="dialog" aria-modal="true" '
            'aria-label="%(title)s" aria-hidden="true" data-index="%(index)s">'
            '<div class="search-pop-backdrop" data-sp-close></div>'
            '<div class="search-pop-panel">'
            '<div class="sp-head">'
            '<span class="sp-ico" aria-hidden="true"><svg class="ic ic-line" viewBox="0 0 24 24">'
            '<use href="#i-search"></use></svg></span>'
            '<input class="sp-input" id="sp-input" type="search" autocomplete="off" spellcheck="false" '
            'placeholder="%(ph)s" aria-label="%(title)s">'
            '<button class="sp-close" type="button" data-sp-close aria-label="%(close)s" title="%(close)s">'
            '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-close"></use></svg></button>'
            '</div>'
            '<div class="sp-types seg" role="group" aria-label="%(typelabel)s">%(chips)s</div>'
            '<div class="sp-body"><p class="sp-state" id="sp-state" aria-live="polite"></p>'
            '<div class="sp-results" id="sp-results" role="listbox"></div></div>'
            '<div class="sp-foot"><span>%(updown)s</span><span>%(enter)s</span><span>%(esc)s</span></div>'
            '</div></div>'
        ) % {
            "title": esc(self.t("search.title")), "index": esc(self.prefix + "assets/search-index." + self.locale + ".json"),
            "ph": esc(self.t("search.placeholder")), "close": esc(self.t("a11y.close")),
            "typelabel": esc(self.t("filter.type")), "chips": chips,
            "updown": esc(self.t("search.upDown")), "enter": esc(self.t("search.enter")), "esc": esc(self.t("search.esc")),
        }

    def page_body(self, page):
        d = self.data()
        if page == "videos":
            return [self.videos_body()]
        if page == "music":
            return [self.music_body()]
        if page == "projects":
            return [self.projects_body()]
        if page == "articles":
            return [self.articles_body()]
        return []

    def about_body(self):
        """关于页（Batch 7）：陈述式首屏 + 蓝印署名 + 平台目录行 + 数据概览；保留原正文/名称/平台链接与数量。"""
        d = self.data()
        about = self.curated.get("about") or {}
        prof = self.profiles
        bili, github, netease = (prof.get(k) or {} for k in ("bilibili", "github", "netease"))
        name = bili.get("name") or self.cfg["site"]["owner"]
        body = about.get("body") or bili.get("bio") or ""
        seal = name[:2] if name else self.t("site.name")
        handles = [x.get("handle") for x in (bili, github, netease) if x.get("handle")]

        plats = []
        def add_plat(pf, icon, metric_n, metric_unit, delay):
            if not pf or not pf.get("url"):
                return
            av = pf.get("avatarLocal")
            av_html = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
                       % (self.prefix, esc(av)) if av else
                       '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-%s"></use></svg>' % icon)
            plats.append(
                '<a class="plat-row rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer" '
                'data-platform="%s">'
                '<span class="plat-no num" aria-hidden="true">%02d</span>'
                '<span class="plat-avatar">%s</span>'
                '<span class="plat-main"><span class="plat-name">%s</span>'
                '<span class="plat-handle">%s</span></span>'
                '<span class="plat-metric"><b class="num">%s</b><span>%s</span></span>'
                '<span class="plat-link" aria-hidden="true">'
                '<svg class="ic ic-line" viewBox="0 0 24 24"><use href="#i-external"></use></svg></span>'
                '</a>' % (delay, esc(pf["url"]), esc(pf.get("platform", "")), len(plats) + 1, av_html,
                          esc(PLATFORM_LABEL.get(pf.get("platform", ""), pf.get("platform", ""))),
                          esc(pf.get("handle") or ""), esc(str(metric_n)), esc(metric_unit)))
        add_plat(bili, "play", fmt_num((bili.get("stats") or {}).get("followers")), self.t("unit.fans"), 0)
        add_plat(netease, "music", str(len(d["songs"])), self.t("unit.tracks"), 45)
        add_plat(github, "code", str(len(d["projects"])), self.t("unit.projects"), 90)

        rows = [(len(d["videos"]), self.t("unit.videos")),
                (len(d["articleLists"]), self.t("unit.collections")),
                (len(d["posts"]), self.t("unit.articles")),
                (len(d["songs"]), self.t("unit.tracks")),
                (len(d["projects"]), self.t("unit.projects"))]
        stats = "".join('<div class="about-stat"><b class="num">%s</b><span>%s</span></div>'
                        % (esc(str(n)), esc(k)) for n, k in rows)
        return (
            '<section class="section about-sec" id="about"><div class="wrap">'
            '<a class="crumb about-crumb" href="%s">← %s</a>'
            '<header class="about-hero rise">'
            '<div class="about-hero-copy">'
            '<div class="about-hero-top"><span class="eyebrow">ABOUT</span>'
            '<span class="about-kicker">%s</span></div>'
            '<h1 class="about-title">%s</h1>'
            '<p class="about-statement">%s</p>'
            '<p class="about-desc">%s</p>'
            '</div>'
            '<aside class="about-sign" aria-label="%s">'
            '<span class="about-seal" aria-hidden="true">%s</span>'
            '<span class="about-sign-name">%s</span>'
            '<span class="about-sign-handles">%s</span>'
            '</aside>'
            '</header>'
            '<div class="about-section">'
            '<div class="ed-subhead"><span class="eyebrow">PLATFORMS</span>'
            '<h2>%s</h2><span class="sub">%d</span></div>'
            '<div class="plat-list">%s</div></div>'
            '<div class="about-section">'
            '<div class="ed-subhead"><span class="eyebrow">OVERVIEW</span>'
            '<h2>%s</h2></div>'
            '<div class="about-stats">%s</div>'
            '<p class="about-note">%s</p></div>'
            '</div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(self.t("site.tagline")),
             esc(self.t("about.title")), esc(body), esc(self.t("site.desc")), esc(name),
             esc(seal), esc(name), esc(" · ".join(handles)),
             esc(self.t("about.platforms")), len(plats), "".join(plats),
             esc(self.t("about.overview")), stats, esc(self.t("hero.note")))

    def search_body(self):
        """独立搜索页（Batch 8）：统一版式 + 类型/年份气泡筛选 + 结果列表（视频/音频走播放体系）。"""
        d = self.data()
        years = sorted({fmt_date(i.get("publishedAt"))[:4] for i in self.items
                        if fmt_date(i.get("publishedAt"))[:4]}, reverse=True)
        types = [("", self.t("search.allTypes")), ("video", self.t("nav.videos")),
                 ("audio", self.t("nav.music")), ("post", self.t("nav.articles")),
                 ("project", self.t("nav.projects"))]
        tchips = "".join('<button class="chip-btn%s" type="button" data-value="%s" aria-pressed="%s">%s</button>'
                         % (" on" if not v else "", esc(v), "true" if not v else "false", esc(label))
                         for v, label in types)
        ychips = '<button class="chip-btn on" type="button" data-value="" aria-pressed="true">%s</button>' % esc(self.t("search.allYears"))
        ychips += "".join('<button class="chip-btn" type="button" data-value="%s" aria-pressed="false">%s</button>'
                          % (esc(y), esc(y)) for y in years)
        return (
            '<section class="section search-sec" id="search"><div class="wrap">'
            '<a class="crumb search-crumb" href="%s">← %s</a>'
            '<header class="search-head rise">'
            '<div class="search-head-top"><span class="eyebrow">SEARCH</span>'
            '<span class="search-kbd-hint">/ · Ctrl K</span></div>'
            '<h1 class="search-title">%s</h1>'
            '<p class="search-tagline">%s</p>'
            '</header>'
            '<div class="search-page" id="search-page" data-index="%sassets/search-index.%s.json">'
            '<label class="searchbox">'
            '<span class="searchbox-ico" aria-hidden="true"><svg class="ic ic-line" viewBox="0 0 24 24">'
            '<use href="#i-search"></use></svg></span>'
            '<input class="search-input" id="q" type="search" autocomplete="off" spellcheck="false" '
            'placeholder="%s" aria-label="%s">'
            '</label>'
            '<div class="search-filters">'
            '<div class="filter-row" data-filter="type"><span class="filter-label">%s</span>%s</div>'
            '<div class="filter-row" data-filter="year"><span class="filter-label">%s</span>%s</div>'
            '</div>'
            '<p class="search-note" id="search-note" aria-live="polite">%s</p>'
            '<div class="sresults" id="search-results"></div>'
            '</div></div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(self.t("search.title")), esc(self.t("search.sub")),
             esc(self.prefix), esc(self.locale), esc(self.t("search.placeholder")), esc(self.t("search.title")),
             esc(self.t("filter.type")), tchips, esc(self.t("filter.year")), ychips, esc(self.t("search.hint")))

    def stats_body(self):
        """数据统计页（Batch 7）：大数字概览 + 年度趋势/平台分布蓝阶图表 + Top10 排行；全部数字由快照计算。"""
        d = self.data()
        videos, songs, posts, projects = d["videos"], d["songs"], d["posts"], d["projects"]

        total_play = sum((v.get("stats") or {}).get("play") or 0 for v in videos)
        total_cmt = sum((s.get("stats") or {}).get("comments") or 0 for s in songs)
        total_sec = sum((v.get("durationSec") or 0) for v in videos) + \
                    sum((s.get("durationSec") or 0) for s in songs)
        years = sorted({fmt_date(i.get("publishedAt"))[:4] for i in videos + songs + posts
                        if fmt_date(i.get("publishedAt"))})
        yr = ("%s — %s" % (years[0], years[-1])) if len(years) > 1 else (years[0] if years else "")
        total_items = len(videos) + len(songs) + len(posts) + len(projects)

        # 内容概览：9 格大数字（原 8 项数据全保留，并补入文章数）
        cards = [
            (str(len(videos)), self.t("unit.videos")),
            (str(len(songs)), self.t("unit.tracks")),
            (str(len(posts)), self.t("unit.articles")),
            (str(len(d["articleLists"])), self.t("unit.collections")),
            (str(len(projects)), self.t("unit.projects")),
            (fmt_num(total_play), self.t("stats.totalPlay")),
            (fmt_num(total_cmt), self.t("stats.totalComments")),
            ("%.0f" % (total_sec / 3600.0), self.t("stats.hours")),
            (str(len(years)), self.t("stats.years")),
        ]
        cells = "".join(
            '<div class="stat-cell"><span class="stat-idx num" aria-hidden="true">%02d</span>'
            '<b class="stat-big num">%s</b><span class="stat-label">%s</span></div>'
            % (i + 1, esc(v), esc(k)) for i, (v, k) in enumerate(cards))

        # 年度发布趋势：每年按视频/歌曲/文章堆叠（蓝阶 + 萤火青，不用红色）
        per_year = {}
        for it in videos + songs + posts:
            y = fmt_date(it.get("publishedAt"))[:4]
            if not y:
                continue
            row = per_year.setdefault(y, {"v": 0, "s": 0, "p": 0})
            if it["type"] == "video":
                row["v"] += 1
            elif it["type"] == "audio":
                row["s"] += 1
            elif it["type"] == "post":
                row["p"] += 1
        peak = max((sum(r.values()) for r in per_year.values()), default=1) or 1
        trend_rows = []
        for y in sorted(per_year, reverse=True):
            r = per_year[y]
            n = sum(r.values())
            segs = []
            for key, cls in (("v", "cseg-video"), ("s", "cseg-song"), ("p", "cseg-post")):
                if r[key]:
                    segs.append('<i class="cseg %s" style="width:%.2f%%"></i>' % (cls, r[key] * 100.0 / n))
            trend_rows.append(
                '<div class="chart-row" data-year="%s" data-total="%d" data-video="%d" data-song="%d" data-post="%d" '
                'title="%s: %d">'
                '<span class="chart-label num">%s</span>'
                '<span class="chart-track"><span class="chart-bar" style="width:%.1f%%">%s</span></span>'
                '<span class="chart-val num">%d</span></div>'
                % (esc(y), n, r["v"], r["s"], r["p"], esc(y), n, esc(y), n * 100.0 / peak, "".join(segs), n))

        # 平台分布（沿用原统计口径：除专辑元数据外的全部条目）
        plats = {}
        for it in self.items:
            if (it.get("extra") or {}).get("isAlbum"):
                continue
            plats[it["platform"]] = plats.get(it["platform"], 0) + 1
        ptot = sum(plats.values()) or 1
        pcls = {"bilibili": "plat-bili", "netease": "plat-netease", "github": "plat-github"}
        plat_rows = []
        for p, n in sorted(plats.items(), key=lambda kv: (-kv[1], kv[0])):
            plat_rows.append(
                '<div class="chart-row plat-row" data-platform="%s" data-count="%d" title="%s: %d">'
                '<span class="chart-label plat-name">%s</span>'
                '<span class="chart-track"><span class="chart-bar %s" style="width:%.1f%%"></span></span>'
                '<span class="chart-val num">%d</span></div>'
                % (esc(p), n, esc(PLATFORM_LABEL.get(p, p)), n, esc(PLATFORM_LABEL.get(p, p)),
                   pcls.get(p, "plat-bili"), n * 100.0 / ptot, n))

        # Top10 排行：沿用 mini()（保留 [data-play] 点击播放钩子）
        top_v = "".join(self.mini(v, i + 1) for i, v in enumerate(videos[:10]))
        top_s = "".join(self.mini(s, i + 1) for i, s in enumerate(songs[:10]))

        return (
            '<section class="section stats-sec" id="stats"><div class="wrap">'
            '<a class="crumb stats-crumb" href="%s">← %s</a>'
            '<header class="stats-head rise">'
            '<div class="stats-head-top"><span class="eyebrow">DATA</span>'
            '<span class="stats-years num">%s</span></div>'
            '<h1 class="stats-title">%s</h1>'
            '<p class="stats-tagline">%s</p>'
            '</header>'
            '<div class="stats-block stats-overview-block">'
            '<div class="ed-subhead"><span class="eyebrow">OVERVIEW</span><h2>%s</h2>'
            '<span class="sub">%s %d</span></div>'
            '<div class="stats-grid">%s</div>'
            '<p class="stats-note">%s</p></div>'
            '<div class="stats-charts">'
            '<div class="stats-block stats-trend-block">'
            '<div class="ed-subhead"><span class="eyebrow">TIMELINE</span><h2>%s</h2>'
            '<span class="sub">%s</span></div>'
            '<div class="chart-legend"><span><i class="lg lg-video"></i>%s</span>'
            '<span><i class="lg lg-song"></i>%s</span><span><i class="lg lg-post"></i>%s</span></div>'
            '<div class="chart-list">%s</div></div>'
            '<div class="stats-block stats-platform-block">'
            '<div class="ed-subhead"><span class="eyebrow">SOURCES</span><h2>%s</h2>'
            '<span class="sub">%s %d</span></div>'
            '<div class="chart-list">%s</div></div>'
            '</div>'
            '<div class="stats-top">'
            '<div class="stats-top-col">'
            '<div class="ed-subhead"><span class="eyebrow">RANKING 01</span><h2>%s</h2>'
            '<span class="sub">TOP 10</span></div>'
            '<div class="mini-list stats-rank">%s</div></div>'
            '<div class="stats-top-col">'
            '<div class="ed-subhead"><span class="eyebrow">RANKING 02</span><h2>%s</h2>'
            '<span class="sub">TOP 10</span></div>'
            '<div class="mini-list stats-rank">%s</div></div>'
            '</div>'
            '</div></section>'
        ) % (self.url("index"), esc(self.t("crumb.home")), esc(yr), esc(self.t("stats.title")),
             esc(self.t("stats.sub")),
             esc(self.t("stats.overview")), esc(self.t("stats.items")), total_items, cells,
             esc(self.t("stats.note")),
             esc(self.t("stats.trend")), esc("%s — %s" % (min(per_year) if per_year else "", max(per_year) if per_year else "")),
             esc(self.t("nav.videos")), esc(self.t("nav.music")), esc(self.t("nav.articles")),
             "".join(trend_rows),
             esc(self.t("stats.platforms")), esc(self.t("stats.items")), ptot, "".join(plat_rows),
             esc(self.t("stats.topVideos")), top_v,
             esc(self.t("stats.topSongs")), top_s)

    # ---------- 搜索索引 ----------
    def search_index(self):
        d = self.data()
        out = []
        for it in self.items:
            if it["id"] in self.hidden:
                continue
            # 专辑条目只是歌曲的元数据来源，页面上已不再作为独立条目展示，
            # 所以不进搜索索引；专辑名通过歌曲的 extra.album 参与检索。
            if (it.get("extra") or {}).get("isAlbum"):
                continue
            st = it.get("stats") or {}
            kind = it["type"]
            ex = it.get("extra") or {}
            heat = st.get("comments") if kind == "audio" else st.get("play")
            if kind == "post":
                heat = st.get("view")
            if kind == "project":
                heat = st.get("stars")
            bits = []
            if kind == "project" and (it.get("tags") or [None])[0]:
                bits.append(it["tags"][0])
            if heat:
                key = {"video": "meta.play", "audio": "meta.comments",
                       "post": "meta.view", "project": "meta.heat"}.get(kind, "meta.heat")
                bits.append("%s %s" % (fmt_num(heat), self.t(key)))
            dt = fmt_date(it.get("publishedAt"))
            if dt:
                bits.append(dt)
            cover = it.get("cover")
            embed = ""
            if kind == "audio":
                embed = (it.get("embed") or {}).get("src", "")
            elif kind == "video":
                embed = bili_embed((it.get("embed") or {}).get("bvid") or it["nativeId"],
                                   (it.get("embed") or {}).get("cid"))
            extra = ex.get("album") or ((it.get("collections") or [None])[0] if kind == "post" else None) or ""
            # 检索用的字段：标题 + 专辑/文集名 + 标签 + 描述摘要。
            # 注意描述只进检索、不上屏，所以不放进索引的展示字段里，
            # 否则会把字体子集撑大一圈（字体是按上屏用字切的）。
            hay = " ".join([it.get("title") or "", extra or "",
                            " ".join(it.get("tags") or []),
                            " ".join(it.get("collections") or []),
                            (it.get("description") or "")[:120]])
            out.append({
                "i": it["id"], "t": it.get("title") or "", "k": kind, "pl": it["platform"],
                "u": it.get("url") or "", "c": (self.prefix + cover) if cover else "",
                "e": embed, "x": extra, "d": dt, "h": int(heat or 0),
                "l": self.t("player.openSourceAudio" if kind == "audio" else "player.openSource"),
                "m": " · ".join(bits),
                "s": hay.lower(),
            })
        return out

    # ---------- 输出 ----------
    def page_head(self, page):
        """子页面顶部：面包屑 + 大标题。"""
        crumb = ('<div class="wrap"><a class="crumb" href="%s">← %s</a></div>'
                 % (self.url("index"), esc(self.t("crumb.home"))))
        if page in ("videos", "music", "projects", "articles"):
            title, sub = self.t("nav.%s" % page), self.t("section.%s.sub" % page)
        elif page == "search":
            title, sub = self.t("search.title"), self.t("search.sub")
        elif page == "stats":
            title, sub = self.t("stats.title"), self.t("stats.sub")
        elif page == "about":
            title, sub = self.t("about.title"), self.t("site.tagline")
        else:
            return ""
        return crumb + '<div class="wrap page-head"><h1>%s</h1><span class="sub">%s</span></div>' % (
            esc(title), esc(sub))

    def write(self):
        os.makedirs(self.out_dir(), exist_ok=True)
        out = []
        for page in PAGES:
            if page == "index":
                body = self.home_body()
                title = self.t("site.name")
            elif page == "search":
                body = self.search_body()
                title = "%s · %s" % (self.t("search.title"), self.t("site.name"))
            elif page == "about":
                body = self.about_body()
                title = "%s · %s" % (self.t("about.title"), self.t("site.name"))
            elif page == "stats":
                body = self.stats_body()
                title = "%s · %s" % (self.t("stats.title"), self.t("site.name"))
            else:
                body = "".join(self.page_body(page))
                title = "%s · %s" % (self.t("nav.%s" % page), self.t("site.name"))
            if page not in ("music", "videos", "articles", "projects", "stats", "about", "search"):
                body = self.page_head(page) + body
            p = os.path.join(self.out_dir(), page + ".html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(self.shell(page, title, body))
            out.append(p)

        idx = os.path.join(DIST, "assets", "search-index.%s.json" % self.locale)
        os.makedirs(os.path.dirname(idx), exist_ok=True)
        with open(idx, "w", encoding="utf-8") as f:
            json.dump(self.search_index(), f, ensure_ascii=False, separators=(",", ":"))
        return out

    def out_dir(self):
        return DIST if not self.sub else os.path.join(DIST, self.sub)


SHELL = """<!DOCTYPE html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#f4f9fd">
<meta name="color-scheme" content="light">
<meta name="robots" content="index,follow">
%(detect)s
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<meta property="og:type" content="website">
<meta property="og:site_name" content="%(brand)s">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:image" content="%(og_url)s">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="%(og_locale)s">
%(og_alt_links)s<meta property="og:url" content="%(canonical)s">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="%(title)s">
<meta name="twitter:description" content="%(desc)s">
<meta name="twitter:image" content="%(og_url)s">
<link rel="canonical" href="%(canonical)s">
%(alt_links)s
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Ccircle cx='16' cy='16' r='13' fill='%%232980b9'/%%3E%%3Ccircle cx='21' cy='11' r='4' fill='%%233fb6a8'/%%3E%%3C/svg%%3E">
%(font_preload)s
<link rel="stylesheet" href="%(prefix)sassets/css/main.css?v=%(asset_v)s">
%(head_extra)s
</head>
<body class="%(body_class)s">
%(icon_sprite)s
<a class="skip-link" href="#main">%(a11y_skip)s</a>
<div class="loadbar" id="loadbar"><span></span></div>

<header class="topbar">
  <div class="wrap topbar-in">
    <a class="brand" href="%(home)s" aria-label="%(brand)s">
      <span class="brand-seal" aria-hidden="true">雪</span>
      <span class="brand-text">
        <span class="brand-name">%(brand)s</span>
        %(brand_sub)s
      </span>
    </a>
    <nav class="nav" aria-label="%(brand)s">%(nav)s</nav>
    <div class="top-actions">
      <a class="icon-btn" id="search-btn" href="%(search_url)s" aria-label="%(search_label)s" title="%(search_hint)s">
        <svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-search"></use></svg>
      </a>
      <button class="icon-btn bgm-btn" id="bgm-btn" type="button" title="BGM" aria-label="%(bgm_label)s">
        <svg class="ic ic-line thin" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-music"></use></svg>
      </button>
      <div class="lang">
        <button class="lang-btn" id="lang-btn" type="button" aria-haspopup="true" aria-expanded="false" aria-label="%(lang_label)s">
          <svg class="ic ic-line thin" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-globe"></use></svg>
          <span class="lang-btn-text">%(lang_btn)s</span>
          <svg class="ic ic-line lang-caret" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-chevron-down"></use></svg>
        </button>
        <div class="lang-menu" id="lang-menu" role="menu">
          <span class="lang-bubble" aria-hidden="true"></span>
          %(lang_menu)s
        </div>
      </div>
    </div>
  </div>
</header>

<main id="main" tabindex="-1">
%(body)s
</main>

<footer class="footer">
  <div class="wrap foot-grid">
    <div class="foot-col foot-brand">
      <div class="foot-sign">
        <span class="brand-seal small" aria-hidden="true">雪</span>
        <span class="foot-name">%(brand)s</span>
      </div>
      <p class="foot-tag">%(tagline)s</p>
      <p class="foot-copy">%(footer_copyright)s</p>
    </div>
    <div class="foot-col foot-meta">
      <span class="foot-label">%(footer_updated_label)s</span>
      <span class="foot-val">%(footer_updated_val)s</span>
      <span class="foot-label">%(footer_status_label)s</span>
      <div class="foot-status">%(footer_status)s</div>
    </div>
    <div class="foot-col foot-act">
      <button class="foot-share" id="foot-share" type="button">
        <svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-share"></use></svg>
        <span>%(footer_share)s</span>
      </button>
      <p class="foot-build">%(footer_note)s</p>
    </div>
  </div>
</footer>

<nav class="mnav" aria-label="%(brand)s">
  <div class="mnav-in">%(mnav)s</div>
</nav>

<div class="mdrawer" id="mdrawer" aria-hidden="true">
  <div class="mdrawer-mask" data-mdrawer-close></div>
  <div class="mdrawer-sheet" role="dialog" aria-modal="true" aria-label="%(a11y_menu)s">
    <div class="mdrawer-head">
      <span class="mdrawer-title"><span class="brand-seal small" aria-hidden="true">雪</span>%(brand)s</span>
      <button class="mdrawer-x" id="mdrawer-close" type="button" aria-label="%(a11y_close)s">
        <svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-close"></use></svg>
      </button>
    </div>
    <div class="mdrawer-grid">%(draw_links)s</div>
    <div class="mdrawer-langs">
      <span class="foot-label">%(lang_label)s</span>
      <div class="mlang-row">%(mlang)s</div>
    </div>
  </div>
</div>

<!-- 视频详情弹窗（音频走底部 Dock 与全屏聆听室，不进这里） -->
<div class="modal-mask" id="modal">
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="m-title">
    <div class="modal-head">
      <div class="modal-head-main">
        <span class="modal-eyebrow"><span class="eyebrow">VIDEO</span><span class="modal-kicker">Bilibili</span></span>
        <h3 id="m-title"></h3>
        <div class="mmeta" id="m-meta"></div>
      </div>
      <button class="modal-close" type="button" aria-label="%(a11y_close)s" title="%(a11y_close)s">
        <svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-close"></use></svg>
      </button>
    </div>
    <div class="modal-stage" id="m-stage"></div>
    <div class="modal-foot" id="m-foot"></div>
  </div>
</div>

%(player_shell)s

%(search_shell)s

<!-- BGM 管理抽屉：右侧滑入（手机底部抽屉），支持播放单拖拽/模式/开关/进度 -->
<div class="bgm-dim" id="bgm-dim" aria-hidden="true"></div>
<aside class="bgm-panel" id="bgm-panel" role="dialog" aria-modal="true" aria-labelledby="bgp-title" aria-hidden="true">
  <div class="bgp-head">
    <div class="bgp-head-main"><span class="eyebrow">BGM</span><span class="bgp-title" id="bgp-title">BGM</span></div>
    <button class="bgp-x" id="bgm-close" type="button" aria-label="%(a11y_close)s" title="%(a11y_close)s">
      <svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-close"></use></svg>
    </button>
  </div>
  <p class="bgp-hint" id="bgp-hint"></p>
  <ul class="bgm-list" id="bgm-list"></ul>
  <div class="bgp-bar">
    <span class="bgp-now" id="bgm-now"></span>
    <span class="op-seek" id="bgm-seek">
      <span class="op-track"><span class="op-fill" id="bgm-fill"></span></span>
      <span class="op-knob" id="bgm-knob"></span>
    </span>
    <div class="bgp-btns">
      <button class="op-btn" id="bgm-prev" type="button" aria-label="%(bgm_prev)s" title="%(bgm_prev)s"><svg class="ic ic-fill" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-prev"></use></svg></button>
      <button class="op-btn main" id="bgm-toggle" type="button" aria-label="%(bgm_play)s" title="%(bgm_play)s"><svg class="ic ic-fill" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-play"></use></svg></button>
      <button class="op-btn" id="bgm-next" type="button" aria-label="%(bgm_next)s" title="%(bgm_next)s"><svg class="ic ic-fill" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-next"></use></svg></button>
      <button class="op-btn wide" id="bgm-mode" type="button" title="%(bgm_mode)s"></button>
      <button class="op-btn" id="bgm-off" type="button" title="on/off"><svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-power"></use></svg></button>
    </div>
  </div>
</aside>

<!-- 分享弹窗：明信片纸卡 + 蓝印 + 二维码 + 复制原链接 / 保存 -->
<div class="share-modal" id="share-modal" role="dialog" aria-modal="true" aria-labelledby="sm-title">
  <div class="sm-box">
    <div class="sm-head">
      <span class="sm-eyebrow eyebrow">SHARE</span>
      <span class="sm-title" id="sm-title"></span>
      <button class="sm-x" id="share-x" type="button" aria-label="%(a11y_close)s" title="%(a11y_close)s">
        <svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-close"></use></svg>
      </button>
    </div>
    <div class="sm-shot">
      <img id="share-img" alt="">
      <div class="sm-load" id="share-load" aria-hidden="true"><span class="sm-spin"></span></div>
    </div>
    <p class="sm-hint" id="sm-hint"></p>
    <div class="sm-actions">
      <button class="sm-link" id="share-copy" type="button"></button>
      <a class="pill-link primary" id="share-dl" download></a>
    </div>
  </div>
</div>

<!-- 进入页面时询问是否播放 BGM（文案走页面语言的 i18n） -->
<div class="ask-bgm" id="ask-bgm" role="dialog" aria-modal="false">
  <div class="abk-box">
    <span class="abk-mark" aria-hidden="true"><svg class="ic ic-line thin" viewBox="0 0 24 24"><use href="#i-music"></use></svg></span>
    <span class="abk-text" id="ask-bgm-text"></span>
    <div class="abk-btns">
      <button class="abk-btn primary" id="ask-bgm-yes" type="button"></button>
      <button class="abk-btn" id="ask-bgm-no" type="button"></button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>window.SYS_I18N=%(i18n_json)s;window.SYS_LOCALE="%(lang)s";window.SYS_PREFIX="%(prefix)s";window.SYS_PLAYER=%(player_cfg)s;window.SYS_BGM_WU=%(bgm_wu)s;window.SYS_BUILD="%(build_id)s";window.SYS_SEAL="%(seal)s";</script>
<script src="%(prefix)sassets/js/app.js?v=%(asset_v)s"></script>
</body>
</html>
"""

# 首访语言自动判断。做成内联脚本放在 <head>，在渲染前就决策，避免先闪一下中文再跳走。
# 优先级：用户手选过 > 浏览器语言（中文/日文可立即判定，零网络请求） > IP 归属地 > 英文兜底。
# 设计系统样式模块（按顺序拼接为 dist/assets/css/main.css；fonts.css 由 main() 前置注入）
STYLE_MODULES = ("tokens.css", "base.css", "legacy.css", "layout.css", "components.css",
                 "pages.css", "overlays.css", "player.css", "motion.css", "responsive.css")


def merge_styles():
    """把 src/styles/*.css 按 STYLE_MODULES 顺序合并为 dist/assets/css/main.css。"""
    out = []
    for mod in STYLE_MODULES:
        fp = os.path.join(SRC, "styles", mod)
        if os.path.exists(fp):
            txt = open(fp, "r", encoding="utf-8").read().rstrip()
            out.append("/* ==================== %s ==================== */\n%s" % (mod, txt))
    return "\n\n".join(out) + "\n"


def icon_sprite():
    """读取统一图标 sprite（src/assets/img/icons.svg），内联注入每个页面 body 顶部。"""
    fp = os.path.join(SRC, "assets", "img", "icons.svg")
    try:
        raw = open(fp, "r", encoding="utf-8").read()
    except OSError:
        return ""
    i = raw.find("<symbol")
    j = raw.rfind("</svg>")
    if i < 0 or j < 0:
        return ""
    return ('<svg class="icon-sprite" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">'
            + raw[i:j] + "</svg>")


DETECT_SCRIPT = """<script>(function(){
var REGIONS=%(regions)s, GEOIP=%(geoip)s, DEFAULT=%(default)s;
var SUB={"zh-CN":"","zh-TW":"zh-TW/","en":"en/","ja":"ja/"};
var CANON={"zh-cn":"zh-CN","zh-tw":"zh-TW","en":"en","ja":"ja"};
var HERE="zh-CN";
// 「用户手选」才算数：只有点过语言菜单才会同时写下 sys-locale-pick。
// 旧版本、或别处只写过 sys-locale 而没有 pick 标记的，一律当没手选 —— 否则那个值会把
// IP 判断永久短路：首次进来没跳成、当前语言被写进 sys-locale，之后每次都在这里提前 return。
function saved(){try{return localStorage.getItem("sys-locale-pick")?localStorage.getItem("sys-locale"):null;}catch(e){return null;}}
function remember(v){try{localStorage.setItem("sys-locale",v);localStorage.setItem("sys-locale-pick","1");}catch(e){}}
function forget(){try{localStorage.removeItem("sys-locale");localStorage.removeItem("sys-locale-pick");}catch(e){}}
function go(target){
  if(!target||target===HERE||!(target in SUB))return;
  var path=location.pathname;
  if(path.indexOf("zh-TW/")>=0||path.indexOf("en/")>=0||path.indexOf("ja/")>=0)return;
  var prefix=SUB[target];
  location.replace(path.replace(/[^/]*$/,prefix)+location.hash);
}
// 语言菜单：点哪一项＝明确选择；点「自动」＝清掉选择、按网络位置重新判断。
try{
  document.addEventListener("click",function(ev){
    var el=ev.target;
    var a=el&&el.closest?el.closest(".lang-item,[data-mlang]"):null;
    if(!a)return;
    var hl=String(a.getAttribute("hreflang")||a.getAttribute("data-mlang")||"").toLowerCase();
    if(hl==="auto"){ev.preventDefault();forget();location.reload();return;}
    if(CANON[hl])remember(CANON[hl]);
  },true);
}catch(e){}
var pick=saved();
if(pick&&(pick in SUB)){go(pick);return;}
// 浏览器语言只当「兜底」算出来，不直接跳转 —— 归属地（IP）优先，
// 这样人在日本、浏览器却是中文时也会落到日文站。
function byLang(){
  var langs=(navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||""]).map(function(s){return String(s||"").toLowerCase();});
  for(var i=0;i<langs.length;i++){
    var l=langs[i];
    if(/^zh(-|$)/.test(l)){return /hant|tw|hk|mo/.test(l)?"zh-TW":"zh-CN";}
    if(/^ja(-|$)/.test(l)){return "ja";}
    if(/^en(-|$)/.test(l)){return "en";}
  }
  return "";
}
// 设备时区兜底：地理接口被墙/被拦/超时时，时区比浏览器语言更接近「人在哪」。
function byTz(){
  try{
    var tz=String((Intl.DateTimeFormat().resolvedOptions()||{}).timeZone||"");
    if(/^Asia\/(Tokyo|Osaka|Sapporo|Fukuoka)$/.test(tz))return "ja";
    if(/^Asia\/(Shanghai|Chongqing|Urumqi|Harbin|Kashgar)$/.test(tz))return "zh-CN";
    if(/^Asia\/(Taipei|Hong_Kong|Macau)$/.test(tz))return "zh-TW";
  }catch(e){}
  return "";
}
function fallback(){return byTz()||byLang()||"en";}
if(!GEOIP){go(fallback());return;}
var done=false;
function byGeo(c){if(done)return;done=true;for(var k in REGIONS){if(c&&(REGIONS[k]||[]).indexOf(c)>=0){go(k);return;}}go(fallback());}
var CK="sys-geo";
try{var g=sessionStorage.getItem(CK);if(g){byGeo(g);return;}}catch(e){}
// 多个地理源一起问，谁先答用谁：单点被墙/被拦/超时都不会退化成浏览器语言。
var SRCS=[GEOIP,"https://get.geojs.io/v1/ip/country.json"], left=SRCS.length;
function miss(){if(--left<=0&&!done)byGeo("");}
for(var i=0;i<SRCS.length;i++){(function(u){
  try{
    var x=new XMLHttpRequest();x.open("GET",u,true);x.timeout=2500;
    x.onload=function(){
      var c="";
      try{var d=JSON.parse(x.responseText)||{};c=String(d.country||d.country_code||"").toUpperCase();}catch(e){}
      if(c){try{sessionStorage.setItem(CK,c);}catch(e){}byGeo(c);}else{miss();}
    };
    x.onerror=x.ontimeout=function(){miss();};
    x.send();
  }catch(e){miss();}
})(SRCS[i]);}
})();</script>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--clean", action="store_true", help="先清空 dist（本机沙箱下很慢）")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()

    print("== 渲染站点 ==")
    t0 = time.time()
    shared = {
        "cfg": load_json(CONFIG),
        "snap": load_json(SNAPSHOT, {}) or {},
        "curated": load_json(CURATED, {}) or {},
        "i18n": {c: (load_json(os.path.join(SRC, "i18n", c + ".json"), {}) or {})
                 for c, _, _ in LOCALES},
    }
    if not shared["snap"].get("items"):
        print("  ! 快照为空，请先运行 collect_all.py")
        return 1

    os.makedirs(DIST, exist_ok=True)
    if args.clean:
        print("  清空 dist …")
        clean_dir(DIST)

    # 翻译记忆：按界面语言替换稿件/文集标题（原文保留在 titleSrc，供悬浮提示）
    cache = load_json(I18N_CACHE, {}) or {}
    tmap, cmap = cache.get("titles") or {}, cache.get("collections") or {}
    snap0 = shared["snap"]

    def snap_for(code):
        if code == "zh-CN" or not tmap:
            return snap0
        s2 = copy.deepcopy(snap0)
        hit = 0
        for it in s2.get("items") or []:
            e = tmap.get(it.get("id"))
            if e and e.get(code):
                it["titleSrc"] = it["title"]; it["title"] = e[code]; hit += 1
        for c2 in s2.get("collections") or []:
            e = cmap.get(c2.get("id"))
            if e and e.get(code):
                c2["titleSrc"] = c2["title"]; c2["title"] = e[code]; hit += 1
        print("   %-6s 标题译文 %d 条" % (code, hit))
        return s2

    per_locale = []
    for code, label, _ in LOCALES:
        shared["snap"] = snap_for(code)
        files = Builder(code, shared).write()
        per_locale.append((label, files))
    shared["snap"] = snap0          # 共享资源（BGM 等）仍用中文原始数据

    os.makedirs(os.path.join(DIST, "assets"), exist_ok=True)
    for src_sub, dist_sub in (("styles", "css"), ("scripts", "js")):
        s = os.path.join(SRC, src_sub)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(DIST, "assets", dist_sub), dirs_exist_ok=True)
    for sub in ("covers", "avatars", "fonts", "img", "og", "hero"):
        s = os.path.join(SRC, "assets", sub)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(DIST, "assets", sub), dirs_exist_ok=True)

    # 样式模块合并：src/styles/{tokens,base,legacy,layout,components,pages,overlays,player,motion,responsive}.css
    css_path = os.path.join(DIST, "assets", "css", "main.css")
    os.makedirs(os.path.dirname(css_path), exist_ok=True)
    with open(css_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(merge_styles())
    # 字体声明（Content / Lyrics / Ext 三层 + 拉丁 Cormorant/Manrope）内联进 main.css：
    # 单独开一个 <link> 就多一次请求，内联进同一份 CSS 更省。
    css = open(css_path, "r", encoding="utf-8").read()
    fonts_css_path = os.path.join(SRC, "styles", "fonts.css")
    if os.path.exists(fonts_css_path):
        css = open(fonts_css_path, "r", encoding="utf-8").read() + "\n" + css
    else:
        print("  ! 找不到 src/styles/fonts.css（先跑一次 build_font.py）")

    # 字体缓存破版：文件名不变，浏览器（尤其是手机）会一直用旧字体，
    # 导致哪怕字体里已经补上假名，用户看到的还是旧版。用文件哈希做查询串。
    try:
        fonts_dir = os.path.join(SRC, "assets", "fonts")
        if os.path.isdir(fonts_dir):
            for font in sorted(os.listdir(fonts_dir)):
                if not font.endswith(".woff2"):
                    continue
                h = hashlib.sha256(open(os.path.join(fonts_dir, font), "rb").read()).hexdigest()[:10]
                css = css.replace("../fonts/" + font, "../fonts/%s?v=%s" % (font, h))
        open(css_path, "w", encoding="utf-8").write(css)
        print("  字体缓存破版已应用（woff2 查询串带哈希）")
    except Exception as exc:  # noqa: BLE001
        print("  ! 字体缓存破版跳过：%s" % exc)

    # 分享卡用的二维码：构建期生成，运行时只管拼图
    qr_dir = os.path.join(DIST, "assets", "qr")
    os.makedirs(qr_dir, exist_ok=True)
    qr_count = 0
    if segno is not None or qrcode is not None:
        for it in (shared["snap"].get("items") or []):
            url = it.get("url") or ""
            if not url:
                continue
            if (it.get("extra") or {}).get("isAlbum"):
                continue
            name = "%s-%s.png" % (it["platform"], re.sub(r"[^A-Za-z0-9_.-]", "_", str(it["nativeId"]))[:60])
            try:
                write_qr(url, os.path.join(qr_dir, name))
                qr_count += 1
            except Exception:  # noqa: BLE001
                continue
        print("  二维码 %d 张" % qr_count)
    else:
        print("  ! 未安装 segno/qrcode，跳过二维码生成（分享卡将不带二维码）")

    # BGM 用的曲目元数据（构建期生成，运行时按 id 查表；避免前端到处扫描 DOM）
    try:
        bgm = {}
        for it in (shared["snap"].get("items") or []):
            if it.get("type") != "audio":
                continue
            if (it.get("extra") or {}).get("isAlbum"):
                continue
            sid = str((it.get("embed") or {}).get("songId") or "")
            if not sid:
                continue
            cover = it.get("cover")
            bgm[sid] = {"t": it.get("title") or "", "c": cover or "", "a": ((it.get("extra") or {}).get("album") or "")
            }
        # 全站二维码点阵表：搜索结果、播放器队列、气泡这些入口的卡片是 JS 动态生成的，
        # 元素上没有 data-qrm；分享时按「原链接」来查这张表（约 50 KB，真要用才拉一次）。
        qrmap = {}
        for it in (shared["snap"].get("items") or []):
            u = it.get("url") or ""
            if u and u not in qrmap:
                b = qr_matrix_b64(u)
                if b:
                    qrmap[u] = b
        open(os.path.join(DIST, "assets", "qr-matrix.json"), "w", encoding="utf-8").write(
            json.dumps(qrmap, ensure_ascii=False, separators=(",", ":")))

        open(os.path.join(DIST, "assets", "bgm-meta.json"), "w", encoding="utf-8").write(json.dumps(bgm, ensure_ascii=False, separators=(",", ":")))
        print("  BGM 曲目表 %d 首" % len(bgm))
    except Exception as exc:  # noqa: BLE001
        print("  ! BGM 曲目表生成失败：%s" % exc)

    # CSS / JS 也加缓存破版（同字体，防止浏览器用旧版导致新功能全部失效）。
    # 注意：这一段原先被误缩进到了上面 BGM 的 except 分支里，只有「BGM 曲目表
    # 生成失败」时才会执行 —— 结果是 main.css / app.js 单独改动时，手机可能一直
    # 吃旧版（看起来像「改了没生效」）。这里挪回正常流程，并按各自文件算哈希。
    try:
        for asset_sub, ext in (("css", "css"), ("js", "js")):
            ap = os.path.join(DIST, "assets", asset_sub)
            if not os.path.isdir(ap):
                continue
            for f in sorted(os.listdir(ap)):
                if not f.endswith("." + ext):
                    continue
                fp = os.path.join(ap, f)
                h = hashlib.sha256(open(fp, "rb").read()).hexdigest()[:10]
                # 只替换 HTML 里的引用；已有 ?v=xxx 的一并规范化，避免出现两个查询串
                pat = re.compile(r"assets/%s/%s(\?v=[0-9a-fA-F]+)?" % (asset_sub, re.escape(f)))
                for page in glob.glob(os.path.join(DIST, "**", "*.html"), recursive=True):
                    pt = open(page, "r", encoding="utf-8").read()
                    nt = pat.sub("assets/%s/%s?v=%s" % (asset_sub, f, h), pt)
                    if nt != pt:
                        open(page, "w", encoding="utf-8").write(nt)
        print("  CSS / JS 缓存破版已应用")
    except Exception as exc:  # noqa: BLE001
        print("  ! CSS / JS 缓存破版跳过：%s" % exc)

    # 首屏那几张图加 fetchpriority=high：和字体抢带宽时先走；
    # 其余图片仍是 loading=lazy，不会被提前拉。
    try:
        for page in glob.glob(os.path.join(DIST, "**", "*.html"), recursive=True):
            pt = open(page, "r", encoding="utf-8").read()
            parts = pt.split("<img ")
            if len(parts) <= 1:
                continue
            for k in range(1, min(7, len(parts))):
                attrs = parts[k][:parts[k].find(">")] if ">" in parts[k] else parts[k]
                if "fetchpriority" in attrs:
                    continue
                # 懒加载/装饰图不抢首屏带宽（新版 Hero 的 hero-ed-line 等）
                if 'loading="lazy"' in attrs or 'aria-hidden="true"' in attrs:
                    continue
                parts[k] = 'fetchpriority="high" ' + parts[k]
            nt = "<img ".join(parts)
            if nt != pt:
                open(page, "w", encoding="utf-8").write(nt)
        print("  首屏图片已标 fetchpriority=high")
    except Exception as exc:  # noqa: BLE001
        print("  ! 首屏图片优先级跳过：%s" % exc)

    # 歌词译文：按语言导出，前端打开播放器时按需读取
    for code, _, _ in LOCALES:
        if code == "zh-CN":
            continue
        m = {}
        for sid, ent in (cache.get("lyrics") or {}).items():
            d = ent.get(code)
            if isinstance(d, dict) and d:
                m[sid] = d
        with open(os.path.join(DIST, "assets", "i18n-lyrics.%s.json" % code), "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, separators=(",", ":"))
        print("   歌词译文 %-6s %d 首" % (code, len(m)))

    shutil.copy(SNAPSHOT, os.path.join(DIST, "snapshot.json"))
    with open(os.path.join(DIST, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n")

    # 播放器运行时数据（多档音频直链 + 动态歌词），独立成一个文件按需加载，
    # 不塞进页面，避免四个语言版本各背一份。
    player = shared["snap"].get("player") or {}
    pd = {k: v for k, v in player.items() if v.get("q") or v.get("l")}
    # 构建时间戳：前端据此判断「签名直链是否还新鲜」，过期就改用不过期的对外入口。
    # 用 dict 包一层，避免污染按 songId 遍历的地方（如字体子集脚本）。
    pd["__build"] = {"ts": int(time.time())}
    with open(os.path.join(DIST, "assets", "player-data.json"), "w", encoding="utf-8") as f:
        json.dump(pd, f, ensure_ascii=False, separators=(",", ":"))
    psz = os.path.getsize(os.path.join(DIST, "assets", "player-data.json"))
    songs = {k: v for k, v in pd.items() if k != "__build"}
    print("  播放器数据：%d 首，%.0f KB（直链 %d 首 / 歌词 %d 首）"
          % (len(songs), psz / 1024,
             sum(1 for v in songs.values() if v.get("q")),
             sum(1 for v in songs.values() if v.get("l"))))

    total = nfiles = 0
    for dp, dn, fn in os.walk(DIST):
        for f2 in fn:
            total += os.path.getsize(os.path.join(dp, f2))
            nfiles += 1

    print("  每种语言 %d 个页面：" % len(PAGES))
    first_label, first_files = per_locale[0]
    for p in first_files:
        print("    %-46s %5.0f KB" % (os.path.relpath(p, DIST), os.path.getsize(p) / 1024))
    print("  语言：%s" % "、".join(l for l, _ in per_locale))
    print("  构建完成：%d 个文件，共 %.1f MB，用时 %.1fs"
          % (nfiles, total / 1048576, time.time() - t0))

    if args.serve:
        import functools
        import http.server
        import socketserver
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=DIST)
        socketserver.TCPServer.allow_reuse_address = True
        with socketserver.TCPServer(("127.0.0.1", args.port), handler) as httpd:
            print("  预览：http://127.0.0.1:%d/" % args.port)
            httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
