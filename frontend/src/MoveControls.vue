<script setup lang="ts">
defineProps<{ index: number; count: number; label: string; minimum: number }>();
defineEmits<{ up: []; down: []; remove: [] }>();
</script>
<template>
  <div class="actions-row controls">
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
  gap: 7px;
}
.controls button {
  padding: 10px 12px;
  min-width: 40px;
}
.remove {
  color: #94153e;
}
</style>
