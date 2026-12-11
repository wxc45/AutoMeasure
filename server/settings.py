#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""参数持久化：配置文件放在用户目录，跨平台。"""

import json
import os
import sys
from pathlib import Path

APP_NAME = "AutoMeasure"

DEFAULTS = {
    # 路径
    "report_path": "",          # 报表 xlsx
    "xml_path": "",             # 工程软件任务定义 FlowProject.xml
    "dest_dir": "",             # json / csv 输出目录（工程软件读取目录）
    "result_dir": "",           # 工程软件结果 csv 所在目录
    "template_path": "",        # 测试命令 csv 表头模板（空=使用内置默认）
    # 解析规则
    "data_row_offset": 0,       # 0 = 自动探测；>0 = 表头行 + N 为第一个数据行
    "sub_column": 0,            # 回填到方向下的第几个子列（0 起）
    "signal_group": "SMA_Test_CH1",
    "json_upper": True,         # 命名转为大写
    "json_prefix": "",          # 命名统一前缀，如 PP_
    "name_overrides": {},       # {报表文件名: {pin号: 命名}}
    # 生成
    "base_name": "",            # 任务基名，决定 GPIO_<base>.json / flow_GPIO_<base>.csv
    "xml_enable": False,        # 新建的 Sequence 是否 enable
    "xml_task_name": "Running", # 目标 Task 节点
    "enable_dcr": True,
    "enable_diode": True,
    "enable_ivcurve": True,
    "enable_os": True,
    "dcr_range": "1Mohm",
    "diode_curr": "1",
    "os_range": "1Mohm",
    "iv_min": -2000,
    "iv_max": 2000,
    "iv_step": 100,
    # IV 曲线分析
    "iv_dirs": [],
    "iv_dir_labels": {},
    "iv_labels": {},
    # 回填
    "convert_unit": True,       # Ohm -> KΩ，mV -> V
    "text_value_mode": "keep",  # keep = 保留 open/short 文本；blank = 留空
    # 结果矫正
    "value_decimals": 2,        # 数值保留小数位
    "volt_limit": 2.0,          # 电压上限（V）
    "ol_gap": 0.05,             # 距上限小于该值则写 OL
    "mega_threshold": 1000,     # 电阻超过该值（KΩ）改用 MΩ
    "use_mega": True,
    # 其它
    "last_result_file": "",
    "auto_watch": False,
}


def app_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return app_data_dir() / "config.json"


def load() -> dict:
    data = dict(DEFAULTS)
    p = config_path()
    if p.exists():
        try:
            saved = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                for k, v in saved.items():
                    if k in DEFAULTS:
                        data[k] = v
        except Exception:
            pass
    return data


def save(patch: dict) -> dict:
    data = load()
    for k, v in patch.items():
        if k in DEFAULTS:
            data[k] = v
    p = config_path()
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
