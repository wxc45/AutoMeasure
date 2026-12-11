#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试任务管理：把 XML 里的 Sequence 与其关联文件聚合成一条任务。"""

import os
import time

from . import xml_edit


def _file_info(path, root):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return {
        "path": path,
        "name": os.path.basename(path),
        "dir": root,
        "size": st.st_size,
        "mtime": int(st.st_mtime),
    }


def _base_from_procedure(procedure):
    """flow_GPIO_Spectre_MEM_T.csv -> GPIO 前缀对应的基名。"""
    name = os.path.basename((procedure or "").strip())
    if name.lower().endswith(".csv"):
        name = name[:-4]
    if name.startswith("flow_"):
        name = name[5:]
    if name.startswith("GPIO_"):
        name = name[5:]
    return name


def list_tasks(xml_path, task_name="Running", dest_dir="", result_dir=""):
    info = xml_edit.inspect(xml_path, task_name)
    tasks = []
    for s in info["sequences"]:
        seq_name = (s.get("name") or "").strip()
        label = (s.get("label") or "").strip()
        procedure = (s.get("procedure") or "").strip()
        base = _base_from_procedure(procedure)

        files = []
        if dest_dir and procedure:
            for fn in (procedure, f"GPIO_{base}.json"):
                p = os.path.join(dest_dir, fn)
                fi = _file_info(p, dest_dir)
                if fi:
                    fi["role"] = "命令文件" if fn.lower().endswith(".csv") else "引脚定义"
                    files.append(fi)

        results = []
        if result_dir and os.path.isdir(result_dir) and seq_name:
            for fn in sorted(os.listdir(result_dir)):
                if not fn.lower().endswith(".csv"):
                    continue
                if fn.split(" ")[0].strip() != seq_name:
                    continue
                fi = _file_info(os.path.join(result_dir, fn), result_dir)
                if fi:
                    fi["role"] = "测试结果"
                    results.append(fi)
            results.sort(key=lambda x: x["mtime"], reverse=True)

        tasks.append({
            "name": seq_name,
            "label": label,
            "procedure": procedure,
            "base": base,
            "enable": (s.get("enable") or "").lower() == "true",
            "files": files,
            "results": results[:8],
            "result_count": len(results),
        })

    return {
        "xml_path": xml_path,
        "task_name": task_name,
        "task_found": info["task_found"],
        "tasks": tasks,
        "next_index": info["next_index"],
        "duplicate_indexes": info["duplicate_indexes"],
    }


def delete_task(xml_path, key, dest_dir="", result_dir="", with_files=False):
    """删除任务；with_files 时把命令文件与结果文件移入回收站。"""
    from . import trash

    targets = []
    if with_files:
        task = None
        for t in list_tasks(xml_path, dest_dir=dest_dir, result_dir=result_dir)["tasks"]:
            if key in (t["name"], t["label"]):
                task = t
                break
        if task:
            targets = [f["path"] for f in task["files"]]
            if result_dir and os.path.isdir(result_dir):
                for fn in os.listdir(result_dir):
                    if fn.lower().endswith(".csv") and fn.split(" ")[0].strip() == task["name"]:
                        targets.append(os.path.join(result_dir, fn))

    out = xml_edit.remove_sequence(xml_path, key, backup_root=None)
    trashed = trash.to_trash_many(targets) if targets else {"deleted": 0, "failed": [], "results": []}
    return {"xml": out, "files": trashed, "checked_at": int(time.time())}
