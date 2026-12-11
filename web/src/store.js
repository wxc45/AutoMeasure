import { reactive } from 'vue'

export const S = reactive({
  cfg: {},
  ready: false,
  step: 1,
  saving: false,
  report: null,
  pins: [],
  overrides: {},
  gen: null,
  genBusy: false,
  xmlBusy: false,
  fillBusy: false,
  files: [],
  preview: null,
  picker: { open: false },
  toasts: []
})

let toastSeq = 0

export function toast(title, msg = '', type = 'info', ttl = 3200) {
  const id = ++toastSeq
  S.toasts.push({ id, title, msg, type })
  setTimeout(() => {
    const i = S.toasts.findIndex((t) => t.id === id)
    if (i >= 0) S.toasts.splice(i, 1)
  }, ttl)
}

async function req(url, body, method) {
  const opt = { method: method || (body === undefined ? 'GET' : 'POST') }
  if (body !== undefined) {
    opt.headers = { 'Content-Type': 'application/json' }
    opt.body = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(url, opt)
  } catch (e) {
    throw new Error('无法连接本地服务，请重启程序')
  }
  let data = null
  try {
    data = await res.json()
  } catch (e) {
    data = null
  }
  if (!res.ok) {
    throw new Error((data && data.error) || `请求失败（${res.status}）`)
  }
  return data
}

export function baseName(p) {
  if (!p) return ''
  return p.split(/[\\/]/).pop()
}

export async function loadConfig() {
  const cfg = await req('/api/config')
  S.cfg = cfg
  S.ready = true
}

let saveTimer = null
export function saveCfg(patch = {}) {
  Object.assign(S.cfg, patch)
  clearTimeout(saveTimer)
  saveTimer = setTimeout(async () => {
    S.saving = true
    try {
      const plain = JSON.parse(JSON.stringify(S.cfg))
      await req('/api/config', { patch: plain })
    } catch (e) {
      toast('配置保存失败', e.message, 'err')
    } finally {
      setTimeout(() => (S.saving = false), 350)
    }
  }, 350)
}

export async function parseReport(quiet = false) {
  if (!S.cfg.report_path) {
    if (!quiet) toast('请先选择报表文件', '第一步设置报表路径', 'err')
    return
  }
  try {
    const res = await req('/api/report/parse', {
      path: S.cfg.report_path,
      offset: Number(S.cfg.data_row_offset) || 0,
      table_index: Number(S.cfg.table_index) || 0
    })
    S.report = res
    S.overrides = {}
    S.gen = null
    const saved = (S.cfg.name_overrides || {})[baseName(S.cfg.report_path)] || {}
    S.pins = res.pins.map((p) => ({
      ...p,
      enabled: true,
      json_name: saved[p.pin_no] || p.json_name
    }))
    if (!quiet) toast('解析完成', `共 ${res.pins.length} 个 pin`, 'ok')
  } catch (e) {
    S.report = null
    S.pins = []
    toast('解析失败', e.message, 'err', 6000)
  }
}

export async function recalcNames() {
  if (!S.pins.length) return
  try {
    const res = await req('/api/naming/recalc', {
      pins: S.pins.map(({ enabled, ...rest }) => rest),
      overrides: S.overrides,
      upper: S.cfg.json_upper,
      prefix: S.cfg.json_prefix
    })
    const map = {}
    for (const p of res.pins) map[p.pin_no] = p
    S.pins = S.pins.map((p) => {
      const n = map[p.pin_no]
      return n ? { ...p, ...n, enabled: p.enabled } : p
    })
  } catch (e) {
    toast('命名计算失败', e.message, 'err')
  }
}

export function resetNames() {
  S.overrides = {}
  recalcNames()
  persistOverrides()
}

export function persistOverrides() {
  const key = baseName(S.cfg.report_path)
  const ov = {}
  for (const p of S.pins) ov[p.pin_no] = p.json_name
  const all = { ...(S.cfg.name_overrides || {}) }
  all[key] = ov
  saveCfg({ name_overrides: all })
}

export function activePins() {
  return S.pins.filter((p) => p.enabled && p.json_name).map(({ enabled, ...rest }) => rest)
}

export async function generate() {
  if (!S.report) {
    toast('请先解析报表', '第二步确认 pin 与命名', 'err')
    return
  }
  S.genBusy = true
  try {
    const res = await req('/api/generate', {
      report_path: S.cfg.report_path,
      table_index: Number(S.cfg.table_index) || 0,
      offset: Number(S.cfg.data_row_offset) || 0,
      base: S.cfg.base_name,
      dest_dir: S.cfg.dest_dir,
      group: S.cfg.signal_group,
      pins: activePins(),
      overrides: S.overrides,
      upper: S.cfg.json_upper,
      prefix: S.cfg.json_prefix,
      template_path: S.cfg.template_path,
      write_json: true,
      write_csv: true,
      xml_path: S.cfg.xml_path,
      enable: !!S.cfg.xml_enable,
      task_name: S.cfg.xml_task_name || 'Running',
      xml_mode: 'auto'
    })
    S.gen = res
    persistOverrides()
    toast('生成完成', `${res.json_name} · ${res.csv_lines} 行命令`, 'ok')
  } catch (e) {
    toast('生成失败', e.message, 'err', 6000)
  } finally {
    S.genBusy = false
  }
}

export async function applyXml() {
  if (!S.gen || !S.cfg.xml_path) return
  S.xmlBusy = true
  try {
    const res = await req('/api/xml/apply', {
      xml_path: S.cfg.xml_path,
      label: S.gen.label,
      procedure: S.gen.csv_name,
      enable: !!S.cfg.xml_enable,
      task_name: S.cfg.xml_task_name || 'Running',
      mode: 'auto'
    })
    toast(
      res.action === 'add' ? '已新增测试任务' : '已更新同名任务',
      res.index ? `dut${res.index} · ${S.gen.csv_name}` : S.gen.csv_name,
      'ok'
    )
    if (res.backup) S.gen.lastBackup = res.backup
    S.gen.xmlApplied = true
  } catch (e) {
    toast('写入 XML 失败', e.message, 'err', 6000)
  } finally {
    S.xmlBusy = false
  }
}

export async function listResults() {
  if (!S.cfg.result_dir) {
    S.files = []
    return
  }
  try {
    const res = await req('/api/result/list', { dir: S.cfg.result_dir })
    S.files = res.files || []
  } catch (e) {
    toast('读取结果目录失败', e.message, 'err')
  }
}

export async function ensureReport() {
  if (S.report) return true
  if (!S.cfg.report_path) return false
  await parseReport(true)
  return !!S.report
}

export async function previewResult() {
  if (!S.cfg.report_path) {
    toast('请先选择报表文件', '第四步顶部可直接选', 'err')
    return
  }
  if (!S.cfg.last_result_file) {
    toast('请选择结果文件', '可先刷新列表', 'err')
    return
  }
  S.fillBusy = true
  try {
    const saved = (S.cfg.name_overrides || {})[baseName(S.cfg.report_path)] || {}
    const ov = Object.keys(S.overrides).length ? S.overrides : saved
    const res = await req('/api/result/preview', {
      result_path: S.cfg.last_result_file,
      report_path: S.cfg.report_path,
      table_index: Number(S.cfg.table_index) || 0,
      offset: Number(S.cfg.data_row_offset) || 0,
      sub_index: Number(S.cfg.sub_column) || 0,
      pins: S.pins.length ? activePins() : null,
      overrides: ov,
      upper: S.cfg.json_upper,
      prefix: S.cfg.json_prefix,
      unit_convert: !!S.cfg.convert_unit,
      text_mode: S.cfg.text_value_mode || 'keep',
      decimals: S.cfg.value_decimals ?? 2,
      volt_limit: S.cfg.volt_limit ?? 2,
      ol_gap: S.cfg.ol_gap ?? 0.05,
      mega_threshold: S.cfg.mega_threshold ?? 1000,
      use_mega: S.cfg.use_mega !== false
    })
    S.preview = res
    toast('结果解析完成', `匹配 ${res.summary.matched} 项`, 'ok')
  } catch (e) {
    S.preview = null
    toast('解析结果失败', e.message, 'err', 6000)
  } finally {
    S.fillBusy = false
  }
}

export async function applyResult() {
  if (!S.preview || !S.preview.entries.length) return
  S.fillBusy = true
  try {
    const res = await req('/api/result/apply', {
      report_path: S.cfg.report_path,
      sheet: S.preview.sheet,
      entries: S.preview.entries
    })
    toast('已写入报表', `${res.written} 个单元格${res.backup ? '，已备份原文件' : ''}`, 'ok', 5000)
    S.preview = { ...S.preview, entries: [], applied: res }
  } catch (e) {
    toast('写入报表失败', e.message, 'err', 7000)
  } finally {
    S.fillBusy = false
  }
}

export async function openPath(path) {
  try {
    await req('/api/open', { path })
  } catch (e) {
    toast('打开失败', e.message, 'err')
  }
}

export function openPicker(opts) {
  S.picker = {
    open: true,
    mode: opts.mode || 'file',
    ext: opts.ext || '',
    title: opts.title || '选择',
    path: opts.path || S.cfg.report_path || '',
    onPick: opts.onPick
  }
}

export async function startAuto() {
  try {
    await loadConfig()
    if (S.cfg.report_path) await parseReport(true)
    await listResults()
    startWatch()
  } catch (e) {
    toast('初始化失败', e.message, 'err')
  }
}

let watchTimer = null
let lastTopMtime = 0

export function startWatch() {
  stopWatch()
  watchTimer = setInterval(async () => {
    if (!S.cfg.auto_watch || !S.cfg.result_dir) return
    try {
      const res = await req('/api/result/list', { dir: S.cfg.result_dir })
      const files = res.files || []
      S.files = files
      const top = files[0]
      if (!top) return
      if (lastTopMtime && top.mtime > lastTopMtime) {
        saveCfg({ last_result_file: top.path })
        toast('发现新的测试结果', top.name, 'ok', 5000)
      }
      lastTopMtime = Math.max(lastTopMtime, top.mtime)
    } catch (e) {
      /* 静默 */
    }
  }, 6000)
}

export function stopWatch() {
  if (watchTimer) clearInterval(watchTimer)
  watchTimer = null
}
