<script setup>
import { computed, watch } from 'vue'
import { S, scanIv, saveCfg, openPicker, setIvLabel, ensureReport, openPath } from '../store'
import IvChart from '../components/IvChart.vue'

const dirs = computed(() => S.cfg.iv_dirs || [])

const pinSet = computed(() => {
  const set = new Set()
  for (const p of S.pins || []) {
    if (p.name) set.add(String(p.name).toUpperCase())
    if (p.json_name) set.add(String(p.json_name).toUpperCase())
    if (p.signal) set.add(String(p.signal).toUpperCase())
  }
  return set
})

const checked = computed(() =>
  (S.ivSeries || []).map((s) => ({
    s,
    ok: !pinSet.value.size ? null : pinSet.value.has(String(s.pin || '').toUpperCase())
  }))
)
const unknownCount = computed(() => checked.value.filter((x) => x.ok === false).length)
const visibleCount = computed(() => S.ivSeries.filter((s) => s.visible).length)

function addDir() {
  openPicker({
    mode: 'dir',
    title: '添加结果目录',
    path: S.cfg.result_dir || '',
    onPick: (v) => {
      const list = [...dirs.value]
      if (!list.includes(v)) list.push(v)
      saveCfg({ iv_dirs: list })
    }
  })
}

function removeDir(d) {
  saveCfg({ iv_dirs: dirs.value.filter((x) => x !== d) })
}

function useResultDir() {
  const list = [...dirs.value]
  if (S.cfg.result_dir && !list.includes(S.cfg.result_dir)) list.push(S.cfg.result_dir)
  saveCfg({ iv_dirs: list })
}

function toggleAll(v) {
  S.ivSeries.forEach((s) => (s.visible = v))
}

function dirName(p) {
  const parts = String(p || '').split(/[\\/]/).filter(Boolean)
  return parts[parts.length - 1] || p
}

watch(
  () => S.ready,
  async (ready) => {
    if (!ready) return
    await ensureReport()
    if (!S.ivSeries.length && dirs.value.length) scanIv()
  },
  { immediate: true }
)
</script>

<template>
  <div class="body-inner">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title">数据来源</div>
          <div class="card-desc">可添加多个目录，合并不同批次、不同任务的 IV 扫描结果</div>
        </div>
        <div style="display: flex; gap: 6px">
          <button class="btn sm" @click="useResultDir" :disabled="!S.cfg.result_dir">用结果目录</button>
          <button class="btn sm" @click="addDir">添加目录</button>
        </div>
      </div>

      <div v-if="!dirs.length" class="empty" style="padding: 26px">
        <div class="big">还没有数据目录</div>
        <div>添加存有 <code>SMA_IVCurve_&lt;pin&gt;.csv</code> 的文件夹</div>
      </div>
      <div v-else>
        <div v-for="d in dirs" :key="d" class="entry" style="border-radius: 8px">
          <span class="ico">▸</span>
          <span class="nm mono" style="font-family: var(--mono); font-size: 12px">{{ d }}</span>
          <button class="btn sm ghost" @click="removeDir(d)">移除</button>
        </div>
      </div>

      <div class="card-foot">
        <button class="btn primary" :disabled="S.ivBusy || !dirs.length" @click="scanIv">
          {{ S.ivBusy ? '读取中…' : '扫描并载入' }}
        </button>
        <span class="hintline">只识别 SMA_IVCurve_&lt;pin&gt;.csv，结果 csv 与 png 自动忽略</span>
      </div>
    </div>

    <div v-if="S.ivSkipped.length" class="card" style="padding: 12px 18px">
      <div class="hintline warn">跳过 {{ S.ivSkipped.length }} 项：{{ S.ivSkipped.map((x) => x.error).slice(0, 3).join('；') }}</div>
    </div>

    <div v-if="S.ivSeries.length" class="card">
      <div class="card-head">
        <div>
          <div class="card-title">
            IV 曲线
            <span class="chip">{{ S.ivSeries.length }} 条</span>
            <span class="chip accent">显示 {{ visibleCount }}</span>
            <span v-if="unknownCount" class="chip warn">{{ unknownCount }} 个 pin 未在报表中</span>
          </div>
          <div class="card-desc">鼠标悬停查看各曲线在同电压下的电流；标签可改，会记住</div>
        </div>
        <div style="display: flex; gap: 6px">
          <button class="btn sm" @click="toggleAll(true)">全显</button>
          <button class="btn sm" @click="toggleAll(false)">全隐</button>
        </div>
      </div>

      <IvChart :series="S.ivSeries" :height="440" />

      <div class="tablewrap" style="margin-top: 12px; max-height: 300px">
        <table class="tbl">
          <thead>
            <tr>
              <th class="narrow"></th>
              <th style="width: 90px">Pin</th>
              <th style="width: 200px">标签</th>
              <th style="width: 90px">点数</th>
              <th>文件</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in checked" :key="item.s.id">
              <td>
                <label style="display: flex; align-items: center; gap: 6px; cursor: pointer">
                  <input type="checkbox" v-model="item.s.visible" />
                  <span class="dot" :style="{ background: item.s.color, width: '8px', height: '8px' }"></span>
                </label>
              </td>
              <td>
                <span class="pin-tag">{{ item.s.pin || '—' }}</span>
                <span v-if="item.ok === false" class="chip warn" style="margin-left: 4px">未匹配</span>
              </td>
              <td>
                <input type="text" :value="item.s.label" @input="setIvLabel(item.s, $event.target.value)" />
              </td>
              <td class="num">{{ item.s.points.length }}</td>
              <td class="num" style="color: var(--tx3); cursor: pointer" @click="openPath(item.s.file)">
                {{ item.s.name }} · {{ dirName(item.s.source_dir) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-else class="card">
      <div class="empty">
        <div class="big">还没有载入 IV 数据</div>
        <div>添加目录后点“扫描并载入”</div>
      </div>
    </div>
  </div>
</template>
