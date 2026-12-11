<script setup>
import { computed, ref } from 'vue'
import { S, parseReport, recalcNames, resetNames, persistOverrides, activePins } from '../store'

const filter = ref('')
const onlyIssue = ref(false)

const rows = computed(() => {
  const q = filter.value.trim().toUpperCase()
  return S.pins.filter((p) => {
    if (onlyIssue.value && p.name_source === 'auto') return false
    if (!q) return true
    return (
      String(p.pin_no).includes(q) ||
      (p.name || '').toUpperCase().includes(q) ||
      (p.json_name || '').toUpperCase().includes(q) ||
      (p.signal || '').toUpperCase().includes(q)
    )
  })
})

const picked = computed(() => S.pins.filter((p) => p.enabled).length)

let timer = null
function editName(p, v) {
  p.json_name = v.trim()
  p.name_source = 'manual'
  S.overrides[p.pin_no] = p.json_name
  clearTimeout(timer)
  timer = setTimeout(() => {
    recalcNames()
    persistOverrides()
  }, 450)
}

function toggleAll(v) {
  S.pins.forEach((p) => (p.enabled = v))
}

function go(n) {
  S.step = n
}
</script>

<template>
  <div class="body-inner">
    <div v-if="!S.report" class="card">
      <div class="empty">
        <div class="big">还没有解析报表</div>
        <div style="margin-bottom: 14px">请先在第一步选择报表文件，或直接点击下方按钮</div>
        <button class="btn primary" :disabled="!S.cfg.report_path" @click="parseReport()">解析报表</button>
      </div>
    </div>

    <template v-else>
      <div class="card">
        <div class="card-head">
          <div>
            <div class="card-title">
              {{ S.report.label || '（表头上方为空）' }}
              <span class="chip accent">任务名 label</span>
            </div>
            <div class="card-desc">
              工作表 {{ S.report.sheet }} · 表头第 {{ S.report.header_row }} 行 · 数据第
              {{ S.report.data_start_row }}–{{ S.report.data_end_row }} 行 · 偏移
              {{ S.report.offset_used }} 行{{ S.report.offset_auto ? '（自动）' : '（手动）' }}
            </div>
          </div>
          <div style="display: flex; gap: 6px">
            <button class="btn sm" @click="resetNames">按规则重算命名</button>
            <button class="btn sm" @click="parseReport()">重新解析</button>
          </div>
        </div>

        <div class="kv" style="margin-bottom: 4px">
          <span>有效 pin <b>{{ S.pins.length }}</b></span>
          <span>已勾选 <b>{{ picked }}</b></span>
          <span>命名列 <b>{{ S.report.blocks.map((b) => b.name_col).join(' / ') }}</b></span>
          <span>引脚列 <b>{{ S.report.blocks.map((b) => b.pin_col).join(' / ') }}</b></span>
          <span style="color: var(--tx3)">
            方向 {{ S.report.blocks[0].directions.map((d) => d.label).join(' · ') }}
          </span>
        </div>

        <div v-if="S.report.warnings.length" class="hintline warn" style="margin-top: 10px">
          {{ S.report.warnings.join('；') }}
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <div class="card-title">Pin 与命名</div>
            <div class="card-desc">json 键名可直接修改，修改结果会记住并在下次解析时沿用</div>
          </div>
          <div style="display: flex; gap: 6px; align-items: center">
            <input
              v-model="filter"
              placeholder="筛选 pin / 命名 / 信号"
              style="width: 200px; height: 28px; font-size: 12px"
            />
            <button class="btn sm" @click="toggleAll(true)">全选</button>
            <button class="btn sm" @click="toggleAll(false)">全不选</button>
          </div>
        </div>

        <div class="tablewrap">
          <table class="tbl">
            <thead>
              <tr>
                <th class="narrow">
                  <input
                    type="checkbox"
                    :checked="picked === S.pins.length"
                    @change="toggleAll($event.target.checked)"
                  />
                </th>
                <th style="width: 64px">Pin</th>
                <th style="width: 170px">报表命名</th>
                <th style="width: 190px">json 键名</th>
                <th>Signal</th>
                <th style="width: 70px">栏块</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in rows" :key="p.pin_no">
                <td>
                  <input type="checkbox" v-model="p.enabled" />
                </td>
                <td><span class="pin-tag">{{ p.pin_no }}</span></td>
                <td :style="{ color: p.name === 'GND' ? 'var(--tx3)' : 'inherit' }">
                  {{ p.name || '—' }}
                </td>
                <td>
                  <input
                    type="text"
                    :value="p.json_name"
                    :style="{ borderColor: p.name_source === 'manual' ? 'var(--accent)' : '' }"
                    @input="editName(p, $event.target.value)"
                  />
                </td>
                <td class="num" style="color: var(--tx3)">{{ p.signal || '—' }}</td>
                <td><span class="chip">{{ p.block === 0 ? '左' : '右' }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="card-foot">
          <button class="btn ghost" @click="go(1)">上一步</button>
          <button class="btn primary" :disabled="!picked" @click="go(3)">下一步：生成文件</button>
          <span class="hintline" v-if="!picked">至少选择一个 pin</span>
        </div>
      </div>
    </template>
  </div>
</template>
