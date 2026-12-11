<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { S } from '../store'

const data = ref({ path: '', parent: '', dirs: [], files: [], roots: [], sep: '/' })
const sel = ref('')
const loading = ref(false)
const err = ref('')
const path = ref('')

const sep = computed(() => data.value.sep || '/')
const parts = computed(() => {
  const p = path.value || ''
  if (sep.value === '/') return p.split('/').filter(Boolean)
  const arr = p.split(/[\\/]/).filter(Boolean)
  return arr
})

function pathAt(i) {
  if (sep.value === '/') return '/' + parts.value.slice(0, i + 1).join('/')
  const first = parts.value[0].endsWith(':') ? parts.value[0] + '\\' : parts.value[0]
  return [first, ...parts.value.slice(1, i + 1)].join('\\')
}

async function go(p) {
  loading.value = true
  err.value = ''
  try {
    const q = new URLSearchParams({ path: p || '', mode: S.picker.mode, ext: S.picker.ext || '' })
    const res = await fetch('/api/fs/list?' + q.toString())
    const d = await res.json()
    if (!res.ok) throw new Error(d.error || '读取目录失败')
    data.value = d
    path.value = d.path
    sel.value = ''
  } catch (e) {
    err.value = e.message
  } finally {
    loading.value = false
  }
}

function enter(d) {
  go(d.path)
}

function fmt(f) {
  const kb = f.size / 1024
  const size = kb > 1024 ? (kb / 1024).toFixed(1) + ' MB' : kb.toFixed(0) + ' KB'
  const d = new Date(f.mtime * 1000)
  const p = (n) => String(n).padStart(2, '0')
  return `${size} · ${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

function close() {
  S.picker.open = false
}

function pick(value) {
  if (S.picker.onPick) S.picker.onPick(value)
  close()
}

function chooseDir() {
  pick(path.value)
}

function chooseFile() {
  if (sel.value) pick(sel.value)
}

watch(
  () => S.picker.open,
  (v) => {
    if (v) go(S.picker.path || '')
  },
  { immediate: true }
)

onMounted(() => {
  if (!data.value.path) go(S.picker.path || '')
})
</script>

<template>
  <div class="mask" @click.self="close">
    <div class="modal">
      <div class="modal-head">
        <b>{{ S.picker.title }}</b>
        <button class="btn sm ghost" @click="close">关闭</button>
      </div>

      <div style="padding: 10px 16px 6px">
        <div class="crumb">
          <button v-for="r in data.roots" :key="r.path" @click="go(r.path)">{{ r.name }}</button>
          <span class="sep">/</span>
          <template v-for="(p, i) in parts" :key="i">
            <button @click="go(pathAt(i))">{{ p }}</button>
            <span v-if="i < parts.length - 1" class="sep">/</span>
          </template>
        </div>
        <input class="mono-input" v-model="path" @keyup.enter="go(path)" placeholder="直接输入路径后回车" />
        <div v-if="err" class="hintline warn" style="margin-top: 8px">{{ err }}</div>
      </div>

      <div class="modal-body">
        <div v-if="loading" class="empty" style="border: 0">读取中…</div>
        <template v-else>
          <div v-if="data.parent && data.parent !== path" class="entry" @click="go(data.parent)">
            <span class="ico">↑</span><span class="nm">上级目录</span>
          </div>
          <div v-for="d in data.dirs" :key="d.path" class="entry" @click="enter(d)">
            <span class="ico">▸</span><span class="nm">{{ d.name }}</span>
          </div>
          <div
            v-for="f in data.files"
            :key="f.path"
            class="entry"
            :class="{ sel: sel === f.path }"
            @click="sel = f.path"
            @dblclick="pick(f.path)"
          >
            <span class="ico">·</span>
            <span class="nm">{{ f.name }}</span>
            <span class="meta">{{ fmt(f) }}</span>
          </div>
          <div v-if="!data.dirs.length && !data.files.length" class="empty" style="border: 0">
            此目录下没有可选项
          </div>
        </template>
      </div>

      <div class="modal-foot">
        <div class="hintline" style="flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">
          {{ sel || path }}
        </div>
        <button class="btn" @click="chooseDir">用此目录</button>
        <button v-if="S.picker.mode === 'file'" class="btn primary" :disabled="!sel" @click="chooseFile">
          选择文件
        </button>
      </div>
    </div>
  </div>
</template>
