<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  series: { type: Array, default: () => [] },
  width: { type: Number, default: 900 },
  height: { type: Number, default: 420 }
})

const M = { l: 54, r: 18, t: 14, b: 38 }
const hover = ref(null)

const visible = computed(() => props.series.filter((s) => s.visible && s.points?.length))

const domain = computed(() => {
  const pts = visible.value.flatMap((s) => s.points)
  if (!pts.length) return { x0: -1, x1: 1, y0: -1, y1: 1 }
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity
  for (const [x, y] of pts) {
    if (x < x0) x0 = x
    if (x > x1) x1 = x
    if (y < y0) y0 = y
    if (y > y1) y1 = y
  }
  if (x1 === x0) { x0 -= 1; x1 += 1 }
  const pad = (y1 - y0) * 0.08 || 1
  return { x0, x1, y0: y0 - pad, y1: y1 + pad }
})

function niceTicks(min, max, count = 6) {
  const span = max - min
  if (!isFinite(span) || span <= 0) return [min]
  const raw = span / count
  const mag = Math.pow(10, Math.floor(Math.log10(raw)))
  const norm = raw / mag
  let step = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10
  step *= mag
  const out = []
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) {
    out.push(Math.abs(v) < 1e-9 ? 0 : +v.toFixed(6))
  }
  return out
}

const xTicks = computed(() => niceTicks(domain.value.x0, domain.value.x1, props.width < 700 ? 5 : 8))
const yTicks = computed(() => niceTicks(domain.value.y0, domain.value.y1, 5))

const innerW = computed(() => props.width - M.l - M.r)
const innerH = computed(() => props.height - M.t - M.b)

function sx(v) {
  const d = domain.value
  return M.l + ((v - d.x0) / (d.x1 - d.x0)) * innerW.value
}
function sy(v) {
  const d = domain.value
  return M.t + (1 - (v - d.y0) / (d.y1 - d.y0)) * innerH.value
}

const lines = computed(() =>
  visible.value.map((s) => ({
    id: s.id,
    color: s.color,
    d: s.points.map(([x, y], i) => `${i ? 'L' : 'M'}${sx(x).toFixed(1)} ${sy(y).toFixed(1)}`).join(' '),
    label: s.label
  }))
)

const showDots = computed(() => visible.value.every((s) => s.points.length <= 60))

function onMove(e) {
  const rect = e.currentTarget.getBoundingClientRect()
  const px = ((e.clientX - rect.left) / rect.width) * props.width
  const d = domain.value
  if (px < M.l - 4 || px > props.width - M.r + 4) {
    hover.value = null
    return
  }
  const xv = d.x0 + ((px - M.l) / innerW.value) * (d.x1 - d.x0)
  const rows = visible.value
    .map((s) => {
      let best = null
      for (const p of s.points) {
        if (!best || Math.abs(p[0] - xv) < Math.abs(best[0] - xv)) best = p
      }
      return best ? { label: s.label, color: s.color, x: best[0], y: best[1] } : null
    })
    .filter(Boolean)
  if (!rows.length) {
    hover.value = null
    return
  }
  const anchor = rows[0]
  hover.value = {
    x: sx(anchor.x),
    y: sy(anchor.y),
    left: (sx(anchor.x) / props.width) * 100,
    top: (sy(anchor.y) / props.height) * 100,
    rows
  }
}

function tickFmt(v) {
  return String(Number(v.toFixed(4)))
}

function fmt(v, digits = 3) {
  if (!isFinite(v)) return '—'
  const a = Math.abs(v)
  if (a >= 100) return v.toFixed(1)
  if (a >= 1) return v.toFixed(digits)
  return v.toFixed(digits + 1)
}
</script>

<template>
  <div style="position: relative" @mouseleave="hover = null">
    <svg :viewBox="`0 0 ${width} ${height}`" width="100%" role="img" @mousemove="onMove">
      <title>IV 曲线</title>

      <g stroke="#eef0f3" stroke-width="1">
        <line v-for="t in yTicks" :key="'gy' + t" :x1="M.l" :x2="width - M.r" :y1="sy(t)" :y2="sy(t)" />
      </g>
      <g stroke="#eef0f3" stroke-width="1" stroke-dasharray="2 3">
        <line v-for="t in xTicks" :key="'gx' + t" :x1="sx(t)" :x2="sx(t)" :y1="M.t" :y2="height - M.b" />
      </g>

      <g font-size="11" fill="#8a93a0" font-family="ui-monospace, Menlo, monospace">
        <text v-for="t in yTicks" :key="'ty' + t" :x="M.l - 8" :y="sy(t) + 4" text-anchor="end">{{ tickFmt(t) }}</text>
        <text v-for="t in xTicks" :key="'tx' + t" :x="sx(t)" :y="height - M.b + 16" text-anchor="middle">{{ tickFmt(t) }}</text>
      </g>

      <line :x1="M.l" :x2="width - M.r" :y1="height - M.b" :y2="height - M.b" stroke="#d5dae2" stroke-width="1" />
      <line :x1="M.l" :x2="M.l" :y1="M.t" :y2="height - M.b" stroke="#d5dae2" stroke-width="1" />

      <text :x="M.l + innerW / 2" :y="height - 6" text-anchor="middle" font-size="11" fill="#5a6472">Voltage (mV)</text>
      <text :x="12" :y="M.t + innerH / 2" text-anchor="middle" font-size="11" fill="#5a6472"
            :transform="`rotate(-90 12 ${M.t + innerH / 2})`">Current (mA)</text>

      <path v-for="l in lines" :key="l.id" :d="l.d" fill="none" :stroke="l.color" stroke-width="1.7"
            stroke-linejoin="round" stroke-linecap="round" />
      <template v-if="showDots">
        <g v-for="l in lines" :key="l.id + 'd'">
          <circle v-for="(p, i) in series.find((s) => s.id === l.id).points" :key="i"
                  :cx="sx(p[0])" :cy="sy(p[1])" r="1.5" :fill="l.color" />
        </g>
      </template>

      <g v-if="hover">
        <line :x1="hover.x" :x2="hover.x" :y1="M.t" :y2="height - M.b" stroke="#b0b7c2" stroke-width="1"
              stroke-dasharray="3 3" />
        <circle :cx="hover.x" :cy="hover.y" r="3.5" fill="#fff" :stroke="hover.rows[0].color" stroke-width="2" />
      </g>
    </svg>

    <div v-if="hover" class="ivtip"
         :style="{ left: `min(max(${hover.left}%, 90px), calc(100% - 40px))`, top: `${hover.top}%` }">
      <div class="ivtip-x">V = {{ tickFmt(hover.rows[0].x) }} mV</div>
      <div v-for="(r, i) in hover.rows" :key="i" class="ivtip-row">
        <span class="sw" :style="{ background: r.color }"></span>
        <span class="nm">{{ r.label }}</span>
        <span class="vl">{{ fmt(r.y) }} mA</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ivtip {
  position: absolute;
  transform: translate(-50%, -100%);
  margin-top: -8px;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 7px 10px;
  font-size: 11.5px;
  box-shadow: 0 6px 18px rgba(16, 24, 40, .1);
  pointer-events: none;
  white-space: nowrap;
  z-index: 5;
}
.ivtip-x { color: var(--tx3); font-family: var(--mono); margin-bottom: 4px; }
.ivtip-row { display: flex; align-items: center; gap: 6px; padding: 1px 0; }
.ivtip-row .sw { width: 7px; height: 7px; border-radius: 2px; flex: 0 0 auto; }
.ivtip-row .nm { color: var(--tx2); }
.ivtip-row .vl { margin-left: auto; font-family: var(--mono); color: var(--tx); }
</style>
