# 雪萤小驿 · 设计系统（晴蓝 · 流泡）

> 版本：Batch 1 建立（2026-12-28）；配色修订（同日）回归原站与吴语两站蓝白体系；**Batch 11（2026-12-29）** 按 WCAG AA 微调辅助/主蓝令牌并固定 transform/opacity 动效体系。
> 风格来源：友站 `richard-of-reverie.uk` 的编辑排版气质（仅版式/字体节奏，不照搬其色系）+ 本号 `wugniu_zyinzozin` / `wugniu_yundu` / 原版小站的 Material You 蓝白配色、气泡滑行、多语言等高与霞鹜文楷全覆盖经验；不复制参考站插画、文案或版式细节。

## 1. 气质与原则

- **蓝白底（对齐原站与吴语两站）**：冷白蓝底 `#f4f9fd`、白卡 `#ffffff`、浅蓝面 `#f8fbfe / #eaf2f9 / #e3eef8`、墨蓝文字 `#1a2a3a`；主色沿用原站蓝阶 `#2980b9 / #1d6fa5 / #1a5276`；萤火青 `#3fb6a8` 只作极少量点缀。**不再使用暖黄纸底与朱红/红色强调**（原朱红位置全部改蓝系）。
- **编辑排版**：大衬线标题 + 编号（01/02…）/ 日期 / 竖印小标签 / 细线；拉丁展示用 Cormorant Garamond，数字与细节用 Manrope；CJK 全部霞鹜文楷三层。保留参考站/改版的版式气质，但色系贴合原小站。
- **流泡**：可点击控件为胶囊，切换/筛选/语言/排序用**滑动气泡**（必须按实时动画位置刷新，不能瞬间硬切）；内容卡小圆角（2–6px），弹窗 14–18px。
- **克制动效**：只动 `transform / opacity / filter`；时长/缓动统一令牌；尊重 `prefers-reduced-motion`；不牺牲旧功能。
- **不变量**：不改采集器、数据模型、作品内容/翻译；新增 UI 文案四种语言同步；32 页静态多语言、SEO/OG、播放器/歌词/视频/BGM/分享/搜索/置顶等既有功能不回归。

## 2. 色彩令牌（`src/styles/tokens.css`）

> 完整色板与原版小站 / `wugniu_zyinzozin` / `wugniu_yundu` 一致；旧版兼容令牌 `--blue-* / --ink / --surface / --bg / --line / --r-* / --shadow-*` 已恢复为原站数值。

| 令牌 | 值 | 用途 |
| --- | --- | --- |
| `--c-bg` | `#f4f9fd` | 页面冷白蓝底（原站 `--bg`） |
| `--c-bg-2` | `#f8fbfe` | 抬升面/卡片底（原站 `--surface-2`） |
| `--c-bg-3` | `#eaf2f9` | 下沉/次级面 |
| `--c-bg-deep` | `#e3eef8` | 分隔带/浅蓝块 |
| `--c-ink` | `#1a2a3a` | 主文字（原站 `--ink`） |
| `--c-ink-2` | `#1a5276` | 深蓝标题/强调（原站 `--blue-800`） |
| `--c-ink-3` | `#3d5871` | 正文次级（原站 `--ink-soft`） |
| `--c-ink-soft` / `--c-ink-faint` | `#46657e` / `#4c6d88` | 辅助/微弱信息（Batch 11 按 WCAG AA 加深；对白底/冷白底/浅蓝面均 ≥4.8） |
| `--c-accent` | `#2472a8` | 主蓝（Batch 11 由 #2980b9 微调以满足白字/文字对比 ≥4.5）：印章、eyebrow、编号、当前底线、主按钮（原朱红位置） |
| `--c-accent-2` | `#1d6fa5` | 主蓝 hover / 链接（原站 `--blue-700`） |
| `--c-accent-deep` | `#1a5276` | 深蓝胶囊/toast/页脚分享等（原站 `--blue-800`） |
| `--c-firefly` / `-soft` | `#3fb6a8` / `#c8eae4` | 原站萤火青：仅正常状态点/BGM 轻点缀 |
| `--c-gold` | `#e0a12c` | 仅数据源 stale 状态点（原站同色 `#e0a12c`） |
| `--c-line` / `-soft` / `-strong` | `#dce8f3` / `#eaf2f9` / `#bdd4e6` | 细线/分隔（原站 `--line` 系列） |
| `--c-surface*` | `#ffffff / #f8fbfe / #eef6fc` | 弹层/输入/白卡 |
| `--c-ink-wash` | `rgba(41,128,185,.06)` | hover 淡蓝底 |

> 迁移期：`tokens.css` 末尾保留旧版 `--blue-* / --ink / --surface / --bg / --line / --accent / --r-* / --shadow-*` 令牌，**数值已恢复改版前原站蓝白/原圆角/原阴影**，供 `legacy.css` 使用；新代码只使用 `--c-*` 新令牌。旧朱红/暖黄令牌（`--c-paper*`、`--c-vermilion*`）已移除。

## 3. 字体系统

### 3.1 CJK：霞鹜文楷三层（不变）
- `LXGW WenKai Content`：首屏必下，页面 HTML/CSS/JS + 四语 i18n + BGM 曲名用字；
- `LXGW WenKai Lyrics`：歌词 + 搜索索引用字，带 `unicode-range`，按需下载；
- `LXGW WenKai Ext`：其余全部汉字/假名/符号，分片 `unicode-range` 按需；
- 回退栈 `--font-cjk`。首屏 **只 preload Content 层**（`lxgw-wenkai-content.woff2?v=<hash>`），Lyrics/Ext 不预载。
- 生成：`scripts/build_font.py`（产物 `src/assets/fonts/lxgw-wenkai-*` 与 `src/styles/fonts.css`）。改版不改三层逻辑。
- Batch 2 起改用本地新版源 **霞鹜文楷 v1.530**（`D:\Wu\NetDisk Download\lxgw-wenkai-v1.530\lxgw-wenkai-v1.530`，仅取其 Regular TTF 喂给 `build_font.py`；源文件不进仓库）：全面审查修复后重建 Content **2428 字 / 567KB**（580,296 bytes，排除注释与整份 `config/site.json` 备注取字）、Lyrics 1315 字 / 299KB（306,532 bytes）、Ext 13 片约 7.0MB（覆盖 30249 码位）；首屏仍只 preload Content。

### 3.2 拉丁：Cormorant Garamond + Manrope（本次新增，已内嵌）
- **Cormorant Garamond**（展示衬线，400 + 400 italic，latin + latin-ext）：用于大标题英文/拼音、编号、引文、斜体副题；令牌 `--font-serif`。
- **Manrope**（可变字重 200–800，实际用 500/600，latin + latin-ext）：用于数字、日期、eyebrow、元信息、控件小字；令牌 `--font-sans` / `--font-num`。
- 授权：均 **SIL Open Font License 1.1**；来源 Google Fonts 仓库 `ofl/cormorantgaramond`、`ofl/manrope`（字体版权：Cormorant Project Authors / The Manrope Project Authors）；许可文本随仓库保存于 `src/assets/fonts/OFL-cormorantgaramond.txt` 与 `OFL-manrope.txt`。
- 文件（均在 `src/assets/fonts/`，体积小计约 147KB）：
  - `cormorant-garamond-400.woff2`（22.9KB）、`-400-ext`（19.9KB）、`-400-italic`（23.7KB）、`-400-italic-ext`（20.3KB）
  - `manrope-var.woff2`（24.5KB）、`manrope-var-ext.woff2`（15.2KB）
- 声明位置：`src/styles/fonts.css` 尾部（由 `build_font.py` 一并生成，勿手改）；`build_site.py` 自动给 `../fonts/*.woff2` 加哈希查询串。只在页面实际用到相应 `font-family` 时才下载。

### 3.3 字号与排版令牌
- 流式字号：`--step--2`（~12px 辅助）…`--step-6`（clamp 最大 4.4rem 展示标题）。
- 字族：`--font-cjk`（正文）、`--font-serif`（标题/展示）、`--font-sans`（UI 元信息）、`--font-num`（数字等宽）、`--font-mono`（代码）。
- 工具类：`.eyebrow`（原站蓝大写小标）、`.num`（tabler-nums）、`.rule-hairline`（细线）、`.paper-grain`（极轻纸纹，默认不启用）。

## 4. 间距 / 圆角 / 阴影 / 层级

- 间距：`--space-1..9` = 4, 8, 12, 16, 22, 30, 44, 64, 92px；版心边距 `--edge: clamp(20px, 5.5vw, 150px)`；最大宽 `--maxw-wide: 1660px`，正文 `--maxw-text: 760px`；顶栏高 `--topbar-h: 64px`。
- 圆角：内容小圆角 `--radius-xs..md` = 2/4/6px；控件胶囊 `--radius-pill`；弹窗 `--radius-lg/xl` = 14/18px。
- 阴影：`--shadow-paper`、`--shadow-card`、`--shadow-pop`、`--shadow-hairline`（始终以细线与纸感为主，避免重投影）。
- 层级：`--z-base 0` / `--z-header 60` / `--z-dock 120` / `--z-panel 190` / `--z-overlay 250` / `--z-toast 400`。旧组件自身 z-index 待各批迁移时对齐。

## 5. 动效规范

- 时长：`--dur-fast 180ms` / `--dur-mid 300ms` / `--dur-slow 480ms`；缓动 `--ease cubic-bezier(.2,.8,.25,1)`、`--ease-soft`、`--ease-spring`；兼容别名 `--t-fast/--t-mid/--t-slow`。
- 统一原语（`motion.css`）：`ink-rise / ink-fade / ink-pop` 与 `@view-transition { navigation: auto; }`（仅在 `prefers-reduced-motion: no-preference` 下启用；已移除 3 个未引用 `.m-*-in` 类）。
- 首页低功耗萤火青粒子：`<canvas class="hero-fireflies" id="hero-fireflies">`（桌面 18 / 移动 10 颗，~30fps 节流，`visibilitychange` 与离屏 `IntersectionObserver` 暂停，`prefers-reduced-motion: reduce` 隐藏停用）。
- **气泡滑动硬规则**：任何切换类气泡（语言、视图、筛选、排序、tab、分段控件等）位移必须由动画帧驱动（读取真实位置并平滑过渡），不得用无动画硬吸/瞬间跳位；新写组件在响应式变化/resize/字体加载后重算气泡位置。
- 滚动入场：沿用 `[data-reveal]` 与 `.rise` 钩子，可替换实现但不得删除钩子；`prefers-reduced-motion: reduce` 下全部降级静态（不隐藏内容）。
- FLIP 重排用于排序/筛选/展开/网格↔时间轴切换；禁止对布局属性做长动画。

## 6. 图标系统

- 单一来源：`src/assets/img/icons.svg`（24×24，仅几何、不带填充/描边），由 `build_site.py` 的 `icon_sprite()` **内联注入每个页面 `<body>` 顶部**（`.icon-sprite` 隐藏）。
- 现有 26 个符号：`i-play / i-pause / i-prev / i-next / i-volume / i-mute / i-search / i-music / i-globe / i-chevron-down / i-arrow-down / i-arrow-right / i-external / i-check / i-power` + Batch 2 新增 `i-home / i-grid / i-menu / i-close / i-share` + Batch 3 新增 `i-arrow-left` + Batch 4 新增 `i-chevron-up`（Dock 展开）+ Batch 6 新增 `i-code / i-keyboard / i-book / i-type`（项目目录线性图标）。
- 引用：`<svg class="ic ic-fill|ic-line [thin|ic-sm]" viewBox="0 0 24 24" aria-hidden="true"><use href="#i-name"></use></svg>`。
  - `ic-fill`：实心图标（播放/暂停/音量/前后曲/播放 hover 提示），填充继承 `currentColor`，旧上下文 CSS（`.op-btn svg`、`.play-hint svg` 等）仍可覆盖；
  - `ic-line`：线稿（搜索/音乐/语言/箭头/勾选/外链/电源），默认描边 2，`thin` 为 1.8；
  - `app.js` 的 `icon(name)` 已改为返回 sprite 引用；模板与 JS 全站不再保留内联路径图标。
- 新增图标：只往 `icons.svg` 加 `<symbol id="i-xxx">`，几何保持 24×24 线稿/实心风格统一，不引入 emoji 图标。

## 7. Hero 自设素材（Batch 3 落地）

- 源：`D:\Wu\NetDisk Download\雪螢自设\终版.png`（2048×2048 白底、黑发蓝衣持梅花团扇立绘）与 `勾线.png`（2048×2048 线稿）；`草图.jpg` 不进站；全面审查修复后已移除仓库内未引用的 `assets-src/hero/` 与 `src/assets/hero-hd/`。
- **重要修正（Batch 3 + 审查修复）**：原 PNG 的 alpha 实际全为 255（白底不透明）；Batch 3 用边界泛洪去除外部白底，审查修复进一步精修了 11 处封闭背景白洞并做 1px 边缘羽化，同时在 `.hero-ed-figure` 添加底部柔和 `mask-image` 渐变；派生 5 档 RGBA WebP（`512`=50KB / `768`=94KB / `1024`=142KB / `1536`=240KB / `2048`=307KB）与深蓝线稿 `512/1024`。
- 用法：首页 `<img class="hero-ed-figure" srcset="...512w...2048w" sizes="(max-width:900px) 84vw, (max-width:1280px) 44vw, 560px" fetchpriority="high">`（唯一 eager 主图）；`hero-ed-line` 勾线为 `loading="lazy"` 装饰层，叠加 `#hero-fireflies` 低功耗萤火青粒子 Canvas 与纸面墨圈氛围。
- 构建优先级：`build_site.py` 只给**非懒加载且非 `aria-hidden`** 的前几张 `<img>` 补 `fetchpriority="high"`，装饰/懒加载图不抢首屏带宽。

## 8. 样式模块与构建管线

- 源目录 `src/styles/`：
  - `fonts.css`（自动生成：霞鹜文楷三层 + 拉丁字体）
  - `tokens.css`（设计令牌 + 旧版兼容令牌）
  - `base.css`（重置/表单继承/冷白底/选区/焦点/滚动条/淡蓝纹理与图标工具）
  - `legacy.css`（迁移期桥接，现 532 行：Batch 9 清 `.page-head`/旧统计块，Batch 11 删除未引用旧 Hero/音频行/置顶/关于卡/排序动画，剩余为多页仍复用的旧基础组件）
  - `layout.css`、`components.css`、`pages-home.css`、`pages-media.css`、`pages-content.css`、`pages-data.css`、`overlays.css`、`player.css`、`motion.css`、`responsive.css`（新模块；原 `pages.css` 在 Batch 9 按页面拆为四模块）
- 合并顺序（`scripts/render/templates.py` 的 `STYLE_MODULES`）：
  `tokens → base → legacy → layout → components → pages-home → pages-media → pages-content → pages-data → overlays → player → motion → responsive`，随后前置 `fonts.css`，统一输出 `dist/assets/css/main.css`（dist 不再拷贝原始模块）；字体 URL 追加哈希查询串，HTML 引用 `main.css?v=<hash>`。
- 构建：`py -3 scripts/build_site.py`（薄入口 → `scripts/render/cli.py`，产出 `dist/`，32 HTML、718 文件 / 27.7MB，含本地 `segno` 派生 249 张二维码与 32 张 OG）；字体生成 `py -3 scripts/build_font.py [--report <json>]`（需 fontTools，找不到本地字体包时保留已有字体文件）；`build_assets.py` 仅处理封面与头像 WebP（已移除未引用的 `hero-hd` 派生）；JS 由 `src/scripts/app/*.js` 排序合并为单一 IIFE 输出 `dist/assets/js/app.js`。
- 首屏性能约束：preload 仅 `lxgw-wenkai-content.woff2`；拉丁字体已 `font-display: swap` 且按需加载；图片除首屏前几张外懒加载（既有构建逻辑保留）。

## 9. QA 命令（本地）

```bash
cd SYSite
py -3 scripts/qa/check_static.py      # 32 页 / i18n 四语键 / 本地引用 / 占位符
py -3 scripts/qa/check_fonts.py       # 三层 CJK + 拉丁字体声明/覆盖/首屏 preload
py -3 scripts/qa/screens.py --out "D:\项目上下文归档\2026-12-28 雪萤小驿\截图\batchN" --marker bN
py -3 scripts/qa/states.py --out "D:\项目上下文归档\2026-12-28 雪萤小驿\截图\batchN\states" --locales zh-CN,en --marker bN
py -3 scripts/qa/test_detect.py      # DETECT_SCRIPT 16 场景（需 node）
py -3 scripts/qa/shell_audit.py --out "D:\...\截图\batchN\viewports"  # 四语×5 宽度 + 交互/触控/持久化审计
py -3 scripts/qa/home_audit.py --out "D:\...\截图\batchN\home"   # 首页矩阵/Hero LCP/精选联动/Folio 全交互
py -3 scripts/qa/music_audit.py --out "D:\...\截图\batchN\music" # 音乐页矩阵/Dock/聆听室/歌词/筛选排序/失败降级/BGM 互斥/减动效
py -3 scripts/qa/videos_audit.py --out "D:\...\截图\batchN\videos" # 视频页矩阵/系列筛选/组合计数/空态/排序 FLIP/时间轴/弹窗焦点/iframe 卸载/移动 sheet
py -3 scripts/qa/content_audit.py --out "D:\...\截图\batchN\content" # 文集/项目矩阵 + snapshot 顺序核对 + 置顶加权 + 展开/移动端信息完整
py -3 scripts/qa/stats_about_audit.py --out "D:\...\截图\batchN\data" # 统计/关于矩阵 + snapshot 数字核对 + Top10 播放 + 关于原文逐字核对 + 移动端
py -3 scripts/qa/search_overlay_audit.py --out "D:\...\截图\batchN\overlay" # 搜索面板/搜索页 + 分享明信片(蓝印像素) + BGM 抽屉记忆 + OG 28 张
```

- `check_fonts.py` 结果：UI 文案 0 缺字；旧内容中 11 个字符（蒙古文 `ᠠᠢᠣᠨᠩᠬᠭᠮᠯᠲ` 与装饰符 `❃`）不在霞鹜文楷包内，按原设计回落系统字体，非本次新增 UI。
- 截图 QA 为全新浏览器上下文：默认先出现 BGM 进站询问；`screens.py` 会先记录静态 64 张（8 页×4 语×桌面/移动），`states.py` 再采集交互态（BGM 询问/播放器/分享卡/BGM 面板/视频弹窗/搜索）。

## 9.1 全局外壳规范（Batch 2 固化）

- **顶栏**：高 70px（移动 62px），半透明冷白底 `rgba(248,251,254,.86)` + 16px blur，滚动后加深并用细线分隔；wordmark = 原站蓝方印「雪」（34px，移动 28–30px）+ 本地化站名 + 小号 `雪螢ノ駅`（日文页显示 `XUEYING STATION`）；导航细字（13.5px，字距 .08em），当前项底部原站蓝 1.5px 短线（hover 半展）；右侧搜索 / BGM / 语言三个控件（桌面 38px 圆形/胶囊；≤900px 全部 44×44 触控）。
- **语言切换**：桌面下拉气泡卡片（222px，圆角 16px，`--shadow-pop`），内含四语链接 + 「自动」，右侧 `ZH-CN/ZH-TW/EN/JA/AUTO` 标签；高亮 `.lang-bubble` 按 `offsetTop/offsetHeight` 滑行（180/300ms，不受开合缩放影响），hover/focus 跟随、移出回到当前项；`aria-expanded` 同步；点击写入规范大小写 `sys-locale`（zh-TW 等）与 `sys-locale-pick=1`；「自动」清除两键并回根路径。移动端语言胶囊在抽屉内（`data-mlang` 共用同一逻辑）。
- **移动导航**：≤900px 隐藏桌面导航，固定底部 `mnav`（首页/视频/音乐/项目/更多，5 等分，高 56px ≥44px 触控），当前项原站蓝；「更多」打开底部抽屉 `#mdrawer`：文集/统计/关于/搜索编号链接 + 四语胶囊；打开锁滚动、焦点入内、Tab 循环、Esc/遮罩关闭并回焦；body 预留底部 56px+safe-area。
- **BGM 询问**：改为左下（移动在底栏上方 12px 边距）轻量气泡 `#ask-bgm`（430px 上限、圆角 16px、带音乐圆标与两按钮），不遮顶栏/导航，15 秒无操作自动收起（原逻辑不变）。
- **页脚**：三列编辑排版 `1.35fr / 1fr / .9fr`：① 蓝印 + 站名 + tagline + 版权（`© {year} ...`）；② 数据更新时间 + 数据源状态胶囊（` .pstat` 正常萤火青 / stale 金点）；③ 「分享本站」胶囊按钮（复制当前 URL + toast）+ 构建版本行。≤900px 2 列（品牌跨列），≤600px 单列堆叠。
- **公共**：`.skip-link` 首个 Tab 可聚焦（顶部 12px 深蓝胶囊，跳 `#main`）；`<main id="main" tabindex="-1">`；toast 深蓝胶囊（`--c-accent-deep`）；全局 `:focus-visible` 原站蓝环；全站旧 `--blue-*` 等兼容令牌已恢复原站蓝白数值，冷白底与淡蓝网格氛围由 `body::before` 统一。
- **HEAD/SEO（Batch 2 扩充）**：`meta theme-color=#f4f9fd`、`color-scheme=light`、`robots=index,follow`；`og:locale` 用 `zh_CN/zh_TW/en_US/ja_JP` 并输出 `og:locale:alternate`；hreflang 增加 `x-default`；新 favicon（原站蓝 `#2980b9` 圆 + 萤火青 `#3fb6a8` 点）；保留 canonical / OG / Twitter / preload Content 字体 / `main.css?v=<hash>`。
- **新增四语 i18n 键（7 个 × 4 语，`scripts/qa/check_static.py` 校验一致）**：`nav.more`、`a11y.skip`、`a11y.menu`、`a11y.close`、`footer.copyright`、`footer.share`、`footer.copied`。

## 9.2 首页编辑式布局（Batch 3 固化）

- 作用域：`body.home-page`（`pages.css`），只影响首页；首页 `.wrap` 最大宽 1280px、边距 `clamp(12px, 4vw, 56px)`，与顶栏/页脚对齐。
- **Hero**：双栏 `1.06fr / .94fr`；左：`雪螢ノ駅 · VOL. 2026` eyebrow + 原站蓝短线、大号 WenKai 标题（clamp 最大 4.7rem）、`site.tagline`（Cormorant italic 优先，CJK 回落文楷）、简介、三枚胶囊 CTA（Bilibili 主按钮 / 网易云 / GitHub，真实外链）；右：透明立绘 + 深蓝勾线 + 原站蓝竖印「雪螢」+ 竖排年份 + 淡蓝墨圈/萤火氛围；≤1000px 单栏，立绘 340–420px 宽居中。首屏入场 `homeEnter/homeArtEnter`，减动效关闭。
- **数字带**：Hero 下方独立细线带，5 项（粉丝 / 视频投稿 / 歌曲 / 项目 / 总播放，总播放取视频 `stats.play` 合计同统计页），最小元信息 `hero.note` 在带内底部；非简历卡。
- **目录 Choices**：3 行（音乐 → music 页 / 视频 → videos 页 / GitHub 外链，GitHub 缺失时回落 Bilibili），每行编号 `01—03`（Cormorant 原站蓝）、标题 + 简介 + 数量 + 圆形箭头；hover 底色微移、箭头反色。
- **精选 Featured**：`repeat(2, minmax(0,1fr))` 双栏（桌面左右、窄屏纵向），6 列顺序按「视频 / 音乐 / 吴语视频 / 吴语音乐 / 多语言 / 项目」重组；两列吴语合集 `is-wuyue` 用浅蓝底 `rgba(227,238,248,.55)` + 原站蓝顶边 + 蓝印「吳」区分（不用红色）；保留全部 `data-top3`、排序刷新、下拉展开 `data-pull-btn`、`mini-list.scroll`；`max_h = 3*68 + 2*10 + 2` 与 68px 卡片一致；项目栏为竖排小卡 `.mini-plain`。
- **Folio**：`#folio[data-folio]`，三则（首个视频 / 首首音乐 / 首个吴语作品，去重）；左侧 16:10 封面舞台（active 透明度/缩放过渡 + 缓慢 1.035 推近），右侧编号 `01 / 03`、大标题、meta、`prev / 01 02 03 胶囊 / next`；`.folio-pill` 按 `offsetLeft/offsetWidth` 滑行；支持点击/Tab/←→ 键（Tab 上左右切并移焦）、触摸水平滑动 >42px、点击当前封面复用全局 `[data-play]` 打开播放器；6s 自动轮播，hover/focus 暂停、弹窗打开跳过、`prefers-reduced-motion` 不启动且过渡关闭。
- **首页区块**：`#videos`(01) / `#music`(02) / `#projects`(03) / `#articles`(04) 章节头（Cormorant 大号原站蓝编号 + WenKai 标题 + 细线）；保留全部 `data-reveal`、`data-sortable`、`data-filterable`、`[data-more-btn]`、`.post[data-reveal]` 逻辑；卡片小圆角 5px 白面、原站蓝激活排序/筛选胶囊；项目改双列目录行（标题/描述/语言★日期/钉选章）；文集改双列编号目录（隐藏重复默认封面，用 `counter` 显示 01—04）+ 文章单列行式。
- **新增四语 i18n 键（7 × 4，共 186 键）**：`home.artAlt`、`home.choices`、`home.choicesSub`、`home.choice.ghDesc`、`home.folio`、`home.folio.prev`、`home.folio.next`。
- **QA**：`scripts/qa/home_audit.py`（四语×320/390/768/1024/1440 Hero/溢出/LCP 96KB、精选展开/排序联动/筛选/更多 12→24、Folio 按钮/Tab/键盘/触摸/弹窗/自动/减动效）。

## 9.3 音乐页与播放体系（Batch 4 固化）

- **作用域**：`body.music-page`（`pages.css`），音乐页不再走通用 `page_head`，由 `music_body()` 自带头部与两栏。
- **两栏布局**：`.music-layout` = `minmax(300px,360px) / 1fr`（最大宽 1280px）。左栏 `.music-now`（sticky `top: header-h + 22px`，≤1000px 变静态横排卡）：唱片衬底 + 86% 大封面按钮、`NOW PLAYING`、当前曲目标题/专辑/平台、状态点 + 进度细线、事实行（曲目数 / 小时 / 专辑数）。右栏 `.music-main`：`DISCOGRAPHY` + 年份跨期、大标题 `h1`、简介、`播放全部` 主按钮 + 动态计数 `n / 43 首歌曲`、工具条、列表行。
- **筛选 / 排序 / 视图气泡化**：年份与专辑筛选各自**单行横向滚动**（隐藏滚动条，不再多行胶囊海）；目录/排序/视图（列表 / 按年）分段切换 + 所有 `.filter-row[data-filter]` 与 `.seg` 由 `app.js bindBubbleRows()` 插入 `.bubble-pill`，按 `.on` 按钮的 `offsetLeft/Top/Width/Height` 滑行（resize 与 fonts.ready 后重算）；原有 `bindFilters / bindSort / bindViewSwitch / applyView` 全部保留，`applyView` 追加更新 `[data-count-for]` 计数；排序方向与 `.year-mark` 时间轴样式沿用。
- **列表行 `.track-row`**：编号 / 52px 封面 / 标题（最多两行）/ 专辑（`card-sub`）/ 时长 / 外链；保留全部 `[data-play]` 载荷、`data-song`、`data-f-year/album`、`data-heat/ts`、`.card-cover img` 与 `.card-sub` 钩子。当前曲目 `.is-current`：原站蓝左标 + 浅蓝底 + 编号切换为三柱均衡器（播放中 `.is-playing` 才跳动）；键盘 Enter/Space 走 [data-play] 委托（外链 Enter 正常开新页）。
- **底部 Dock `#dock`**（`player.css`）：固定底部居中（`--z-dock 130`，移动端抬到底栏上方 64px+safe-area），从下方滑入/收起（480ms）。桌面单行：信息（`#dk-open`，封面+标题+副标+chevron-up）/ 播控（`#dk-prev/#dk-toggle/#dk-next` + 关闭 `#dk-close`）/ 进度（`#dk-cur/#dk-seek/#dk-dur`）/ 译文（`#dk-tr` 字音、`#dk-tt` 翻译歌词）/ 音质（`#dk-q`）/ 音量（`#dk-vol/#dk-volbar`）。≤1060px 两行；≤700px 两行紧凑（信息+播控+关闭 / 进度），次要控件收进聆听室；`body.has-dock` 预留底部空间。
- **全屏聆听室 `#room`**（`--z-overlay 205`，打开锁 body 滚动并 `bringToFront`，同时隐藏 Dock）：深蓝玻璃（延续原站播放器 `#0b1f2e`）+ 封面模糊氛围（`#op-bg` + 渐变`.op-scrim`）；左栏黑胶（`room-disc` 播放时 26s 旋转，减动效停用）+ 88% 大封面 `#op-art` + 标题/副标 + `#room-foot`（原平台 / 分享 `#room-share` / 加入 BGM `#room-bgm-add`）；右栏居中歌词 `#lyr-box/#lyr-clip/#lyr-track`（**已替换旧左下歌曲浮层 + 右侧歌词浮层**）、`#op-tr/#op-tt/#op-q`、进度 `#op-seek`、播控 `#op-prev/#op-toggle/#op-next` + 音量 `#op-vol/#op-volbar`；`#room-close` 关闭聆听室（播放继续，Dock 回来），Esc 同样关闭并回焦。
- **播放器状态机（`app.js`）**：单个 `[data-play]` 委托；音频不再进 `#modal`，由 `startStation()` 接管：`ensureAudio()` 常驻一个 `<audio>` → `previewStationItem()` 立即回显标题/封面 → 首次 `loadAudioData()` → `load()` 完整装载歌词/候选源/音质 → `play()`；视频仍走 `openModal/renderVideoOrEmbed/closeModal`（`#modal` 仅视频）。`srcCandidates` 解析直链中的 UTC 签发时间 `signedFresh()`：仅新鲜直链优先，过期直链排到稳定入口之后，避免先撞一串 403 才出声。失败态 `showPlayerProblem()` 同时在聆听室（`.op-fallback-note`）与 Dock（`#dk-problem`）显示原因 + 重试 + 官方播放器；官方 iframe 仅用户主动点时追加在聆听室（`#op .op-embed`）。
- **歌词/译文/音质/本地存储**：`parseLrc` 三格式、`mergeTrans`、`splitInlineTranslation` 原样保留；同步行按 `--lyr-line/--lyr-mid` 轮转并在打开聆听室/resize 后重算居中；点行跳转；无时间戳整段显示不跳转。`sys-lyrics-tr`（字音）与 `sys-lyrics-tt`（翻译歌词）保持原键；音质档位 `lossless/320/192/128` 双端同步（`fillQualityBars/paintQ/setQuality`）。
- **层级 / 互斥 / 可达性**：`bringToFront SEL` 更新为 `#dock,#room,.op-bubble,#lang-menu,#lang-btn,.lang-btn,#bgm-panel,#modal,#share-modal`；音频起播 `pauseBgmForStation()`，`stopStation()` 关闭 Dock（或打开视频弹窗）时恢复 BGM；`bgmPlayAt` 在 Dock 打开时让位；`tryAutoStart` 的解锁手势排除 `#dock/#room`。所有按钮补 `aria-label/title`；进度与音量 `role=slider tabindex=0 aria-valuenow` 支持 ←→↑↓/Home/End（±5%）；聆听室 Tab 焦点循环、Esc 关闭、焦点归还；Dock/聆听室过渡与黑胶旋转在 `prefers-reduced-motion` 下停用。
- **新增四语 i18n 键（18 × 4，共 204 键）**：`music.nowPlaying / playAll / openRoom / room / list / byYear / idle / playing / paused`、`player.label / prev / next / close / volume / mute / unmute / seek / volumeSlider`。
- **QA**：新增 `scripts/qa/music_audit.py`（四语×5 宽度矩阵、筛选/计数/气泡滑行/排序/按年视图、Dock 播控/音量/译文/键盘进度、歌词跟随/点击跳转、音质同步、分享层级、加入 BGM、焦点循环/Esc/停止复位、移动端两行 Dock+关闭可见+聆听室、横屏、失败降级、BGM 互斥、减动效）。`home_audit` Folio 在音频幻灯片上改验 Dock；`states.py` 更新为 Dock + 聆听室流程。

## 9.4 视频页与视频弹窗（Batch 5 固化）

- **作用域**：`body.videos-page`（`pages.css`）；视频页跳过通用 `page_head`，由 `videos_body()` 自带面包屑与页头。
- **页头**：`VIDEO ARCHIVE` + 年份跨期 `2021 — 2026`、WenKai 大标题 `h1`、tagline（`section.videos.sub`）、事实行（101 支视频 / 358.9万 总播放 / 7.8 小时 / 2 合集）。
- **系列合集 spotlight `.series-spotlight`**：取快照 `collections` 中被视频引用的系列（`吴越春秋` 26、`日月长明` 2）；卡片 `.series-card[data-series-filter]` = 16:9 封面 + 数量徽标 + `SERIES 01` + 本地化标题 + 描述 + 「只看该系列 →」；点击模拟对应合集 chip 点击（联动 `.chip-btn.on`、`aria-pressed`、气泡与计数）并滚到列表；手动点合集筛选 chip 时同步高亮。匹配用 `titleSrc || title` 以兼容翻译后的合集标题。
- **工具条**：年份/合集筛选**单行横向滚动**（隐藏滚动条，`filter-label` nowrap 自适应）；排序 `sortbar("videos")` + 视图 `view_switch()`（网格 / 时间轴）+ 计数 `#videos-count[data-count-for="videos"]` 实时 `n / 101 支视频`；`.bubble-pill` 滑行覆盖全部 `.seg` 与 `.filter-row`。**时间轴按年连续分组**：切到时间轴时若排序不是「投稿时间」，`bindViewSwitch` 自动点选时间排序（`.seg` 气泡同步），避免热度序下年份来回跳。
- **卡片 `.vcard`**（`video_card()`）：16:9 封面 + 左上 Cormorant 序号 `.vcard-no`、右上 `.vcard-badges`（`.vcard-pin` 置顶徽标 + `.vcard-coll` 合集标签，支持 0/1/多枚不溢出）、右下时长 `.dur`、hover/focus 播放圆环；body = 两行标题（WenKai 14px/500）+ meta（播放图标 + 播放量 + 日期）；细蓝边、5–6px 小圆角、白面；悬停抬升 + 原站蓝边 + 卡影；保留 `.card-cover img`、全部 `[data-play]`、`data-kind="video"`、`data-song` 无、`data-f-year/coll`、`data-heat/ts`、`data-embed/source/source-label/platform/qr/qrm`。网格 `auto-fill minmax(252px,1fr)`；≤600px 两列、≤360px 单列。
- **展开/空态**：保留 `data-reveal="24"` + `[data-more-btn]`（24→36→…）、`[data-empty-for="videos"]`；`applyView` 计数、空态与更多按钮禁用逻辑不变。
- **排序 FLIP**：`bindSort().resort()` 重排前记录可见卡片 `getBoundingClientRect`，重排 + `applyView` 后用反向 `translate` 起始、rAF 过渡 `transform .38s` 归位（减动效跳过），取代旧 `sortFade` 网格动画。
- **视频弹窗**（`overlays.css` + `app.js`，`#modal` 仅视频）：遮罩深蓝墨色 `rgba(8,24,38,.56)` + `blur(9px)`；纸白详情 sheet `.modal`（最大 940px、圆角 20px、顶部原站蓝→萤火青 3px 细线、`--shadow-pop` 级投影）；header = `VIDEO · 平台` eyebrow + `#m-title` + `#m-meta` + 44px 圆形 `#i-close` 关闭按钮（四语 `aria-label`）；`#m-stage` 为深墨 16:9 `.vstage`（模糊封面 `.vstage-poster` 预案 + 旋转装载指示 `.vstage-load`，iframe `load` 后加 `.is-ready` 隐藏指示）；官方 iframe `tabindex="-1"`，参数由 `data-embed` 保留（`hideCoverInfo=1&danmaku=0&high_quality=1&autoplay=0&muted=0&as_wide=1` + `cid`），点击打开 60ms 后懒挂载、关闭（×/Esc/遮罩）**立即清空 `#m-stage`/`#m-foot` 卸载 iframe** 并恢复 BGM、背景滚动与焦点；`#m-foot` 复用 `buildFoot(item,"modal")`（原平台外链 `pill-link primary`、平台 `mnote`、`#btn-share` 分享卡，分享窗层级高于弹窗）。打开后焦点入 `.modal-close`，`trapFocus()` 显式循环关闭 → 外链 → 分享；无 embed 时显示 `player.noEmbed` 提示。
- **移动端**：≤640px 弹窗变为底部详情 sheet（全宽、上圆角 20px、顶部拖拽条、`max-height 94vh` 可滚动、底栏含 safe-area），关闭按钮 40px；四语布局一致；横屏矮屏居中滚动，关闭按钮始终在视口内。
- **i18n**：Batch 5 新增 4 键（共 208 键，四语一致）：`videos.series`、`videos.seriesFilter`、`videos.seriesHint`、`videos.pinned`。
- **QA**：新增 `scripts/qa/videos_audit.py`（四语×5 宽度矩阵、系列联动、组合计数 `2023+吴越春秋=10`、空态 `2021+日月长明=0`、展开 24→36、排序+方向、时间轴自动时间排序与唯一年份标记、模拟 3 枚置顶徽标、弹窗 iframe 参数/焦点循环/分享层级/×/Esc/遮罩卸载与回焦、noEmbed、移动 sheet、横屏）。

## 9.5 文集页与项目页（Batch 6 固化）

- **作用域**：`body.articles-page` / `body.projects-page`（`pages.css`）；两页均跳过通用 `page_head`，由 `articles_body()` / `projects_body()` 自带面包屑与页头。
- **文集页 `articles_body()`**：
  - 页头：`JOURNAL` + 年份跨期 `2021 — 2026`、WenKai 大标题、`section.articles.sub`、事实行（65 篇文章 / 9.6万 字 / 2.4万 阅读 / 4 个文集）。
  - 文集栏目 `#articles`（对应 `articleLists` 4 个）：`.journal-grid` 4 列（≤1000 两列、≤600 单列横排卡）；`.jcard` = 16:9 封面 + 左上 `VOL. 01` + 右上「文集」+ 标题 + 篇数/字数/阅读 + 「阅读全文 →」；全部外链 `_blank noopener noreferrer`。
  - 全部文章 `#posts .writings-block`：`.post-list[data-reveal="24"]` + `more_button(24, 65)`；`article_row()` 生成 **杂志目录行 `.post-row`**：Cormorant 编号 `.post-no` / 日期 `.post-date`（年 + 月日）/ 栏目 kicker + 标题 `.post-title` + 摘要 `.post-excerpt`（`brief()` 折叠空白截 112 字，CSS 两行 clamp）+ 字数·阅读·点赞 `.post-meta` / 16:9 封面 `.post-cover`（184px）/ 圆形箭头 `.post-arrow`；hover 白底 + 蓝字 + 箭头实心蓝；≤760px 改为单列卡（编号/日期/箭头 → 16:9 封面 → 标题摘要），链接为原生 `<a>`。
- **项目页 `projects_body()`**：
  - 页头：`OPEN SOURCE` + `GitHub`、标题、`section.projects.sub`、事实行（38 个项目 / 6 精选 / 28 星标 / 13 语言）。
  - **精选项目 `PINNED`**（`.pinned-block .prow-list.is-pinned-list`）：取 `fixed_project_items()`，按 GitHub `pinOrder` 升序（0→5）；2 列加权行 `.prow.prow-feature`（浅蓝渐变卡、左 3px 原站蓝标、14px 圆角、Cormorant 30px 编号、蓝底白图标 50px、17px 蓝字名称 + 「精选」徽标、最多 3 行描述、语言/★/日期）；≤1000px 单列。
  - **全部项目 `REPOSITORIES`**（`.all-block .prow-list`）：沿用 `data()["projects"]` 按最近更新倒序的 38 行（含精选项目，带「精选」徽标与蓝色图标提示），目录顺序不变；`project_row()` 行 = 编号 / 44px 线性图标盒（`project_icon()` 依用途选 `i-keyboard / i-book / i-type / i-globe / i-code`）/ 名称 + 描述（不截断）/ 语言点 + ★ Star + 日期 / 圆形外链 `i-external`；整行是 `<a target="_blank" rel="noopener noreferrer">`，无嵌套链接；≤600px 收紧列宽与字号，语言/Star/日期全部保留可见。
  - **修掉旧偏差**：`fixed_project_items()` 原 `pinOrder or 999` 把 `pinOrder=0`（wugniu_suwu）误排到最后；改为 `None` 判空后首页精选项目与项目页精选均按 0→5 顺序。
- **i18n**：Batch 6 新增 7 键（共 215 键，四语一致）：`projects.pinned / languages / stars / link`、`articles.read / columns / all`；英文 `articles.columns` 取 `Columns` 避免与页面标题 `Collections` 重复。
- **QA**：新增 `scripts/qa/content_audit.py`（四语×5 宽度两页矩阵、snapshot 逐项核对标题/链接/顺序、栏目卡数量、展开 24→36、外链 target/rel、无嵌套 a、精选加权与 pinOrder、首页精选项目顺序同步、移动端信息完整与单列）；`screens.py` 补齐外部 CDN 网络噪声过滤。

## 9.6 统计页与关于页（Batch 7 固化）

- **作用域**：`body.stats-page` / `body.about-page`（`pages.css`）；两页跳过通用 `page_head`，由 `stats_body()` / `about_body()` 自带面包屑与页头。无新增 i18n 键（仍 215 键）、无新增图标（仍 26 symbol）、无新增字体子集变化。
- **统计页 `stats_body()`**：
  - 页头：`DATA` + 年份跨期 `2021 — 2026`、大标题「数据统计」、`stats.sub`。
  - 概览 `.stats-grid` 3×3 九宫格（桌面与移动均 3 列）：视频 101 / 歌曲 43 / 文章 65 / 文集 4 / 项目 38 / 总播放 358.9万 / 总评论 248 / 小时 10 / 跨年 6；每格 Cormorant 序号 `.stat-idx` + 大数字 `.stat-big`（Manrope/Cormorant）+ 标签；原 8 项数据全保留并补入文章数；下方 `stats.note`。
  - 年度发布趋势：按年**堆叠条**（视频 `--c-accent`、歌曲 `--c-firefly`、文章 `--blue-400`，**不用朱红/暖色**），宽度相对峰值年，行带 `data-year/data-total/data-video/data-song/data-post`，分段类 `.cseg`（避开旧 `.seg` 分段控件样式）；图例用 `nav.videos/music/articles`。
  - 平台分布：沿用原统计口径（全部条目除专辑元数据）→ 哔哩哔哩 166 / 网易云音乐 43 / GitHub 38；条色 `plat-bili` 原站蓝、`plat-netease` 萤火青、`plat-github` 深蓝 `#1a5276`；标签 nowrap（列宽 84px / 移动 72px）。
  - Top10 排行：沿用 `mini()`（保留 `[data-play]`/`data-kind`/`data-song` 钩子），重排为 `.stats-rank` 行（54px 封面、Cormorant 蓝色序号、两行标题、meta）；视频与歌曲各 10 条；点击仍走原视频弹窗 / 音频 Dock。
- **关于页 `about_body()`**：
  - 陈述式首屏 `.about-hero`：`ABOUT` + `site.tagline`、`h1` 「关于」、原 `about.body || bilibili.bio` **逐字**以大字 `.about-statement`（clamp 1.15–1.62rem / 行高 1.9）呈现、`site.desc` 副句；右侧 `.about-sign` 蓝印 `.about-seal`（`雪螢` 竖排，原站蓝渐变 + 白色内线）、署名 `雪螢SiqYin`、三个平台 handle（`UID 88266659 · SiqYin · 网易音乐人 56102929`）；≤760px 署名改横排。
  - 平台主页 `.plat-list`：3 行 `.plat-row`（编号 / 本地头像 `avatarLocal` / 平台名 + handle / 右对齐指标（4,005 哔哩哔哩粉丝 · 43 首歌曲 · 38 个项目）/ 圆形外链），链接保留原 `profiles.*.url`、`target=_blank rel="noopener noreferrer"`；hover 抬升 + 蓝边 + 箭头蓝底。
  - 数据概览 `.about-stats`：5 项原数据（101 支视频 / 4 个文集 / 65 篇文章 / 43 首歌曲 / 38 个项目），细线大数字带；下方 `hero.note`；≤600px 两列 + 末项跨列。
- **QA**：新增 `scripts/qa/stats_about_audit.py`（四语×5 宽度矩阵、九格/年度堆叠/平台/Top10 与 `snapshot.json` 计算逐项核对、Top10 视频弹窗与音频 Dock 播放+关闭卸载、关于 bio/站名/seal/平台链接/handle/指标/概览逐字核对、头像加载、hover、移动端 3 列概览与平台/概览可见性）。

## 9.7 搜索命令面板 / 独立搜索页 / 分享明信片 / BGM 抽屉 / OG（Batch 8 固化）

- **搜索命令面板 `#search-pop`**（`overlays.css` + `app.js`，`border-radius 18px` 纸白面板 + 蓝→青顶线）：
  - 触发：Header `#search-btn` 普通左键 → 打开面板（修饰键点击仍走独立页）；全局 `/`（非输入态且无弹层时）；`Ctrl/Cmd+K` 切换开/关。打开：`body.ov-lock`、`bringToFront`、焦点入 `#sp-input`、`refreshBubbles(.sp-types)`；关闭（Esc / 遮罩 `[data-sp-close]` / 关闭按钮）恢复焦点与滚动。
  - 结构：`.sp-head`（搜索图标 + `#sp-input` + `.sp-close`，隐藏原生 `::-webkit-search-cancel-button`）、`.sp-types.seg`（全部/视频/音乐/文集/项目，`data-sp-type`，复用 `.bubble-pill` 滑行）、`#sp-state`（hint/loading/empty/failed）、`#sp-results[role=listbox]`、`.sp-foot` 快捷键提示（↑↓ 上下选择 / Enter 回车打开 / Esc 关闭；不使用字体未覆盖的 `↵` 字符）。
  - 结果：固定分组顺序 video → audio → post → project；每组最多 5 条（选定类型时 12 条），组头显示类型与总数，超出附 `.sp-more`（`search.html?q=…&type=…` 查看全部）；命中词 `<em>` 高亮；类型排序：标题命中优先 → 热度降序。键盘 ↑↓/Home/End 移动 `.sp-hit.is-active`，Enter 打开当前项；点击/Enter 视频→`#modal`（延迟懒挂载 iframe）、音频→开放 `#dock`（`isAudioItem` 从 `embed` 的 `id=` 取 songId）、文集/项目→新标签打开原链接；点击后先关闭面板再打开内容。
  - 索引：`assets/search-index.<locale>.json` 首次打开按需 fetch（`SP.pending` 去重缓存）；失败时面板/搜索页均显示 `search.failed`。
- **独立搜索页 `body.search-page`**：跳过通用 `page_head`，自带页头 `SEARCH` + `/ · Ctrl K` 提示 + `h1` + `search.sub`；大胶囊 `.searchbox` + `#q`；`.search-filters` 单行横向滚动类型/年份气泡（`filter.type` + `filter.year`，`.bubble-pill` 滑行）；`#search-note` 显示 `search.count` / `search.failed` / `search.loading`；结果 `.sresults > .sres`：视频/音频为 `<article class="sres sres-play" data-play data-kind data-title data-meta data-embed data-source data-source-label data-platform>`（内部 `.sres-thumb.card-cover img` 供 `payloadOf` 取封面），文集/项目为 `<a target=_blank rel=noopener>`；支持 URL `?q=&type=&year=` 预填与组合筛选；最多 60 条（Sort: 标题命中 → 热度）；空态 `.sres-empty`。
- **分享明信片弹窗 `#share-modal`**（`overlays.css` 重做）：深蓝墨遮罩 + 纸白 `.sm-box`（圆角 20、`.sm-eyebrow` SHARE、`.sm-title`、圆形 `.sm-x`）；`.sm-shot` 包裹 1200×…画布图（视频 880×560、音频 640×980），`.sm-load` 转圈；`.sm-actions` = `#share-copy`（`share.copyLink` + 截断 URL，点击复制原链接）+ `#share-dl` 保存按钮。Canvas：浅蓝渐变底上叠**明信片纸面**（半透白圆角卡 + 蓝细边）与右上**蓝印**（原站蓝圆角印，白色内框 + `SYS_SEAL` 竖排「雪螢」，原朱红印章位置改蓝系）；共用 overlay 行为：`shareLastFocus` 入/出焦点、focus trap、Esc 优先仅关分享（视频弹窗保留）、遮罩关闭、`syncOvLock()`。
- **BGM 管理抽屉 `#bgm-panel` + `#bgm-dim`**（`overlays.css` 重做）：桌面右侧全高抽屉（390px、左侧蓝→青竖线、圆角 20px 左侧），≤600px 底部抽屉（顶部把手条、82vh、safe-area）；`.bgp-head`（BGM eyebrow、`#bgp-title`、圆形 `#bgm-close`）、`#bgp-hint`、`#bgm-list`（`.bgm-handle` 拖拽、`.bgm-name`、`.bgm-del`，`.on` 当前项）、`.bgp-bar`（`#bgm-now`、进度 `#bgm-seek`、`#bgm-prev/#bgm-toggle/#bgm-next/#bgm-mode/#bgm-off`）；遮罩点击、Esc、关闭按钮关闭并回焦 `#bgm-btn`、focus trap、`ov-lock`。`initBgm()` **尊重 `sys-bgm-list`**（含空数组；此前固定 5 首导致删除/加入不记忆，已修正），`sys-bgm-mode` / `sys-bgm-asked` 保持。
- **Overlay 统一**：`body.ov-lock { overflow:hidden }` 由 `syncOvLock()` 维护（分享/搜索面板/BGM 抽屉）；`trapFocus()` 选择器加入 `input/select/textarea` 并显式列表循环；Esc 优先级 share → search-pop → room → modal → bgm；`bringToFront SEL` 增 `#bgm-dim/#search-pop`；`tryAutoStart` 手势排除 `#search-pop/#bgm-dim`；`prefers-reduced-motion` 关闭新弹层过渡/动画。
- **OG 分享图（`scripts/build_og.py`，32 张 1200×630 JPEG，含 `search` 页）**：纸白卡片 + 左侧原站蓝书脊 + 左上蓝印「雪」与站名/网址 + 右上页面标签胶囊 + 大标题（按词边界换行 + 自动缩字号）+ 蓝色短横线 & 萤火青点 + 副标题最多两行 + 左下作者与 `page / code` + 右下虚线邮票框（蓝印「雪螢」+ POSTCARD + 本地化站标 + `No.`）；样式与「晴蓝 · 流泡」一致。
- **i18n**：Batch 8 新增 8 键（共 **223 键**，四语一致）：`search.loading / triggerHint / upDown / enter / esc / viewAll`、`filter.type`、`share.copyLink`。
- **可访问性与性能（Batch 11）**：文本令牌 `--c-ink-soft #46657e`、`--c-ink-faint #4c6d88`、`--c-accent/--blue-600 #2472a8`（全站 WCAG AA）；关闭态弹层 `inert + aria-hidden=true`；skip-link 用 transform；关键帧与过渡统一 transform/opacity（进度/气泡/加载条 scaleX）；Hero 512 派生；字体首屏取字排除 HTML/CSS/JS 注释（Content 2432 字/569KB）；新增 `scripts/qa/a11y_perf_audit.py`。
- **多端与安全区（Batch 10）**：`viewport-fit=cover`；左右安全区覆盖顶栏/底栏/页脚/移动抽屉/聆听室内容/BGM 面板/弹窗遮罩/搜索浮层/询问气泡/移动 Dock；≤600px 首页筛选行与音乐/视频工具条单行横向滚动；视频系列标题/描述与视频弹窗标题预留固定两行，统计标签/关于平台行在 320px 预留一致高度；触摸媒体查询下 `.pill-link/.folio-tab/.folio-arrow` ≥44px；新增 `scripts/qa/matrix_audit.py` 覆盖 4 语×8 宽度×8 页与组件/横屏/安全区，0 问题 0 一致性差异。
- **QA**：新增 `scripts/qa/search_overlay_audit.py`（四语×5 宽度搜索页矩阵、面板 `/`/Ctrl K/Header、分组/气泡/高亮/键盘 Enter 视频与音频、Esc 回焦、遮罩、空态/失败态、焦点循环；搜索页 URL 参数与组合计数对索引一致、视频/音频点播、外链；分享尺寸/蓝印像素扫描/复制/下载/Esc 最上层/遮罩/焦点；BGM 抽屉桌面右侧/移动底部、dim/锁/焦点/Esc/遮罩/模式/播放单删除记忆刷新保持/询问气泡；减动效；OG 28 张 1200×630）。

## 10. 迁移状态（随批更新）

| 批次 | 状态 | 内容 |
| --- | --- | --- |
| Batch 1 | ✅ | tokens/base 拆分、拉丁字体内嵌、图标 sprite、hero 白名单、字体 preload、motion 原语、本文件 |
| Batch 2 | ✅ | 全局外壳：纸底主题、顶栏/wordmark/导航底线、语言滑行气泡、BGM 底部气泡、移动底栏/抽屉、页脚三列、分享本站、skip-link/toast、HEAD 扩充、字体 v1.530 |
| Batch 3 | ✅ | 首页重做：自设透明立绘 Hero、数字带、目录三行、编辑式精选（吴语区分）、Folio 轮播、章节化区块、文集/项目目录行、首图优先级与懒加载 |
| 配色修订 | ✅ | 同日按用户反馈全面回归原站/吴语两站蓝白配色：冷白底 `#f4f9fd`、原站蓝 `#2980b9/#1d6fa5/#1a5276`、萤火青少量；移除暖黄纸底与朱红（含 hero 线稿改深蓝 alpha）。详见 `工作记录/2026-12-28-配色修订-回归原站蓝白.md` |
| Batch 4 | ✅ | 音乐页两栏目录（sticky 当前曲目 / 标题统计播放全部列表）、筛选排序气泡化与单行滚动；底部 Dock 播放器 + 全屏聆听室替换旧左右双浮层；歌词三格式/译文/音质/分享/加入 BGM/失败降级/键盘焦点/减动效；`music_audit.py` 37 项 0 问题 |
| Batch 5 | ✅ | 视频页编辑式页头 + 系列合集 spotlight 联动筛选 + 单行气泡筛选/排序/视图；16:9 序号/合集/置顶卡片重设计；排序 FLIP、时间轴自动时间排序；纸白详情 sheet + 深墨舞台视频弹窗（懒挂载/立即卸载/焦点循环/Focus Trap/分享/外链/移动 bottom sheet）；`videos_audit.py` 27 项 0 问题 |
| Batch 6 | ✅ | 文集页杂志目录（4 栏目卡 + 65 行：编号/日期/栏目/标题/摘要/封面/箭头，移动端单列）；项目页精选项目 2 列加权（pinOrder 0→5）+ 38 行目录（线性图标/名称/描述/语言·Star·日期/外链）；`content_audit.py` 12 项 0 问题 / 54 张 |
| Batch 7 | ✅ | 统计页：3×3 大数字概览 + 年度堆叠趋势（蓝阶/萤火青）+ 平台分布 + Top10（保留播放钩子）；关于页：陈述式首屏 + 蓝印署名 + 平台目录行（本地头像/handle/指标/外链）+ 数据概览；原文逐字保留；`stats_about_audit.py` 16 项 0 问题 / 55 张 |
| Batch 8 | ✅ | 搜索命令面板（`/`、Ctrl K、Header）+ 独立搜索页统一版式；分享明信片（纸卡 + 蓝印 + 二维码 + 复制）+ OG 28 张重绘；BGM 抽屉（桌面右抽屉/移动底部抽屉 + 记忆修正）；Dialog/Overlay 统一（ov-lock、焦点陷阱、Esc 优先级、遮罩）；`search_overlay_audit.py` 41 项 0 问题 / 36 张 |
| Batch 9 | ✅ 完成 | 工程拆分（render/*、app 5 片段、pages 四模块）、workflow v1.530、hero-hd 派生、校验脚本更新；9 套审计 0 问题 |
| Batch 10 | ✅ 完成 | 四语 × 多端专项：8 宽度矩阵 256 页态 0 问题、跨语言组件高度一致、横屏/触摸/安全区、11 项细节修复；`matrix_audit.py` 0 问题 / 256 张 |
| Batch 11 | ✅ 完成 | 可访问性/动效/性能：对比度 AA、inert/aria-hidden、动画只 transform/opacity、Content 569KB、Hero 512 派生、legacy 清理；`a11y_perf_audit.py` 0 问题 |
| Batch 12 | ✅ | 回归/文档/交接/`online_check`/rebase 合并 `main` `e9a4635`/部署 run `52487677649` success |
| 全面审查修复 | ✅ | 逐项修复 12 批审查发现的 34 项问题（P0×6/P1×11/P2×11/P3×6）：四语精选栏对等 6 列、排序保留属性、封面清理与隔离、BGM 模式与滑块、真译文开关显隐、全站 i18n 本地化、OG 32 张与按词换行、无障碍/焦点/搜索修复、萤火青粒子与 `@view-transition`、精修抠图、移除 `hero-hd`/`assets-src/hero`、`.gitattributes`、stats 英文平台名防裁切、QA 全量升级回归 0 问题 |

> 后续改动设计令牌或既有视觉约定时，必须同步更新本文件与归档 `D:\项目上下文归档\2026-12-28 雪萤小驿\`。
