from .core import *
from .templates import STYLE_MODULES, merge_styles, merge_scripts, icon_sprite, DETECT_SCRIPT
from .builder import Builder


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
    # JS：src/scripts/app/*.js 按顺序拼接为 dist/assets/js/app.js（片段目录本身不进 dist）
    s_scripts = os.path.join(SRC, "scripts")
    d_js = os.path.join(DIST, "assets", "js")
    os.makedirs(d_js, exist_ok=True)
    if os.path.isdir(s_scripts):
        for fn in os.listdir(s_scripts):
            fp = os.path.join(s_scripts, fn)
            if os.path.isfile(fp):
                shutil.copy2(fp, os.path.join(d_js, fn))
    with open(os.path.join(d_js, "app.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write(merge_scripts())
    for sub in ("covers", "avatars", "fonts", "img", "og", "hero", "hero-hd"):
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
