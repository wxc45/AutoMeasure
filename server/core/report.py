#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""报表 xlsx 解析。

识别规则（全部基于表头文本，不依赖固定行列号）：
1. 某行同时存在 "Pin" 单元格，且存在 >=2 个可识别的测量方向单元格 -> 表头行。
2. 表头行上一行的第一个非空文本 = 任务 label。
3. 表头行每个 "Pin" 单元格定义一个栏块；其左侧一列为命名列，右侧一列为 Signal 列。
4. 方向单元格按文本分类：含 Reverse -> 反向电压；含 Diode -> 正向电压；含 DCR/Resistance -> 电阻。
   同一方向的连续列（含合并单元格展开后）构成该方向的子列组。
5. 表头行下方第一处出现数字 pin 的行 = 第一个数据行（也可用固定偏移覆盖）。
"""

import os
import re

from .xlsxgrid import load_grids, norm_key

DIRECTIONS = {
    "fp": {"label": "Diode Check (V)", "unit": "V"},
    "rp": {"label": "Diode Reverse Check (V)", "unit": "V"},
    "dcr": {"label": "DCR (KΩ)", "unit": "KΩ"},
}
DIR_ORDER = ["fp", "rp", "dcr"]


def classify_direction(text: str):
    t = norm_key(text)
    if not t:
        return None
    if "reverse" in t or "反向" in t:
        return "rp"
    if "diode" in t or "forward" in t or "正向" in t or t.startswith("vf"):
        return "fp"
    if "dcr" in t or "resistance" in t or "电阻" in t:
        return "dcr"
    return None


def parse_pin_no(text: str):
    """'5' / 'P5' / '5.0' -> 5；其它返回 None。"""
    t = (text or "").strip()
    m = re.fullmatch(r"[PpNn]?\s*(\d{1,3})", t)
    if not m:
        return None
    return int(m.group(1))


def _is_header_row(g, r) -> bool:
    has_pin = False
    dirs = set()
    for c in range(1, g.max_col + 1):
        t = g.text(r, c)
        if not t:
            continue
        if norm_key(t) in ("pin", "pinno", "pinname", "pin脚", "管脚"):
            has_pin = True
        d = classify_direction(t)
        if d:
            dirs.add(d)
    return has_pin and len(dirs) >= 2


def _direction_runs(g, header_row, start_col, end_col):
    runs = []
    cur = None
    for c in range(start_col, end_col + 1):
        cls = classify_direction(g.text(header_row, c))
        if cls:
            if cur is not None and cur["key"] == cls:
                cur["end"] = c
            else:
                cur = {"key": cls, "start": c, "end": c}
                runs.append(cur)
        elif cur is not None:
            cur["end"] = c
    return runs


def _parse_table(g, header_row, offset=0):
    warnings = []
    label = g.first_text_in_row(header_row - 1) if header_row > 1 else ""

    pin_cols = [
        c for c in range(1, g.max_col + 1)
        if norm_key(g.text(header_row, c)) in ("pin", "pinno", "pinname", "pin脚", "管脚")
    ]
    if not pin_cols:
        return None

    blocks = []
    for i, p in enumerate(pin_cols):
        start_col = p - 1 if p - 1 >= 1 else p
        end_col = (pin_cols[i + 1] - 2) if i + 1 < len(pin_cols) else g.max_col
        if end_col < p:
            end_col = p
        name_col = p - 1 if p - 1 >= 1 else None
        signal_col = p + 1 if p + 1 <= end_col else None
        runs = _direction_runs(g, header_row, (signal_col or p) + 1, end_col)
        directions = []
        for r in runs:
            directions.append({
                "key": r["key"],
                "label": DIRECTIONS[r["key"]]["label"],
                "unit": DIRECTIONS[r["key"]]["unit"],
                "start": r["start"],
                "end": r["end"],
                "width": r["end"] - r["start"] + 1,
            })
        if not directions:
            continue
        blocks.append({
            "start_col": start_col,
            "pin_col": p,
            "name_col": name_col,
            "signal_col": signal_col,
            "end_col": end_col,
            "directions": directions,
        })

    if not blocks:
        return None

    # 子表头行（Spectre P1 Golden / P2 / Failing Module ...）
    sub_row = None
    for cand in (header_row + 1, header_row + 2):
        if cand > g.max_row:
            break
        if any(g.text(cand, d["start"]) for d in blocks[0]["directions"]):
            sub_row = cand
            break

    # 数据起始行
    scan_from = (sub_row or header_row) + 1
    auto_start = None
    for r in range(scan_from, g.max_row + 1):
        for b in blocks:
            if parse_pin_no(g.text(r, b["pin_col"])) is not None:
                auto_start = r
                break
        if auto_start:
            break
    if auto_start is None:
        warnings.append("未找到任何数字 pin 行，请检查报表结构")
        auto_start = scan_from

    auto_offset = auto_start - header_row
    data_start = header_row + offset if offset and offset > 0 else auto_start
    if offset and offset > 0 and data_start != auto_start:
        warnings.append(
            f"手动偏移 {offset} 行得到数据起始行 {data_start}，自动探测为 {auto_start}，已按手动设置执行"
        )

    # 数据结束行：第一个各栏块 pin 与命名同时为空的行
    data_end = data_start - 1
    for r in range(data_start, g.max_row + 1):
        if r > g.max_row:
            break
        has_any = False
        for b in blocks:
            pv = g.text(r, b["pin_col"])
            nv = g.text(r, b["name_col"]) if b["name_col"] else ""
            if pv or nv:
                has_any = True
                break
        if not has_any:
            break
        data_end = r
    if data_end < data_start:
        data_end = data_start

    # pin 列表
    pins = []
    seen = {}
    for r in range(data_start, data_end + 1):
        for bi, b in enumerate(blocks):
            pin_no = parse_pin_no(g.text(r, b["pin_col"]))
            if pin_no is None:
                continue
            name = g.text(r, b["name_col"]) if b["name_col"] else ""
            signal = g.text(r, b["signal_col"]) if b["signal_col"] else ""
            if name in ("/", "／") and not signal:
                continue
            if pin_no in seen:
                warnings.append(
                    f"pin {pin_no} 在报表中重复出现（第 {b['pin_col']} 列与第 {seen[pin_no]['pin_col']} 列），回填时只使用第一处"
                )
                continue
            entries = []
            for d in b["directions"]:
                for i in range(d["width"]):
                    entries.append({
                        "key": d["key"],
                        "index": i,
                        "col": d["start"] + i,
                        "row": r,
                    })
            pin = {
                "pin_no": pin_no,
                "name": name,
                "signal": signal,
                "row": r,
                "block": bi,
                "pin_col": b["pin_col"],
                "cells": entries,
            }
            seen[pin_no] = pin
            pins.append(pin)

    pins.sort(key=lambda x: (x["pin_no"], x["row"]))

    sub_headers = []
    for d in blocks[0]["directions"]:
        for i in range(d["width"]):
            t = g.text(sub_row, d["start"] + i).replace("\n", " ") if sub_row else ""
            sub_headers.append({"key": d["key"], "index": i, "title": t or f"第{i + 1}列"})

    return {
        "sheet": g.title,
        "label": label,
        "header_row": header_row,
        "sub_header_row": sub_row,
        "data_start_row": data_start,
        "data_end_row": data_end,
        "offset": auto_offset,
        "offset_used": data_start - header_row,
        "offset_auto": not (offset and offset > 0),
        "blocks": blocks,
        "pins": pins,
        "sub_headers": sub_headers,
        "warnings": warnings,
    }


def parse_report(path, offset=0, table_index=0):
    """解析报表，返回所有表头块；table_index 指定使用哪一个。"""
    if not path or not os.path.exists(path):
        raise FileNotFoundError(f"报表文件不存在：{path}")
    _, grids = load_grids(path)
    tables = []
    for g in grids:
        for r in range(1, g.max_row + 1):
            if _is_header_row(g, r):
                t = _parse_table(g, r, offset)
                if t:
                    tables.append(t)
    if not tables:
        raise ValueError("未找到符合规则的表头行（需同时含 Pin 与 DCR/Check 表头）")
    idx = table_index if 0 <= table_index < len(tables) else 0
    result = dict(tables[idx])
    result["path"] = path
    result["table_count"] = len(tables)
    result["table_index"] = idx
    result["tables_summary"] = [
        {"index": i, "sheet": t["sheet"], "label": t["label"], "header_row": t["header_row"], "pin_count": len(t["pins"])}
        for i, t in enumerate(tables)
    ]
    return result
