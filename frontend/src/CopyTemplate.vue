<script setup lang="ts">
import { ref } from "vue";
import { ask } from "./dialog";
import { request } from "./common";

const props = defineProps<{ code: string; title: string }>();
const busy = ref(false);
const error = ref("");
async function duplicate() {
  if (busy.value) return;
  const heading = await ask({
    title: "Копия бинго",
    details:
      "Скопируются раунды, вопросы, варианты ответов, оформление и тексты карточек. История сессий и результаты останутся в исходном бинго.",
    action: "Создать копию",
    input: {
      label: "Название копии",
      value: ("Копия · " + props.title).slice(0, 120),
      limit: 120,
    },
  });
  if (!heading) return;
  busy.value = true;
  error.value = "";
  try {
    const created = await request<{ code: string }>(
      "/api/admin/" + props.code + "/copy",
      { heading },
    );
    location.assign("/admin?event=" + created.code);
  } catch (e) {
    error.value = (e as Error).message;
    busy.value = false;
  }
}
</script>
<template>
  <button type="button" class="duplicate" :disabled="busy" @click="duplicate">
    {{ busy ? "Копируем…" : "Создать копию" }}
  </button>
  <p v-if="error" role="alert">{{ error }}</p>
</template>
