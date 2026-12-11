<script setup>
import { S } from '../store'
</script>

<template>
  <div class="toasts">
    <div v-for="t in S.toasts" :key="t.id" class="toast" :class="t.type">
      <div class="t">{{ t.title }}</div>
      <div v-if="t.msg" class="m">{{ t.msg }}</div>
    </div>
  </div>
</template>
