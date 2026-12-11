#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import csv
import os

def read_json(json_file):
    """读取JSON文件并返回数据"""
    with open(json_file, 'r', encoding='utf-8') as f:
        return json.load(f)

def read_template(template_file):
    """读取模板文件并返回前5行"""
    with open(template_file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        lines = []
        for i, row in enumerate(reader):
            if i < 5:
                lines.append(row)
            else:
                break
    return lines

def get_valid_ios(json_data):
    """从JSON数据中提取SMA_Test_CH1下有效的IO（过滤掉SMA开头的）"""
    ios = []
    if "SMA_Test_CH1" in json_data:
        for io_name in json_data["SMA_Test_CH1"].keys():
            if not io_name.startswith("SMA"):
                ios.append(io_name)
    return ios

def generate_dcr_rows(ios, start_id):
    """生成SMA_DCR部分的行"""
    rows = []
    for idx, io_name in enumerate(ios):
        row_id = start_id + idx
        row = [
            "SMA_DCR",
            row_id,
            "Normal",
            "TRUE",
            f"DCR_{io_name}",
            ":Workflow.MeasureDCR",
            f"SMA_DCR;Net:{io_name};Range:1Mohm;Mode:FP",
            "",
            "FALSE",
            "1",
            "",
            "",
            "",
            "Ohm",
            "60000",
            "",
            "",
            ""
        ]
        rows.append(row)
    # 添加空行
    rows.append([])
    return rows, row_id + 1
def generate_diode_rows(ios, start_id):
    """生成SMA_Diode部分的行（FP和RP两组，每组前面3行reset + 每个IO一行）"""
    rows = []
    
    # FP组
    # 前3行reset
    reset_rows_fp = [
        ["SMA_Diode", start_id, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_Diode", start_id + 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
        ["SMA_Diode", start_id + 2, "Normal", "TRUE", "SMA_VPOS_GND_Mode", ":Workflow.DominoNegSelect", "SMA_VENG_GND_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""]
    ]
    rows.extend(reset_rows_fp)
    
    # 每个IO一行
    current_id = start_id + 3
    for idx, io_name in enumerate(ios):
        row_id = current_id + idx
        row = [
            "SMA_Diode",
            row_id,
            "Normal",
            "TRUE",
            f"{io_name}_Diode{idx + 1}",
            ":Workflow.DiodeTest1",
            f"SMA_Diode;Net:{io_name};Curr:1;Mode:FP",
            "",
            "FALSE",
            "1",
            "",
            "",
            "",
            "mV",
            "60000",
            "",
            "",
            "setCurrent unit is mA"
        ]
        rows.append(row)
    
    # 添加空行
    rows.append([])
    
    # RP组
    rp_start_id = row_id + 2
    # 前3行reset
    reset_rows_rp = [
        ["SMA_Diode", rp_start_id, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_Diode", rp_start_id + 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
        ["SMA_Diode", rp_start_id + 2, "Normal", "TRUE", "SMA_OS_Mode", ":Workflow.DominoNegSelect", "SMA_OS_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""]
    ]
    rows.extend(reset_rows_rp)
    
    # 每个IO一行
    current_id = rp_start_id + 3
    for idx, io_name in enumerate(ios):
        row_id = current_id + idx
        row = [
            "SMA_Diode",
            row_id,
            "Normal",
            "TRUE",
            f"{io_name}_Diode{idx + 1}",
            ":Workflow.DiodeTest1",
            f"SMA_Diode;Net:{io_name};Curr:1;Mode:RP",
            "",
            "FALSE",
            "1",
            "",
            "",
            "",
            "mV",
            "60000",
            "",
            "",
            "setCurrent unit is mA"
        ]
        rows.append(row)
    
    # 添加空行
    rows.append([])
    
    return rows, row_id + 1
def generate_ivcurve_rows(ios, start_id):
    """生成SMA_IVCurve部分的行（前面4行reset + 每个IO一行）"""
    rows = []

    # 前4行reset
    reset_rows = [
        ["SMA_IVCurve", start_id, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_IVCurve", start_id + 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
        ["SMA_IVCurve", start_id + 2, "Normal", "TRUE", "SMA_DEFAULT", ":Workflow.DominoNegSelect", "SMA_DEFAULT", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_IVCurve", start_id + 3, "Normal", "TRUE", "SMA_OS_Mode", ":Workflow.DominoNegSelect", "SMA_OS_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""]
    ]
    rows.extend(reset_rows)

    # 每个IO一行
    current_id = start_id + 4
    for idx, io_name in enumerate(ios):
        row_id = current_id + idx
        row = [
            "SMA_IVCurve",
            row_id,
            "Normal",
            "TRUE",
            f"{io_name}_IVCurve",
            ":Workflow.IVCurveAnalysisl",
            f"SMA_IVCurve;Net:{io_name};MinVolt:-2000;MaxVolt:2000;step:100",
            "",
            "FALSE",
            "1",
            "",
            "",
            "",
            "mA",
            "60000",
            "",
            "",
            ""
        ]
        rows.append(row)

    # 添加空行
    rows.append([])
    return rows, row_id + 1

def generate_os_rows(ios, start_id):
    """生成SMA_OS部分的行（前面3行reset + 两两组合的IO，每个IO组合后有空行）"""
    rows = []

    # 前3行reset
    reset_rows = [
        ["SMA_OS", start_id, "Normal", "TRUE", "Fixture_reset", ":Workflow.DominoNegSelect", "Fixture_reset", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""],
        ["SMA_OS", start_id + 1, "Normal", "TRUE", "Set_Sample_Rate", ":Workflow.SetSampleRate", "Rate:100", "", "FALSE", "1", "", "", "", "", "60000", "", "", "after fixture reset"],
        ["SMA_OS", start_id + 2, "Normal", "TRUE", "SMA_OS_Mode", ":Workflow.DominoNegSelect", "SMA_OS_Mode", "", "FALSE", "1", "", "", "", "", "60000", "", "", ""]
    ]
    rows.extend(reset_rows)

    # 两两组合的IO，每个IO组合后有空行
    current_id = start_id + 3
    for i in range(len(ios)):
        io1 = ios[i]
        # 找到当前IO后面有多少个IO
        remaining_ios = ios[i + 1:]
        for j, io2 in enumerate(remaining_ios):
            row_id = current_id
            row = [
                "SMA_OS",
                row_id,
                "Normal",
                "TRUE",
                f"{io1}_{io2}_OS",
                ":Workflow.OpenShortTest",
                f"SMA_OpenShortTest;Net1:{io1};Net2:{io2};Range:1Mohm",
                "",
                "FALSE",
                "1",
                "",
                "",
                "",
                "Ohm",
                "60000",
                "",
                "",
                ""
            ]
            rows.append(row)
            current_id += 1

        # 在每个IO组合后添加空行（最后一个IO组合除外）
        if i < len(ios) - 1:
            rows.append([])

    return rows, current_id
def generate_final_reset_row(start_id):
    """生成最后的reset行"""
    row = [
        "SMA_RESET",
        start_id,
        "Normal",
        "TRUE",
        "Fixture_reset",
        ":Workflow.DominoNegSelect",
        "Fixture_reset",
        "",
        "FALSE",
        "1",
        "",
        "",
        "",
        "",
        "60000",
        "",
        "",
        ""
    ]
    return row, start_id + 1

def write_csv(output_file, header, all_rows):
    """写入CSV文件，最后一行不加换行符"""
    with open(output_file, 'w', encoding='utf-8') as f:
        # 写入header
        f.write(','.join(str(x) for x in header) + '\n')
        # 写入其他行
        for i, row in enumerate(all_rows):
            if len(row) == 0:
                # 空行
                if i < len(all_rows) - 1:
                    f.write('\n')
            else:
                # 非空行
                line = ','.join(str(x) for x in row)
                if i == len(all_rows) - 1:
                    # 最后一行不加换行符
                    f.write(line)
                else:
                    f.write(line + '\n')

def main():
    # 获取当前文件所在目录路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    json_file = os.path.join(script_dir, "GPIO_Spectre_MEM_T.json")   #拼接文件路径
    template_file = os.path.join(script_dir, "Template.csv")
    output_file = os.path.join(script_dir, "flow_GPIO_Spectre_MEM_T.csv")

    # 读取JSON和模板
    json_data = read_json(json_file)
    template_rows = read_template(template_file)

    # 提取有效的IO
    ios = get_valid_ios(json_data)

    print(f"找到 {len(ios)} 个有效的IO引脚: {ios}")

    # 准备所有行
    all_rows = []
    header = template_rows[0]
    # 处理模板行，修改第二行的args列
    template_rows_modified = template_rows[1:]
    if template_rows_modified:
        # 获取JSON文件名的前缀（如GPIO_PSM.json -> PSM）
        json_basename = os.path.basename(json_file)
        json_prefix = json_basename.replace("GPIO_", "").replace(".json", "")
        # 修改第二行的args列
        template_rows_modified[0][6] = f"GPIO_{json_prefix}"
    all_rows.extend(template_rows_modified)  # 添加前5行（不包括header）

    current_id = 5  # 从ID 5开始，因为模板到4

    # 生成SMA_DCR部分
    dcr_rows, current_id = generate_dcr_rows(ios, current_id)
    all_rows.extend(dcr_rows)
    print(f"生成SMA_DCR部分: {len(dcr_rows)} 行")

    # 生成SMA_Diode部分
    diode_rows, current_id = generate_diode_rows(ios, current_id)
    all_rows.extend(diode_rows)
    print(f"生成SMA_Diode部分: {len(diode_rows)} 行")

    # 生成SMA_IVCurve部分
    ivcurve_rows, current_id = generate_ivcurve_rows(ios, current_id)
    all_rows.extend(ivcurve_rows)
    print(f"生成SMA_IVCurve部分: {len(ivcurve_rows)} 行")

    # 生成SMA_OS部分
    os_rows, current_id = generate_os_rows(ios, current_id)
    all_rows.extend(os_rows)
    print(f"生成SMA_OS部分: {len(os_rows)} 行")

    # 生成最后的reset行
    final_reset_row, _ = generate_final_reset_row(current_id)
    # 设置最后一行的groupName为前一行的groupName（跳过空行）
    if all_rows:
        # 从后往前找到第一个非空行
        for i in range(len(all_rows)-1, -1, -1):
            if all_rows[i]:
                final_reset_row[0] = all_rows[i][0]
                break
    all_rows.append(final_reset_row)

    # 写入CSV
    write_csv(output_file, header, all_rows)

    print(f"\n成功生成 {output_file}，总共 {len(all_rows)} 行")

if __name__ == "__main__":
    main()