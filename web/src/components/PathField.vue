<script setup>
import { S, openPicker } from '../store'

const props = defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, default: '' },
  hint: { type: String, default: '' },
  mode: { type: String, default: 'file' },
  ext: { type: String, default: '' },
  placeholder: { type: String, default: '' },
  disabled: { type: Boolean, default: false }
})
const emit = defineEmits(['update:modelValue', 'change'])

function set(v) {
  emit('update:modelValue', v)
  emit('change', v)
}

function browse() {
  openPicker({
    mode: props.mode,
    ext: props.ext,
    title: props.label,
    path: props.modelValue || S.cfg.report_path || '',
    onPick: set
  })
}
</script>

<template>
  <div class="field">
    <div class="fl">
      <label>{{ label }}</label>
      <span v-if="hint" class="fh">{{ hint }}</span>
    </div>
    <div class="fi">
      <input
        class="mono-input"
        :value="modelValue"
        :title="modelValue"
        :placeholder="placeholder"
        :disabled="disabled"
        spellcheck="false"
        @input="set($event.target.value)"
      />
      <button class="btn sm" @click="browse" :disabled="disabled">浏览</button>
    </div>
  </div>
</template>
