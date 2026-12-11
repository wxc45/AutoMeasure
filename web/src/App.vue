<script setup>
import { computed, onMounted } from 'vue'
import { S, startAuto, generate, previewResult, loadTasks } from './store'
import Step1 from './views/Step1.vue'
import Step2 from './views/Step2.vue'
import Step3 from './views/Step3.vue'
import Step4 from './views/Step4.vue'
import Tasks from './views/Tasks.vue'
import IvCurve from './views/IvCurve.vue'
import Picker from './components/Picker.vue'
import Toasts from './components/Toasts.vue'

const views = { 1: Step1, 2: Step2, 3: Step3, 4: Step4, 5: Tasks, 6: IvCurve }

const flow = computed(() => [
  { i: 1, t: '参数设置', d: '路径与解析规则', done: !!S.cfg.report_path },
  { i: 2, t: '报表解析', d: 'pin 与命名确认', done: S.pins.length > 0 },
  { i: 3, t: '生成任务', d: 'json / csv / XML', done: !!(S.gen && S.gen.ok) },
  { i: 4, t: '结果回填', d: '结果写入报表', done: !!(S.preview && S.preview.applied) }
])

const tools = computed(() => [
  { i: 5, t: '任务管理', d: '启停与删除', done: S.tasks.length > 0 },
  { i: 6, t: 'IV 曲线', d: '合并与比对', done: S.ivSeries.length > 0 }
])

const meta = computed(() => [...flow.value, ...tools.value].find((s) => s.i === S.step) || flow.value[0])
const current = computed(() => views[S.step] || Step1)

function go(i) {
  S.step = i
  if (i === 5) loadTasks()
}

onMounted(async () => {
  const qs = new URLSearchParams(location.search)
  const n = Number(qs.get('step'))
  if (n >= 1 && n <= 6) S.step = n
  await startAuto()
  if (qs.get('autogen') === '1' && S.report) await generate()
  if (qs.get('autopreview') === '1' && S.report) await previewResult()
})
</script>

<template>
  <div class="app">
    <aside class="rail">
      <div class="brand">
        <div class="logo">AM</div>
        <div>
          <div class="btitle">AutoMeasure</div>
          <div class="bsub">自动量测流程助手</div>
        </div>
      </div>

      <button
        v-for="s in flow"
        :key="s.i"
        class="step"
        :class="{ active: S.step === s.i, done: s.done && S.step !== s.i }"
        @click="go(s.i)"
      >
        <span class="num">{{ s.done && S.step !== s.i ? '✓' : s.i }}</span>
        <span class="txt">
          <b>{{ s.t }}</b>
          <i>{{ s.d }}</i>
        </span>
      </button>

      <div class="rail-sep"><span>工具</span></div>

      <button
        v-for="s in tools"
        :key="s.i"
        class="step"
        :class="{ active: S.step === s.i, done: s.done && S.step !== s.i }"
        @click="go(s.i)"
      >
        <span class="num">{{ s.done && S.step !== s.i ? '✓' : '·' }}</span>
        <span class="txt">
          <b>{{ s.t }}</b>
          <i>{{ s.d }}</i>
        </span>
      </button>

      <div class="railfoot">
        <div class="hint">配置自动保存 · {{ S.saving ? '保存中' : '已同步' }}</div>
        <div class="mono">{{ S.cfg._config_path }}</div>
      </div>
    </aside>

    <main class="main">
      <header class="top">
        <div>
          <h1>{{ meta.t }}</h1>
          <p class="sub">{{ meta.d }}</p>
        </div>
        <div class="topright">
          <span v-if="S.report" class="chip accent">{{ S.report.label || '未取到任务名' }}</span>
          <span v-if="S.report" class="chip">{{ S.report.pins.length }} pin</span>
          <span v-if="!S.ready" class="chip"><span class="dot"></span>初始化…</span>
        </div>
      </header>

      <div class="body">
        <component :is="current" />
      </div>
    </main>

    <Picker v-if="S.picker.open" />
    <Toasts />
  </div>
</template>
