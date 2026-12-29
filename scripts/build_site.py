#!/usr/bin/env python3
"""静态站点渲染入口（Batch 9 起实现拆分到 scripts/render/*）。

用法保持不变：
    python scripts/build_site.py [--serve] [--clean]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from render.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
