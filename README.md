# AutoMeasure · 自动量测流程助手

把「报表 → 测试命令 → 工程任务 → 结果回填」这条手工链路收敛成四次点击。
桌面应用（macOS `.app` / Windows exe），本地运行、离线可用、不依赖任何云服务。

> A desktop helper that automates pin-measurement workflows: it parses a pin report
> (xlsx), generates pin-definition JSON and tester command CSV, registers a test task
> in the project XML, then writes measurement results back into the report — with
> unit conversion, rounding and out-of-limit detection.

---

## 它解决什么问题

原本每个 DUT 都要人工做这几件事：

1. 从报表里一个个抄出 pin 号和信号名
2. 手写或改一份 pin 定义 json，再跑脚本生成测试命令 csv
3. 在工程 XML 里复制粘贴一段 `<Sequence>`，改编号、改任务名、改文件名
4. 设备跑完后，对照结果 csv 一条条把数值敲回报表，还要换算 mV→V、Ω→KΩ

这四步现在分别对应界面上的四个页签，参数只需配一次。

## 功能

| 步骤 | 做什么 |
|---|---|
| 参数设置 | 路径与解析规则，全部自动保存 |
| 报表解析 | 按表头文本识别 pin、命名、三个测量方向；命名可逐行修改并记住 |
| 生成任务 | 输出 `GPIO_<基名>.json` + `flow_GPIO_<基名>.csv`，预览后写入工程 XML |
| 结果回填 | 读结果 csv，预览「原值 → 新值 → 单元格」，确认后写回 xlsx |

另外两个工具页：

| 工具 | 做什么 |
|---|---|
| 任务管理 | 列出 XML 中的测试任务，一键启停；删除时可选把命令文件与结果文件一起移入回收站 |
| IV 曲线 | 汇总多个目录的 `SMA_IVCurve_<pin>.csv`，多曲线叠加比对，标签可改 |

几点设计取向：

- **不依赖固定行列号**：报表靠表头文字定位，左右双栏、不规则行距都能吃
- **写完可回溯**：改 XML / 写 xlsx / 删文件前都会留副本或走回收站
- **幂等**：同样的任务名重复注册不会堆出一串重复 `<Sequence>`，而是更新
- **可回填优先**：已有跑好的结果时，不必生成命令文件，直接选报表 + 结果 csv 就能填
- **不误读**：结果 csv 与 IV 数据、png、log 混在同一目录时，按表头特征区分类型

## 快速开始

要求：Python 3.10+；从源码运行需要 Node.js 18+（仅用于构建前端）。

```bash
# macOS / Linux
./start.command

# Windows
start.bat
```

首次运行会自动安装 Python 依赖并构建前端。也可以手动来：

```bash
python3 -m pip install -r requirements.txt
cd web && npm install && npm run build && cd ..
python3 run.py
```

## 打包

```bash
./build_macos.sh          # 产出 dist/AutoMeasure.app
build_windows.bat         # 产出 dist\AutoMeasure.exe
```

## 数据约定

工具靠下面这些结构定位数据，结构对不上就会解析失败，所以这里写清楚。

### 报表 xlsx

```
A1  表格 1                     ← 自由文本
A2  Demo DUT pin measurement   ← 表头行上一行 = 任务标签(label)
A3  /    Pin  Signal  Diode Check (V)  Diode Reverse Check (V)  DCR (KΩ)   ...
A4           P1  P2  Failing Module   ...                                 ← 子表头行
A5  (空行)
A6  命名 23   Signal值   …                          ← 数据行开始
```

- **表头行**：同一行里既有 `Pin` 单元格，又有至少两个可识别的方向单元格（含 `Diode` / `Reverse` / `DCR`）
- **任务标签**：表头行的**上一行**第一个非空文本
- **栏块**：每个 `Pin` 列定义一个栏块，其**左侧一列**为命名列，右侧一列为 Signal
- **方向**：`Diode Check` → 正向电压；`Diode Reverse` → 反向电压；`DCR` → 电阻。同一方向的连续列构成该方向的子列组（示例每方向 3 列，实际列数不限）
- **数据行**：表头行 + N 起，N 默认自动探测（第一个 pin 列为数字的行），可手动覆盖

左右两栏并存时各自独立定位，互不影响。

### 引脚定义 json

```json
{
  "SMA_Test_CH1": {
    "AVDD2": ["P1", "N1"],
    "STROBE": ["P2", "N2"]
  }
}
```

顶层键为分组名（可配置），值为 `["P<pin>", "N<pin>"]`。

### 测试命令 csv

18 列，第一段为初始化流程，其后依次是 DCR / Diode(正+反) / IVCurve / Open-Short 四段。
行结构与 `legacy/generate.py` 完全一致，**模板（表头 + 前 4 行）需自备**：在界面里指定你们的 `Template.csv`；未指定时使用内置默认表头（列名可能与工程实际不同，但列数、列序一致）。

四段可单独开关，测试条件也可改（生成前在第三步的「生成项与参数」里调）：

| 项 | 默认 | 生成到 |
|---|---|---|
| DCR 量程 | `1Mohm` | `SMA_DCR;Net:<pin>;Range:…;Mode:FP` |
| Diode 电流 | `1`（mA） | `SMA_Diode;Net:<pin>;Curr:…;Mode:FP/RP` |
| IV 起止 / 步进 | `-2000 / 2000 / 100`（mV） | `SMA_IVCurve;Net:<pin>;MinVolt:…;MaxVolt:…;step:…` |
| OS 量程 | `1Mohm` | `SMA_OpenShortTest;Net1:…;Net2:…;Range:…` |

### 工程 XML

```xml
<Task name="Running" ...>
  <Sequence name="dut1" label="任务名" enable="false" interval="0" loopRun="false">
    <Procedure>flow_GPIO_xxx.csv</Procedure>
    <Config key="ip">169.254.1.32</Config>
    <Config key="test">test234</Config>
  </Sequence>
</Task>
```

新增任务取 `max(dut N) + 1`；`label` 取自报表标签；`Config` 沿用工程内现有值；注释与缩进原样保留。任务管理页可单独切换 `enable` 或整段删除（删前备份 XML）。

### 结果目录里的文件

一次测试跑完，产物目录通常是这样：

```
dut8 Pass_2026_12_01 17_07_528.csv     ← 测试结果，<Sequence name> Pass/Fail_<时间戳>.csv
log.log
SMA_IVCurve_D0P.csv  / .png            ← 每个 pin 的 IV 扫描数据与图片
SMA_IVCurve_D1N.csv  / .png
...
```

回填页只认结果文件（表头含 `args` 与 `value`），`SMA_IVCurve_*.csv`、`.png`、`.log` 一律忽略；
即便误选 IV 文件，也会提示「缺少 args / value 列」而不是静默读进错误数据。

### 结果 csv

`value` 为测量值，`args` 里 `Net:` 给引脚、`Mode:FP/RP` 区分正反向：

| args 中的测试项 | 映射到报表 |
|---|---|
| `SMA_DCR` | DCR 列 |
| `SMA_Diode ... Mode:FP` | Diode Check 列 |
| `SMA_Diode ... Mode:RP` | Diode Reverse Check 列 |

`SMA_IVCurve` / `SMA_OpenShortTest` 不参与回填。

## 结果矫正

设备输出与报表单位不一致，回填时统一处理（参数都可改，默认值如下）：

| 规则 | 默认 | 说明 |
|---|---|---|
| 小数位 | 2 | 电阻与电压统一保留 2 位 |
| 单位换算 | 开 | mV → V，Ω → KΩ |
| 转 MΩ 阈值 | 1000 KΩ | 超过则改用 MΩ，如 `2.50 MΩ` |
| 电压上限 | 2.0 V | 超过则判定 OL |
| OL 间距 | 0.05 V | 与上限差距小于该值直接写 `OL`，避免出现 `1.99511` 这类贴上限读数 |
| 非数值 | 原样保留 | `open` / `short` 按文本写入，或选择留空 |

## IV 曲线分析

`SMA_IVCurve_<pin>.csv`（列为 `StartTime, set_voltage, IVCurve(mA)`）会被识别为 IV 数据。

默认视图是**按 pin 分组**：一个 pin 一张图，同一 pin 在不同批次 / 不同目录的曲线叠在一起比对——
这正是 IV 比对的主要用途。

- 每个目录可设**标签**（批次号、样品号等），标签直接作为曲线图例名，出现在图上与悬停浮层里
- 单条曲线标签仍可单独改，按文件路径记住；清空则回到目录标签
- 颜色按目录顺序分配，同一目录在每张图上颜色一致
- 需要横向比对不同 pin 时，切到「全部叠加」，所有曲线画在一张图上
- 文件名里的 pin 会与报表 pin 表校验，不在报表中的标「未匹配」，但仍会绘制

## 配置文件

解析规则、路径、矫正参数保存在用户目录，删除即恢复默认：

- macOS `~/Library/Application Support/AutoMeasure/config.json`
- Windows `%APPDATA%\AutoMeasure\config.json`

备份与写入记录在同级的 `backups/` 下。

## 测试

```bash
python3 smoke_test.py
```

测试夹具在运行时现场生成（`tests/make_fixture.py`），不依赖任何真实报表或芯片数据。
覆盖 57 项：报表解析、命名去重、csv 分段行数与参数、XML 幂等写入 / 启停 / 删除、
结果与 IV 文件类型区分、单位换算 / MΩ / OL 判定、单元格定位与落盘。

## 目录结构

```
server/
  main.py            FastAPI 接口
  settings.py        参数持久化
  core/
    xlsxgrid.py      合并单元格展开
    report.py        报表解析
    naming.py        命名规范化
    flow_gen.py      命令 csv 生成
    xml_edit.py      XML 任务注册 / 启停 / 删除
    result.py        结果解析与回填、文件类型识别
    tasks.py         任务与关联文件聚合
    trash.py         删除到系统回收站
web/                 Vue 3 + Vite 前端（构建产物输出到 server/static）
tests/               测试夹具生成器
legacy/generate.py   最初的单文件脚本，仅作行结构参考，运行时不使用
run.py               本地服务 + 原生窗口启动器
```

## 已知限制

- 命令 csv 的表头依赖你们自己的模板文件，仓库不提供
- 一次处理一个 DUT，多台设备并发回填需要分次操作
- 报表子列数按表头下实际列数识别，但回填目标列需在界面里选定（默认记住上次选择）
- 任务管理只读取指定 Task（默认 `Running`）下的 Sequence

## License

[MIT](LICENSE)
