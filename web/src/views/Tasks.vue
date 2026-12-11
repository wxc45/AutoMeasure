<script setup>
import { computed, watch } from 'vue'
import { S, loadTasks, toggleTask, removeTask, saveCfg, openPath } from '../store'

const ready = computed(() => !!S.cfg.xml_path)

function sizeText(n) {
  if (!n) return '—'
  const kb = n / 1024
  return kb > 1024 ? (kb / 1024).toFixed(1) + ' MB' : kb.toFixed(0) + ' KB'
}

function fmtTime(ts) {
  const d = new Date(ts * 1000)
  const p = (x) => String(x).padStart(2, '0')
  return `${d.getMonth() + 1}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

async function doDelete(task) {
  const withFiles = !!S.cfg.trash_files_on_delete
  const files = [
    ...task.files.map((f) => f.name),
    ...(withFiles ? task.results.map((r) => r.name) : [])
  ]
  const msg = withFiles
    ? `删除任务 ${task.name}（${task.label}）？\n\n以下 ${files.length} 个文件会被移入回收站：\n${files.join('\n') || '（无关联文件）'}`
    : `删除任务 ${task.name}（${task.label}）？\n\n只从 XML 移除，关联文件保留。`
  if (!window.confirm(msg)) return
  try {
    await removeTask(task, withFiles)
  } catch (e) {
    window.alert('删除失败：' + e.message)
  }
}

// 配置是异步载入的，就绪后再拉任务列表
watch(
  () => [S.ready, S.cfg.xml_path],
  ([ready, path]) => {
    if (ready && path) loadTasks()
  },
  { immediate: true }
)
</script>

<template>
  <div class="body-inner">
    <div v-if="!ready" class="card">
      <div class="empty">
        <div class="big">还没有指定任务定义 XML</div>
        <div>在第一步选择 FlowProject.xml 后，这里会列出其中的测试任务</div>
        <button class="btn" style="margin-top: 12px" @click="S.step = 1">去设置</button>
      </div>
    </div>

    <template v-else>
      <div class="card">
        <div class="card-head">
          <div>
            <div class="card-title">
              测试任务
              <span class="chip">{{ S.tasks.length }} 个</span>
            </div>
            <div class="card-desc">
              读取 {{ S.cfg.xml_task_name || 'Running' }} 节点下的 Sequence，并关联同名命令文件与结果文件
            </div>
          </div>
          <div style="display: flex; gap: 8px; align-items: center">
            <label class="switch">
              <input type="checkbox" :checked="S.cfg.trash_files_on_delete"
                     @change="saveCfg({ trash_files_on_delete: $event.target.checked })" />
              <span class="track"></span>
              <span class="hintline">删除时移入回收站</span>
            </label>
            <button class="btn sm" :disabled="S.tasksBusy" @click="loadTasks">
              {{ S.tasksBusy ? '读取中…' : '刷新' }}
            </button>
          </div>
        </div>

        <div v-if="!S.tasks.length" class="empty">
          <div class="big">XML 里没有测试任务</div>
          <div>先到第三步生成一个，或检查目标 Task 节点名是否正确</div>
        </div>

        <div v-else class="tablewrap" style="max-height: none">
          <table class="tbl">
            <thead>
              <tr>
                <th style="width: 70px">任务</th>
                <th style="width: 220px">显示名 label</th>
                <th>命令文件</th>
                <th style="width: 150px">关联结果</th>
                <th style="width: 90px">启用</th>
                <th style="width: 70px"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in S.tasks" :key="t.name + t.label">
                <td><span class="pin-tag">{{ t.name }}</span></td>
                <td>{{ t.label || '—' }}</td>
                <td>
                  <div style="display: flex; flex-wrap: wrap; gap: 4px">
                    <span
                      v-for="f in t.files"
                      :key="f.path"
                      class="chip"
                      :title="f.path"
                      @click="openPath(f.path)"
                      style="cursor: pointer"
                    >
                      {{ f.name }} · {{ sizeText(f.size) }}
                    </span>
                    <span v-if="!t.files.length" class="chip warn">命令文件缺失</span>
                  </div>
                </td>
                <td>
                  <span v-if="t.result_count" class="chip ok" :title="t.results[0]?.name">
                    {{ t.result_count }} 个
                  </span>
                  <span v-else class="chip">无</span>
                  <div v-if="t.results[0]" class="hintline" style="margin-top: 2px">
                    {{ fmtTime(t.results[0].mtime) }}
                  </div>
                </td>
                <td>
                  <label class="switch">
                    <input type="checkbox" :checked="t.enable" @change="toggleTask(t, $event.target.checked)" />
                    <span class="track"></span>
                  </label>
                </td>
                <td>
                  <button class="btn sm danger" @click="doDelete(t)">删除</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="card-foot">
          <button class="btn sm" @click="openPath(S.cfg.xml_path)">打开 XML</button>
          <span class="hintline">停止的任务仍保留在 XML 中，只是 enable="false"</span>
        </div>
      </div>
    </template>
  </div>
</template>
