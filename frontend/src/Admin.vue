<script setup lang="ts">
import { ref } from "vue";
import Editor from "./Editor.vue";
const editing = ref<Pick<EventInfo, "code" | "n">>(),
  notice = ref("");
async function saved(nextCode: string) {
  code.value = nextCode;
  closeEditor();
  await update();
  notice.value = "Изменения сохранены · " + nextCode;
  window.scrollTo(0, 0);
}
import { request, type Content } from "./common";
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
    : { code: "", n: 0 };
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
      key.value,
    );
    download("bingo-" + target + ".json", data);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}

type EventInfo = {
  title: string;
  current: boolean;
  pinned: boolean;
  listed: boolean;
  code: string;
  state: string;
  published: boolean;
  n: number;
};
type Entry = { phrase: string; amount: number };
const key = ref(""),
  role = ref(""),
  error = ref(""),
  code = ref(new URLSearchParams(location.search).get("event") || "");
const list = ref<EventInfo[]>([]),
  queue = ref<Entry[]>([]),
  newCode = ref(""),
  newListed = ref(true),
  busy = ref(false);
async function update(path?: string, body?: object) {
  if (busy.value) return;
  notice.value = "";
  busy.value = true;
  error.value = "";
  try {
    if (path)
      await request("/api/admin" + (path === "/" ? "" : path), body, key.value);
    if (path === "/") {
      code.value = newCode.value;
      newCode.value = "";
      newListed.value = true;
    }
    const data = await request<{ role: string; events: EventInfo[] }>(
      "/api/admin",
      undefined,
      key.value,
    );
    role.value = data.role;
    list.value = data.events;
    if (!list.value.some((e) => e.code === code.value))
      code.value = list.value[0]?.code || "";
    queue.value = code.value
      ? await request<Entry[]>(
          "/api/admin/" + code.value + "/queue",
          undefined,
          key.value,
        )
      : [];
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
function windowTop() {
  window.scrollTo(0, 0);
}
function logout() {
  notice.value = "";
  key.value = "";
  role.value = "";
  list.value = [];
  queue.value = [];
  error.value = "";
}
</script>
<template>
  <h2>Управление бинго</h2>
  <form v-if="!role" @submit.prevent="update()" class="box">
    <label
      >Код организатора или модератора<input
        required
        type="password"
        autocomplete="current-password"
        v-model="key" /></label
    ><button class="primary" :disabled="busy">Войти</button>
  </form>
  <Editor
    v-else-if="editing && role === 'admin'"
    :access-key="key"
    :code="editing.code"
    :has-votes="editing.n > 0"
    @close="closeEditor"
    :imported="imported"
    @saved="saved"
  />
  <template v-else>
    <p v-if="notice" role="status" class="status">{{ notice }}</p>
    <fieldset :disabled="busy">
      <div class="line">
        <button @click="update()">Обновить</button
        ><button @click="logout">Выйти</button>
      </div>
      <button
        class="primary bottom"
        v-if="role === 'admin'"
        @click="
          editing = { code: '', n: 0 };
          notice = '';
          error = '';
          windowTop();
        "
      >
        Новое бинго с нуля
      </button>
      <Exchange
        v-if="role === 'admin'"
        :access-key="key"
        :code="code"
        :can-replace="list.some((e) => e.code === code && e.n === 0)"
        @import="openImported"
      />
      <form
        v-if="role === 'admin' && list.some((e) => e.code === 'demo')"
        class="box"
        @submit.prevent="update('/', { code: newCode, listed: newListed })"
      >
        <label
          >Код нового мероприятия<input
            required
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
      <label
        >Мероприятие
        <select
          v-model="code"
          @change="
            queue = [];
            update();
          "
        >
          <option v-for="e in list" :key="e.code" :value="e.code">
            {{
              e.current
                ? "Текущее · "
                : e.state === "archived"
                  ? "Архив · "
                  : ""
            }}{{ e.title }} · {{ e.code }} · {{ e.n }} анкет
          </option>
        </select></label
      >
      <div
        v-for="e in list.filter((x) => x.code === code)"
        :key="e.code"
        class="box"
      >
        <h3>{{ e.title }}</h3>
        <p v-if="e.current">
          <b>Текущее бинго</b> ·
          {{ e.pinned ? "закреплено первым" : "выбрано автоматически" }}
        </p>
        <div class="line">
          <a :href="'/e/' + e.code" target="_blank">Бинго участника</a
          ><a :href="'/e/' + e.code + '/screen'" target="_blank">Проектор</a
          ><a :href="'/e/' + e.code + '/results'" target="_blank">Итоги</a>
        </div>
        <button
          class="primary bottom"
          v-if="role === 'admin'"
          @click="
            notice = '';
            error = '';
            editing = e;
            windowTop();
          "
        >
          Редактировать вопросы и карточки
        </button>
        <button
          class="bottom"
          v-if="role === 'admin'"
          @click="exportJson(e.code)"
        >
          Экспорт JSON
        </button>
        <div class="line bottom" v-if="role === 'admin'">
          <select v-model="e.state" aria-label="Приём анкет">
            <option value="open">Приём открыт</option>
            <option value="closed">Приём закрыт</option>
            <option value="archived">В архиве</option>
          </select>
          <label
            ><input type="checkbox" v-model="e.published" /> Показывать итоги и
            облако</label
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
      <h3>Фразы на проверке · {{ queue.length }}</h3>
      <div class="line box" v-for="item in queue" :key="item.phrase">
        <b>{{ item.phrase }} × {{ item.amount }}</b>
        <button
          class="primary"
          @click="
            update('/' + code + '/queue', {
              phrase: item.phrase,
              approve: true,
            })
          "
        >
          В облако
        </button>
        <button
          @click="
            update('/' + code + '/queue', {
              phrase: item.phrase,
              approve: false,
            })
          "
        >
          Пропустить
        </button>
      </div>
    </fieldset></template
  >
  <p role="alert" class="warn">{{ error }}</p>
</template>
