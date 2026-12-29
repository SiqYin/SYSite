from .core import *


class MusicMixin(object):
    def track_row(self, it, idx):
        """音乐页列表行：编号 / 封面 / 标题 / 专辑 / 时长 / 外链；保留卡片全部播放载荷与筛选排序属性。"""
        st = it.get("stats") or {}
        ex = it.get("extra") or {}
        heat = st.get("comments") or 0
        bits = []
        if heat:
            bits.append("%s %s" % (self.fmt_num(heat), self.t("meta.comments")))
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
        plat = self.plat_label(it["platform"])
        label = self.t("player.openSourceAudio")
        no = ("%02d" % (idx + 1)) if idx < 99 else str(idx + 1)
        dur_html = '<span class="track-dur num">%s</span>' % esc(dur) if dur else '<span class="track-dur"></span>'
        album_html = '<span class="track-album card-sub">%s</span>' % esc(album) if album else '<span class="track-album card-sub"></span>'
        return (
            '<article class="track-row" data-ts="%d" data-heat="%d" data-f-year="%s" data-f-album="%s" data-song="%s">'
            '<button class="track-main" type="button" data-play="1" data-kind="audio" '
            'data-qr="%s" data-qrm="%s" data-song="%s" data-title="%s" data-meta="%s" data-embed="%s" '
            'data-source="%s" data-source-label="%s" data-platform="%s">'
            '<span class="track-no num" aria-hidden="true"><span class="track-idx">%s</span>'
            '<span class="track-eq" aria-hidden="true"><i></i><i></i><i></i></span></span>'
            '<span class="card-cover track-cover">%s'
            '<span class="track-play" aria-hidden="true">'
            '<svg class="ic ic-fill" viewBox="0 0 24 24"><use href="#i-play"></use></svg></span></span>'
            '<span class="track-body"><span class="track-title">%s</span>%s</span>'
            '%s'
            '</button>'
            '<a class="track-ext" href="%s" target="_blank" rel="noopener noreferrer" '
            'aria-label="%s%s%s" title="%s">'
            '<svg class="ic ic-line" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-external"></use></svg></a>'
            '</article>'
        ) % (to_epoch(it.get("publishedAt")), int(heat or 0), esc(year), esc(album), esc(song_id),
             esc(qr), esc(qrm), esc(song_id), esc(it["title"]), esc(meta), esc(embed), esc(it["url"]), esc(label), esc(plat),
             no, img, esc(it["title"]), album_html, dur_html, esc(it["url"]), esc(label), esc(self.colon()), esc(it["title"]),
             esc(label))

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
                                       self.plat_label(first["platform"]) if first else ""] if x])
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
            '<aside class="dock" id="dock" role="region" aria-label="%(player_label)s" aria-hidden="true" inert>\n'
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
            '<div class="room" id="room" role="dialog" aria-modal="true" aria-label="%(room_label)s" aria-hidden="true" inert>\n'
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
