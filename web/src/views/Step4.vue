<script setup>
import { computed, onMounted } from 'vue'
import {
  S,
  listResults,
  previewResult,
  applyResult,
  saveCfg,
  openPath,
  openPicker,
  ensureReport
} from '../store'
import PathField from '../components/PathField.vue'

const DIR_LABEL = { fp: '正向 Diode', rp: '反向 Diode', dcr: 'DCR' }

const up = (k, v) => saveCfg({ [k]: v })

const subOptions = computed(() => {
  const seen = new Map()
  for (const s of S.report?.sub_headers || []) {
    if (!seen.has(s.title)) seen.set(s.title, s.index)
  }
  return [...seen.entries()].map(([title, index]) => ({ title, index }))
})

const entries = computed(() => S.preview?.entries || [])

const summary = computed(() => S.preview?.summary || null)

function fmtTime(ts) {
  const d = new Date(ts * 1000)
  const p = (n) => String(n).padStart(2, '0')
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

function fmtVal(v, unit) {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'number') return `${v}${unit ? ' ' + unit : ''}`
  return String(v)
}

function pickFile() {
  openPicker({
    mode: 'file',
    ext: '.csv',
    title: '选择结果 csv',
    path: S.cfg.result_dir || '',
    onPick: (v) => saveCfg({ last_result_file: v })
  })
}

onMounted(async () => {
  await ensureReport()
  if (!S.files.length) listResults()
})
</script>

<template>
  <div class="body-inner">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title">测试结果</div>
          <div class="card-desc">已有跑好的结果文件时，不必走前三步，这里选好文件即可直接回填</div>
        </div>
        <button class="btn sm" :disabled="!S.cfg.result_dir" @click="listResults()">刷新列表</button>
      </div>

      <PathField
        label="报表文件"
        hint="要写入的 xlsx"
        mode="file"
        ext=".xlsx,.xlsm"
        placeholder="选择报表 xlsx"
        :model-value="S.cfg.report_path"
        @update:model-value="up('report_path', $event)"
        @change="ensureReport()"
      />

      <PathField
        label="结果目录"
        hint="工程软件输出位置"
        mode="dir"
        placeholder="选择一个目录"
        :model-value="S.cfg.result_dir"
        @update:model-value="up('result_dir', $event)"
        @change="listResults()"
      />

      <div class="field">
        <div class="fl">
          <label>结果文件</label>
          <span class="fh">按修改时间倒序</span>
        </div>
        <div class="fi">
          <select
            :value="S.cfg.last_result_file"
            @change="up('last_result_file', $event.target.value)"
          >
            <option value="">— 请选择 —</option>
            <option v-for="f in S.files" :key="f.path" :value="f.path">
              {{ f.name }} · {{ fmtTime(f.mtime) }}
            </option>
          </select>
          <button class="btn sm" @click="pickFile">浏览</button>
          <button
            class="btn sm ghost"
            :disabled="!S.cfg.last_result_file"
            @click="openPath(S.cfg.last_result_file)"
          >
            打开
          </button>
        </div>
      </div>

      <div v-if="!S.files.length && S.cfg.result_dir" class="hintline">
        目录下暂无可选 csv，可点“刷新列表”或直接“浏览”指定文件
      </div>

      <div class="grid2">
        <div class="field">
          <div class="fl">
            <label>回填到</label>
            <span class="fh">每个方向下的子列</span>
          </div>
          <div class="fi">
            <select
              v-if="subOptions.length"
              :value="Number(S.cfg.sub_column) || 0"
              @change="up('sub_column', Number($event.target.value))"
            >
              <option v-for="o in subOptions" :key="o.index" :value="o.index">{{ o.title }}</option>
            </select>
            <input
              v-else
              type="number"
              min="0"
              style="width: 90px"
              :value="S.cfg.sub_column"
              @change="up('sub_column', Number($event.target.value) || 0)"
            />
          </div>
        </div>

        <div class="field">
          <div class="fl">
            <label>非数值</label>
            <span class="fh">open / short</span>
          </div>
          <div class="fi">
            <select
              :value="S.cfg.text_value_mode || 'keep'"
              @change="up('text_value_mode', $event.target.value)"
            >
              <option value="keep">原样写入</option>
              <option value="blank">留空</option>
            </select>
          </div>
        </div>
      </div>

      <details class="adv">
        <summary>结果矫正（单位与数值格式）</summary>
        <div class="grid2" style="margin-top: 8px">
          <div class="field">
            <div class="fl">
              <label>小数位</label>
              <span class="fh">电阻与电压统一</span>
            </div>
            <div class="fi">
              <input
                type="number"
                min="0"
                max="6"
                style="width: 80px"
                :value="S.cfg.value_decimals ?? 2"
                @change="up('value_decimals', Math.max(0, Number($event.target.value) || 0))"
              />
            </div>
          </div>

          <div class="field">
            <div class="fl">
              <label>单位换算</label>
              <span class="fh">mV→V，Ω→KΩ</span>
            </div>
            <div class="fi">
              <label class="switch">
                <input
                  type="checkbox"
                  :checked="S.cfg.convert_unit"
                  @change="up('convert_unit', $event.target.checked)"
                />
                <span class="track"></span>
                <span class="hintline">{{ S.cfg.convert_unit ? '已换算' : '按原值写入' }}</span>
              </label>
            </div>
          </div>

          <div class="field">
            <div class="fl">
              <label>电压上限</label>
              <span class="fh">接近则写 OL</span>
            </div>
            <div class="fi">
              <input
                type="number"
                step="0.1"
                style="width: 80px"
                :value="S.cfg.volt_limit ?? 2"
                @change="up('volt_limit', Number($event.target.value) || 0)"
              />
              <span class="hintline">V</span>
            </div>
          </div>

          <div class="field">
            <div class="fl">
              <label>OL 间距</label>
              <span class="fh">与上限差小于此值</span>
            </div>
            <div class="fi">
              <input
                type="number"
                step="0.01"
                style="width: 80px"
                :value="S.cfg.ol_gap ?? 0.05"
                @change="up('ol_gap', Number($event.target.value) || 0)"
              />
              <span class="hintline">V</span>
            </div>
          </div>

          <div class="field">
            <div class="fl">
              <label>转 MΩ 阈值</label>
              <span class="fh">超过此值用 MΩ</span>
            </div>
            <div class="fi">
              <input
                type="number"
                step="100"
                style="width: 90px"
                :value="S.cfg.mega_threshold ?? 1000"
                @change="up('mega_threshold', Number($event.target.value) || 0)"
              />
              <span class="hintline">KΩ</span>
            </div>
          </div>

          <div class="field">
            <div class="fl"><label>自动发现结果</label></div>
            <div class="fi">
              <label class="switch">
                <input
                  type="checkbox"
                  :checked="S.cfg.auto_watch"
                  @change="up('auto_watch', $event.target.checked)"
                />
                <span class="track"></span>
                <span class="hintline">新文件自动选中</span>
              </label>
            </div>
          </div>
        </div>
      </details>

      <div class="card-foot">
        <button
          class="btn primary"
          :disabled="S.fillBusy || !S.cfg.last_result_file || !S.cfg.report_path"
          @click="previewResult"
        >
          {{ S.fillBusy ? '解析中…' : '解析结果并预览' }}
        </button>
        <button class="btn ghost" :disabled="!S.cfg.report_path" @click="openPath(S.cfg.report_path)">
          打开报表
        </button>
      </div>
    </div>

    <div v-if="S.preview" class="card">
      <div class="card-head">
        <div>
          <div class="card-title">
            回填预览
            <span v-if="S.preview.applied" class="chip ok">已写入 {{ S.preview.applied.written }} 格</span>
          </div>
          <div class="card-desc">
            共 {{ summary.records }} 条测量记录，匹配 {{ summary.matched }} 项，未匹配
            {{ summary.unmatched }} 项
          </div>
        </div>
        <div style="display: flex; gap: 6px; flex-wrap: wrap">
          <span class="chip">正向 {{ summary.directions.fp }}</span>
          <span class="chip">反向 {{ summary.directions.rp }}</span>
          <span class="chip">DCR {{ summary.directions.dcr }}</span>
          <span v-if="summary.ol" class="chip warn">OL {{ summary.ol }}</span>
          <span v-if="summary.mega" class="chip accent">MΩ {{ summary.mega }}</span>
        </div>
      </div>

      <div v-if="S.preview.unmatched.length" class="hintline warn" style="margin-bottom: 10px">
        未匹配：{{ S.preview.unmatched.join('、') }}
      </div>

      <div class="tablewrap">
        <table class="tbl">
          <thead>
            <tr>
              <th style="width: 58px">Pin</th>
              <th style="width: 140px">命名</th>
              <th style="width: 104px">方向</th>
              <th style="width: 66px">单元格</th>
              <th style="width: 120px">原值</th>
              <th style="width: 130px">新值</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(e, i) in entries" :key="i">
              <td><span class="pin-tag">{{ e.pin_no }}</span></td>
              <td class="num">{{ e.json_name }}</td>
              <td>{{ DIR_LABEL[e.direction] || e.direction }}</td>
              <td class="num" style="color: var(--tx3)">{{ e.cell }}</td>
              <td class="num" style="color: var(--tx3)">{{ fmtVal(e.old) }}</td>
              <td class="num" style="font-weight: 500">{{ fmtVal(e.new, e.unit) }}</td>
              <td>
                <span v-if="e.kind === 'ol'" class="chip warn">超上限 → OL</span>
                <span v-else-if="e.kind === 'mega'" class="chip accent">MΩ</span>
                <span v-else-if="e.kind === 'text'" class="chip warn">文本 · {{ e.raw }}</span>
                <span v-else-if="e.kind === 'empty'" class="chip">空值跳过</span>
                <span v-else-if="e.dup" class="chip warn">重复，取最后一个</span>
                <span v-else class="chip ok">就绪</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="card-foot">
        <button class="btn primary" :disabled="S.fillBusy || !entries.length" @click="applyResult">
          写入报表
        </button>
        <span class="hintline">{{ entries.length }} 个单元格将被覆盖，写入前自动备份原文件</span>
      </div>
    </div>

    <div v-else class="card">
      <div class="empty">
        <div class="big">还没有解析结果</div>
        <div>选择结果文件后点击“解析结果并预览”，确认无误再写入报表</div>
      </div>
    </div>
  </div>
</template>
