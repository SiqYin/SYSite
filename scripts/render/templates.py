from .core import *

SHELL = """<!DOCTYPE html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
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
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Ccircle cx='16' cy='16' r='13' fill='%%232472a8'/%%3E%%3Ccircle cx='21' cy='11' r='4' fill='%%233fb6a8'/%%3E%%3C/svg%%3E">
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
    <nav class="nav" aria-label="%(nav_main_label)s">%(nav)s</nav>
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
        <div class="lang-menu" id="lang-menu" role="menu" aria-hidden="true" inert>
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

<nav class="mnav" aria-label="%(nav_mobile_label)s">
  <div class="mnav-in">%(mnav)s</div>
</nav>

<div class="mdrawer" id="mdrawer" aria-hidden="true" inert>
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
<div class="modal-mask" id="modal" aria-hidden="true" inert>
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
<aside class="bgm-panel" id="bgm-panel" role="dialog" aria-modal="true" aria-labelledby="bgp-title" aria-hidden="true" inert>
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
    <span class="op-seek" id="bgm-seek" role="slider" tabindex="0" aria-label="%(seek)s" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">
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
<div class="share-modal" id="share-modal" role="dialog" aria-modal="true" aria-labelledby="sm-title" aria-hidden="true" inert>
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
<div class="ask-bgm" id="ask-bgm" role="dialog" aria-modal="false" aria-hidden="true" inert>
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

<script>window.SYS_I18N=%(i18n_json)s;window.SYS_LOCALE="%(lang)s";window.SYS_PREFIX="%(prefix)s";window.SYS_PLAYER=%(player_cfg)s;window.SYS_BUILD="%(build_id)s";window.SYS_SEAL="%(seal)s";</script>
<script src="%(prefix)sassets/js/app.js?v=%(asset_v)s"></script>
</body>
</html>
"""

# 首访语言自动判断。做成内联脚本放在 <head>，在渲染前就决策，避免先闪一下中文再跳走。
# 优先级：用户手选过 > 浏览器语言（中文/日文可立即判定，零网络请求） > IP 归属地 > 英文兜底。
# 设计系统样式模块（按顺序拼接为 dist/assets/css/main.css；fonts.css 由 main() 前置注入）
STYLE_MODULES = ("tokens.css", "base.css", "legacy.css", "layout.css", "components.css",
                 "pages-home.css", "pages-media.css", "pages-content.css", "pages-data.css",
                 "overlays.css", "player.css", "motion.css", "responsive.css")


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


def merge_scripts():
    """把 src/scripts/app/*.js 按文件名顺序包入单一 IIFE 产出 dist/assets/js/app.js。

    每个源片段本身都是合法可独立通过 `node --check` 校验的 JS 文件，构建期统一包裹
    `(function(){ "use strict"; ... })();` 避免任何变量泄漏到全局 window。
    """
    d = os.path.join(SRC, "scripts", "app")
    parts = []
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".js"):
                txt = open(os.path.join(d, fn), "r", encoding="utf-8").read().rstrip()
                parts.append("/* ---- %s ---- */\n%s" % (fn, txt))
    return '(function () {\n  "use strict";\n\n' + "\n\n".join(parts) + "\n})();\n"
