# 雪萤小驿 · 工程交接说明（HANDOVER）

> 适用版本：全面审查修复完成版（Batch 0–12 + 34 项审查问题修复，2026-12-29）。
> 详细设计与逐批验收见 `docs/DESIGN_SYSTEM.md` 及项目上下文归档中的 `最终核查报告-12批计划与实现对照.md` 与 `工作记录/2026-12-29-全面审查修复.md`。

## 1. 架构速览

- **纯静态生成**：`scripts/build_site.py`（15 行薄入口）→ `scripts/render/cli.py`。
  - `core.py`：路径、常量、JSON、二维码、日期工具。
  - `templates.py`：`SHELL`、`STYLE_MODULES`、`merge_styles()`、`merge_scripts()`、`icon_sprite()`、`DETECT_SCRIPT`。
  - `base.py`：`BaseBuilder`（i18n `t()`、数据、页头/排序筛选/写文件/资源 URL/locale_url）。
  - `cards.py / home.py / music.py / video.py / content.py`：各页面 Mixin；`builder.py` 组合。
  - 输出：4 语 × 8 页 = 32 HTML；`dist/assets/{css/main.css, js/app.js, fonts, covers, avatars, hero, og, img, qr...}`；**718 文件 / 27.7MB**（含 `segno` 本地派生 249 张二维码与 32 张 OG）。
- **CSS**：`src/styles/` 模块按 `STYLE_MODULES` 合并为 `dist/assets/css/main.css`（`fonts.css` 前置内联）。`legacy.css` 仍保留 532 行被多页复用的基础组件；其余按页拆分在 `pages-home/media/content/data.css`。
- **JS**：`src/scripts/app/*.js` 5 个片段各自为独立语法合法模块（均可 `node --check`），由 `merge_scripts()` 排序包入单一 IIFE 输出 `dist/assets/js/app.js`（依赖顺序：core-player → ui-controls → lang-search → share → bgm-init）。不要直接改 `dist/`。
- **字体**：霞鹜文楷 v1.530 三层（Content **2428 字 / 567KB**、Lyrics **1315 字 / 299KB**、Ext 13 片 / 30249 码位）+ 拉丁 Cormorant/Manrope；`scripts/build_font.py` 生成 `src/styles/fonts.css` 与 `src/assets/fonts/lxgw-wenkai-*.woff2`。首屏只 preload Content。
- **行尾规范**：仓库根目录已添加 `.gitattributes`，文本文件统一 LF，二进制文件标记为 binary。
- **数据**：`data/snapshot.json` 由采集器写入；`data/curated.json` 人工策展；`config/site.json` 站点配置。采集器/adapter 未改。
- **部署**：`.github/workflows/update.yml` 每 20 分钟 + main push 触发，最终 `dist/` 作为 Pages artifact 发布。

## 2. 本地构建顺序

```bash
python scripts/build_assets.py
python scripts/build_og.py
python scripts/build_site.py
LXGW_FONT_ARCHIVE=<zip 绝对路径> python scripts/build_font.py --report .cache/font-report.json
python scripts/build_site.py          # 字体更新后必须再渲染一次，内联最新 fonts.css
python scripts/build_site.py --serve --port 8080
```

- 字体包默认 `.cache/fonts/lxgw-wenkai-v1.530.zip`（CI 自动下载缓存）；缺包时 `build_font.py` 保留仓库已有字体。
- `build_font.py` 首屏取字排除 HTML/CSS/JS 注释与整份 `config/site.json` 备注，使用字符串安全单遍 JS 注释剥离；修改首屏 UI/文案后需重跑并确认 `check_fonts.py`。
- 已移除未引用的 `assets-src/hero/` 与 `src/assets/hero-hd/`；`build_assets.py` 仅处理封面/头像 WebP。
- 本地构建需安装 `segno>=1.6`（见 `requirements.txt`），否则不会生成 249 张二维码 PNG 与 `qr-matrix.json`。
- Hero 5 档透明立绘（512/768/1024/1536/2048）已完成封闭白洞精修与底部柔和渐变，并叠加低功耗 `#hero-fireflies` Canvas 粒子。

## 3. 测试与质量门禁

所有 QA 脚本位于 `scripts/qa/`，需要本地 `playwright` + Chrome；截图/报告输出目录默认忽略（`_shots/`）。完整清单见 README。

关键门禁：
1. `check_static.py`：32 页、四语 223 键一致、本地资源引用与占位符。
2. `check_fonts.py`：三层 + 拉丁字体声明/文件/覆盖/首屏 preload；旧内容 11 个字符（蒙古文/❃）按原设计回落系统字体。
3. `test_detect.py`：16/16 首访语言检测。
4. `verify_share_zindex.js`：分享/BGM/搜索置顶与 `app.js` 合并一致性（8 项）。
5. 页面/交互套件：`screens`（64 图）、`states`（20 图）、`shell_audit`（46 图）、`home_audit`（39 图）、`music_audit`（37 项）、`videos_audit`（27 项）、`content_audit`（12 项）、`stats_about_audit`（16 项）、`search_overlay_audit`（41 项）。
6. `matrix_audit.py`：8 页 × 4 语 × 8 宽度（320–1440）= 256 页态溢出/裁切/按钮换行 + 跨语言组件高度 + 横屏/触摸/安全区。
7. `a11y_perf_audit.py`：32 页语义 + WCAG AA 对比度、键盘/焦点、reduced-motion、首屏性能/字体层。

## 4. 必须保持的不变量

- **内容与数据**：不改采集器/数据模型/作品标题与翻译；`data/snapshot.json` 只由采集/自动更新写入，不手改。
- **多语言**：四语（zh-CN、zh-TW、en、ja）界面键一致；新增键四份 JSON 同步；作品标题保留原语言。
- **既有功能**：播放（Dock/聆听室/歌词/译文/音质/失败降级）、BGM、视频弹窗、搜索面板/搜索页、分享明信片/OG、语言切换与检测、筛选/排序/视图、收藏/置顶等钩子均不可删改。
- **配色**：只用蓝白令牌（冷白底/白卡/原站蓝系/少量萤火青）；**禁止**暖黄纸底与朱红/红色强调。
- **对比度**：新颜色需满足 WCAG AA（普通 4.5 / 大字 3.0）；不要回退 `tokens.css` 中 Batch 11 的加深值。
- **动效**：统一 `transform/opacity`；`prefers-reduced-motion` 必须全组件生效；切换类交互保留平滑气泡滑行。
- **响应式**：所有新组件需通过 `matrix_audit.py`（8 宽度 × 四语 + 横屏 844×390 等 + 安全区 `viewport-fit=cover`）。
- **弹层焦点**：关闭态弹层必须同时 `inert` + `aria-hidden="true"`；打开时先移 inert 再 focus；关闭时恢复并回焦触发元素。
- **隐私**：不引入第三方统计/追踪脚本；站内搜索索引与资源全部本地。

## 5. 常见坑（已经踩过）

- **弹层 inert**：`#modal/#share-modal/#search-pop/#bgm-panel/#dock/#room/#mdrawer/#lang-menu` 初始 inert；漏掉会造成隐藏控件进入 Tab 顺序或提示 aria-hidden focusable。
- **气泡 / 进度动画**：CSS 只过渡 `transform`；JS 需用 `scaleX()`：`moveBubble`/`movePill`/`loadStart`/`paintNowProgress`。`moveBubble` 记录 `pill._w` 计算旧/新宽比例。
- **CSS 覆盖顺序**：`pages-media.css` 中基础 `.videos-toolbar` 定义在文件后部，移动端覆盖必须放在其后（文件末尾 `@media (max-width:600px)`），否则被反超。
- **首页长胶囊**：`.home-page .filter-row` 单行横向滚动，胶囊需 `flex:none; white-space:nowrap; max-width:none`，否则 320px 裁切。
- **跨语言高度**：视频弹窗标题 2 行 clamp + `min-height:3.1em`，系列卡标题/描述预留固定行高，统计标签 360px 预留两行，平台行 320px 最小高度 75px；改动文案长度后跑 `matrix_audit`。
- **字体取字**：新增首屏符号/文案后跑 `build_font.py` + `check_fonts.py`；不要在 UI 文案中使用字体未覆盖的字符（如 `↵`）。
- **搜索卡片封面**：搜索结果缩略图需保留 `.card-cover` 类，供 `payloadOf` 取封面（分享卡依赖）。
- **统计趋势分段**：勿用 `.seg`（全局分段控件样式冲突），用 `.cseg-*`。
- **置顶排序**：`pinOrder` 为 0 基，判空用 `is None`，不能用 `or 999`。
- **自动化时序**：首页 Folio 每 6s 自动轮播，Playwright 点击当前幻灯片偶发竞争超时；属测试时序，应用正常，重跑即可（或先 hover 暂停）。
- **workflow 自动提交**：`main` 每 20 分钟由 Actions 提交 `data/`、`src/` 生成物；从分支合并前先 `git fetch origin main && git rebase origin/main`，快照取 main 最新，字体/fonts.css 如冲突以分支版本为准后**重跑 build_font + build_site**。

## 6. 扩展指引

- **加页面**：在 `scripts/render/` 对应 Mixin 加 `*_body()`，在 `Builder`/`cli.PAGES` 与 i18n 四语补键；注意在 `screens.py`/`matrix_audit.py` 的 PAGES 列表登记。
- **加文案**：四份 `src/i18n/*.json` 同步增键（当前 223 键），保持 CRLF；重跑构建/字体。
- **加图标**：在 `src/assets/img/icons.svg` 添 `<symbol id="i-xxx">`；模板/JS 用 `<use href="#i-xxx">`。
- **调样式**：新令牌写 `--c-*`；页面作用域使用 `body.<page>-page`；改完跑对应页面审计 + `matrix_audit` + `a11y_perf_audit`。
- **改数据逻辑**：仅改 `scripts/adapter_*.py`/`collect_all.py` 时注意保留失败沿用旧快照与 `curated.json` 不被覆盖；本次重构未触碰采集器。

## 7. 已知边界 / 遗留

- `legacy.css` 仍有 532 行被多页复用的旧基础组件（`.section/.chip/.card/.post` 等），未强行清空；后续逐页替换旧 class 后可继续删减。
- 旧内容中 11 个字符（蒙古文等）不在霞鹜文楷字体包内，按原设计回落系统字体；非新增 UI。
- 视频弹窗标题视觉限制 2 行（DOM 中保留完整标题文本，供读屏/搜索）；如未来要求长标题完整展开，需同步更新 `matrix_audit` 跨语言高度基线。
- 音乐/视频/搜索/Dock 依赖外部平台直链或官方 iframe；离线/节点不可达时按原设计降级提示，不属站点脚本错误；自动化审计已过滤外域网络噪声。
- 自动化截图与验收报告保存在项目上下文归档（本地 `D:\项目上下文归档\2026-12-28 雪萤小驿\`），不随仓库体积提交。
