#!/bin/sh
# 打包为 macOS 应用（dist/AutoMeasure.app），双击即可运行
set -e
cd "$(dirname "$0")"

echo "[1/3] 构建前端"
cd web
[ -d node_modules ] || npm install
npm run build
cd ..

echo "[2/3] 安装 Python 依赖"
python3 -m pip install -r requirements.txt pyinstaller

echo "[3/3] 打包 .app"
python3 -m PyInstaller --noconfirm --clean --windowed --name AutoMeasure \
  --icon assets/AppIcon.icns \
  --osx-bundle-identifier com.automeasure.desktop \
  --add-data "server/static:server/static" \
  --collect-data webview \
  --hidden-import uvicorn.logging \
  --hidden-import uvicorn.loops.auto \
  --hidden-import uvicorn.protocols.http.auto \
  --hidden-import uvicorn.protocols.websockets.auto \
  --hidden-import uvicorn.lifespan.on \
  run.py

echo
echo "完成：dist/AutoMeasure.app（可直接拖进「应用程序」文件夹）"
