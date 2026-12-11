@echo off
chcp 65001 >nul
cd /d "%~dp0"

python -c "import fastapi, uvicorn, openpyxl" >nul 2>nul
if errorlevel 1 (
  echo 首次运行，安装 Python 依赖...
  python -m pip install -r requirements.txt
)

if not exist "server\static\index.html" (
  where npm >nul 2>nul
  if errorlevel 1 (
    echo 缺少前端构建产物。请安装 Node.js 后执行：
    echo   cd web ^&^& npm install ^&^& npm run build
    pause
    exit /b 1
  )
  echo 首次运行，构建前端...
  pushd web
  call npm install
  call npm run build
  popd
)

python run.py
pause
