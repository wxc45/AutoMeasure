#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""工程软件结果 csv 解析与报表回填。"""

import csv
import os
import re
import shutil
import time

import openpyxl

from .xlsxgrid import SheetGrid

DIRECTION_BY_TEST = {
    "SMA_DCR": "dcr",
    "SMA_DIODE": None,
}

# 结果文件：`dut8 Pass_2026_12_01 17_07_528.csv`
RESULT_NAME_RE = re.compile(r"^(?P<seq>.+?)\s+(?P<status>Pass|Fail)_.*\.csv$", re.I)
# IV 曲线文件：`SMA_IVCurve_D0P.csv`
IV_NAME_RE = re.compile(r"^SMA_IVCurve(?:_(?P<pin>.+?))?\.csv$", re.I)


def read_text(path):
    """按常见编码读取文本（结果文件可能是 GBK）。"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"文件不存在：{path}")
    last = None
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                return f.read()
        except UnicodeDecodeError as e:
            last = e
    raise ValueError(f"文件编码无法识别：{path}") from last


def sniff_csv(path):
    """判断 csv 类型：result（测试结果）/ ivcurve（IV 扫描）/ unknown。

    先看表头特征，再看文件名，二者都不可靠时返回 unknown。
    """
    name = os.path.basename(path)
    info = {"kind": "unknown", "header": [], "seq": "", "status": "", "pin": "", "name": name}
    m = IV_NAME_RE.match(name)
    if m:
        info["kind"] = "ivcurve"
        info["pin"] = m.group("pin") or ""
    m2 = RESULT_NAME_RE.match(name)
    if m2:
        info["seq"] = m2.group("seq")
        info["status"] = m2.group("status").capitalize()

    try:
        text = read_text(path)
    except Exception:
        return info
    first = text.splitlines()[0] if text else ""
    header = [h.strip() for h in first.split(",")]
    low = [h.lower() for h in header]
    info["header"] = header
    if "set_voltage" in low and any("ivcurve" in h for h in low):
        info["kind"] = "ivcurve"
    elif "args" in low and "value" in low:
        info["kind"] = "result"
    return info


def read_iv_csv(path):
    """读取单个 IV 扫描文件，返回一条序列。"""
    info = sniff_csv(path)
    text = read_text(path)
    rows = list(csv.reader(text.splitlines()))
    if not rows:
        raise ValueError(f"IV 文件为空：{path}")
    header = [h.strip().lower() for h in rows[0]]

    def idx(*names):
        for n in names:
            for i, h in enumerate(header):
                if h == n or h.startswith(n):
                    return i
        return None

    i_v = idx("set_voltage", "voltage")
    i_i = idx("ivcurve", "current")
    if i_v is None or i_i is None:
        raise ValueError(f"IV 文件缺少 set_voltage / IVCurve 列：{os.path.basename(path)}")

    points = []
    for r in rows[1:]:
        if len(r) <= max(i_v, i_i):
            continue
        try:
            v = float(r[i_v])
            i = float(r[i_i])
        except (ValueError, TypeError):
            continue
        points.append([v, i])

    return {
        "file": path,
        "name": os.path.basename(path),
        "pin": info.get("pin", ""),
        "points": points,
    }


def read_result(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"结果文件不存在：{path}")
    text = read_text(path)
    rows = list(csv.reader(text.splitlines()))
    if not rows:
        raise ValueError("结果文件为空")
    header = [h.strip() for h in rows[0]]
    low = [h.lower() for h in header]
    if "args" not in low or "value" not in low:
        raise ValueError(
            "这不是测试结果文件（缺少 args / value 列）。"
            "结果文件通常是 `<Sequence> Pass_<时间戳>.csv`，"
            f"当前文件表头为：{', '.join(header[:6])}"
        )

    def col(*names):
        for n in names:
            for i, h in enumerate(header):
                if h.lower() == n.lower():
                    return i
        return None

    i_group = col("groupName", "group")
    i_id = col("id")
    i_name = col("name")
    i_args = col("args")
    i_result = col("result")
    i_value = col("value")
    i_unit = col("unit")
    i_remark = col("remark")
    if i_args is None or i_value is None:
        # 退化为固定列位
        i_group, i_id, i_name, i_args = 0, 1, 2, 3
        i_result, i_value, i_unit, i_remark = 5, 6, 9, 11

    def get(r, i):
        return r[i].strip() if i is not None and i < len(r) else ""

    records = []
    for r in rows[1:]:
        if not r or not any(x.strip() for x in r):
            continue
        if len(r) < 4:
            continue
        group = get(r, i_group)
        if re.match(r"^(StartTime|EndTime|TotalTime)", group):
            continue
        records.append({
            "group": group,
            "id": get(r, i_id),
            "name": get(r, i_name),
            "args": get(r, i_args),
            "result": get(r, i_result),
            "value": get(r, i_value),
            "unit": get(r, i_unit),
            "remark": get(r, i_remark),
        })
    return {"header": header, "records": records}


def parse_args(args):
    parts = [p.strip() for p in (args or "").split(";") if p.strip()]
    test = parts[0].upper() if parts else ""
    kv = {}
    for p in parts[1:]:
        if ":" in p:
            k, v = p.split(":", 1)
            kv[k.strip().lower()] = v.strip()
    net1 = kv.get("net1") or kv.get("net")
    net2 = kv.get("net2")
    mode = (kv.get("mode") or "").upper()
    return {"test": test, "net1": net1, "net2": net2, "mode": mode, "kv": kv}


def direction_of(rec, parsed):
    test = parsed["test"]
    mode = parsed["mode"]
    if test == "SMA_DCR":
        return "dcr"
    if test in ("SMA_DIODE",) or "_DIODE" in test:
        if mode == "FP":
            return "fp"
        if mode in ("RP", "RV"):
            return "rp"
        return None
    name = (rec.get("name") or "").upper()
    if name.startswith("DCR_"):
        return "dcr"
    return None


def convert_value(raw, direction, opts=None):
    """结果矫正：单位换算 + 小数位 + 大电阻转 MΩ + 近上限转 OL。

    opts: unit_convert / decimals / mega_threshold / use_mega / volt_limit / ol_gap / text_mode
    返回 (写入值, 类型, 显示单位)
    """
    opts = opts or {}
    txt = (raw or "").strip()
    if not txt:
        return None, "empty", ""

    try:
        num = float(txt)
    except ValueError:
        if opts.get("text_mode") == "blank":
            return None, "blank", ""
        return txt, "text", ""

    dec = max(0, int(opts.get("decimals", 2)))
    unit_convert = opts.get("unit_convert", True)

    if direction == "dcr":
        kohm = num / 1000.0 if unit_convert else num
        threshold = float(opts.get("mega_threshold") or 1000)
        if opts.get("use_mega", True) and threshold > 0 and kohm >= threshold:
            return round(kohm / 1000.0, dec), "mega", "MΩ"
        return round(kohm, dec), "num", "KΩ"

    volt = num / 1000.0 if unit_convert else num
    limit = opts.get("volt_limit")
    gap = float(opts.get("ol_gap") or 0)
    if limit and float(limit) > 0 and volt >= float(limit) - gap:
        return "OL", "ol", "V"
    return round(volt, dec), "num", "V"


def build_plan(report, pins, records, sub_index=0, opts=None):
    opts = opts or {}
    by_json = {}
    by_name = {}
    for p in pins:
        by_json[p["json_name"]] = p
        by_name.setdefault((p.get("name") or "").upper(), p)
        if p.get("signal"):
            by_name.setdefault(p["signal"].upper(), p)

    # 报表当前值（用于差异预览）
    wb = openpyxl.load_workbook(report["path"], data_only=True)
    ws = wb[report["sheet"]]
    grid = SheetGrid(ws)

    entries = []
    unmatched = []
    seen = {}
    for rec in records:
        parsed = parse_args(rec["args"])
        direction = direction_of(rec, parsed)
        if not direction:
            continue
        net = parsed["net1"] or ""
        pin = by_json.get(net) or by_name.get(net.upper())
        if not pin:
            unmatched.append(net or rec.get("name", ""))
            continue
        cell = None
        for c in pin["cells"]:
            if c["key"] == direction and c["index"] == sub_index:
                cell = c
                break
        if cell is None:
            unmatched.append(f"{net}[{direction}#{sub_index}]")
            continue
        new_val, kind, unit = convert_value(rec["value"], direction, opts)
        old_val = grid.raw(cell["row"], cell["col"])
        key = (pin["pin_no"], direction)
        dup = key in seen
        seen[key] = True
        entries.append({
            "pin_no": pin["pin_no"],
            "json_name": pin["json_name"],
            "report_name": pin.get("name", ""),
            "direction": direction,
            "row": cell["row"],
            "col": cell["col"],
            "cell": _a1(cell["col"], cell["row"]),
            "raw": rec["value"],
            "new": new_val,
            "old": old_val,
            "kind": kind,
            "unit": unit,
            "dup": dup,
            "result": rec.get("result", ""),
            "name": rec.get("name", ""),
        })
    order = {"fp": 0, "rp": 1, "dcr": 2}
    entries.sort(key=lambda e: (e["pin_no"], order.get(e["direction"], 9)))
    return {"entries": entries, "unmatched": sorted(set(unmatched))}


def _a1(col, row):
    s = ""
    c = col
    while c > 0:
        c, rem = divmod(c - 1, 26)
        s = chr(65 + rem) + s
    return f"{s}{row}"


def apply_plan(report_path, sheet, entries, backup_root=None):
    wb = openpyxl.load_workbook(report_path, data_only=False)
    if sheet not in wb.sheetnames:
        raise ValueError(f"工作表 {sheet} 不存在，无法写入")
    ws = wb[sheet]
    written = 0
    for e in entries:
        if e["new"] is None and e["kind"] == "blank":
            continue
        ws.cell(row=e["row"], column=e["col"]).value = e["new"]
        written += 1
    backup = None
    if backup_root:
        os.makedirs(backup_root, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        base = os.path.splitext(os.path.basename(report_path))[0]
        backup = os.path.join(backup_root, f"{base}.{stamp}.bak.xlsx")
        shutil.copy2(report_path, backup)
    wb.save(report_path)
    return {"written": written, "backup": backup}
