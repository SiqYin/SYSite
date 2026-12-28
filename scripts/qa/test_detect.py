#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DETECT_SCRIPT 首访语言判断 16 场景回归（提取 dist/index.html 实际内联脚本，用 Node vm 沙箱执行）。

先运行 `python scripts/build_site.py`，再运行本脚本；需要本机 node（开发环境已有）。
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIST = os.path.join(ROOT, "dist")

SCENARIOS = [
    {"name": "handpick zh-CN stays root", "pick": "zh-CN", "locale": "en-US", "geo": "US", "want": None},
    {"name": "handpick zh-TW redirect", "pick": "zh-TW", "locale": "en-US", "geo": "US", "want": "/SYSite/zh-TW/"},
    {"name": "handpick en redirect", "pick": "en", "locale": "zh-CN", "geo": "JP", "want": "/SYSite/en/"},
    {"name": "handpick ja redirect", "pick": "ja", "locale": "zh-CN", "geo": "CN", "want": "/SYSite/ja/"},
    {"name": "no-pick locale ignored, geo wins", "locale": "ja-JP", "geo": "US", "tz": "Asia/Shanghai",
     "want": None, "storedLocale": "ja"},
    {"name": "geo CN -> root", "locale": "en-US", "geo": "CN", "tz": "Asia/Tokyo", "want": None},
    {"name": "geo TW -> zh-TW", "locale": "en-US", "geo": "TW", "tz": "Asia/Tokyo", "want": "/SYSite/zh-TW/"},
    {"name": "geo HK -> zh-TW", "locale": "en-US", "geo": "HK", "tz": "Asia/Tokyo", "want": "/SYSite/zh-TW/"},
    {"name": "geo JP -> ja", "locale": "en-US", "geo": "JP", "tz": "Asia/Shanghai", "want": "/SYSite/ja/"},
    {"name": "geo unmapped US + Tokyo tz -> ja", "locale": "en-US", "geo": "US", "tz": "Asia/Tokyo", "want": "/SYSite/ja/"},
    {"name": "geo US + Shanghai tz -> root", "locale": "en-US", "geo": "US", "tz": "Asia/Shanghai", "want": None},
    {"name": "geo fail + Taipei tz -> zh-TW", "locale": "en-US", "geo": "", "tz": "Asia/Taipei", "want": "/SYSite/zh-TW/"},
    {"name": "geo fail + unknown tz + zh-TW browser", "locale": "zh-TW", "geo": "", "tz": "Europe/London", "want": "/SYSite/zh-TW/"},
    {"name": "geo fail + unknown tz + ja browser", "locale": "ja-JP", "geo": "", "tz": "Europe/London", "want": "/SYSite/ja/"},
    {"name": "geo fail + unknown tz + en browser", "locale": "en-US", "geo": "", "tz": "Europe/London", "want": "/SYSite/en/"},
    {"name": "geo fail + unknown tz + ko browser -> en", "locale": "ko-KR", "geo": "", "tz": "Europe/London", "want": "/SYSite/en/"},
]

HARNESS = r"""
const vm = require('vm');
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const scenarios = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const script = src.match(/<script>(\(function\(\)\{[\s\S]*?\}\)\(\);)<\/script>/);
if (!script) { console.error('DETECT_SCRIPT not found'); process.exit(2); }
const code = script[1];
let fail = 0;
for (const sc of scenarios) {
  const store = {},
        sess = {};
  if (sc.pick) { store['sys-locale'] = sc.pick; store['sys-locale-pick'] = '1'; }
  if (sc.storedLocale) store['sys-locale'] = sc.storedLocale;
  if (sc.sessionGeo) sess['sys-geo'] = sc.sessionGeo;
  const ls = {
    getItem: k => (k in store ? store[k] : null),
    setItem: (k, v) => { store[k] = String(v); },
    removeItem: k => { delete store[k]; }
  };
  const ss = {
    getItem: k => (k in sess ? sess[k] : null),
    setItem: (k, v) => { sess[k] = String(v); },
    removeItem: k => { delete sess[k]; }
  };
  const loc = {
    pathname: '/SYSite/index.html', hash: '', replaced: null,
    replace(u) { this.replaced = u; }
  };
  class XHR {
    open(m, u) { this.url = u; }
    send() {
      // 模拟两个地理源：返回 sc.geo（空字符串＝网络失败）
      if (sc.geo) {
        this.responseText = JSON.stringify({ country: sc.geo });
        if (this.onload) this.onload();
      } else {
        if (this.onerror) this.onerror();
      }
    }
  }
  const RealDTF = Intl.DateTimeFormat;
  const IntlMock = {
    DateTimeFormat: function () {
      return { resolvedOptions: () => ({ timeZone: sc.tz || 'Europe/London' }) };
    }
  };
  const nav = { language: sc.locale, languages: [sc.locale] };
  const documentMock = { addEventListener() {} };
  vm.runInNewContext(code, {
    localStorage: ls, sessionStorage: ss, location: loc, navigator: nav,
    document: documentMock, Intl: IntlMock, XMLHttpRequest: XHR,
    setTimeout, clearTimeout, console, JSON, String, RegExp
  });
  const got = loc.replaced;
  const want = sc.want;
  // 若目标即 HERE，go() 不跳转（replaced 为 null）；比较时把根目录目标视为 null
  const ok = got === want;
  if (!ok) fail++;
  console.log((ok ? 'PASS ' : 'FAIL ') + sc.name + '  ->  ' + JSON.stringify(got) + '  want ' + JSON.stringify(want));
}
console.log('DETECT ' + (scenarios.length - fail) + '/' + scenarios.length + ' passed');
process.exit(fail ? 1 : 0);
"""


def main():
    idx = os.path.join(DIST, "index.html")
    if not os.path.exists(idx):
        sys.exit("请先运行 python scripts/build_site.py 生成 dist")
    html = io.open(idx, encoding="utf-8").read()
    if "var REGIONS=" not in html:
        sys.exit("dist/index.html 中未找到 DETECT_SCRIPT")
    node = shutil.which("node")
    if not node:
        print("SKIP：本机未安装 node，无法执行 DETECT_SCRIPT 场景测试")
        return 0
    tmp = tempfile.mkdtemp(prefix="sys_detect_")
    try:
        js = os.path.join(tmp, "harness.js")
        jsn = os.path.join(tmp, "scenarios.json")
        io.open(js, "w", encoding="utf-8").write(HARNESS)
        io.open(jsn, "w", encoding="utf-8").write(json.dumps(SCENARIOS, ensure_ascii=False))
        r = subprocess.run([node, js, idx, jsn], capture_output=True, text=True, encoding="utf-8")
        sys.stdout.write(r.stdout)
        if r.stderr:
            sys.stderr.write(r.stderr)
        return r.returncode
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
