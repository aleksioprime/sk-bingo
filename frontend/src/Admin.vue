<script setup lang="ts">
import { computed, ref } from "vue";
import {
  request,
  templateLabel,
  type User,
  type TemplateInfo,
  type Content,
} from "./common";
import Editor from "./Editor.vue";
import Exchange from "./Exchange.vue";
import ChoiceSelect from "./ChoiceSelect.vue";
const props = defineProps<{ user: User }>();
const manager = !props.user.moderator_for;
const editing = ref(false),
  imported = ref<Content>();
const busy = ref(false),
  error = ref("");
const list = ref<TemplateInfo<number>[]>([]);
const search = ref(""),
  filter = ref("all");
const filters = [
  { value: "all", text: "Все статусы" },
  { value: "open", text: "Доступны для запуска" },
  { value: "closed", text: "Запуск отключён" },
  { value: "hidden", text: "Скрыты из каталога" },
  { value: "archived", text: "В архиве" },
];
const visible = computed(() => {
  const text = search.value.trim().toLowerCase();
  return list.value.filter(
    (e) =>
      (filter.value === "all" ||
        (filter.value === "hidden"
          ? !e.listed && e.state !== "archived"
          : e.state === filter.value)) &&
      [e.title, e.code, props.user.is_admin ? e.owner : ""].some((x) =>
        x.toLowerCase().includes(text),
      ),
  );
});
async function update() {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    list.value = (
      await request<{ events: TemplateInfo<number>[] }>(
        "/api/admin?overview=true",
      )
    ).events;
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
function start(data?: Content) {
  imported.value = data;
  editing.value = true;
  window.scrollTo(0, 0);
}
function saved(code: string) {
  location.assign("/settings/" + code + "?created=1");
}
if (manager && new URLSearchParams(location.search).has("new")) {
  start();
  history.replaceState(null, "", "/admin");
}
update();
</script>
<template>
  <div class="line intro">
    <h2>Управление бинго</h2>
    <div v-if="!editing" class="actions-row">
      <button v-if="manager" class="primary" @click="start()">
        Новое бинго
      </button>
      <button @click="update" :disabled="busy">Обновить</button>
    </div>
  </div>
  <Editor
    v-if="editing && manager"
    code=""
    :imported="imported"
    @close="editing = false"
    @saved="saved"
  />
  <template v-else>
    <Exchange v-if="manager" @import="start" />
    <p v-if="error" role="alert" class="warn">{{ error }}</p>
    <p v-else-if="busy" role="status">Загружаем бинго…</p>
    <p v-else-if="!list.length" class="box">
      {{
        manager
          ? "Пока нет бинго. Создайте первое с нуля или загрузите JSON."
          : "Пока нет бинго для модерации."
      }}
    </p>
    <section v-if="list.length" aria-label="Список бинго">
      <div class="filters">
        <input
          type="search"
          v-model="search"
          aria-label="Поиск бинго"
          placeholder="Название или идентификатор"
        />
        <ChoiceSelect
          v-model="filter"
          label="Фильтр по статусу"
          :options="filters"
        />
      </div>
      <p v-if="!visible.length">
        Ничего не найдено. Измените запрос или выберите другой статус.
      </p>
      <ul>
        <li v-for="e in visible" :key="e.code" class="line">
          <div class="title">
            <div class="tags">
              <span v-if="e.current">Текущее бинго</span>
              <span v-else :class="{ inactive: e.state !== 'open' }">{{
                e.state === "open"
                  ? "Доступно для запуска"
                  : e.state === "archived"
                    ? "В архиве"
                    : "Запуск отключён"
              }}</span>
              <span v-if="!e.listed && e.state !== 'archived'" class="inactive"
                >Скрыто из каталога</span
              >
            </div>
            <h3>{{ e.title }}</h3>
            <small v-if="templateLabel(e.code) || user.is_admin">
              <template v-if="templateLabel(e.code)"
                >#{{ e.code }}{{ user.is_admin ? " · " : "" }}</template
              >
              <template v-if="user.is_admin">{{ e.owner }}</template>
            </small>
          </div>
          <div class="actions-row">
            <a :href="'/settings/' + e.code + '#history'"
              >{{ manager ? "История" : "Модерация" }} ({{ e.runs }})</a
            >
            <a
              v-if="manager"
              class="settings-link"
              :href="'/settings/' + e.code"
              >Настройки</a
            >
          </div>
        </li>
      </ul>
    </section>
  </template>
</template>
<style scoped>
.filters {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 30%);
  gap: 12px;
  align-items: center;
  margin: 24px 0 16px;
}
.filters input {
  margin: 0;
}
ul {
  list-style: none;
  padding: 0;
  margin: 0 0 28px;
}
li {
  border: 1px solid #e6ddf4;
  border-radius: 20px;
  margin-top: 12px;
  padding: clamp(16px, 2vw, 24px);
}
.title {
  flex: 1 1 310px;
}
h3 {
  margin: 10px 0 4px;
  font-size: clamp(22px, 2.1vw, 28px);
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.tags span {
  background: #dbf6f1;
  color: #00665e;
  font-weight: bold;
  font-size: 14px;
  padding: 5px 10px;
  border-radius: 12px;
}
.tags .inactive {
  background: #efedf5;
  color: #544866;
}
a {
  font-weight: bold;
  text-underline-offset: 4px;
  padding-block: 10px;
}
.settings-link {
  background: #f3edff;
  text-decoration: none;
  padding: 12px 16px;
  border-radius: 14px;
}
.settings-link:hover {
  background: #e6ddf4;
}
@media (max-width: 660px) {
  .filters {
    grid-template-columns: 1fr;
  }
  li .actions-row {
    width: 100%;
    justify-content: space-between;
    font-size: 15px;
  }
  .settings-link {
    padding: 10px;
  }
}
</style>
