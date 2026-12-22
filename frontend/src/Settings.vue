<script setup lang="ts">
import { ask } from "./dialog";
import ChoiceSelect from "./ChoiceSelect.vue";
import { ref, nextTick } from "vue";
import RunHistory from "./RunHistory.vue";
import CopyTemplate from "./CopyTemplate.vue";
import Launch from "./Launch.vue";
import Editor from "./Editor.vue";
import {
  request,
  templateLabel,
  type Content,
  type User,
  type BingoRun,
  type TemplateInfo,
} from "./common";
import { download } from "./download";
import Exchange from "./Exchange.vue";
const props = defineProps<{
  user: User;
  templateCode: string | null;
  sessionCode: string | null;
}>();
const manager = !props.user.moderator_for;
const session = ref(props.sessionCode);
const error = ref(""),
  notice = ref(""),
  busy = ref(false),
  editing = ref(false);
const imported = ref<Content>();
type EventInfo = TemplateInfo<BingoRun[]>;
const e = ref<EventInfo>();
function edit(data?: Content) {
  imported.value = data;
  editing.value = true;
  notice.value = error.value = "";
  window.scrollTo(0, 0);
}
function closeEditor() {
  editing.value = false;
  imported.value = undefined;
}
function savedMessage(code: string) {
  return templateLabel(code)
    ? "Изменения сохранены · " + code
    : "Изменения сохранены";
}
async function saved(nextCode: string) {
  if (nextCode !== e.value?.code) {
    location.assign("/settings/" + nextCode + "?created=1");
    return;
  }
  closeEditor();
  await update();
  if (!error.value) notice.value = savedMessage(nextCode);
  window.scrollTo(0, 0);
}
async function exportJson(target: string) {
  busy.value = true;
  error.value = "";
  try {
    const data = await request<object>(
      "/api/admin/" + target + "/export",
      undefined,
    );
    download("bingo-" + (templateLabel(target) || "event") + ".json", data);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}

const states = [
  { value: "open", text: "Доступно для запуска" },
  { value: "closed", text: "Запуск отключён" },
  { value: "archived", text: "В архиве" },
] as const;
async function update(path?: string, body?: object) {
  if (busy.value) return;
  notice.value = "";
  busy.value = true;
  error.value = "";
  try {
    if (path) await request("/api/admin" + path, body);
    const filter = new URLSearchParams();
    const target = e.value?.code ?? props.templateCode;
    if (target !== null) filter.set("event", target);
    if (session.value !== null) filter.set("session", session.value);
    const data = await request<{ events: EventInfo[] }>("/api/admin?" + filter);
    const first = !e.value;
    e.value = data.events[0];
    if (!e.value) return;
    document.title =
      e.value.title + " · " + (manager ? "Настройки бинго" : "Модерация");
    if (first) {
      const historyLink = !!session.value || location.hash === "#history";
      if (new URLSearchParams(location.search).has("created"))
        notice.value = savedMessage(e.value.code);
      history.replaceState(
        null,
        "",
        "/settings/" +
          e.value.code +
          (session.value
            ? "?session=" + encodeURIComponent(session.value)
            : "") +
          (historyLink ? "#history" : ""),
      );
      if (historyLink) {
        await nextTick();
        document.getElementById("history")?.scrollIntoView();
      }
    }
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
      error.value = "Нет других активных организаторов для передачи бинго.";
      return;
    }
    next = await ask({
      title: "Передать бинго?",
      details:
        "Выбранный организатор станет владельцем бинго «" +
        e.title +
        "» и сможет изменять его и запускать сессии.",
      action: "Передать бинго",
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
function deleted(runCode: string) {
  if (!e.value) return;
  e.value.runs = e.value.runs.filter((run) => run.code !== runCode);
  if (session.value === runCode) {
    session.value = null;
    history.replaceState(null, "", "/settings/" + e.value.code + "#history");
  }
}
update();
</script>
<template>
  <div class="line intro">
    <h2>{{ manager ? "Настройки бинго" : "Модерация" }}</h2>
    <button v-if="!editing && e" @click="update()" :disabled="busy">
      Обновить
    </button>
  </div>
  <p v-if="error" role="alert" class="warn">{{ error }}</p>
  <p v-if="notice" role="status" class="status">{{ notice }}</p>
  <p v-if="!e && busy" role="status">Загружаем бинго…</p>
  <section class="box" v-else-if="!e">
    <h3>{{ session ? "Сессия недоступна" : "Бинго недоступно" }}</h3>
    <p>Проверьте ссылку и права доступа или выберите другое бинго.</p>
    <a href="/admin">Перейти в управление</a>
  </section>
  <Editor
    v-else-if="editing && manager"
    :code="e.code"
    :title="e.title"
    :imported="imported"
    @close="closeEditor"
    @saved="saved"
  />
  <fieldset v-else :disabled="busy">
    <div class="box">
      <div v-if="templateLabel(e.code)" class="over">#{{ e.code }}</div>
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
          Передать бинго
        </button>
      </p>
      <p v-if="e.current">
        <b>Текущее бинго</b> ·
        {{ e.pinned ? "закреплено первым" : "выбрано автоматически" }}
      </p>
      <div class="actions-row bottom" v-if="manager">
        <button class="primary" @click="edit()">
          Редактировать вопросы и карточки
        </button>
        <CopyTemplate :code="e.code" :title="e.title" />
        <button @click="exportJson(e.code)">Экспорт JSON</button>
      </div>
      <div class="actions-row settings" v-if="manager">
        <ChoiceSelect
          class="state"
          v-model="e.state"
          label="Статус бинго"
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
    <Exchange v-if="manager" :code="e.code" :title="e.title" @import="edit" />
    <RunHistory
      :runs="e.runs"
      :manager="manager"
      :selected="session || ''"
      @refresh="update()"
      @deleted="deleted"
    />
  </fieldset>
</template>
<style scoped>
.over {
  margin-bottom: 8px;
  text-transform: none;
  overflow-wrap: anywhere;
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
  .settings :deep(.state) {
    width: 100%;
  }
}
</style>
