/* 层级契约检查（Batch 9 更新：去 WorkBuddy 旧路径 / jsdom 依赖）。
   直接读取当前仓库源码片段与构建产物，验证：
   1) app 源码里 bringToFront / pointerdown SEL 补丁 / 分享与 BGM 打开时置顶逻辑仍在；
   2) main.css 中弹窗 < 搜索 < 分享等基础层级关系；
   3) dist/assets/js/app.js 与合并结果一致（若已构建）。 */
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");

function read(p) {
  return fs.readFileSync(path.join(ROOT, p), "utf8").replace(/\r\n/g, "\n");
}
function must(name, ok) {
  console.log((ok ? "PASS" : "FAIL") + " - " + name);
  if (!ok) process.exitCode = 1;
}
function joinApp() {
  const dir = path.join(ROOT, "src", "scripts", "app");
  if (!fs.existsSync(dir)) return "";
  const parts = fs.readdirSync(dir).filter(f => f.endsWith(".js")).sort()
    .map(f => "/* ---- " + f + " ---- */\n" + read(path.join("src", "scripts", "app", f)).trimEnd());
  return '(function () {\n  "use strict";\n\n' + parts.join("\n\n") + "\n})();\n";
}
function block(css, selector, prop) {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const m = css.match(new RegExp(esc + "\\s*\\{([^}]*)\\}"));
  if (!m) return NaN;
  const p = m[1].match(new RegExp(prop + "\\s*:\\s*(\\d+)"));
  return p ? parseInt(p[1], 10) : NaN;
}

const src = joinApp();
must("app 源码包含 bringToFront 定义", /var zTop\s*=\s*\d+;[\s\S]*?function bringToFront\s*\(/.test(src));
must("保留 pointerdown 置顶补丁", /SEL\s*=\s*["'][^"']*share-modal/.test(src));
must("打开分享窗时调用 bringToFront", /var box = document\.getElementById\("share-modal"\)[\s\S]*?bringToFront\(box\)/.test(src));
must("BGM 面板打开时调用 bringToFront", /function openBgmDrawer\(\)[\s\S]*?bringToFront\(p\)/.test(src));
const zTop = src.match(/var zTop\s*=\s*(\d+);/);
must("zTop 高于基础遮罩层级 200", zTop && parseInt(zTop[1], 10) > 200);

const cssPath = path.join(ROOT, "dist", "assets", "css", "main.css");
if (fs.existsSync(cssPath)) {
  const css = fs.readFileSync(cssPath, "utf8");
  const zModal = block(css, ".modal-mask", "z-index");
  const zShare = block(css, ".share-modal", "z-index");
  const zBgm = block(css, ".bgm-panel", "z-index");
  must("构建 CSS：分享窗基础层级高于视频弹窗", zShare > zModal && zShare > 0);
  must("构建 CSS：BGM 抽屉基础层级低于分享窗", zBgm > 0 && zBgm < zShare);
  const out = read("dist/assets/js/app.js");
  must("构建产物 app.js 与源码片段合并一致", out === src);
} else {
  console.log("SKIP - dist 尚未构建，跳过 CSS/产物检查");
}
