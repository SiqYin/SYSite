from .core import *
from .templates import SHELL, DETECT_SCRIPT, icon_sprite


class BaseBuilder(object):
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

    def qr_name(self, it):
        """二维码文件名，与构建期生成的 PNG 保持一致。"""
        import re as _re
        return "%s-%s.png" % (it["platform"], _re.sub(r"[^A-Za-z0-9_.-]", "_", str(it["nativeId"]))[:60])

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
