#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删除到系统回收站（跨平台）。

优先用 send2trash；未安装时回退到各平台原生命令。
"""

import os
import platform
import subprocess


def _to_trash_macos(path):
    script = 'tell application "Finder" to delete POSIX file "{}"'.format(path.replace('"', '\\"'))
    subprocess.run(["osascript", "-e", script], check=True, capture_output=True)


def _to_trash_linux(path):
    for cmd in (["gio", "trash", path], ["trash-put", path]):
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    raise RuntimeError("系统没有可用的回收站命令（gio / trash-put）")


def _to_trash_windows(path):
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_uint16),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    FO_DELETE, FOF_ALLOWUNDO, FOF_SILENT, FOF_NOCONFIRMATION = 3, 0x0040, 0x0004, 0x0010
    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = path + "\0\0"
    op.fFlags = FOF_ALLOWUNDO | FOF_SILENT | FOF_NOCONFIRMATION
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if res != 0:
        raise RuntimeError(f"移入回收站失败，错误码 {res}")


def to_trash(path):
    path = os.path.abspath(path)
    if not os.path.exists(path):
        return {"path": path, "ok": False, "error": "文件不存在"}
    try:
        from send2trash import send2trash  # type: ignore

        send2trash(path)
        return {"path": path, "ok": True}
    except ImportError:
        pass
    except Exception as e:  # noqa: BLE001
        return {"path": path, "ok": False, "error": str(e)}

    try:
        system = platform.system()
        if system == "Darwin":
            _to_trash_macos(path)
        elif system == "Windows":
            _to_trash_windows(path)
        else:
            _to_trash_linux(path)
        return {"path": path, "ok": True}
    except Exception as e:  # noqa: BLE001
        return {"path": path, "ok": False, "error": str(e)}


def to_trash_many(paths):
    results = [to_trash(p) for p in paths]
    ok = [r for r in results if r["ok"]]
    fail = [r for r in results if not r["ok"]]
    return {"deleted": len(ok), "failed": fail, "results": results}
