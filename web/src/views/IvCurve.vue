<script setup>
import { computed, ref, watch } from 'vue'
import {
  S, scanIv, saveCfg, openPicker, setIvLabel, setDirLabel, ensureReport, openPath, dirLabelOf
} from '../store'
import IvChart from '../components/IvChart.vue'

const mode = ref('pin')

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

function pinOk(pin) {
  if (!pinSet.value.size) return null
  return pinSet.value.has(String(pin || '').toUpperCase())
}

const groups = computed(() => {
  const map = new Map()
  for (const s of S.ivSeries) {
    const key = s.pin || s.name
    if (!map.has(key)) map.set(key, [])
    map.get(key).push(s)
  }
  return [...map.entries()]
    .map(([pin, list]) => ({ pin, series: list }))
    .sort((a, b) => String(a.pin).localeCompare(String(b.pin), undefined, { numeric: true }))
})

const unknownCount = computed(() => groups.value.filter((g) => pinOk(g.pin) === false).length)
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

function toggleGroup(g, v) {
  g.series.forEach((s) => (s.visible = v))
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
          <div class="card-desc">给每个目录起个标签（批次号 / 样品号），标签会直接显示在曲线的图例里</div>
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
        <div v-for="d in dirs" :key="d" class="dirrow">
          <input
            class="dirlabel"
            :value="S.cfg.iv_dir_labels?.[d] || ''"
            :placeholder="dirLabelOf(d)"
            @change="setDirLabel(d, $event.target.value)"
            title="目录标签，显示在曲线图例中"
          />
          <span class="dirpath mono">{{ d }}</span>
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
      <div class="hintline warn">
        跳过 {{ S.ivSkipped.length }} 项：{{ S.ivSkipped.map((x) => x.error).slice(0, 3).join('；') }}
      </div>
    </div>

    <template v-if="S.ivSeries.length">
      <div class="card" style="padding: 12px 18px">
        <div style="display: flex; align-items: center; gap: 12px; flex-wrap: wrap">
          <div class="seg">
            <button :class="{ on: mode === 'pin' }" @click="mode = 'pin'">按 pin 分组</button>
            <button :class="{ on: mode === 'all' }" @click="mode = 'all'">全部叠加</button>
          </div>
          <span class="chip">
            {{ S.ivSeries.length }} 条曲线 · {{ groups.length }} 个 pin · 显示 {{ visibleCount }}
          </span>
          <span v-if="unknownCount" class="chip warn">{{ unknownCount }} 个 pin 未在报表中</span>
          <div style="margin-left: auto; display: flex; gap: 6px">
            <button class="btn sm" @click="toggleAll(true)">全显</button>
            <button class="btn sm" @click="toggleAll(false)">全隐</button>
          </div>
        </div>
      </div>

      <div v-if="mode === 'pin'" class="ivgrid">
        <div v-for="g in groups" :key="g.pin" class="card ivpanel">
          <div class="card-head" style="margin-bottom: 6px">
            <div style="display: flex; align-items: center; gap: 8px">
              <span class="pin-tag">{{ g.pin || '未知' }}</span>
              <span class="chip">{{ g.series.length }} 条</span>
              <span v-if="pinOk(g.pin) === false" class="chip warn">未在报表中</span>
            </div>
            <div style="display: flex; gap: 4px">
              <button class="btn sm ghost" @click="toggleGroup(g, true)">显</button>
              <button class="btn sm ghost" @click="toggleGroup(g, false)">隐</button>
            </div>
          </div>

          <IvChart :series="g.series" :width="520" :height="300" />

          <div class="legend">
            <div v-for="s in g.series" :key="s.id" class="lgrow">
              <input type="checkbox" v-model="s.visible" />
              <span class="dot" :style="{ background: s.color, width: '8px', height: '8px' }"></span>
              <input type="text" class="lginput" :value="s.label"
                     @input="setIvLabel(s, $event.target.value)" />
              <span class="lgfile" :title="s.file" @click="openPath(s.file)">{{ s.name }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-else class="card">
        <div class="card-head">
          <div>
            <div class="card-title">全部叠加</div>
            <div class="card-desc">不同 pin 画在同一张图上，用于横向比对；默认还是「按 pin 分组」</div>
          </div>
        </div>
        <IvChart :series="S.ivSeries" :width="900" :height="440" />

        <div class="tablewrap" style="margin-top: 12px; max-height: 320px">
          <table class="tbl">
            <thead>
              <tr>
                <th class="narrow"></th>
                <th style="width: 86px">Pin</th>
                <th style="width: 180px">标签</th>
                <th style="width: 150px">来源目录</th>
                <th style="width: 70px">点数</th>
                <th>文件</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in S.ivSeries" :key="s.id">
                <td>
                  <label style="display: flex; align-items: center; gap: 6px; cursor: pointer">
                    <input type="checkbox" v-model="s.visible" />
                    <span class="dot" :style="{ background: s.color, width: '8px', height: '8px' }"></span>
                  </label>
                </td>
                <td>
                  <span class="pin-tag">{{ s.pin || '—' }}</span>
                  <span v-if="pinOk(s.pin) === false" class="chip warn" style="margin-left: 4px">未匹配</span>
                </td>
                <td><input type="text" :value="s.label" @input="setIvLabel(s, $event.target.value)" /></td>
                <td><span class="chip">{{ s.dirLabel }}</span></td>
                <td class="num">{{ s.points.length }}</td>
                <td class="num" style="color: var(--tx3); cursor: pointer" @click="openPath(s.file)">
                  {{ s.name }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <div v-else class="card">
      <div class="empty">
        <div class="big">还没有载入 IV 数据</div>
        <div>添加目录、填好标签后点“扫描并载入”</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dirrow {
  display: flex; align-items: center; gap: 8px;
  padding: 5px 0;
}
.dirlabel {
  width: 140px; height: 30px; flex: 0 0 auto;
  border: 1px solid var(--line); border-radius: 7px;
  padding: 0 9px; font-size: 12.5px; background: #fff;
}
.dirpath {
  flex: 1; min-width: 0; font-size: 11.5px; color: var(--tx3);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  font-family: var(--mono);
}
.ivgrid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.ivpanel { margin-bottom: 0; }
.legend { margin-top: 8px; border-top: 1px dashed var(--line); padding-top: 8px; }
.lgrow { display: flex; align-items: center; gap: 7px; padding: 2px 0; }
.lginput {
  width: 120px; height: 26px; font-size: 12px;
  border: 1px solid var(--line); border-radius: 6px; padding: 0 7px; background: #fff;
}
.lgfile {
  flex: 1; min-width: 0; font-size: 11px; color: var(--tx3);
  font-family: var(--mono); cursor: pointer;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
</style>
