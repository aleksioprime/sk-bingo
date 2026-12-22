<script setup lang="ts">
import { ask } from "./dialog";
import ChoiceSelect from "./ChoiceSelect.vue";
import { ref, nextTick, computed } from "vue";
import RunHistory from "./RunHistory.vue";
import Launch from "./Launch.vue";
import Editor from "./Editor.vue";
const editing = ref<Pick<EventInfo, "code">>(),
  notice = ref("");
async function saved(nextCode: string) {
  code.value = nextCode;
  closeEditor();
  await update();
  notice.value = "Изменения сохранены · " + nextCode;
  window.scrollTo(0, 0);
}
import { request, type Content, type User, type BingoRun } from "./common";
import { download } from "./download";
import Exchange from "./Exchange.vue";
const imported = ref<Content>();
function closeEditor() {
  editing.value = undefined;
  imported.value = undefined;
}
function openImported(data: Content, replace: boolean) {
  imported.value = data;
  editing.value = replace
    ? list.value.find((e) => e.code === code.value)
    : { code: "" };
  notice.value = "";
  error.value = "";
  windowTop();
}
async function exportJson(target: string) {
  busy.value = true;
  error.value = "";
  try {
    const data = await request<object>(
      "/api/admin/" + target + "/export",
      undefined,
    );
    download("bingo-" + target + ".json", data);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}

type EventInfo = {
  owner: string;
  runs: BingoRun[];
  title: string;
  current: boolean;
  pinned: boolean;
  listed: boolean;
  code: string;
  state: string;
  published: boolean;
};
const session = new URLSearchParams(location.search).get("session") || "";
let initial = true;
const props = defineProps<{ user: User }>();
const manager = !props.user.moderator_for;
const error = ref(""),
  code = ref(new URLSearchParams(location.search).get("event") || "");
const list = ref<EventInfo[]>([]),
  newCode = ref(""),
  newListed = ref(true),
  busy = ref(false);
const templates = computed(() =>
  list.value.map((e) => ({
    value: e.code,
    text:
      (e.current ? "Текущее · " : e.state === "archived" ? "Архив · " : "") +
      e.title +
      " · " +
      e.code +
      " · Сессий " +
      e.runs.length,
  })),
);
const states = [
  { value: "open", text: "Доступен для запуска" },
  { value: "closed", text: "Запуск отключён" },
  { value: "archived", text: "В архиве" },
] as const;
async function update(path?: string, body?: object) {
  if (busy.value) return;
  notice.value = "";
  busy.value = true;
  error.value = "";
  try {
    if (path === "/") {
      const created = await request<{ code: string }>("/api/admin", body);
      code.value = created.code;
      newCode.value = "";
      newListed.value = true;
    } else if (path) await request("/api/admin" + path, body);
    const data = await request<{ events: EventInfo[] }>(
      "/api/admin",
      undefined,
    );

    list.value = data.events;
    if (initial && session)
      code.value =
        list.value.find((e) => e.runs.some((r) => r.code === session))?.code ||
        "";
    if (!list.value.some((e) => e.code === code.value))
      code.value = list.value[0]?.code || "";
    if (initial && (session || location.hash === "#history")) {
      await nextTick();
      document.getElementById("history")?.scrollIntoView();
    }
    initial = false;
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function save(row: EventInfo, makeCurrent?: boolean) {
  await update("/" + row.code, {
    state: row.state,
    published: row.published,
    listed: row.listed,
    make_current: makeCurrent,
  });
  if (!error.value)
    notice.value = makeCurrent
      ? "Текущее бинго · " + row.title
      : "Настройки сохранены";
}
async function transfer(e: EventInfo) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  let next;
  try {
    const users = await request<User[]>("/api/users");
    const owners = users
      .filter((u) => u.is_active && !u.moderator_for && u.login !== e.owner)
      .map((u) => ({
        value: u.login,
        text: u.display_name ? u.display_name + " · " + u.login : u.login,
      }));
    if (!owners.length) {
      error.value = "Нет других активных организаторов для передачи шаблона.";
      return;
    }
    next = await ask({
      title: "Передать шаблон?",
      details:
        "Выбранный организатор станет владельцем шаблона «" +
        e.title +
        "» и сможет изменять его и запускать сессии.",
      action: "Передать шаблон",
      owners,
    });
  } catch (err) {
    error.value = (err as Error).message;
  } finally {
    busy.value = false;
  }
  if (!next) return;
  await update("/" + e.code + "/owner", {
    owner: next,
    expected_owner: e.owner,
  });
  if (!error.value) notice.value = "Новый владелец · " + next;
}
function deleted(template: EventInfo, runCode: string) {
  template.runs = template.runs.filter((run) => run.code !== runCode);
  if (session === runCode) {
    history.replaceState(
      null,
      "",
      "/admin?event=" + template.code + "#history",
    );
  }
}
function windowTop() {
  window.scrollTo(0, 0);
}
update();
</script>
<template>
  <div class="line intro admin-title">
    <h2>Управление бинго</h2>
    <div v-if="!editing" class="actions-row">
      <button
        class="primary"
        v-if="manager"
        :disabled="busy"
        @click="
          editing = { code: '' };
          notice = '';
          error = '';
          windowTop();
        "
      >
        Новое бинго с нуля
      </button>
      <button @click="update()" :disabled="busy">Обновить</button>
    </div>
  </div>
  <Editor
    v-if="editing && manager"
    :code="editing.code"
    @close="closeEditor"
    :imported="imported"
    @saved="saved"
  />
  <template v-else>
    <p v-if="notice" role="status" class="status">{{ notice }}</p>
    <fieldset :disabled="busy">
      <Exchange
        v-if="manager"
        :code="code"
        :can-replace="!!code"
        @import="openImported"
      />
      <form
        v-if="manager && list.some((e) => e.code === 'demo')"
        class="box create-template"
        @submit.prevent="
          update('/', { code: newCode || undefined, listed: newListed })
        "
      >
        <label
          >Идентификатор нового шаблона (необязательно)<input
            pattern="[a-z0-9][a-z0-9\-]{2,39}"
            placeholder="От 3 до 40 символов, a-z, 0-9 и дефис"
            v-model="newCode"
        /></label>
        <label
          ><input type="checkbox" v-model="newListed" /> Показывать на
          главной</label
        >
        <button class="primary">Создать по шаблону репетиции</button>
      </form>
      <div v-if="list.length" class="template-select">
        <b>Шаблон бинго</b>
        <ChoiceSelect
          v-model="code"
          label="Шаблон бинго"
          :options="templates"
          @change="update()"
        />
      </div>
      <div
        v-for="e in list.filter((x) => x.code === code)"
        :key="e.code"
        class="box"
      >
        <div class="line template-title">
          <h3>{{ e.title }}</h3>
          <Launch
            v-if="manager && e.state === 'open'"
            :code="e.code"
            :active="e.runs.filter((r) => r.state === 'open').length"
          />
        </div>
        <p class="actions-row" v-if="user.is_admin">
          <span>Организатор · {{ e.owner }}</span>
          <button v-if="!e.runs.length" class="small" @click="transfer(e)">
            Передать шаблон
          </button>
        </p>
        <p v-if="e.current">
          <b>Текущее бинго</b> ·
          {{ e.pinned ? "закреплено первым" : "выбрано автоматически" }}
        </p>
        <div class="actions-row bottom" v-if="manager">
          <button
            class="primary"
            @click="
              notice = '';
              error = '';
              editing = e;
              windowTop();
            "
          >
            Редактировать вопросы и карточки
          </button>
          <button @click="exportJson(e.code)">Экспорт JSON</button>
        </div>
        <div class="actions-row settings" v-if="manager">
          <ChoiceSelect
            class="state"
            v-model="e.state"
            label="Статус шаблона"
            :options="states"
          />
          <label
            ><input type="checkbox" v-model="e.published" /> Открывать итоги в
            новых сессиях</label
          >
          <label v-if="e.state !== 'archived'"
            ><input type="checkbox" v-model="e.listed" /> Показывать на
            главной</label
          >
        </div>
        <div v-if="manager" class="actions-row bottom">
          <button class="primary" @click="save(e)">Сохранить</button>
          <button
            v-if="e.state === 'open' && e.listed"
            @click="save(e, !e.pinned)"
          >
            {{
              e.pinned
                ? "Снять закрепление"
                : e.current
                  ? "Закрепить первым"
                  : "Сделать текущим"
            }}
          </button>
        </div>
      </div>
      <RunHistory
        v-for="e in list.filter((x) => x.code === code)"
        :key="e.code"
        :runs="e.runs"
        :manager="manager"
        :selected="session"
        @refresh="update()"
        @deleted="deleted(e, $event)"
      /></fieldset
  ></template>
  <p role="alert" class="warn">{{ error }}</p>
</template>
<style scoped>
.admin-title {
  margin-bottom: 0;
}
.admin-title + fieldset > .exchange {
  margin-top: 16px;
}

.create-template,
.template-select {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px 22px;
}
.create-template > label:first-child {
  flex: 1 1 370px;
  min-width: 0;
}
.create-template input:not([type="checkbox"]) {
  display: block;
  margin: 8px 0 0;
}
.create-template > button,
.create-template > label:nth-child(2) {
  align-self: end;
}
.create-template > label:nth-child(2) {
  min-height: 49px;
}
.template-select {
  margin: 28px 0 18px;
  gap: 10px 18px;
}
.template-select :deep(.choice) {
  flex: 1 1 425px;
}
.template-title h3 {
  margin: 0;
}
.template-title {
  margin-bottom: 16px;
}
.settings {
  border-top: 1px solid #dcd0f2;
  margin-top: 24px;
  padding-top: 22px;
  column-gap: 24px;
}
.settings :deep(.state) {
  width: auto;
  min-width: min(255px, 100%);
}
@media (max-width: 740px) {
  .create-template {
    gap: 14px;
  }
  .create-template > label:first-child {
    flex-basis: 100%;
  }
  .create-template > label:nth-child(2) {
    min-height: 0;
    align-self: center;
  }
  .settings :deep(.state) {
    width: 100%;
  }
}
</style>
