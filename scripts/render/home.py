from .core import *


class HomeMixin(object):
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
                           for n in (512, 768, 1024, 1536, 2048))
        return ('<section class="hero-ed" id="top">'
                '<canvas class="hero-fireflies" id="hero-fireflies" aria-hidden="true"></canvas>'
                '<div class="wrap hero-ed-grid">'
                '<div class="hero-ed-copy">'
                '<div class="hero-eyebrow"><span class="eyebrow">雪螢ノ駅 · VOL. %s</span><span class="hero-rule"></span></div>'
                '<h1 class="hero-ed-title">%s</h1>'
                '<p class="hero-ed-tagline">%s</p>'
                '<p class="hero-ed-bio">%s</p>'
                '<div class="hero-ed-actions">%s</div>'
                '</div>'
                '<div class="hero-ed-art">'
                '<img class="hero-ed-line" src="%sassets/hero/xueying-lineart-512.webp" srcset="%sassets/hero/xueying-lineart-512.webp 512w, %sassets/hero/xueying-lineart-1024.webp 1024w" sizes="(max-width: 600px) 86vw, (max-width: 900px) 76vw, 500px" width="1024" height="1024" alt="" aria-hidden="true" loading="lazy" decoding="async">'
                '<img class="hero-ed-figure" src="%sassets/hero/xueying-final-1024.webp" srcset="%s" '
                'sizes="(max-width: 900px) 84vw, (max-width: 1280px) 44vw, 560px" width="1024" height="1024" '
                'alt="%s" fetchpriority="high" decoding="async">'
                '<span class="hero-ed-seal" aria-hidden="true">雪螢</span>'
                '<span class="hero-ed-year" aria-hidden="true">%s</span>'
                '</div>'
                '</div></section>'
                ) % (year_now, esc(name), esc(self.t("site.tagline")), esc(bio), "".join(links),
                     self.prefix, self.prefix, self.prefix, self.prefix, esc(srcset),
                     esc(self.t("home.artAlt")), year_now)

    def stats_band(self):
        """首页数字条：从简历卡移出，改为克制的数字带（粉丝/投稿/音乐/项目/总播放）。"""
        d = self.data()
        bili = self.profiles.get("bilibili") or {}
        items = []
        followers = (bili.get("stats") or {}).get("followers")
        if followers:
            items.append((self.fmt_num(followers), self.t("unit.fans")))
        total_play = sum((v.get("stats") or {}).get("play") or 0 for v in d["videos"])
        items += [
            (str(len(d["videos"])), self.t("unit.videos")),
            (str(len(d["songs"])), self.t("unit.tracks")),
            (str(len(d["projects"])), self.t("unit.projects")),
            (self.fmt_num(total_play), self.t("stats.totalPlay")),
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
            bits.append("%s %s" % (self.fmt_num(heat),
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
        img = ('<span class="card-cover folio-cover"><img src="%s%s" alt="" loading="lazy" decoding="async"></span>'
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
                     self.plat_label(it["platform"]), esc(it["title"]),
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
        # 规则一：本站投稿里标题含「吴语」（含繁体「吳語」）的全部视频（始终用原文 titleSrc 匹配，避免非简中译文漏检）
        for v in vids:
            t = v.get("titleSrc") or v.get("title") or ""
            if "吴语" in t or "吳語" in t:
                picked[v["id"]] = v
        # 规则二：featured.wuSource 指定的视频合集（默认「吴越春秋」）内的全部视频，
        #         作为人工策展的补充 —— 标题没写「吴语」但已归入合集的也收。
        season = None
        for c in self.collections:
            if (c.get("extra") or {}).get("kind") != "season":
                continue
            if ((c.get("titleSrc") or c.get("title") or "").strip()) != name:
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
            hay = " ".join([(i.get("titleSrc") or ""), (i.get("title") or ""), " ".join(i.get("tags") or []),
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
        bits.append("★ %s" % self.fmt_num(stars))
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
            t = v.get("titleSrc") or v.get("title") or ""
            if "多语" in t or "多語" in t:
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

        # 预览列表至少放 max(24, feat_limit) 条（首屏只露 12 条），这样精选栏的「前 30 名」在首页排序时也能取满
        feat_limit = int((self.cfg.get("featured") or {}).get("maxItems") or 30)
        preview_n = max(24, feat_limit)
        sec.append(self.section("videos",
                                [self.media_card(v, delay=min(i, 8) * 45) for i, v in enumerate(d["videos"][:preview_n])],
                                cls="videos", sub="%d %s" % (len(d["videos"]), self.t("unit.videos")),
                                reveal=12, right=self.view_switch() + self.sortbar("videos"),
                                sortable="videos", filterable="videos", chapter="01",
                                filters=self.filter_row("year", self.year_options(d["videos"])),
                                tail=self.more_link("videos")))

        sec.append(self.section("music",
                                [self.media_card(s, square=True, delay=min(i, 8) * 45,
                                                 sub=(s.get("extra") or {}).get("album"))
                                 for i, s in enumerate(d["songs"][:preview_n])],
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
