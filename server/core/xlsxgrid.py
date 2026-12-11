#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""xlsx 单元格网格：合并区域展开、文本归一化。"""

import re

import openpyxl


def cell_text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else str(v)
    return str(v).strip()


def norm_key(v) -> str:
    """用于比较表头文本：去空白、下划线、连字符，转小写。"""
    return re.sub(r"[\s_\-]+", "", cell_text(v)).lower()


class SheetGrid:
    def __init__(self, ws):
        self.ws = ws
        self.title = ws.title
        self.max_row = max(ws.max_row, 1)
        self.max_col = max(ws.max_column, 1)
        self._cells = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None:
                    self._cells[(c.row, c.column)] = c.value
        self.merged = list(ws.merged_cells.ranges)
        for rng in self.merged:
            v = self._cells.get((rng.min_row, rng.min_col))
            if v is None:
                continue
            for r in range(rng.min_row, rng.max_row + 1):
                for c in range(rng.min_col, rng.max_col + 1):
                    self._cells.setdefault((r, c), v)

    def raw(self, r, c):
        return self._cells.get((r, c))

    def text(self, r, c) -> str:
        return cell_text(self._cells.get((r, c)))

    def row_texts(self, r):
        return [self.text(r, c) for c in range(1, self.max_col + 1)]

    def first_text_in_row(self, r) -> str:
        for c in range(1, self.max_col + 1):
            t = self.text(r, c)
            if t:
                return t
        return ""


def load_grids(path):
    """返回 (data_only 工作簿, [SheetGrid...])，读取用缓存值。"""
    wb = openpyxl.load_workbook(path, data_only=True)
    grids = [SheetGrid(ws) for ws in wb.worksheets]
    return wb, grids
