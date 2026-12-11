<script setup>
import { computed } from 'vue'
import { S, saveCfg, parseReport } from '../store'
import PathField from '../components/PathField.vue'

const up = (k, v) => saveCfg({ [k]: v })

const offsetHint = computed(() => {
  if (S.report && S.report.offset) return `自动探测 ${S.report.offset} 行`
  return '0 = 自动探测'
})

const tables = computed(() => S.report?.tables_summary || [])

async function next() {
  if (!S.cfg.report_path) return
  await parseReport()
  if (S.report) S.step = 2
}
</script>

<template>
  <div class="body-inner">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title">文件与目录</div>
          <div class="card-desc">选择报表、工程任务定义文件，以及两个交付目录</div>
        </div>
        <span class="chip" :class="S.saving ? 'accent' : 'ok'">
          <span class="dot"></span>{{ S.saving ? '保存中' : '已自动保存' }}
        </span>
      </div>

      <PathField
        label="报表文件"
        hint="人工填写的 xlsx"
        mode="file"
        ext=".xlsx,.xlsm"
        placeholder="选择报表 xlsx"
        :model-value="S.cfg.report_path"
        @update:model-value="up('report_path', $event)"
      />
      <PathField
        label="任务定义 XML"
        hint="FlowProject.xml"
        mode="file"
        ext=".xml"
        placeholder="选择工程软件的任务定义文件"
        :model-value="S.cfg.xml_path"
        @update:model-value="up('xml_path', $event)"
      />
      <PathField
        label="输出目录"
        hint="json 与 csv 投放位置"
        mode="dir"
        placeholder="留空则与报表同目录"
        :model-value="S.cfg.dest_dir"
        @update:model-value="up('dest_dir', $event)"
      />
      <PathField
        label="结果目录"
        hint="工程软件写结果 csv 的位置"
        mode="dir"
        placeholder="选择一个目录"
        :model-value="S.cfg.result_dir"
        @update:model-value="up('result_dir', $event)"
      />
      <PathField
        label="表头模板"
        hint="可选，Template.csv"
        mode="file"
        ext=".csv"
        placeholder="留空则使用内置默认表头"
        :model-value="S.cfg.template_path"
        @update:model-value="up('template_path', $event)"
      />
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title">解析规则</div>
          <div class="card-desc">按表头文本识别，无需固定行列号</div>
        </div>
        <span v-if="S.report" class="chip ok">
          <span class="dot"></span>已解析 {{ S.report.pins.length }} pin
        </span>
      </div>

      <div class="grid2">
        <div class="field">
          <div class="fl">
            <label>数据行偏移</label>
            <span class="fh">{{ offsetHint }}</span>
          </div>
          <div class="fi">
            <input
              type="number"
              min="0"
              max="20"
              style="width: 92px"
              :value="S.cfg.data_row_offset"
              @change="up('data_row_offset', Number($event.target.value) || 0)"
            />
            <span class="hintline">表头行 + N 为第一个数据行</span>
          </div>
        </div>

        <div class="field">
          <div class="fl">
            <label>表头块</label>
            <span class="fh">同一文件多个表时选择</span>
          </div>
          <div class="fi">
            <select
              v-if="tables.length > 1"
              :value="S.cfg.table_index || 0"
              @change="up('table_index', Number($event.target.value))"
            >
              <option v-for="t in tables" :key="t.index" :value="t.index">
                第{{ t.index + 1 }}块 · 第{{ t.header_row }}行 · {{ t.pin_count }} pin
              </option>
            </select>
            <span v-else class="hintline">未发现多个表头块</span>
          </div>
        </div>

        <div class="field">
          <div class="fl">
            <label>信号分组名</label>
            <span class="fh">json 顶层键</span>
          </div>
          <div class="fi">
            <input
              class="mono-input"
              :value="S.cfg.signal_group"
              @input="up('signal_group', $event.target.value)"
            />
          </div>
        </div>

        <div class="field">
          <div class="fl">
            <label>命名前缀</label>
            <span class="fh">可选，如 PP_</span>
          </div>
          <div class="fi">
            <input
              class="mono-input"
              :value="S.cfg.json_prefix"
              placeholder="不填则不加前缀"
              @input="up('json_prefix', $event.target.value)"
            />
          </div>
        </div>

        <div class="field">
          <div class="fl"><label>命名转大写</label></div>
          <div class="fi">
            <label class="switch">
              <input
                type="checkbox"
                :checked="S.cfg.json_upper"
                @change="up('json_upper', $event.target.checked)"
              />
              <span class="track"></span>
              <span class="hintline">连字符自动转下划线</span>
            </label>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title">生成与任务注册</div>
          <div class="card-desc">产出 GPIO_&lt;基名&gt;.json 与 flow_GPIO_&lt;基名&gt;.csv，并在 XML 中新建任务</div>
        </div>
      </div>

      <div class="grid2">
        <div class="field">
          <div class="fl">
            <label>任务基名</label>
            <span class="fh">留空则取报表标题</span>
          </div>
          <div class="fi">
            <input
              class="mono-input"
              :value="S.cfg.base_name"
              placeholder="如 Spectre_MEM_T"
              @input="up('base_name', $event.target.value)"
            />
          </div>
        </div>

        <div class="field">
          <div class="fl">
            <label>目标 Task</label>
            <span class="fh">Sequence 写入该节点</span>
          </div>
          <div class="fi">
            <input
              class="mono-input"
              :value="S.cfg.xml_task_name"
              placeholder="Running"
              @input="up('xml_task_name', $event.target.value)"
            />
          </div>
        </div>

        <div class="field">
          <div class="fl"><label>新任务默认启用</label></div>
          <div class="fi">
            <label class="switch">
              <input
                type="checkbox"
                :checked="S.cfg.xml_enable"
                @change="up('xml_enable', $event.target.checked)"
              />
              <span class="track"></span>
              <span class="hintline">{{ S.cfg.xml_enable ? 'enable="true"' : 'enable="false"' }}</span>
            </label>
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="padding: 12px 18px">
      <div class="card-foot" style="margin: 0; padding: 0; border: 0">
        <button class="btn primary" :disabled="!S.cfg.report_path" @click="next">
          下一步：解析报表
        </button>
        <button class="btn ghost" @click="S.step = 4">直接去回填结果</button>
        <span class="hintline">所有参数会随修改自动保存；回填相关的矫正参数在第四步</span>
      </div>
    </div>
  </div>
</template>
