<script setup lang="ts">
import { ask } from "./dialog";
import { ref } from "vue";
import { request, HttpError, randomId } from "./common";
const props = defineProps<{ code: string; active: number }>();
const busy = ref(false);
const error = ref("");
const key = "sk-bingo-launch:" + props.code;
type Attempt = { request_id: string; expected_active: number; expires: number };
let pending: Attempt | undefined;
try {
  pending = JSON.parse(sessionStorage.getItem(key) || "null");
} catch {
  /* memory only */
}
function save(attempt?: Attempt) {
  pending = attempt;
  try {
    if (attempt) sessionStorage.setItem(key, JSON.stringify(attempt));
    else sessionStorage.removeItem(key);
  } catch {
    /* memory only */
  }
}
async function start() {
  if (busy.value) return;
  if (pending && pending.expires < Date.now()) save();
  if (
    !pending &&
    props.active &&
    !(await ask({
      title: "Запустить ещё одну сессию?",
      details:
        "У этого бинго уже есть открытая сессия. У новой сессии будут отдельный код, QR-код и результаты.",
      action: "Запустить сессию",
    }))
  )
    return;
  busy.value = true;
  error.value = "";
  try {
    const attempt = pending ?? {
      request_id: randomId(),
      expected_active: props.active,
      expires: Date.now() + 120000,
    };
    save(attempt);
    const run = await request<{ code: string }>(
      "/api/admin/" + props.code + "/runs",
      {
        request_id: attempt.request_id,
        expected_active: attempt.expected_active,
      },
    );
    save();
    location.assign("/e/" + run.code + "/screen");
  } catch (e) {
    if (e instanceof HttpError && !e.transient) save();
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
