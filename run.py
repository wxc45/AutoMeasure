#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""桌面启动器：起本地服务 + 原生窗口（无 pywebview 时回退到默认浏览器）。"""

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn

from server.main import app


def free_port(start=8765):
    for port in range(start, start + 60):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("找不到可用端口")


def wait_ready(port, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.2)
    return False


def main():
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    if not wait_ready(port):
        print("服务启动失败")
        return 1

    try:
        import webview  # type: ignore
        window = webview.create_window(
            "AutoMeasure · 自动量测流程助手",
            url,
            width=1280,
            height=860,
            min_size=(1024, 700),
            background_color="#F5F6F8",
        )
        webview.start()
    except Exception:
        webbrowser.open(url)
        print(f"AutoMeasure 已启动：{url}")
        print("关闭此窗口即退出程序")
        try:
            while t.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
