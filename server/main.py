#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastAPI 服务：解析 / 生成 / 改 XML / 结果回填。"""

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import settings
from .core import flow_gen, naming, report as report_mod, result as result_mod, tasks as tasks_mod, xml_edit

BASE_DIR = Path(__file__).resolve().parent


def _static_dir() -> Path:
    """打包成 .app / exe 后，静态文件位于 sys._MEIPASS 下。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        return base / "server" / "static"
    return BASE_DIR / "static"


STATIC_DIR = _static_dir()
BACKUP_DIR = settings.app_data_dir() / "backups"

app = FastAPI(title="AutoMeasure")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CfgPatch(BaseModel):
    patch: dict


class ParseReq(BaseModel):
    path: str
    offset: int = 0
    table_index: int = 0


class NamingReq(BaseModel):
    pins: list
    overrides: dict = {}
    upper: bool = True
    prefix: str = ""


class GenReq(BaseModel):
    report_path: str
    table_index: int = 0
    offset: int = 0
    base: str = ""
    dest_dir: str = ""
    group: str = "SMA_Test_CH1"
    pins: list | None = None
    overrides: dict = {}
    upper: bool = True
    prefix: str = ""
    template_path: str = ""
    parts: list = ["dcr", "diode", "ivcurve", "os"]
    opts: dict = {}
    write_json: bool = True
    write_csv: bool = True
    xml_path: str = ""
    enable: bool = False
    task_name: str = "Running"
    xml_mode: str = "auto"


class XmlApplyReq(BaseModel):
    xml_path: str
    label: str
    procedure: str
    enable: bool = False
    task_name: str = "Running"
    mode: str = "auto"


class ResultPreviewReq(BaseModel):
    result_path: str
    report_path: str
    table_index: int = 0
    offset: int = 0
    sub_index: int = 0
    pins: list | None = None
    overrides: dict = {}
    upper: bool = True
    prefix: str = ""
    unit_convert: bool = True
    text_mode: str = "keep"
    decimals: int = 2
    volt_limit: float = 2.0
    ol_gap: float = 0.05
    mega_threshold: float = 1000
    use_mega: bool = True


class ResultApplyReq(BaseModel):
    report_path: str
    sheet: str
    entries: list


def _pins_with_names(rep, overrides, upper, prefix):
    return naming.build_pin_table(rep["pins"], overrides=overrides, upper=upper, prefix=prefix)


@app.get("/api/config")
def get_config():
    data = settings.load()
    data["_config_path"] = str(settings.config_path())
    data["_platform"] = platform.system()
    return data


@app.post("/api/config")
def set_config(req: CfgPatch):
    return settings.save(req.patch)


@app.get("/api/fs/list")
def fs_list(path: str = "", mode: str = "dir", ext: str = ""):
    target = Path(path).expanduser() if path else Path.home()
    if target.is_file():
        target = target.parent
    if not target.exists():
        target = Path.home()
    try:
        dirs, files = [], []
        for entry in sorted(target.iterdir(), key=lambda x: x.name.lower()):
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir():
                    dirs.append({"name": entry.name, "path": str(entry)})
                elif mode == "file":
                    if ext:
                        wanted = [e.strip().lower() for e in ext.split(",") if e.strip()]
                        if entry.suffix.lower() not in wanted:
                            continue
                    files.append({
                        "name": entry.name,
                        "path": str(entry),
                        "size": entry.stat().st_size,
                        "mtime": int(entry.stat().st_mtime),
                    })
            except OSError:
                continue
        roots = []
        if platform.system() == "Windows":
            import string
            for letter in string.ascii_uppercase:
                d = f"{letter}:\\"
                if os.path.exists(d):
                    roots.append({"name": d, "path": d})
        else:
            roots = [{"name": "/", "path": "/"}, {"name": "~", "path": str(Path.home())}]
        return {
            "path": str(target),
            "parent": str(target.parent),
            "home": str(Path.home()),
            "sep": os.sep,
            "dirs": dirs,
            "files": files,
            "roots": roots,
        }
    except PermissionError:
        raise HTTPException(403, f"没有访问权限：{target}")


@app.post("/api/report/parse")
def report_parse(req: ParseReq):
    try:
        rep = report_mod.parse_report(req.path, offset=req.offset, table_index=req.table_index)
    except Exception as e:
        raise HTTPException(400, str(e))
    cfg = settings.load()
    pins = _pins_with_names(rep, cfg.get("name_overrides", {}).get(Path(req.path).name, {}),
                            cfg["json_upper"], cfg["json_prefix"])
    rep["pins"] = pins
    return rep


@app.post("/api/naming/recalc")
def naming_recalc(req: NamingReq):
    return {"pins": naming.build_pin_table(req.pins, overrides=req.overrides,
                                           upper=req.upper, prefix=req.prefix)}


@app.post("/api/generate")
def generate(req: GenReq):
    logs = []
    try:
        rep = report_mod.parse_report(req.report_path, offset=req.offset, table_index=req.table_index)
    except Exception as e:
        raise HTTPException(400, f"解析报表失败：{e}")

    base = (req.base or "").strip()
    if not base:
        base = _safe_base(rep.get("label") or "task")
    if req.pins:
        pins = [p for p in req.pins if p.get("json_name")]
    else:
        pins = _pins_with_names(rep, req.overrides, req.upper, req.prefix)
    ios = [p["json_name"] for p in pins if not p["json_name"].upper().startswith("SMA")]

    logs.append(f"报表 {Path(req.report_path).name}：{len(pins)} 个有效 pin，任务名 {rep.get('label') or '（空）'}")
    if not ios:
        raise HTTPException(400, "没有可用的 pin（命名全部以 SMA 开头或为空）")

    dest = req.dest_dir or str(Path(req.report_path).parent)
    os.makedirs(dest, exist_ok=True)

    json_name = f"GPIO_{base}.json"
    csv_name = f"flow_GPIO_{base}.csv"
    json_path = os.path.join(dest, json_name)
    csv_path = os.path.join(dest, csv_name)

    payload = {req.group: {p["json_name"]: [f"P{p['pin_no']}", f"N{p['pin_no']}"] for p in pins}}
    json_text = json.dumps(payload, ensure_ascii=False, indent=4)
    if req.write_json:
        with open(json_path, "w", encoding="utf-8", newline="") as f:
            f.write(json_text)
        logs.append(f"已写入 {json_path}")

    template_rows = flow_gen.read_template(req.template_path) if req.template_path else None
    if req.template_path and not template_rows:
        logs.append(f"模板文件不可用（{req.template_path}），已回退为内置默认表头")
    header, rows, stats = flow_gen.build_rows(ios, base, template_rows, req.parts, req.opts)
    csv_text = flow_gen.render_csv(header, rows)
    if req.write_csv:
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write(csv_text)
        logs.append(
            f"已写入 {csv_path}（DCR {stats.get('dcr', 0)} 行 / Diode {stats.get('diode', 0)} 行 / "
            f"IVCurve {stats.get('ivcurve', 0)} 行 / OS {stats.get('os', 0)} 行）"
        )

    xml_info = None
    if req.xml_path:
        try:
            xml_info = xml_edit.plan(
                req.xml_path, label=rep.get("label") or base, procedure=csv_name,
                base=base, task_name=req.task_name, enable=req.enable, mode=req.xml_mode,
            )
            xml_info["preview"] = xml_edit.render_preview("", xml_info)
            logs.append(
                f"XML 计划：{'新增 dut' + str(xml_info['index']) if xml_info['action'] == 'add' else '更新同名任务'}"
                f"（label={rep.get('label') or base}）"
            )
        except Exception as e:
            logs.append(f"XML 预览失败：{e}")
            xml_info = {"error": str(e)}

    return {
        "ok": True,
        "base": base,
        "json_path": json_path,
        "csv_path": csv_path,
        "json_name": json_name,
        "csv_name": csv_name,
        "pin_count": len(pins),
        "ios": ios,
        "stats": stats,
        "warnings": rep.get("warnings", []),
        "logs": logs,
        "json_text": json_text,
        "csv_preview": "\n".join(csv_text.splitlines()[:40]),
        "csv_lines": len(csv_text.splitlines()),
        "xml": xml_info,
        "label": rep.get("label") or base,
    }


@app.post("/api/xml/apply")
def xml_apply(req: XmlApplyReq):
    try:
        p = xml_edit.plan(req.xml_path, label=req.label, procedure=req.procedure,
                          task_name=req.task_name, enable=req.enable, mode=req.mode)
        p["task_name"] = req.task_name
        out = xml_edit.apply(req.xml_path, p, backup_root=str(BACKUP_DIR))
    except Exception as e:
        raise HTTPException(400, f"写入 XML 失败：{e}")
    out["action"] = p["action"]
    out["index"] = p["index"]
    return out


@app.post("/api/result/list")
def result_list(req: dict):
    """列出目录里的 csv，按类型过滤（默认只返回测试结果文件）。"""
    directory = req.get("dir") or ""
    kinds = req.get("kinds") or ["result"]
    if not directory or not os.path.isdir(directory):
        return {"files": [], "dir": directory}
    files = []
    for name in os.listdir(directory):
        if not name.lower().endswith(".csv"):
            continue
        full = os.path.join(directory, name)
        info = result_mod.sniff_csv(full)
        if kinds and info["kind"] not in kinds:
            continue
        st = os.stat(full)
        files.append({
            "name": name,
            "path": full,
            "size": st.st_size,
            "mtime": int(st.st_mtime),
            "kind": info["kind"],
            "seq": info["seq"],
            "status": info["status"],
        })
    files.sort(key=lambda x: x["mtime"], reverse=True)
    return {"files": files, "dir": directory}


class IvScanReq(BaseModel):
    dirs: list = []
    downsample: int = 0


@app.post("/api/iv/scan")
def iv_scan(req: IvScanReq):
    """扫描若干目录，读取所有 SMA_IVCurve_<pin>.csv。"""
    series, skipped = [], []
    for d in req.dirs:
        if not d or not os.path.isdir(d):
            skipped.append({"dir": d, "error": "目录不存在"})
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith(".csv"):
                continue
            full = os.path.join(d, fn)
            if result_mod.sniff_csv(full)["kind"] != "ivcurve":
                continue
            try:
                s = result_mod.read_iv_csv(full)
            except Exception as e:  # noqa: BLE001
                skipped.append({"file": full, "error": str(e)})
                continue
            s["source_dir"] = d
            series.append(s)
    return {"series": series, "skipped": skipped, "count": len(series)}


@app.post("/api/tasks/list")
def tasks_list(req: dict):
    try:
        return tasks_mod.list_tasks(
            req.get("xml_path") or "",
            task_name=req.get("task_name") or "Running",
            dest_dir=req.get("dest_dir") or "",
            result_dir=req.get("result_dir") or "",
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))


@app.post("/api/tasks/toggle")
def tasks_toggle(req: dict):
    try:
        return xml_edit.set_enable(
            req.get("xml_path") or "", req.get("key") or "",
            enable=bool(req.get("enable")), backup_root=str(BACKUP_DIR),
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))


@app.post("/api/tasks/delete")
def tasks_delete(req: dict):
    try:
        return tasks_mod.delete_task(
            req.get("xml_path") or "", req.get("key") or "",
            dest_dir=req.get("dest_dir") or "",
            result_dir=req.get("result_dir") or "",
            with_files=bool(req.get("with_files")),
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))


@app.post("/api/result/preview")
def result_preview(req: ResultPreviewReq):
    try:
        rep = report_mod.parse_report(req.report_path, offset=req.offset, table_index=req.table_index)
        pins = req.pins or _pins_with_names(rep, req.overrides, req.upper, req.prefix)
        data = result_mod.read_result(req.result_path)
    except Exception as e:
        raise HTTPException(400, str(e))
    plan = result_mod.build_plan(
        rep, pins, data["records"], sub_index=req.sub_index,
        opts={
            "unit_convert": req.unit_convert,
            "text_mode": req.text_mode,
            "decimals": req.decimals,
            "volt_limit": req.volt_limit,
            "ol_gap": req.ol_gap,
            "mega_threshold": req.mega_threshold,
            "use_mega": req.use_mega,
        },
    )
    summary = {
        "records": len(data["records"]),
        "matched": len(plan["entries"]),
        "unmatched": len(plan["unmatched"]),
        "directions": {
            k: len([e for e in plan["entries"] if e["direction"] == k])
            for k in ("fp", "rp", "dcr")
        },
        "ol": len([e for e in plan["entries"] if e["kind"] == "ol"]),
        "mega": len([e for e in plan["entries"] if e["kind"] == "mega"]),
    }
    return {"entries": plan["entries"], "unmatched": plan["unmatched"],
            "summary": summary, "sheet": rep["sheet"], "sub_headers": rep["sub_headers"]}


@app.post("/api/result/apply")
def result_apply(req: ResultApplyReq):
    try:
        out = result_mod.apply_plan(req.report_path, req.sheet, req.entries, backup_root=str(BACKUP_DIR))
    except PermissionError as e:
        raise HTTPException(400, f"无法写入报表（可能仍在 Excel 中打开）：{e}")
    except Exception as e:
        raise HTTPException(400, str(e))
    return out


@app.post("/api/open")
def open_path(req: dict):
    target = req.get("path") or ""
    if not target or not os.path.exists(target):
        raise HTTPException(400, "路径不存在")
    try:
        if platform.system() == "Windows":
            os.startfile(target)  # noqa: S606
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", target if os.path.isdir(target) else os.path.dirname(target)])
        else:
            subprocess.Popen(["xdg-open", target if os.path.isdir(target) else os.path.dirname(target)])
    except Exception as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


def _safe_base(label: str) -> str:
    t = (label or "").strip()
    t = t.replace(" ", "_")
    keep = "".join(ch for ch in t if ch.isalnum() or ch in "_-.")
    return keep or "task"


if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(STATIC_DIR / "assets")), name="assets")

    @app.get("/")
    def index():
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/{path:path}")
    def static_fallback(path: str):
        f = STATIC_DIR / path
        if f.is_file():
            return FileResponse(str(f))
        return FileResponse(str(STATIC_DIR / "index.html"))


@app.exception_handler(HTTPException)
def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
