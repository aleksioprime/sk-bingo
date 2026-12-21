<script setup lang="ts">
import { ref, nextTick } from "vue";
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
  const next = prompt(
    "Введите логин нового владельца шаблона «" + e.title + "»",
  )
    ?.trim()
    .toLowerCase();
  if (
    !next ||
    next === e.owner ||
    !confirm("Передать шаблон «" + e.title + "» пользователю " + next + "?")
  )
    return;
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
  <h2>Управление бинго</h2>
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
      <div class="line">
        <button @click="update()">Обновить</button>
      </div>
      <button
        class="primary bottom"
        v-if="manager"
        @click="
          editing = { code: '' };
          notice = '';
          error = '';
          windowTop();
        "
      >
        Новое бинго с нуля
      </button>
      <Exchange
        v-if="manager"
        :code="code"
        :can-replace="!!code"
        @import="openImported"
      />
      <form
        v-if="manager && list.some((e) => e.code === 'demo')"
        class="box"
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
      <label v-if="list.length"
        >Шаблон бинго
        <select v-model="code" @change="update()">
          <option v-for="e in list" :key="e.code" :value="e.code">
            {{
              e.current
                ? "Текущее · "
                : e.state === "archived"
                  ? "Архив · "
                  : ""
            }}{{ e.title }} · {{ e.code }} · Сессий {{ e.runs.length }}
          </option>
        </select></label
      >
      <div
        v-for="e in list.filter((x) => x.code === code)"
        :key="e.code"
        class="box"
      >
        <h3>{{ e.title }}</h3>
        <Launch
          v-if="manager && e.state === 'open'"
          :code="e.code"
          :active="e.runs.filter((r) => r.state === 'open').length"
        />
        <p v-if="user.is_admin">
          Организатор · {{ e.owner }}
          <button v-if="!e.runs.length" class="small" @click="transfer(e)">
            Передать шаблон
          </button>
        </p>
        <p v-if="e.current">
          <b>Текущее бинго</b> ·
          {{ e.pinned ? "закреплено первым" : "выбрано автоматически" }}
        </p>
        <button
          class="primary bottom"
          v-if="manager"
          @click="
            notice = '';
            error = '';
            editing = e;
            windowTop();
          "
        >
          Редактировать вопросы и карточки
        </button>
        <button class="bottom" v-if="manager" @click="exportJson(e.code)">
          Экспорт JSON
        </button>
        <div class="line bottom" v-if="manager">
          <select v-model="e.state" aria-label="Статус шаблона">
            <option value="open">Доступен для запуска</option>
            <option value="closed">Запуск отключён</option>
            <option value="archived">В архиве</option>
          </select>
          <label
            ><input type="checkbox" v-model="e.published" /> Открывать итоги в
            новых сессиях</label
          >
          <label v-if="e.state !== 'archived'"
            ><input type="checkbox" v-model="e.listed" /> Показывать на
            главной</label
          >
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
