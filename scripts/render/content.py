from .core import *


class ContentMixin(object):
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
                    % self.fmt_num(stars or 0))
        if dd:
            bits.append('<span class="prow-date num">%s</span>' % esc(dd))
        badge = ('<span class="prow-badge">%s</span>' % esc(self.t("projects.pinned"))) if it.get("pinned") else ""
        cls = "prow rise" + (" prow-feature" if featured else "") + (" is-pinned" if it.get("pinned") else "")
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        return (
            '<a class="%s" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer" '
            'data-pinned="%s"%s>'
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
             no, self.project_icon(it),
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
            (self.fmt_num(stars), self.t("projects.stars")),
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
            bits.append("%s %s" % (self.fmt_num(ex["words"]), self.t("meta.words")))
        if ex.get("read"):
            bits.append("%s %s" % (self.fmt_num(ex["read"]), self.t("meta.view")))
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
            bits.append("%s %s" % (self.fmt_num(st["view"]), self.t("meta.view")))
        if st.get("like"):
            bits.append("%s %s" % (self.fmt_num(st["like"]), self.t("meta.like")))
        cols = it.get("collections") or []
        kicker = '<span class="post-kicker">%s</span>' % esc(cols[0]) if cols else ""
        cover = it.get("cover")
        img = ('<img src="%s%s" alt="" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover)) if cover else "")
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        return (
            '<a class="post-row rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer">'
            '<span class="post-no num" aria-hidden="true">%s</span>'
            '<span class="post-date num"><b>%s</b><span>%s</span></span>'
            '<span class="post-main">%s<span class="post-title">%s</span>'
            '<span class="post-excerpt">%s</span>'
            '<span class="post-meta">%s</span></span>'
            '<span class="post-cover">%s</span>'
            '<span class="post-arrow" aria-hidden="true">'
            '<svg class="ic ic-line" viewBox="0 0 24 24"><use href="#i-arrow-right"></use></svg></span>'
            '</a>'
        ) % (delay, esc(it["url"]), no,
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
            (self.fmt_num(words), self.t("meta.words")),
            (self.fmt_num(views), self.t("meta.view")),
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
            'aria-label="%(title)s" aria-hidden="true" inert data-index="%(index)s">'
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
                          esc(self.plat_label(pf.get("platform", ""))),
                          esc(pf.get("handle") or ""), esc(str(metric_n)), esc(metric_unit)))
        add_plat(bili, "play", self.fmt_num((bili.get("stats") or {}).get("followers")), self.t("unit.fans"), 0)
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
                        if i["id"] not in self.hidden
                        and not (i.get("extra") or {}).get("isAlbum")
                        and fmt_date(i.get("publishedAt"))[:4]}, reverse=True)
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
            (self.fmt_num(total_play), self.t("stats.totalPlay")),
            (self.fmt_num(total_cmt), self.t("stats.totalComments")),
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

        # 平台分布（统一过滤 hidden 与专辑元数据，与总览口径严格一致）
        plats = {}
        for it in self.items:
            if it["id"] in self.hidden:
                continue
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
                % (esc(p), n, esc(self.plat_label(p)), n, esc(self.plat_label(p)),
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
