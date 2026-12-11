#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试命令 csv 生成（逻辑与工程内 generate.py 保持一致，改为可传参调用）。"""

import csv
import io

BUILTIN_HEADER = [
    "groupName", "id", "type", "enable", "name", "workflow", "args", "col8",
    "skip", "retry", "col11", "col12", "col13", "unit", "timeout", "col16",
    "col17", "remark",
]

_RESET_FP = [
    ["SMA_Diode", 0, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
    ["SMA_Diode", 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
    ["SMA_Diode", 2, "Normal", "TRUE", "SMA_VPOS_GND_Mode", ":Workflow.DominoNegSelect", "SMA_VENG_GND_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
]
_RESET_RP = [
    ["SMA_Diode", 0, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
    ["SMA_Diode", 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
    ["SMA_Diode", 2, "Normal", "TRUE", "SMA_OS_Mode", ":Workflow.DominoNegSelect", "SMA_OS_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
]
_RESET_IV = [
    ["SMA_IVCurve", 0, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
    ["SMA_IVCurve", 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
    ["SMA_IVCurve", 2, "Normal", "TRUE", "SMA_DEFAULT", ":Workflow.DominoNegSelect", "SMA_DEFAULT", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
    ["SMA_IVCurve", 3, "Normal", "TRUE", "SMA_OS_Mode", ":Workflow.DominoNegSelect", "SMA_OS_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
]
_RESET_OS = [
    ["SMA_OS", 0, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
    ["SMA_OS", 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
    ["SMA_OS", 2, "Normal", "TRUE", "SMA_OS_Mode", ":Workflow.DominoNegSelect", "SMA_OS_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
]


def build_builtin_template(base: str):
    header = list(BUILTIN_HEADER)
    rows = [
        ["Init", 1, "Normal", "TRUE", "Init", "", f"GPIO_{base}", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_RESET", 2, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_RESET", 3, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
        ["SMA_RESET", 4, "Normal", "TRUE", "SMA_VENG_GND_Mode", ":Workflow.DominoNegSelect", "SMA_VENG_GND_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
    ]
    return header, rows


def read_template(template_file):
    """读取模板前 5 行；文件不存在时返回 None。"""
    try:
        with open(template_file, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            lines = []
            for i, row in enumerate(reader):
                if i >= 5:
                    break
                lines.append(row)
        return lines if lines else None
    except FileNotFoundError:
        return None


DEFAULT_OPTS = {
    "dcr_range": "1Mohm",
    "diode_curr": "1",
    "os_range": "1Mohm",
    "iv_min": -2000,
    "iv_max": 2000,
    "iv_step": 100,
}


def _opt(opts, key):
    v = (opts or {}).get(key)
    return DEFAULT_OPTS[key] if v in (None, "") else v


def _dcr_rows(ios, start_id, opts=None):
    rows = []
    row_id = start_id - 1
    for idx, io_name in enumerate(ios):
        row_id = start_id + idx
        rows.append([
            "SMA_DCR", row_id, "Normal", "TRUE", f"DCR_{io_name}",
            ":Workflow.MeasureDCR", f"SMA_DCR;Net:{io_name};Range:{_opt(opts, 'dcr_range')};Mode:FP",
            "", "FALSE", "1", "", "", "", "Ohm", "60000", "", "", "",
        ])
    rows.append([])
    return rows, row_id + 1


def _diode_rows(ios, start_id, opts=None):
    rows = []
    for r in _RESET_FP:
        row = list(r)
        row[1] = start_id + r[1]
        rows.append(row)
    row_id = start_id + 2
    for idx, io_name in enumerate(ios):
        row_id = start_id + 3 + idx
        rows.append([
            "SMA_Diode", row_id, "Normal", "TRUE", f"{io_name}_Diode{idx + 1}",
            ":Workflow.DiodeTest1", f"SMA_Diode;Net:{io_name};Curr:{_opt(opts, 'diode_curr')};Mode:FP",
            "", "FALSE", "1", "", "", "", "mV", "60000", "", "", "setCurrent unit is mA",
        ])
    rows.append([])

    rp_start = row_id + 2
    for r in _RESET_RP:
        row = list(r)
        row[1] = rp_start + r[1]
        rows.append(row)
    for idx, io_name in enumerate(ios):
        row_id = rp_start + 3 + idx
        rows.append([
            "SMA_Diode", row_id, "Normal", "TRUE", f"{io_name}_Diode{idx + 1}",
            ":Workflow.DiodeTest1", f"SMA_Diode;Net:{io_name};Curr:{_opt(opts, 'diode_curr')};Mode:RP",
            "", "FALSE", "1", "", "", "", "mV", "60000", "", "", "setCurrent unit is mA",
        ])
    rows.append([])
    return rows, row_id + 1


def _ivcurve_rows(ios, start_id, opts=None):
    rows = []
    for r in _RESET_IV:
        row = list(r)
        row[1] = start_id + r[1]
        rows.append(row)
    row_id = start_id + 3
    for idx, io_name in enumerate(ios):
        row_id = start_id + 4 + idx
        rows.append([
            "SMA_IVCurve", row_id, "Normal", "TRUE", f"{io_name}_IVCurve",
            ":Workflow.IVCurveAnalysisl",
            f"SMA_IVCurve;Net:{io_name};MinVolt:{_opt(opts, 'iv_min')};"
            f"MaxVolt:{_opt(opts, 'iv_max')};step:{_opt(opts, 'iv_step')}",
            "", "FALSE", "1", "", "", "", "mA", "60000", "", "", "",
        ])
    rows.append([])
    return rows, row_id + 1


def _os_rows(ios, start_id, opts=None):
    rows = []
    for r in _RESET_OS:
        row = list(r)
        row[1] = start_id + r[1]
        rows.append(row)
    current_id = start_id + 3
    for i in range(len(ios)):
        io1 = ios[i]
        for io2 in ios[i + 1:]:
            rows.append([
                "SMA_OS", current_id, "Normal", "TRUE", f"{io1}_{io2}_OS",
                ":Workflow.OpenShortTest",
                f"SMA_OpenShortTest;Net1:{io1};Net2:{io2};Range:{_opt(opts, 'os_range')}",
                "", "FALSE", "1", "", "", "", "Ohm", "60000", "", "", "",
            ])
            current_id += 1
        if i < len(ios) - 1:
            rows.append([])
    return rows, current_id


def _final_reset(start_id):
    return [
        "SMA_RESET", start_id, "Normal", "TRUE", "Fixture_reset",
        ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1",
        "", "", "", "", "60000", "", "", "",
    ], start_id + 1


def build_rows(ios, base, template_rows=None, parts=None, opts=None):
    """返回 (header, rows)。parts 可指定生成哪些段，默认全部。"""
    parts = parts or ["dcr", "diode", "ivcurve", "os"]
    if template_rows:
        header = list(template_rows[0])
        body = [list(r) for r in template_rows[1:]]
    else:
        header, body = build_builtin_template(base)
        body = [list(r) for r in body]
    if body:
        while len(body[0]) <= 6:
            body[0].append("")
        body[0][6] = f"GPIO_{base}"

    all_rows = list(body)
    current_id = 5
    stats = {}
    if "dcr" in parts and ios:
        chunk, current_id = _dcr_rows(ios, current_id, opts)
        all_rows.extend(chunk)
        stats["dcr"] = len(chunk)
    if "diode" in parts and ios:
        chunk, current_id = _diode_rows(ios, current_id, opts)
        all_rows.extend(chunk)
        stats["diode"] = len(chunk)
    if "ivcurve" in parts and ios:
        chunk, current_id = _ivcurve_rows(ios, current_id, opts)
        all_rows.extend(chunk)
        stats["ivcurve"] = len(chunk)
    if "os" in parts and ios:
        chunk, current_id = _os_rows(ios, current_id, opts)
        all_rows.extend(chunk)
        stats["os"] = len(chunk)

    if ios:
        final, _ = _final_reset(current_id)
        for r in reversed(all_rows):
            if r:
                final[0] = r[0]
                break
        all_rows.append(final)

    return header, all_rows, stats


def render_csv(header, rows) -> str:
    buf = io.StringIO()
    buf.write(",".join(str(x) for x in header) + "\n")
    for i, row in enumerate(rows):
        if not row:
            if i < len(rows) - 1:
                buf.write("\n")
            continue
        line = ",".join(str(x) for x in row)
        buf.write(line if i == len(rows) - 1 else line + "\n")
    return buf.getvalue()


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(render_csv(header, rows))
