from .core import *


class CardsMixin(object):
    def media_card(self, it, square=False, delay=0, badge=None, sub=None, reveal=True):
        st = it.get("stats") or {}
        kind = "audio" if it["type"] == "audio" else "video"
        heat = st.get("comments") if kind == "audio" else st.get("play")
        bits = []
        if heat:
            bits.append("%s %s" % (self.fmt_num(heat),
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
             self.plat_label(it["platform"]),
             " square" if square else "", img, badge_html, dur_html,
             esc(it["title"]), sub_html, esc(meta))

    def mini(self, it, rank):
        kind = "audio" if it["type"] == "audio" else "video"
        st = it.get("stats") or {}
        heat = st.get("comments") if kind == "audio" else st.get("play")
        bits = []
        if heat:
            bits.append("%s %s" % (self.fmt_num(heat),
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
               self.plat_label(it["platform"]), thumb, cls, rank, esc(it["title"]),
               esc(" · ".join(bits)))

    def project_card(self, it, badge=None, delay=0):
        lang = (it.get("tags") or [None])[0]
        stars = (it.get("stats") or {}).get("stars") or 0
        bits = []
        if lang:
            bits.append('<span class="lang-dot"></span>%s' % esc(lang))
        if stars:
            bits.append("★ %s" % self.fmt_num(stars))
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
            bits.append("%s %s" % (self.fmt_num(st["view"]), self.t("meta.view")))
        if st.get("like"):
            bits.append("%s %s" % (self.fmt_num(st["like"]), self.t("meta.like")))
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
            bits.append("%s %s" % (self.fmt_num(ex["read"]), self.t("meta.view")))
        return ('<a class="card rise" data-delay="%d" href="%s" target="_blank" rel="noopener noreferrer">'
                '<div class="card-cover square">%s<span class="badge">%s</span></div>'
                '<div class="card-body"><h3 class="card-title">%s</h3>'
                '<div class="card-meta"><span>%s</span></div></div></a>'
                ) % (delay, esc(c["url"]), img, esc(self.t("card.collection")), esc(c["title"]),
                     esc(" · ".join(bits)))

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
