<script setup lang="ts">
import { ref } from "vue";
import { request } from "./common";
const props = defineProps<{ code: string; active: boolean }>();
const busy = ref(false);
const error = ref("");
async function start() {
  if (busy.value) return;
  if (
    props.active &&
    !confirm(
      "У этого бинго уже есть открытая сессия. Запустить ещё одну с отдельным кодом и результатами?",
    )
  )
    return;
  busy.value = true;
  error.value = "";
  try {
    const run = await request<{ code: string }>(
      "/api/admin/" + props.code + "/runs",
      {},
    );
    location.assign("/e/" + run.code + "/screen");
  } catch (e) {
    error.value = (e as Error).message;
    busy.value = false;
  }
}
</script>
<template>
  <button class="primary start" :disabled="busy" @click="start">
    {{ busy ? "Запускаем…" : active ? "Новая сессия" : "Запустить бинго" }}
  </button>
  <p v-if="error" role="alert">{{ error }}</p>
</template>
