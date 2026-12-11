#!/bin/sh
# 源码方式启动（macOS / Linux）
cd "$(dirname "$0")" || exit 1

if ! python3 -c "import fastapi, uvicorn, openpyxl" >/dev/null 2>&1; then
  echo "首次运行，安装 Python 依赖..."
  python3 -m pip install -r requirements.txt || exit 1
fi

if [ ! -f server/static/index.html ]; then
  if command -v npm >/dev/null 2>&1; then
    echo "首次运行，构建前端..."
    (cd web && npm install && npm run build) || exit 1
  else
    echo "缺少前端构建产物。请安装 Node.js 后执行："
    echo "  cd web && npm install && npm run build"
    exit 1
  fi
fi

exec python3 run.py
