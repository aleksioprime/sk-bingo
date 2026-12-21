<script setup lang="ts">
defineProps<{ index: number; count: number; label: string; minimum: number }>();
defineEmits<{ up: []; down: []; remove: [] }>();
</script>
<template>
  <div class="line controls">
    <button
      class="small"
      :disabled="index === 0"
      :aria-label="label + ' выше'"
      title="Переместить выше"
      @click="$emit('up')"
    >
      ↑
    </button>
    <button
      class="small"
      :disabled="index === count - 1"
      :aria-label="label + ' ниже'"
      title="Переместить ниже"
      @click="$emit('down')"
    >
      ↓
    </button>
    <button
      class="small remove"
      :disabled="count <= minimum"
      :aria-label="'Удалить ' + label"
      @click="$emit('remove')"
    >
      Удалить
    </button>
  </div>
</template>
<style scoped>
.controls {
  gap: 4px;
}
.controls button {
  padding: 9px 12px;
}
.remove {
  color: #94153e;
}
</style>
