#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成测试夹具（报表 xlsx / 工程 XML / 结果 csv），不依赖任何真实数据。

报表结构与真实报表一致：两栏并排、方向表头合并、子列三列、数据行从表头 +3 开始。
"""

import csv
import os

import openpyxl
from openpyxl.styles import Alignment

LABEL = "Demo DUT pin measurement"

# (pin, 命名, Signal, 所在栏块)
LEFT_PINS = [
    (23, "GND", "GND"),
    (1, "AVDD2", "PP2V33_AVDD2_CONN"),
    (3, "AVDD1", "PP3V2_AVDD1"),
    (5, "I2C-SCL", "I2C_CAM_SCL"),
]
RIGHT_PINS = [
    (2, "STROBE", "GPIO_STROBE_TRIG"),
    (4, "GND", "GND"),
    (6, "D2N", "ISP_D2N"),
]

SUB_HEADERS = ["P1 Golden", "P2 Golden", "Failing Module"]
DIR_HEADERS = ["Diode Check (V)", "Diode Reverse Check (V)", "DCR (KΩ)"]


def _header_block(ws, name_col, pin_col):
    ws.cell(row=3, column=name_col, value="/")
    ws.cell(row=3, column=pin_col, value="Pin")
    ws.cell(row=3, column=pin_col + 1, value="Signal")
    for i, title in enumerate(DIR_HEADERS):
        start = pin_col + 2 + i * 3
        cell = ws.cell(row=3, column=start, value=title)
        cell.alignment = Alignment(horizontal="center")
        ws.merge_cells(start_row=3, start_column=start, end_row=3, end_column=start + 2)
        for j, sub in enumerate(SUB_HEADERS):
            ws.cell(row=4, column=start + j, value=sub)


def make_report(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.cell(row=1, column=1, value="表格 1")
    ws.merge_cells("A1:X1")
    ws.cell(row=2, column=1, value=LABEL)
    ws.merge_cells("A2:X2")

    _header_block(ws, 1, 2)
    _header_block(ws, 13, 14)

    for i, (pin, name, signal) in enumerate(LEFT_PINS):
        r = 6 + i
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=pin)
        ws.cell(row=r, column=3, value=signal)
    for i, (pin, name, signal) in enumerate(RIGHT_PINS):
        r = 6 + i
        ws.cell(row=r, column=13, value=name)
        ws.cell(row=r, column=14, value=pin)
        ws.cell(row=r, column=15, value=signal)

    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["C"].width = 28
    wb.save(path)
    return path


def make_xml(path):
    content = """<?xml version="1.0" encoding="utf-8"?>
<FlowProject product="demo" version="V1.0" showLog="false">
\t<!-- 示例配置 -->
\t<Task name="Running" loopCount="1" taskMode="Strict" taskType="Default">
\t\t<Sequence name="dut1" label="demo_a" enable="false" interval="0" loopRun="false">
\t\t\t<Procedure>flow_a.csv</Procedure>
\t\t\t<Config key="ip">127.0.0.1</Config>
\t\t\t<Config key="test">demo</Config>
\t\t</Sequence>
\t\t<Sequence name="dut3" label="demo_c" enable="false" interval="0" loopRun="false">
\t\t\t<Procedure>flow_c.csv</Procedure>
\t\t\t<Config key="ip">127.0.0.1</Config>
\t\t\t<Config key="test">demo</Config>
\t\t</Sequence>
\t</Task>
</FlowProject>
"""
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    return path


RESULT_ROWS = [
    ("SMA_DCR", "DCR_AVDD2", "SMA_DCR;Net:AVDD2;Range:1Mohm;Mode:FP", "2500000", "Ohm"),
    ("SMA_DCR", "DCR_STROBE", "SMA_DCR;Net:STROBE;Range:1Mohm;Mode:FP", "832357.5", "Ohm"),
    ("SMA_DCR", "DCR_D2N", "SMA_DCR;Net:D2N;Range:1Mohm;Mode:FP", "open", "Ohm"),
    ("SMA_Diode", "AVDD2_Diode1", "SMA_Diode;Net:AVDD2;Curr:1;Mode:FP", "1995.11", "mV"),
    ("SMA_Diode", "AVDD2_Diode2", "SMA_Diode;Net:AVDD2;Curr:1;Mode:RP", "1505.5", "mV"),
    ("SMA_Diode", "STROBE_Diode1", "SMA_Diode;Net:STROBE;Curr:1;Mode:FP", "1900.4", "mV"),
    ("SMA_IVCurve", "AVDD2_IVCurve", "SMA_IVCurve;Net:AVDD2;MinVolt:-2000", "1.2", "mA"),
]


def make_result(path):
    rows = [["groupName", "id", "name", "args", "times(ms)", "result", "value",
             "lowLimit", "highLimit", "unit", "timeout", "remark"],
            ["StartTime2026/12/01 17:07:28.528"] + [""] * 11,
            ["EndTime：2026/12/01 17:11:06.941"] + [""] * 11]
    for i, (group, name, args, value, unit) in enumerate(RESULT_ROWS, start=1):
        rows.append([group, str(i), name, args, "599.076", "Pass", value, "", "",
                     unit, "60000", ""])
    rows.append(["SMA_DCR", "99", "DCR_UNKNOWN",
                 "SMA_DCR;Net:NOT_EXIST;Range:1Mohm;Mode:FP", "599", "Pass",
                 "1000", "", "", "Ohm", "60000", ""])
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)
    return path


IV_VOLTAGES = list(range(-2000, 2001, 100))


def make_iv(path, reference_current=12.5):
    """生成一条 SMA_IVCurve 扫描数据，电压步进 100 mV。"""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["StartTime", "set_voltage", "IVCurve(mA)"])
        for v in IV_VOLTAGES:
            i = reference_current * v / 2000.0
            w.writerow(["2026/12/1 17:09", v, f"{i:.8f}"])
    return path


def make_all(directory):
    os.makedirs(directory, exist_ok=True)
    return {
        "xlsx": make_report(os.path.join(directory, "report.xlsx")),
        "xml": make_xml(os.path.join(directory, "FlowProject.xml")),
        "csv": make_result(os.path.join(directory, "dut4 Pass_2026_12_01 17_07_528.csv")),
        "iv": make_iv(os.path.join(directory, "SMA_IVCurve_AVDD2.csv")),
    }


if __name__ == "__main__":
    import sys
    import tempfile

    target = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="am_fixture_")
    for k, v in make_all(target).items():
        print(f"{k}: {v}")
