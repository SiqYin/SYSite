from .core import *


class VideoMixin(object):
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
        cmap = self.coll_display_map()
        coll_disp = cmap.get(coll, coll) if coll else ""
        embed = bili_embed((it.get("embed") or {}).get("bvid") or it["nativeId"],
                           (it.get("embed") or {}).get("cid"))
        qr = "assets/qr/" + self.qr_name(it)
        qrm = qr_matrix_b64(it.get("url") or "")
        plat = self.plat_label(it["platform"])
        label = self.t("player.openSource")
        bits = []
        if heat:
            bits.append("%s %s" % (self.fmt_num(heat), self.t("meta.play")))
        if dd:
            bits.append(dd)
        meta = " · ".join(bits)
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        badges = []
        if it.get("pinned"):
            badges.append('<span class="vcard-pin">%s</span>' % esc(self.t("videos.pinned")))
        if coll_disp:
            badges.append('<span class="vcard-coll">%s</span>' % esc(coll_disp))
        badge_html = ('<span class="vcard-badges">%s</span>' % "".join(badges)) if badges else ""
        img = ('<img src="%s%s" alt="%s" loading="lazy" decoding="async">'
               % (self.prefix, esc(cover), esc(title)) if cover else "")
        dur_html = '<span class="dur num">%s</span>' % esc(dur) if dur else ""
        play_bits = []
        if heat:
            play_bits.append('<span class="vcard-play"><svg class="ic ic-fill ic-sm" viewBox="0 0 24 24" aria-hidden="true">'
                             '<use href="#i-play"></use></svg>%s %s</span>'
                             % (self.fmt_num(heat), esc(self.t("meta.play"))))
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
            (self.fmt_num(total_play), self.t("stats.totalPlay")),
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
