# 雪萤小驿 · SYSite

**仓库地址**：<https://github.com/SiqYin/SYSite>　｜　**线上地址**：<https://siqyin.github.io/SYSite/>

「雪螢SiqYin」的个人作品聚合站：哔哩哔哩视频、网易云音乐、文集与 GitHub 开源项目，
在同一个蓝白编辑式站点里呈现；内容由 GitHub Actions 定时采集与自动更新。

- **零前端框架**：纯 Python 静态生成，四种语言各自输出独立静态页面（8 页 × 4 语 = 32 HTML）。
- **设计体系「晴蓝 · 流泡」**：冷白蓝底、白卡、原站蓝、低功耗萤火青粒子与少量青点缀；Material You 胶囊气泡滑行 + 编辑排版（Cormorant Garamond / Manrope / 霞鹜文楷三层）。
- **完整既有功能**：音乐 Dock + 全屏聆听室、歌词三格式与译文、视频官方嵌入弹窗、BGM 抽屉、搜索命令面板 + 独立搜索页、分享明信片与 32 张 OG 图、站内语言检测、SEO/hreflang。

设计与令牌细节见 [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md)；工程交接见 [`docs/HANDOVER.md`](docs/HANDOVER.md)。

## 快速开始

```bash
# 依赖：Python 3.10+；字体/图片/采集需要 requirements.txt（fonttools、brotli、pillow、segno）
pip install -r requirements.txt

# 一键流程（采集 → 封面 → OG → 渲染 → 字体）
python scripts/build_all.py
python scripts/build_all.py --skip-collect   # 不抓取，复用 data/snapshot.json

# 分步
python scripts/collect_all.py                # 三平台采集（带缓存，失败自动沿用旧快照）
python scripts/build_assets.py               # 封面/头像本地 WebP
python scripts/build_og.py                   # 32 张 1200×630 OG 卡片
python scripts/build_site.py                 # 渲染到 dist/
python scripts/build_site.py --serve --port 8080   # 构建并本地预览
python scripts/build_font.py --report .cache/font-report.json   # 霞鹜文楷三层子集
python scripts/build_site.py                 # 字体更新后再次渲染（内联最新 fonts.css）
```

字体子集化需要霞鹜文楷 v1.530 压缩包（默认找 `.cache/fonts/lxgw-wenkai-v1.530.zip`，
可用环境变量 `LXGW_FONT_ARCHIVE` 指向本地归档）。拿不到字体包时 `build_font.py`
会自动跳过并保留仓库里已提交的字体与 `styles/fonts.css`。

`dist/` 为完整静态产物（不入库），可直接部署到任意静态托管；GitHub Pages 由
`.github/workflows/update.yml` 构建发布。

## 页面

每种语言 8 页（`/`、`/zh-TW/`、`/en/`、`/ja/`）：

| 页面 | 主要内容 |
| --- | --- |
| `index.html` | 透明自设立绘 Hero、事实数字带、目录三行、精选双栏、Folio 三则轮播、视频/音乐/项目/文集章节预览 |
| `videos.html` | 编辑式页头、系列合集 spotlight（点击联动筛选）、16:9 序号卡片、年份/合集单行气泡筛选、排序 FLIP、网格/时间轴、视频详情弹窗（iframe 懒挂载/关闭即卸载、分享卡、移动底部 sheet） |
| `music.html` | 两栏目录：sticky 当前曲目 + 标题/统计/播放全部/列表；筛选/排序/视图气泡；底部 Dock 与全屏聆听室 |
| `articles.html` | 4 张文集栏目卡 + 文章目录行（编号/日期/栏目/标题/摘要/封面/箭头），支持展开更多 |
| `projects.html` | 6 个精选项目加权双列 + 全部项目目录行（线性图标、描述、语言、Star、更新日期、外链） |
| `stats.html` | 3×3 概览、年度堆叠趋势、平台分布、播放/评论 Top10（保留点播钩子） |
| `about.html` | 陈述式首屏、蓝印署名、三平台目录行（本地头像/handle/指标/外链）、数据概览 |
| `search.html` | 独立搜索页（URL `?q=&type=&year=` 可分享）+ Header/`/`/`Ctrl K` 全局搜索命令面板 |

### 交互与播放体系

- **统一底部 Dock + 全屏聆听室**：点击任意音频（卡片/列表行/搜索/Top10/Folio）进入 Dock；
  展开聆听室查看大封面/旋转黑胶、动态歌词、译文开关、音质与分享；关闭 Dock 恢复 BGM。
- **歌词**：保留三种排布（LRC+tlyric、无时间戳逐行、正文/译文内联交替自动拆分）；
  译文开关持久化 `sys-lyrics-tr`，音质偏好 `sys-lyrics-tt`；无直链/失败时在 Dock 与聆听室
  同时提示可重试或改用官方播放器，过期签名直链自动降级到稳定入口。
- **视频**：`#modal` 仅承载视频；官方 iframe 点击后才挂载、关闭立即清空卸载；参数
  `hideCoverInfo=1&danmaku=0&high_quality=1&autoplay=0&muted=0&as_wide=1` 保留。
  焦点显式循环（关闭 → 外链 → 分享），Esc/遮罩/× 关闭并回焦卡片。
- **全局搜索**：Header 搜索按钮普通左键打开命令面板（修饰键走独立页），`/` 与 `Ctrl/Cmd+K`
  切换；分组 `video→audio→post→project`，每组 5 条、单类型 12 条，↑↓/Home/End/Enter，
  标题命中高亮；独立页支持类型/年份组合筛选与索引一致计数。
- **分享明信片**：Canvas 生成蓝色印章「雪螢」、明信片纸面、二维码与原链接复制；
  视频卡 880×560、音频卡 640×980。OG 32 张 1200×630 由 `build_og.py` 生成。
- **BGM 抽屉**：桌面右侧全高 / 移动底部抽屉，列表增删排序、模式与开关持久化
  （`sys-bgm-list`/`sys-bgm-mode`/`sys-bgm-asked`），起播站内音频时自动让位并在关闭后恢复。
- **多语言与首访检测**：根路径按 `localStorage` 手选 → 浏览器语言 → IP 归属地
  （`api.country.is`/`get.geojs.io` 兜底）→ 英文；16 场景测试 `scripts/qa/test_detect.py`。
- **可访问性**：全站 WCAG AA 对比度、键盘焦点可见、关闭态弹层 `inert + aria-hidden`、
  焦点陷阱与回焦、`prefers-reduced-motion` 全组件覆盖；交互态/播放/搜索/分享均有自动化审计。

## 设计系统

- **色彩**：`src/styles/tokens.css`；冷白底 `#f4f9fd`、白卡 `#ffffff`、蓝阶
  `#2472a8 / #1d6fa5 / #1a5276`、墨蓝文字 `#1a2a3a`、辅助 `#46657e / #4c6d88`、
  萤火青 `#3fb6a8` 少量、stale 金 `#e0a12c`；不使用暖黄纸底与朱红/红色。
- **字体**：
  - 霞鹜文楷 v1.530 三层（`build_font.py` 生成）：Content 首屏用字（2428 字 / 567KB，排除 HTML/CSS/JS 注释与整份 `config/site.json` 备注取字）→ Lyrics 歌词/检索用字（1315 字 / 299KB，按需）→ Ext 其余全部汉字 13 片（30249 码位，按需分片）；首屏只 preload Content。
  - 拉丁：Cormorant Garamond 400/italic + Manrope 可变字体（SIL OFL 1.1，许可文本随 `src/assets/fonts/`）。
- **图标**：`src/assets/img/icons.svg` 26 个 symbol，内联注入页面并由 `<use>` 引用。
- **样式模块**：`src/styles/{tokens,base,legacy,layout,components,pages-home,pages-media,pages-content,pages-data,overlays,player,motion,responsive}.css` + 自动生成 `fonts.css`；构建合并为单文件 `dist/assets/css/main.css`。
- **脚本模块**：`src/scripts/app/00-core-player.js`、`10-ui-controls.js`、`20-lang-search.js`、`30-share.js`、`40-bgm-init.js` 按文件名排序合并进单一 IIFE 输出 `dist/assets/js/app.js`（每个源模块各自通过 `node --check`）。
- **Hero 资产**：`src/assets/hero/`：final 512/768/1024/1536/2048（精修透明底 + 底部淡出遮罩）与 lineart 512/1024 WebP；首屏仅 final 为高优先级非懒加载图，并叠加低功耗萤火青粒子 Canvas `#hero-fireflies`（`prefers-reduced-motion` 下隐藏停用）。已移除未引用的 `hero-hd/` 与 `assets-src/hero/`。
- **OG**：`src/assets/og/` 32 张 1200×630 JPEG（4 语 × 8 页，含 `search`），`build_og.py` 重绘。

## 内容与数据来源

采集器与数据模型保持原样：

- **B 站**：App 端投稿接口、图文、置顶、合集；**网易云**：歌曲/专辑/评论数；**GitHub**：仓库与主页置顶。
- `data/snapshot.json` 为统一内容模型快照；`data/curated.json` 为人工策展（置顶/隐藏/简介），采集永不覆盖。
- 任一平台失败时沿用上次快照该平台数据并在页脚标记「沿用上次快照」。
- 站内**无任何访客统计 / 第三方追踪脚本**；仅根路径首访且浏览器语言无法判定时才查询 IP 归属地（可在 `config/site.json` 的 `localeDetect` 关闭）。

## 工程结构

```
scripts/
  build_site.py          薄入口 → render.cli
  render/                core/templates/base/cards/home/music/video/content/builder/cli
  build_assets.py        封面/头像压缩
  build_og.py            32 张 OG 分享图
  build_font.py          三层霞鹜文楷子集（--report 校验）
  collect_all.py         采集编排（adapter_bilibili/netease/github + lib_*）
  qa/                    静态/字体/截图/交互/多端/可访问性/性能审计脚本
  verify_share_zindex.js 层级契约检查（无外部依赖）
src/
  styles/                设计令牌与模块化 CSS（构建合并 main.css）
  scripts/app/           播放器/DOM 控件/语言搜索/分享/BGM 片段（构建拼接 app.js）
  i18n/                  四语界面文案（223 键，四语一致）
  assets/                covers / avatars / fonts / hero / og / img
docs/
  DESIGN_SYSTEM.md       设计系统与各批组件契约
  HANDOVER.md            工程交接说明
config/site.json         站点配置（站点 URL、账号、字体来源、资源尺寸）
data/                    内容快照与策展配置（入库，由 Actions 定时更新）
.github/workflows/update.yml   定时/推送自动构建与 Pages 部署
```

## 测试与审计

本地 QA 需要 `playwright` 与本机 Chrome（不在 `requirements.txt`，开发环境安装即可）：

```bash
python scripts/qa/check_static.py          # 32 页齐全、四语 i18n 键一致、本地资源引用
python scripts/qa/check_fonts.py           # 三层 CJK + 拉丁字体声明/覆盖/首屏 preload
python scripts/qa/test_detect.py           # 首访语言检测 16 场景
node scripts/verify_share_zindex.js        # 层级契约 + app.js 合并一致性
python scripts/qa/screens.py --out _shots  # 四语×桌面/移动 64 张截图 + 报错/溢出
python scripts/qa/states.py --out _shots/states
python scripts/qa/shell_audit.py --out _shots/shell
python scripts/qa/home_audit.py --out _shots/home
python scripts/qa/music_audit.py --out _shots/music
python scripts/qa/videos_audit.py --out _shots/videos
python scripts/qa/content_audit.py --out _shots/content
python scripts/qa/stats_about_audit.py --out _shots/stats_about
python scripts/qa/search_overlay_audit.py --out _shots/overlay
python scripts/qa/matrix_audit.py --out _shots/matrix              # 8 页×4 语×8 宽度 + 横屏/安全区/组件一致
python scripts/qa/a11y_perf_audit.py --out _shots/a11y --shots     # 语义/对比度/键盘/减动效/性能
```

`_shots/` 与 `dist/`、`.cache/` 已在 `.gitignore` 中，不随仓库提交。

## 自动更新与部署

`.github/workflows/update.yml` 每 20 分钟（UTC `3,23,43 * * * *`）及 `main` push 时运行：
探活 Pages → 安装依赖 → `collect_all.py` → `build_assets.py` → `build_og.py` →
`build_site.py` → 取 v1.530 字体包（缓存）→ `build_font.py --report` → 再次 `build_site.py`
（确保最新 `fonts.css` 内联）→ 有变化则提交 `data/` 与 `src/` → 上传 `dist/` 部署 Pages。

首次启用 Pages 需要仓库管理员在 Settings → Pages → Source 选择 GitHub Actions；
workflow 的 `configure-pages` 也会尝试自动启用并在失败时给出 Step Summary 指引。

## 许可与致谢

- 站点内容与代码：© SiqYin（雪螢SiqYin）
- 字体：霞鹜文楷 LXGW WenKai（SIL OFL 1.1）、Cormorant Garamond（SIL OFL 1.1）、Manrope（SIL OFL 1.1）；许可文本见 `src/assets/fonts/OFL-*.txt`。
- 设计参考：友站 `richard-of-reverie.uk` 的编辑排版气质；配色与气泡动效对齐原版小站及作者吴语字音查询/韵图站。
