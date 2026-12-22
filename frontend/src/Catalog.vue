<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import { request, templateLabel } from "./common";

import CopyTemplate from "./CopyTemplate.vue";
import Launch from "./Launch.vue";
type Entry = {
  active_code: string | null;
  active_count: number;
  runs: number;
  code: string;
  state: "open" | "closed";
  published: boolean;
  current: boolean;
  title: string;
  occasion: string;
  subtitle: string;
  rounds: number;
  questions: number;
};
const entries = ref<Entry[]>([]);
const loading = ref(false);
const error = ref("");
async function refresh() {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    entries.value = await request<Entry[]>("/api/events");
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    loading.value = false;
  }
}
onMounted(() => {
  refresh();
  window.addEventListener("focus", refresh);
  window.addEventListener("pageshow", refresh);
});
onUnmounted(() => {
  window.removeEventListener("focus", refresh);
  window.removeEventListener("pageshow", refresh);
});
const plural = new Intl.PluralRules("ru");
function count(n: number, one: string, few: string, many: string) {
  const key = plural.select(n);
  return n + " " + (key === "one" ? one : key === "few" ? few : many);
}
</script>
<template>
  <div class="catalog">
    <div class="line heading">
      <h1>Мои бинго</h1>
      <div class="actions-row">
        <a class="create" href="/admin?new">Новое бинго</a>
        <button class="small" @click="refresh" :disabled="loading">
          {{ loading ? "Загрузка…" : "Обновить" }}
        </button>
      </div>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <div v-else-if="!loading && !entries.length" class="box">
      <h2>Пока нет бинго</h2>
      <p>
        Нажмите «Новое бинго» или загрузите вопросы из JSON через «Управление».
      </p>
    </div>
    <ul>
      <li
        v-for="e in entries"
        :key="e.code"
        :class="{ current: e.current, closed: e.state === 'closed' }"
      >
        <div class="details">
          <div class="badges">
            <strong>{{
              e.current
                ? "Текущее бинго"
                : e.state === "open"
                  ? "Доступно для запуска"
                  : "Запуск отключён"
            }}</strong>
            <span v-if="templateLabel(e.code)">#{{ e.code }}</span>
          </div>
          <p class="occasion">{{ e.occasion }}</p>
          <h2>{{ e.title }}</h2>
          <p class="subtitle">{{ e.subtitle }}</p>
          <p class="counts">
            {{ count(e.rounds, "раунд", "раунда", "раундов") }} ·
            {{ count(e.questions, "вопрос", "вопроса", "вопросов") }}
          </p>
          <p v-if="e.runs">
            Сессий · {{ e.runs }}
            <span v-if="e.active_count"> · Открыто {{ e.active_count }}</span>
          </p>
          <div class="actions">
            <Launch
              v-if="e.state === 'open'"
              :code="e.code"
              :active="e.active_count"
            />
            <a
              v-if="e.active_code"
              class="project"
              :href="'/e/' + e.active_code + '/screen'"
              >{{
                e.active_count > 1 ? "Последняя сессия" : "Продолжить сессию"
              }}</a
            >
            <a :href="'/settings/' + e.code + '#history'">История</a>
            <a :href="'/settings/' + e.code">Настройки</a>
            <CopyTemplate :code="e.code" :title="e.title" />
          </div>
        </div>
        <div v-if="e.current" aria-hidden="true" class="ticket">
          <span
            v-for="(v, i) in [
              '✓',
              '12',
              '03',
              '08',
              '✓',
              '16',
              '21',
              '05',
              '✓',
            ]"
            :key="i"
            :class="{ mark: v === '✓' }"
            >{{ v }}</span
          >
        </div>
      </li>
    </ul>
  </div>
</template>
<style scoped>
.heading {
  margin: clamp(12px, 3vw, 34px) 0 16px;
}
.create {
  background: var(--p);
  color: white;
  border-radius: 14px;
  padding: 12px 18px;
  font-weight: bold;
  text-decoration: none;
}
.create:hover,
.create:focus-visible {
  outline: 2px solid var(--p);
  outline-offset: 3px;
}
h1 {
  color: inherit;
  font-size: clamp(36px, 5vw, 58px);
}
ul {
  list-style: none;
  padding: 0;
  margin: 0 0 36px;
  display: grid;
  gap: 18px;
}
li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 40px;
  padding: clamp(20px, 4vw, 48px);
  border-radius: 26px;
  background: #f2ecff;
  overflow-wrap: anywhere;
  min-width: 0;
}
.current {
  background: var(--p);
  color: white;
}
.closed {
  background: #f5f4f8;
}
.details {
  min-width: 0;
}
.badges,
.actions {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
  font-weight: bold;
}
.badges,
.counts,
.occasion {
  font-size: 15px;
}
.badges strong {
  background: #c9f4e9;
  color: #06584e;
  padding: 6px 12px;
  border-radius: 20px;
}
.current strong,
.current .actions :deep(.start),
.mark {
  background: #e2fb60;
  color: #371168;
}
.closed strong {
  background: #e1ddeb;
  color: #514269;
}
.occasion {
  margin: 24px 0 4px;
}
h2 {
  font-size: clamp(28px, 3.8vw, 42px);
}
.current h2 {
  font-size: clamp(33px, 5vw, 60px);
}
.subtitle {
  font-size: clamp(18px, 2vw, 24px);
}
.current .counts,
.current .occasion {
  color: #e7dcff;
}
.actions {
  margin-top: 24px;
  gap: 10px;
}
.actions a {
  padding: 12px 16px;
  border-radius: 14px;
  color: inherit;
  text-underline-offset: 4px;
}
.actions :deep(.duplicate) {
  background: white;
  color: var(--p);
  padding: 12px 16px;
}
.actions .start,
.actions .project {
  text-decoration: none;
}
.actions :deep(.start) {
  background: var(--p);
  color: white;
}
.project {
  border: 1px solid currentColor;
}
.actions a:hover,
.actions a:focus-visible {
  outline: 2px solid currentColor;
  outline-offset: 3px;
}
.ticket {
  flex: none;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  width: clamp(165px, 21vw, 246px);
  margin: 0 4% 0 0;
  transform: rotate(10deg);
  color: white;
  font-size: clamp(24px, 3vw, 36px);
  font-weight: bold;
}
.ticket span {
  display: grid;
  place-items: center;
  aspect-ratio: 1;
  border-radius: 22%;
  background-color: #ffffff21;
}
.ticket .mark {
  background-color: #e2fb60;
}
@media (max-width: 800px) {
  .ticket {
    display: none;
  }
  .actions a {
    padding: 12px;
  }
}
@media (max-width: 520px) {
  .actions a {
    text-align: center;
    flex: 1 0 auto;
    padding-inline: 8px;
  }
  .actions :deep(.duplicate),
  .actions .project,
  .actions :deep(.start) {
    text-align: center;
    width: 100%;
  }
  .actions {
    gap: 8px;
  }
}
</style>
