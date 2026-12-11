<script setup>
import { computed, ref } from 'vue'
import { S, generate, applyXml, saveCfg, openPath } from '../store'

const tab = ref('json')
const showFull = ref(false)

const base = computed(() => {
  if (S.cfg.base_name) return S.cfg.base_name
  const l = S.report?.label || ''
  return l.trim().replace(/\s+/g, '_')
})

const dest = computed(() => S.cfg.dest_dir || (S.cfg.report_path ? S.cfg.report_path.replace(/[\\/][^\\/]+$/, '') : ''))

const xml = computed(() => S.gen?.xml || null)

async function run() {
  await generate()
  tab.value = 'json'
}

function go(n) {
  S.step = n
}
</script>

<template>
  <div class="body-inner">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title">输出文件</div>
          <div class="card-desc">两个文件同名，json 加 GPIO_ 前缀，csv 加 flow_ 前缀，一并投放到输出目录</div>
        </div>
      </div>

      <div class="grid2">
        <div class="field">
          <div class="fl">
            <label>任务基名</label>
            <span class="fh">决定两个文件名</span>
          </div>
          <div class="fi">
            <input
              class="mono-input"
              :value="S.cfg.base_name"
              :placeholder="base"
              @input="saveCfg({ base_name: $event.target.value })"
            />
          </div>
        </div>
        <div class="field">
          <div class="fl">
            <label>输出目录</label>
            <span class="fh">工程软件读取</span>
          </div>
          <div class="fi">
            <input class="mono-input" :value="dest" readonly />
            <button class="btn sm" :disabled="!dest" @click="openPath(dest)">打开</button>
          </div>
        </div>
      </div>

      <div class="code" style="margin-top: 8px">
        <div>GPIO_{{ base }}.json</div>
        <div>flow_GPIO_{{ base }}.csv</div>
      </div>

      <div class="card-foot">
        <button class="btn primary" :disabled="S.genBusy || !S.report" @click="run">
          {{ S.genBusy ? '生成中…' : '生成 json 与命令 csv' }}
        </button>
        <button class="btn ghost" @click="go(2)">上一步</button>
        <span class="hintline" v-if="!S.report">请先在第二步解析报表</span>
      </div>
    </div>

    <div v-if="S.gen" class="card">
      <div class="card-head">
        <div>
          <div class="card-title">生成结果</div>
          <div class="card-desc">{{ S.gen.pin_count }} 个 pin · 命令表共 {{ S.gen.csv_lines }} 行</div>
        </div>
        <span class="chip ok"><span class="dot"></span>文件已写入</span>
      </div>

      <div class="kv" style="margin-bottom: 12px">
        <span>DCR <b>{{ S.gen.stats.dcr || 0 }}</b></span>
        <span>Diode <b>{{ S.gen.stats.diode || 0 }}</b></span>
        <span>IVCurve <b>{{ S.gen.stats.ivcurve || 0 }}</b></span>
        <span>OpenShort <b>{{ S.gen.stats.os || 0 }}</b></span>
      </div>

      <ul class="log">
        <li v-for="(l, i) in S.gen.logs" :key="i">{{ l }}</li>
      </ul>

      <div
        v-if="S.gen.warnings && S.gen.warnings.length"
        class="hintline warn"
        style="margin-top: 10px"
      >
        {{ S.gen.warnings.join('；') }}
      </div>

      <div class="card-head" style="margin-top: 14px; margin-bottom: 8px">
        <div class="seg">
          <button :class="{ on: tab === 'json' }" @click="tab = 'json'">json 预览</button>
          <button :class="{ on: tab === 'csv' }" @click="tab = 'csv'">csv 预览</button>
        </div>
        <div style="display: flex; gap: 6px">
          <button
            class="btn sm"
            @click="openPath(tab === 'json' ? S.gen.json_path : S.gen.csv_path)"
          >
            定位文件
          </button>
        </div>
      </div>

      <div v-if="tab === 'json'" class="code">{{ S.gen.json_text }}</div>
      <div v-else class="code">{{ S.gen.csv_preview }}<template v-if="S.gen.csv_lines > 40">

…（仅预览前 40 行）</template></div>
    </div>

    <div v-if="S.gen" class="card">
      <div class="card-head">
        <div>
          <div class="card-title">
            任务注册
            <span class="chip" :class="S.gen.xmlApplied ? 'ok' : xml && xml.action === 'update' ? 'warn' : 'accent'">
              {{ S.gen.xmlApplied ? '已写入' : xml && xml.action === 'update' ? '将更新同名任务' : '将新增任务' }}
            </span>
          </div>
          <div class="card-desc">
            {{ xml && xml.error ? '' : `写入 <Task name="${S.cfg.xml_task_name || 'Running'}"> 节点，Config 沿用工程内现有值` }}
          </div>
        </div>
        <button class="btn sm" :disabled="!S.cfg.xml_path" @click="openPath(S.cfg.xml_path)">
          查看 XML
        </button>
      </div>

      <div v-if="!S.cfg.xml_path" class="hintline warn">未设置任务定义 XML 路径，跳过任务注册</div>
      <div v-else-if="xml && xml.error" class="hintline warn">{{ xml.error }}</div>
      <template v-else-if="xml">
        <div class="code add" style="max-height: 220px">{{ xml.block }}</div>
        <div v-if="xml.warnings && xml.warnings.length" class="hintline warn" style="margin-top: 10px">
          {{ xml.warnings.join('；') }}
        </div>
        <div class="card-foot">
          <button class="btn primary" :disabled="S.xmlBusy || S.gen.xmlApplied" @click="applyXml">
            {{ S.gen.xmlApplied ? '已写入' : S.xmlBusy ? '写入中…' : xml.action === 'update' ? '更新同名任务' : '写入 XML' }}
          </button>
          <span v-if="S.gen.lastBackup" class="hintline">已备份：{{ S.gen.lastBackup }}</span>
          <button class="btn ghost" style="margin-left: auto" @click="go(4)">下一步：结果回填</button>
        </div>
      </template>
    </div>
  </div>
</template>
