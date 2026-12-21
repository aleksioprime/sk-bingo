<script setup lang="ts">
import { ref, watch, computed, nextTick } from "vue";
import { request, type BingoRun } from "./common";
const props = defineProps<{
  runs: BingoRun[];
  manager: boolean;
  selected: string;
}>();
const emit = defineEmits<{ refresh: []; deleted: [code: string] }>();
type Entry = { phrase: string; amount: number };
const selected = ref(props.selected);
const active = computed(
  () =>
    props.runs.find((r) => r.code === selected.value) ??
    props.runs.find((r) => r.state === "open") ??
    props.runs[0],
);
const error = ref(""),
  busy = ref(false);
const queue = ref<Entry[]>([]);
const dialog = ref<HTMLDialogElement>();
const pending = ref<BingoRun>();
const notice = ref("");
const time = new Intl.DateTimeFormat("ru-RU", {
  dateStyle: "short",
  timeStyle: "medium",
});
function date(value: string) {
  return time.format(new Date(value));
}
let seq = 0;
async function refresh() {
  const ticket = ++seq;
  error.value = "";
  queue.value = [];
  if (!active.value) return;
  try {
    const data = await request<Entry[]>(
      "/api/admin/" + active.value.code + "/queue",
    );
    if (ticket === seq) queue.value = data;
  } catch (e) {
    if (ticket === seq) error.value = (e as Error).message;
  }
}
watch(active, refresh, { immediate: true });
async function change(path: string, body: object, moderation = false) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await request(path, body);
    if (moderation) await refresh();
    else emit("refresh");
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function end(r: BingoRun) {
  if (
    confirm(
      "Завершить сессию " +
        r.join_code +
        "? Приём анкет прекратится. Результаты останутся в истории.",
    )
  )
    await change("/api/runs/" + r.code, { end: true });
}
async function askDelete(run: BingoRun) {
  if (busy.value) return;
  notice.value = error.value = "";
  pending.value = run;
  await nextTick();
  dialog.value?.showModal();
}
async function deleteRun() {
  const run = pending.value;
  if (!run || busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await request("/api/runs/" + run.code + "/delete", {
      confirm_join_code: run.join_code,
      expected_n: run.n,
    });
    notice.value = "Сессия " + run.join_code + " и её результаты удалены.";
    emit("deleted", run.code);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
    dialog.value?.close();
  }
}
</script>
<template>
  <section id="history">
    <div class="line">
      <h3>История сессий · {{ runs.length }}</h3>
      <button
        v-if="runs.length"
        class="small"
        :disabled="busy"
        @click="emit('refresh')"
      >
        Обновить сессии
      </button>
    </div>
    <p v-if="notice" role="status" class="status">{{ notice }}</p>
    <p v-if="!runs.length" class="muted">
      Сессий пока нет. При запуске появятся код, QR-код и ссылка для участников.
    </p>
    <fieldset v-else-if="active" :disabled="busy">
      <div class="history-list">
        <button
          v-for="r in runs"
          :key="r.code"
          :aria-pressed="active.code === r.code"
          @click="selected = r.code"
        >
          <span>{{ date(r.started) }} · {{ r.join_code }}</span
          ><span
            >{{ r.state === "open" ? "Идёт" : "Завершена" }} · Анкет
            {{ r.n }}</span
          >
        </button>
      </div>
      <div class="box">
        <div class="line">
          <h3>{{ active.title }}</h3>
          <b
            >{{ active.state === "open" ? "Код входа" : "Код сессии" }} ·
            {{ active.join_code }}</b
          >
        </div>
        <p>
          Начало · {{ date(active.started)
          }}<template v-if="active.ended">
            · Завершение · {{ date(active.ended) }}</template
          >
        </p>
        <p>
          Версия шаблона {{ active.revision }} · Анкет {{ active.n }} ·
          {{ active.published ? "Итоги открыты" : "Итоги скрыты" }}
        </p>
        <div class="line bottom">
          <a
            v-if="active.state === 'open'"
            :href="'/e/' + active.code"
            target="_blank"
            >Анкета участника</a
          >
          <a
            v-if="manager"
            :href="'/e/' + active.code + '/screen'"
            target="_blank"
            >Экран ведущего</a
          >
          <a :href="'/e/' + active.code + '/results'" target="_blank">Итоги</a>
        </div>
        <div v-if="manager" class="line bottom">
          <button
            @click="
              change('/api/runs/' + active.code, {
                published: !active.published,
              })
            "
          >
            {{ active.published ? "Скрыть итоги" : "Открыть итоги" }}
          </button>
          <button
            v-if="active.state === 'open'"
            class="finish"
            @click="end(active)"
          >
            Завершить сессию
          </button>
          <button
            v-else-if="active.state === 'closed' || active.state === 'archived'"
            class="finish"
            @click="askDelete(active)"
          >
            Удалить сессию
          </button>
        </div>
      </div>
      <h3>Фразы на проверке · {{ queue.length }}</h3>
      <div class="line box" v-for="item in queue" :key="item.phrase">
        <b>{{ item.phrase }} × {{ item.amount }}</b>
        <button
          v-for="approve in [true, false]"
          :key="String(approve)"
          :class="{ primary: approve }"
          @click="
            change(
              '/api/admin/' + active.code + '/queue',
              { phrase: item.phrase, approve },
              true,
            )
          "
        >
          {{ approve ? "В облако" : "Пропустить" }}
        </button>
      </div>
    </fieldset>
    <p v-if="error" role="alert" class="warn">{{ error }}</p>
    <dialog
      ref="dialog"
      aria-labelledby="delete-title"
      aria-describedby="delete-details"
      @cancel="busy && $event.preventDefault()"
      @close="pending = undefined"
    >
      <template v-if="pending">
        <h3 id="delete-title">Удалить сессию {{ pending.join_code }}?</h3>
        <div id="delete-details">
          <p>
            <b>{{ pending.title }}</b>
          </p>
          <p>
            Начало · {{ date(pending.started) }}<br />Анкет · {{ pending.n }}
          </p>
          <p>
            Сессия, результаты и все фразы облака будут удалены без возможности
            восстановления. Шаблон и другие сессии сохранятся.
          </p>
        </div>
        <div class="line bottom">
          <button autofocus :disabled="busy" @click="dialog?.close()">
            Отмена
          </button>
          <button class="primary remove" :disabled="busy" @click="deleteRun">
            {{ busy ? "Удаляем…" : "Удалить навсегда" }}
          </button>
        </div>
      </template>
    </dialog>
  </section>
</template>
<style scoped>
section {
  margin: 28px 0;
}
.history-list {
  max-height: 300px;
  overflow: auto;
  display: grid;
  gap: 6px;
  margin-top: 12px;
}
.history-list button {
  display: flex;
  justify-content: space-between;
  align-items: center;
  text-align: left;
  gap: 6px;
  flex-wrap: wrap;
}
.history-list button[aria-pressed="true"] {
  background: var(--p);
  color: white;
}
.finish {
  color: #982048;
}
dialog {
  color: inherit;
  border: none;
  border-radius: 22px;
  padding: clamp(18px, 4vw, 32px);
  width: min(460px, 92vw);
  max-width: 92vw;
  overflow-wrap: anywhere;
}
dialog::backdrop {
  background: #28174199;
}
.remove {
  --c: #a61940;
}
@media (max-width: 440px) {
  dialog button {
    width: 100%;
  }
}
</style>
