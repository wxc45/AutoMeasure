#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""命名规范化：报表命名列 -> json 键名。"""

import re


def normalize(name: str, upper: bool = True, prefix: str = "") -> str:
    t = (name or "").strip()
    t = t.replace("\n", " ")
    t = re.sub(r"[\s\-\./\\]+", "_", t)
    t = re.sub(r"_+", "_", t).strip("_")
    if upper:
        t = t.upper()
    if prefix:
        t = prefix + t
    return t


def build_pin_table(pins, overrides=None, upper=True, prefix=""):
    """给每个 pin 补上 json 键名，overrides 为 {pin号(str): 名称}。"""
    overrides = overrides or {}
    out = []
    used = {}
    for p in pins:
        override = overrides.get(str(p["pin_no"]))
        if override is not None and str(override).strip() != "":
            jn = str(override).strip()
            src = "manual"
        else:
            jn = normalize(p.get("name", ""), upper=upper, prefix=prefix)
            src = "auto"
        if not jn:
            jn = f"PIN{p['pin_no']}"
            src = "fallback"
        if jn in used:
            jn = f"{jn}_{p['pin_no']}"
            src = "dedup"
        used[jn] = True
        item = dict(p)
        item["json_name"] = jn
        item["name_source"] = src
        out.append(item)
    return out
