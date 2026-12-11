#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端冒烟测试：现场生成夹具，跑完整链路，不改动任何外部文件。

    python3 smoke_test.py
"""

import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import openpyxl

from make_fixture import LABEL, make_all
from server.core import (
    flow_gen, naming, result as result_mod, report as report_mod, tasks as tasks_mod, xml_edit,
)

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  PASS  " if cond else "  FAIL  ") + name + (f"  -> {detail}" if detail and not cond else ""))


def main():
    tmp = tempfile.mkdtemp(prefix="am_smoke_")
    files = make_all(tmp)
    xlsx, xml, res_csv = files["xlsx"], files["xml"], files["csv"]

    print("[1] 报表解析")
    rep = report_mod.parse_report(xlsx)
    check("识别任务名行", rep["label"] == LABEL, rep["label"])
    check("识别两个栏块", len(rep["blocks"]) == 2, len(rep["blocks"]))
    check("识别三个方向", [d["key"] for d in rep["blocks"][0]["directions"]] == ["fp", "rp", "dcr"])
    check("数据行自动探测为 6", rep["data_start_row"] == 6, rep["data_start_row"])
    check("pin 数量 7", len(rep["pins"]) == 7, len(rep["pins"]))
    check("pin 号升序", [p["pin_no"] for p in rep["pins"]] == sorted(p["pin_no"] for p in rep["pins"]))

    print("[2] 命名与 json")
    pins = naming.build_pin_table(rep["pins"], upper=True)
    names = [p["json_name"] for p in pins]
    check("连字符转下划线", "I2C_SCL" in names, names)
    check("重名自动去重", len(set(names)) == len(names))
    payload = {p["json_name"]: [f"P{p['pin_no']}", f"N{p['pin_no']}"] for p in pins}
    check("pin 映射格式", payload["AVDD2"] == ["P1", "N1"], payload["AVDD2"])

    print("[3] 命令 csv")
    header, rows, stats = flow_gen.build_rows(names, "Demo_Base")
    text = flow_gen.render_csv(header, rows)
    check("表头 18 列", len(header) == 18, len(header))
    check("含 DCR 段", "SMA_DCR;Net:AVDD2" in text)
    check("含正向 Diode", "Mode:FP" in text)
    check("含反向 Diode", "Mode:RP" in text)
    check("DCR 段行数 = pin + 1 空行", stats["dcr"] == 8, stats["dcr"])
    check("Diode 段行数 = 2*(3+pin+1)", stats["diode"] == 22, stats["diode"])
    check("OS 段两两组合", stats["os"] == 30, stats["os"])
    check("初始化行写入 GPIO 前缀", any(r and r[6] == "GPIO_Demo_Base" for r in rows[:5]))

    print("[4] XML 任务注册")
    plan = xml_edit.plan(xml, label=rep["label"], procedure="flow_GPIO_Demo_Base.csv")
    check("新增编号取最大值+1", plan["index"] == 4, plan["index"])
    out = xml_edit.apply(xml, plan, backup_root=os.path.join(tmp, "bk"))
    after = xml_edit.read_text(xml)
    check("已备份原文件", bool(out["backup"]) and os.path.exists(out["backup"]))
    check("注释保留", "<!-- 示例配置 -->" in after)
    check("dut4 已写入", 'name="dut4"' in after)
    check("正常缩进", '\t\t<Sequence name="dut4"' in after)
    check("Config 沿用工程值", 'key="ip">127.0.0.1<' in after)
    plan2 = xml_edit.plan(xml, label=rep["label"], procedure="flow_GPIO_Demo_Base.csv")
    check("重复执行转为更新", plan2["action"] == "update", plan2["action"])

    print("[5] 结果解析与回填")
    opts = {"unit_convert": True, "text_mode": "keep", "decimals": 2,
            "volt_limit": 2.0, "ol_gap": 0.05, "mega_threshold": 1000, "use_mega": True}
    data = result_mod.read_result(res_csv)
    check("跳过时间戳行", len(data["records"]) == 8, len(data["records"]))
    plan_b = result_mod.build_plan(rep, pins, data["records"], sub_index=2, opts=opts)
    by = {(e["pin_no"], e["direction"]): e for e in plan_b["entries"]}
    check("DCR 换算为 KΩ 且 2 位小数", by[(2, "dcr")]["new"] == 832.36, by[(2, "dcr")]["new"])
    check("大电阻转 MΩ", by[(1, "dcr")]["new"] == 2.5 and by[(1, "dcr")]["unit"] == "MΩ",
          by[(1, "dcr")]["new"])
    check("近上限电压转 OL", by[(1, "fp")]["new"] == "OL" and by[(1, "fp")]["kind"] == "ol",
          by[(1, "fp")]["new"])
    check("正常电压 2 位小数", by[(1, "rp")]["new"] == 1.51, by[(1, "rp")]["new"])
    check("open 保留为文本", by[(6, "dcr")]["new"] == "open")
    check("子列 index=2 落到 Failing Module", by[(1, "dcr")]["cell"] == "L7", by[(1, "dcr")]["cell"])
    check("右侧栏块独立定位", by[(2, "dcr")]["cell"] == "X6", by[(2, "dcr")]["cell"])
    check("IVCurve 不参与回填", len(by) == 6, len(by))
    check("未知 Net 计入未匹配", plan_b["unmatched"] == ["NOT_EXIST"], plan_b["unmatched"])

    out2 = result_mod.apply_plan(xlsx, rep["sheet"], plan_b["entries"], backup_root=os.path.join(tmp, "bk"))
    ws = openpyxl.load_workbook(xlsx)[rep["sheet"]]
    check("写入 DCR 单元格", ws["L7"].value == 2.5, ws["L7"].value)
    check("写入 OL 文本", ws["F7"].value == "OL", ws["F7"].value)
    check("写入反向单元格", ws["I7"].value == 1.51, ws["I7"].value)
    check("报表已备份", bool(out2["backup"]) and os.path.exists(out2["backup"]))

    print("[6] 结果文件与 IV 文件区分")
    info_res = result_mod.sniff_csv(res_csv)
    check("结果文件识别为 result", info_res["kind"] == "result", info_res["kind"])
    check("解析出 Sequence 名", info_res["seq"] == "dut4", info_res["seq"])
    check("解析出 Pass 状态", info_res["status"] == "Pass", info_res["status"])

    iv_csv = files["iv"]
    info_iv = result_mod.sniff_csv(iv_csv)
    check("IV 文件识别为 ivcurve", info_iv["kind"] == "ivcurve", info_iv["kind"])
    check("从文件名解析 pin", info_iv["pin"] == "AVDD2", info_iv["pin"])
    s_iv = result_mod.read_iv_csv(iv_csv)
    check("IV 点数 41", len(s_iv["points"]) == 41, len(s_iv["points"]))
    try:
        result_mod.read_result(iv_csv)
        bad = False
    except ValueError:
        bad = True
    check("把 IV 当结果读会明确报错", bad)

    print("[7] 任务管理")
    flow_gen.write_csv(os.path.join(tmp, "flow_GPIO_Demo_Base.csv"), header, rows)
    with open(os.path.join(tmp, "GPIO_Demo_Base.json"), "w", encoding="utf-8") as f:
        f.write("{}")
    tl = tasks_mod.list_tasks(xml, dest_dir=tmp, result_dir=tmp)
    by_name = {t["name"]: t for t in tl["tasks"]}
    check("任务数量 3", len(tl["tasks"]) == 3, len(tl["tasks"]))
    check("dut4 关联到命令文件", len(by_name["dut4"]["files"]) == 2, by_name["dut4"]["files"])
    check("dut4 关联到结果文件", by_name["dut4"]["result_count"] == 1, by_name["dut4"]["result_count"])
    check("dut1 无关联文件", not by_name["dut1"]["files"])

    xml_edit.set_enable(xml, "dut4", True)
    check("启用任务生效", 'dut4" label="' + LABEL + '" enable="true"' in xml_edit.read_text(xml))
    xml_edit.set_enable(xml, "dut4", False)
    check("停用任务生效", 'dut4" label="' + LABEL + '" enable="false"' in xml_edit.read_text(xml))
    xml_edit.remove_sequence(xml, "dut1")
    after2 = xml_edit.read_text(xml)
    check("删除任务后 XML 干净", "dut1" not in after2 and "dut4" in after2)

    print("[8] 生成项开关与参数")
    h1, r1, st1 = flow_gen.build_rows(names, "B", parts=["dcr"])
    t1 = flow_gen.render_csv(h1, r1)
    check("只生成 DCR 段", "SMA_Diode" not in t1 and "SMA_IVCurve" not in t1)
    check("DCR 段行数正确", st1.get("dcr") == 8, st1)

    h2, r2, st2 = flow_gen.build_rows(
        names, "B", parts=["ivcurve"],
        opts={"iv_min": -500, "iv_max": 1500, "iv_step": 50},
    )
    t2 = flow_gen.render_csv(h2, r2)
    check("IV 电压与步进生效", "MinVolt:-500;MaxVolt:1500;step:50" in t2)
    check("只生成 IV 段", st2.get("ivcurve") == 12 and "dcr" not in st2, st2)

    h3, r3, st3 = flow_gen.build_rows(names, "B", parts=["dcr"], opts={"dcr_range": "10kohm"})
    check("DCR 量程生效", "Range:10kohm" in flow_gen.render_csv(h3, r3))

    print()
    print(f"通过 {len(PASS)} 项，失败 {len(FAIL)} 项")
    if FAIL:
        print("失败项：" + "；".join(FAIL))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
