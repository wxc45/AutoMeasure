#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""工程任务定义 XML 的新增 / 更新。

只做文本级插入，保留原有注释、缩进与属性顺序，避免 ElementTree 重排整个文件。
"""

import os
import re
import shutil
import time
import xml.etree.ElementTree as ET

TASK_OPEN = re.compile(r"<Task\b([^>]*)>")
SEQ_BLOCK = re.compile(r"<Sequence\b[^>]*>.*?</Sequence>", re.S)
SEQ_OPEN = re.compile(r"<Sequence\b([^>]*)>")


def _attr(attrs, key):
    m = re.search(r'\b' + key + r'\s*=\s*"([^"]*)"', attrs or "")
    return m.group(1) if m else ""


def _find_task(text, task_name):
    for m in TASK_OPEN.finditer(text):
        if _attr(m.group(1), "name") == task_name:
            close = text.find("</Task>", m.end())
            if close == -1:
                raise ValueError(f'Task "{task_name}" 没有闭合标签')
            return m.start(), m.end(), close
    return None


def inspect(xml_path, task_name="Running"):
    if not os.path.exists(xml_path):
        raise FileNotFoundError(f"XML 不存在：{xml_path}")
    text = read_text(xml_path)
    span = _find_task(text, task_name)
    sequences = []
    if span:
        body = text[span[1]:span[2]]
        for m in SEQ_OPEN.finditer(body):
            attrs = m.group(1)
            block_start = m.start()
            block_end = body.find("</Sequence>", m.end())
            block = body[block_start:block_end + len("</Sequence>")] if block_end != -1 else ""
            proc = re.search(r"<Procedure>(.*?)</Procedure>", block, re.S)
            sequences.append({
                "name": _attr(attrs, "name"),
                "label": _attr(attrs, "label"),
                "enable": _attr(attrs, "enable"),
                "procedure": proc.group(1).strip() if proc else "",
            })
    indexes = []
    for s in sequences:
        m = re.fullmatch(r"dut(\d+)", s["name"] or "")
        if m:
            indexes.append(int(m.group(1)))
    dup = sorted({i for i in indexes if indexes.count(i) > 1})
    return {
        "task_found": bool(span),
        "task_name": task_name,
        "sequences": sequences,
        "sequence_count": len(sequences),
        "max_index": max(indexes) if indexes else 0,
        "next_index": (max(indexes) + 1) if indexes else 1,
        "duplicate_indexes": dup,
    }


def _config_defaults(text, span):
    ip, test = "169.254.1.32", "test234"
    if span:
        body = text[span[1]:span[2]]
        m = re.search(r'<Config key="ip">(.*?)</Config>', body)
        if m:
            ip = m.group(1).strip()
        m = re.search(r'<Config key="test">(.*?)</Config>', body)
        if m:
            test = m.group(1).strip()
    return ip, test


def _indent_of(body):
    m = re.search(r"\n([ \t]+)<Sequence", body)
    return m.group(1) if m else "\t\t"


def plan(xml_path, label, procedure, base="", task_name="Running", enable=False, mode="auto"):
    text = read_text(xml_path)
    span = _find_task(text, task_name)
    if not span:
        raise ValueError(f'未找到 name="{task_name}" 的 Task 节点')
    info = inspect(xml_path, task_name)
    body = text[span[1]:span[2]]
    indent = _indent_of(body)
    ip, test = _config_defaults(text, span)
    enable_str = "true" if enable else "false"

    existing = None
    for s in info["sequences"]:
        if (s["label"] or "").strip() == (label or "").strip():
            existing = s
            break

    action = "add"
    if existing and mode in ("auto", "update"):
        action = "update"
    elif existing and mode == "add":
        action = "add"

    if action == "update":
        old_block = None
        for m in SEQ_BLOCK.finditer(body):
            if _attr(SEQ_OPEN.match(m.group(0)).group(1), "label").strip() == label.strip():
                old_block = m.group(0)
                break
        new_block = old_block if old_block else ""
        if old_block:
            new_block = re.sub(
                r"<Procedure>.*?</Procedure>",
                f"<Procedure>{procedure}</Procedure>",
                old_block, count=1, flags=re.S,
            )
        index = None
    else:
        index = info["next_index"]
        lines = [
            f'{indent}<Sequence name="dut{index}" label="{label}" enable="{enable_str}" interval="0" loopRun="false">',
            f"{indent}\t<Procedure>{procedure}</Procedure>",
            f'{indent}\t<Config key="ip">{ip}</Config>',
            f'{indent}\t<Config key="test">{test}</Config>',
            f"{indent}</Sequence>",
        ]
        new_block = "\n".join(lines)

    return {
        "action": action,
        "index": index,
        "label": label,
        "procedure": procedure,
        "block": new_block,
        "indent": indent,
        "task_found": True,
        "sequence_count": info["sequence_count"],
        "duplicate_indexes": info["duplicate_indexes"],
        "warnings": (
            [f"XML 中 dut 索引重复：{info['duplicate_indexes']}，已按最大值 +1 编号"]
            if info["duplicate_indexes"] else []
        ),
        "base": base,
    }


def render_preview(text, p):
    """生成一段便于阅读的差异预览。"""
    return {
        "action": "新增" if p["action"] == "add" else "更新",
        "lines": p["block"].split("\n"),
        "index": p["index"],
    }


def _find_sequence_span(text, key):
    """按 label 或 name 定位 Sequence，返回 (含前导缩进的起点, 结束位置)。"""
    for m in SEQ_BLOCK.finditer(text):
        attrs = SEQ_OPEN.match(m.group(0)).group(1)
        if key in (_attr(attrs, "label").strip(), _attr(attrs, "name").strip()):
            start = m.start()
            nl = text.rfind("\n", 0, start)
            if nl != -1 and text[nl + 1:start].strip() == "":
                start = nl
            return start, m.end()
    return None


def _backup(path, backup_root):
    if not backup_root:
        return None
    os.makedirs(backup_root, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(backup_root, f"{os.path.basename(path)}.{stamp}.bak")
    shutil.copy2(path, dest)
    return dest


def set_enable(xml_path, key, enable=True, backup_root=None):
    """切换某个 Sequence 的 enable 属性。"""
    text = read_text(xml_path)
    span = _find_sequence_span(text, key)
    if not span:
        raise ValueError(f"未找到任务：{key}")
    start, end = span
    block = text[start:end]
    new_val = "true" if enable else "false"
    head_end = block.find(">")
    head = block[:head_end]
    if re.search(r'\benable\s*=\s*"[^"]*"', head):
        head = re.sub(r'\benable\s*=\s*"[^"]*"', f'enable="{new_val}"', head, count=1)
    else:
        head = head + f' enable="{new_val}"'
    new_text = text[:start] + head + block[head_end:] + text[end:]
    ET.fromstring(new_text.encode("utf-8"))
    backup = _backup(xml_path, backup_root)
    with open(xml_path, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    return {"ok": True, "backup": backup, "key": key, "enable": enable}


def remove_sequence(xml_path, key, backup_root=None):
    """从 XML 中删除某个 Sequence（返回被删掉的那段文本）。"""
    text = read_text(xml_path)
    span = _find_sequence_span(text, key)
    if not span:
        raise ValueError(f"未找到任务：{key}")
    start, end = span
    removed = text[start:end]
    new_text = text[:start] + text[end:]
    ET.fromstring(new_text.encode("utf-8"))
    backup = _backup(xml_path, backup_root)
    with open(xml_path, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    return {"ok": True, "backup": backup, "key": key, "removed": removed.strip()}


def apply(xml_path, p, backup_root=None):
    text = read_text(xml_path)
    span = _find_task(text, p.get("task_name") or "Running")
    if not span:
        raise ValueError("Task 节点不存在，无法写入")
    body = text[span[1]:span[2]]

    if p["action"] == "update":
        old_blocks = list(SEQ_BLOCK.finditer(body))
        target = None
        for m in old_blocks:
            if _attr(SEQ_OPEN.match(m.group(0)).group(1), "label").strip() == p["label"].strip():
                target = m
                break
        if target is None:
            raise ValueError("要更新的 Sequence 已不存在，请重新预览")
        new_body = body[:target.start()] + p["block"] + body[target.end():]
    else:
        insert_at = len(body.rstrip())
        tail = body[insert_at:]
        prefix = body[:insert_at]
        if not prefix.endswith("\n"):
            prefix += "\n"
        new_body = prefix + p["block"] + "\n" + tail.lstrip("\n")

    new_text = text[:span[1]] + new_body + text[span[2]:]
    ET.fromstring(new_text.encode("utf-8"))

    backup = None
    if backup_root:
        os.makedirs(backup_root, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup = os.path.join(backup_root, f"{os.path.basename(xml_path)}.{stamp}.bak")
        shutil.copy2(xml_path, backup)
    with open(xml_path, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    return {"written": True, "backup": backup, "path": xml_path}


def read_text(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return f.read()
