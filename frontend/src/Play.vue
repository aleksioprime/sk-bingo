<script setup lang="ts">
import BottomBar from "./BottomBar.vue";
import { ask } from "./dialog";
import { layout, options } from "./common";
import { computed, ref, onUnmounted, watch } from "vue";
import { storeToRefs } from "pinia";
import {
  api,
  colors,
  num,
  request,
  HttpError,
  randomId,
  type Content,
} from "./common";
import { blank, sessionFor } from "./session";
import Portrait from "./Portrait.vue";
import BingoBoard from "./BingoBoard.vue";
import Intro from "./Intro.vue";
const props = defineProps<{ data: Content; portrait: boolean }>();
defineEmits(["cloud"]);
const { s, storage } = storeToRefs(sessionFor(props.data));
const n = computed(() => s.value.a.filter((v) => v != null).length);
const { total, all, publicQuestions, starts, hasBonus } = layout(props.data);
const summary = total + 1;
const step = computed({
  get: () => s.value.step,
  set: (value: number) => {
    s.value.step = value;
  },
});
if (
  !Number.isInteger(step.value) ||
  step.value < -1 ||
  step.value > summary ||
  (step.value >= total && n.value !== total)
)
  step.value = -1;
watch(
  () => props.portrait,
  (show) => {
    if (show && s.value.sent) go(summary);
  },
);
const j = computed(() => all[step.value].j);
const r = computed(() => all[step.value].r);
const local = computed(() => all[step.value].k);
const busy = ref(false),
  error = ref("");
function go(i: number) {
  step.value = i;
  window.scrollTo(0, 0);
}
function next() {
  go(step.value < total - 1 ? step.value + 1 : n.value === total ? total : -1);
}
function pick(k: number) {
  s.value.a[step.value] = k;
  next();
}
async function reset() {
  if (
    await ask({
      title: "Начать заново?",
      details:
        "Все ответы и личная запись в этой анкете будут удалены с устройства.",
      action: "Очистить ответы",
      danger: true,
    })
  ) {
    s.value = blank(total);
    go(-1);
  }
}
let retry: number | undefined,
  failures = 0,
  disposed = false;
function resume() {
  if (s.value.pending && !disposed && navigator.onLine) void submit();
}
function visible() {
  if (document.visibilityState === "visible") resume();
}
window.addEventListener("online", resume);
document.addEventListener("visibilitychange", visible);
onUnmounted(() => {
  disposed = true;
  window.clearTimeout(retry);
  window.removeEventListener("online", resume);
  document.removeEventListener("visibilitychange", visible);
});
async function submit() {
  const draft = s.value;
  if (draft.sent || busy.value || n.value !== total) return;
  window.clearTimeout(retry);
  error.value = "";
  if (!draft.pending) {
    draft.tag = draft.tag.trim().toLowerCase().replace(/ +/g, " ");
    if (draft.tag && !/^[а-яё][а-яё –-]+$/u.test(draft.tag)) {
      error.value = "Напишите фразу кириллицей без знаков препинания.";
      return;
    }
    draft.token ||= randomId();
    draft.pending = true;
  }
  if (!navigator.onLine) return;
  busy.value = true;
  try {
    await request(api + "/vote", {
      revision: props.data.revision,
      answers: publicQuestions.map((q) => draft.a[q.i]),
      phrase: draft.tag,
      token: draft.token,
    });
    draft.sent = true;
    draft.pending = false;
    go(summary);
  } catch (e) {
    if (e instanceof HttpError && e.transient && !disposed) {
      const delay =
        Math.min(30000, 1500 * 2 ** failures++) + Math.random() * 1000;
      retry = window.setTimeout(resume, delay);
    } else {
      draft.pending = false;
      if (e instanceof HttpError && e.status === 422) draft.token = "";
      error.value = (e as Error).message;
    }
  } finally {
    busy.value = false;
  }
}
resume();
</script>
<template>
  <p v-if="!storage" class="warn">
    Не закрывайте вкладку. Сохранение отключено.
  </p>
  <p v-if="data.state !== 'open'" class="warn">Приём ответов закрыт.</p>
  <p v-if="s.pending" role="status" class="warn">
    {{
      busy
        ? "Отправляем анкету…"
        : "Анкета ждёт отправки. Повторим автоматически при восстановлении связи."
    }}
  </p>
  <p v-else-if="s.sent && step === summary" role="status">Ответы приняты</p>
  <p v-if="error" class="warn" role="alert">{{ error }}</p>
  <template v-if="step === -1">
    <Intro :labels="data.labels" />
    <div class="line">
      <b>{{
        s.sent
          ? "Ответы приняты"
          : n === total
            ? "Бинго собрано!"
            : "Выберите номер на экране"
      }}</b>
    </div>
    <p class="muted">
      {{ data.labels.instructions }}
    </p>
    <BingoBoard
      :data="data"
      :marked="(index) => s.a[index] != null"
      @pick="go"
    />
    <BottomBar class="line">
      <span class="status">Ответов · {{ n }} / {{ total }}</span>
      <button
        class="primary"
        @click="go(s.sent ? summary : n === total ? total : s.a.indexOf(null))"
      >
        {{
          s.sent
            ? "Мой итог"
            : n === total
              ? "К финалу →"
              : n
                ? "Продолжить →"
                : "Начать →"
        }}
      </button>
    </BottomBar>
    <div class="line foot">
      <small
        >{{ storage ? "Ответы сохранены в этом браузере. " : ""
        }}{{ hasBonus ? "Бонусные ответы остаются у вас." : "" }}</small
      ><button v-if="!s.token" class="quiet" @click="reset">
        Начать заново
      </button>
    </div>
  </template>
  <template v-else-if="step < total">
    <div class="box" :style="colors(j)">
      <div class="over">
        {{ num(step) }} / {{ total }} ·
        {{ r.bonus ? "Бонус · только для себя" : "Раунд " + num(j) }}　/　{{
          r.title
        }}
      </div>
      <div class="ticks">
        <i
          v-for="(_, k) in r.q"
          :key="k"
          :class="{ fill: s.a[starts[j] + k] != null }"
        />
      </div>
      <h3>{{ r.q[local] }}</h3>
      <div class="opts">
        <button
          v-for="(o, k) in options(r, local)"
          :key="k"
          :disabled="!!s.token && !r.bonus"
          :class="{ on: s.a[step] === k }"
          @click="pick(k)"
        >
          <b>{{ s.a[step] === k ? "✓" : k + 1 }}</b>{{ o }}
        </button>
      </div>
    </div>
    <BottomBar class="line question-nav">
      <button class="small" @click="go(-1)">← Всё поле</button>
      <div class="actions-row">
        <button v-if="step" class="small" @click="go(step - 1)">← Назад</button>
        <button class="small primary" @click="next">
          {{ step === total - 1 ? "Завершить →" : "Дальше →" }}
        </button>
      </div>
    </BottomBar>
  </template>
  <template v-else-if="step === total">
    <div class="line bottom">
      <h2>Минута для себя</h2>
      <button class="small" @click="go(-1)">К ответам</button>
    </div>
    <div class="box">
      <div class="over">Только для вас</div>
      <h3>{{ data.reflection }}</h3>
      <textarea
        aria-label="Личная запись"
        v-model="s.note"
        placeholder="Можно оставить себе заметку…"
      ></textarea>
      <p>
        Обсудите в паре, что хотите сохранить в своей работе и что готовы
        изменить.
      </p>
    </div>
    <h3>{{ data.stem }}</h3>
    <template v-if="s.sent"
      ><p>{{ s.tag || "Без фразы" }}</p>
      <p>Анкета принята. Свои формулировки появятся после проверки.</p>
      <div class="actions-row bottom">
        <button class="primary" @click="$emit('cloud')">Общее облако</button
        ><button @click="go(summary)">Мои итоги</button>
      </div></template
    >
    <template v-else>
      <p>
        Выберите одно продолжение или напишите своё. Чем чаще встречается фраза,
        тем крупнее она в облаке.
      </p>
      <div class="chips">
        <button
          v-for="t in data.seeds"
          :key="t"
          :class="{ on: s.tag === t }"
          :disabled="!!s.token"
          @click="s.tag = s.tag === t ? '' : t"
        >
          {{ t }}
        </button>
      </div>
      <input
        aria-label="Фраза для облака"
        maxlength="44"
        placeholder="Например, появится клуб дебатов"
        v-model="s.tag"
        :disabled="!!s.token"
      />
      <p class="muted">
        До 44 знаков, кириллица, пробелы и дефис. Без имён. Свои фразы проходят
        проверку. Можно оставить поле пустым.
      </p>
      <p>
        В общую картину попадут только ответы основных раундов и эта фраза.
        После отправки основные ответы зафиксированы.
      </p>
      <div class="actions-row bottom">
        <button
          class="primary"
          @click="submit"
          :disabled="busy || (!s.pending && data.state !== 'open')"
        >
          {{
            busy
              ? "Отправляем…"
              : s.token
                ? "Повторить отправку"
                : "Отправить и увидеть портрет →"
          }}
        </button>
        <button class="quiet" @click="go(summary)">
          Посмотреть портрет до отправки
        </button>
      </div>
    </template></template
  >
  <Portrait v-else :data="data" @back="go(total)" @cloud="$emit('cloud')" />
</template>

<style scoped>
@media (max-width: 520px) {
  .question-nav .actions-row {
    justify-content: flex-end;
  }
  .question-nav button {
    padding-inline: 8px;
    font-size: 13px;
  }
}
</style>
