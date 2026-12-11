@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/3] 构建前端
pushd web
if not exist node_modules (
  call npm install || goto :fail
)
call npm run build || goto :fail
popd

echo [2/3] 安装 Python 依赖
python -m pip install -r requirements.txt pyinstaller || goto :fail

echo [3/3] 打包单文件 exe
python -m PyInstaller --noconfirm --clean --onefile --windowed --name AutoMeasure ^
  --add-data "server\static;server\static" ^
  --hidden-import uvicorn.logging ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.websockets.auto ^
  --hidden-import uvicorn.lifespan.on ^
  run.py || goto :fail

echo.
echo 完成：dist\AutoMeasure.exe
pause
exit /b 0

:fail
echo.
echo 构建失败，请查看上方错误信息
pause
exit /b 1
