<script setup lang="ts">
import { options } from "./common";
import { computed, ref } from "vue";
import { storeToRefs } from "pinia";
import { api, colors, num, request, type Content } from "./common";
import { blank, sessionFor } from "./session";
import Portrait from "./Portrait.vue";
import Intro from "./Intro.vue";
const props = defineProps<{ data: Content; portrait: boolean }>();
defineEmits(["cloud"]);
const { s, storage } = storeToRefs(sessionFor(props.data.revision));
const n = computed(() => s.value.a.filter((v) => v != null).length);
const step = ref(props.portrait && s.value.sent ? 22 : -1);
const j = computed(() => Math.floor(step.value / 4));
const r = computed(() => props.data.R[j.value]);
const busy = ref(false),
  error = ref("");
function go(i: number) {
  step.value = i;
  window.scrollTo(0, 0);
}
function next() {
  go(step.value < 19 ? step.value + 1 : n.value === 20 ? 20 : -1);
}
function pick(k: number) {
  s.value.a[step.value] = k;
  next();
}
function reset() {
  if (confirm("Очистить карточки и личную запись?")) {
    s.value = blank();
    go(-1);
  }
}
async function submit() {
  const draft = s.value;
  if (draft.sent || busy.value || n.value !== 20) return;
  draft.tag = draft.tag.trim().toLowerCase().replace(/ +/g, " ");
  if (draft.tag && !/^[а-яё][а-яё –-]+$/u.test(draft.tag)) {
    error.value = "Напишите фразу кириллицей без знаков препинания.";
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    draft.token ||= Array.from(
      crypto.getRandomValues(new Uint8Array(16)),
      (b) => b.toString(16).padStart(2, "0"),
    ).join("");
    await request(api + "/vote", {
      revision: props.data.revision,
      answers: draft.a.slice(0, 16),
      phrase: draft.tag,
      token: draft.token,
    });
    draft.sent = true;
    go(22);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <p v-if="!storage" class="warn">
    Не закрывайте вкладку. Сохранение отключено.
  </p>
  <p v-if="data.state !== 'open'" class="warn">Приём ответов закрыт.</p>
  <template v-if="step === -1">
    <Intro :labels="data.labels" />
    <div class="line">
      <b>{{
        s.sent
          ? "Ответы приняты"
          : n === 20
            ? "Бинго собрано!"
            : "Выберите номер на экране"
      }}</b><span class="status">{{ n }} / 20</span>
      <button
        class="primary"
        @click="go(s.sent ? 22 : n === 20 ? 20 : s.a.indexOf(null))"
      >
        {{
          s.sent
            ? "Мой итог"
            : n === 20
              ? "К финалу →"
              : n
                ? "Продолжить →"
                : "Начать →"
        }}
      </button>
    </div>
    <p class="muted">
      {{ data.labels.instructions }}
    </p>
    <div v-for="(round, l) in data.R" :key="l" class="row" :style="colors(l)">
      <div class="label">
        <span>{{ l === 4 ? "БОНУС" : "РАУНД " + num(l) }}</span>{{
          round.title
        }}
      </div>
      <button
        v-for="(_, k) in round.q"
        :key="k"
        :class="{ done: s.a[l * 4 + k] != null }"
        @click="go(l * 4 + k)"
      >
        <b>{{ num(l * 4 + k) }}{{ s.a[l * 4 + k] != null ? " ✓" : "" }}</b
        >{{ data.short[l * 4 + k] }}
      </button>
    </div>
    <div class="line foot">
      <small
        >{{ storage ? "Ответы сохранены в этом браузере. " : "" }}Бонус остаётся
        у вас.</small
      ><button v-if="!s.token" class="quiet" @click="reset">
        Начать заново
      </button>
    </div>
  </template>
  <template v-else-if="step < 20">
    <div class="line bottom">
      <button class="small" @click="go(-1)">← Всё поле</button
      ><b>{{ num(step) }} / 20</b>
    </div>
    <div class="box" :style="colors(j)">
      <div class="over">
        {{ j === 4 ? "Бонус · только для себя" : "Раунд " + num(j) }}　/　{{
          r.title
        }}
      </div>
      <div class="ticks">
        <i
          v-for="(_, k) in r.q"
          :key="k"
          :class="{ fill: s.a[j * 4 + k] != null }"
        />
      </div>
      <h3>{{ r.q[step % 4] }}</h3>
      <div class="opts">
        <button
          v-for="(o, k) in options(r, step)"
          :key="k"
          :disabled="!!s.token && step < 16"
          :class="{ on: s.a[step] === k }"
          @click="pick(k)"
        >
          <b>{{ s.a[step] === k ? "✓" : k + 1 }}</b>{{ o }}
        </button>
      </div>
      <div class="line">
        <button v-if="step" class="small" @click="go(step - 1)">← Назад</button
        ><button class="small" @click="next">
          {{ step === 19 ? "Завершить →" : "Дальше →" }}
        </button>
      </div>
    </div>
  </template>
  <template v-else-if="step === 20">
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
      <button class="primary" @click="$emit('cloud')">Облако гимназии</button
      ><button @click="go(22)">Мои итоги</button></template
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
        В общую картину попадут только ответы 01–16 и эта фраза. После отправки
        основные ответы зафиксированы.
      </p>
      <button
        class="primary"
        @click="submit"
        :disabled="busy || data.state !== 'open'"
      >
        {{
          busy
            ? "Отправляем…"
            : s.token
              ? "Повторить отправку"
              : "Отправить и увидеть портрет →"
        }}
      </button>
      <button class="quiet" @click="go(22)">
        Посмотреть портрет до отправки
      </button>
      <p class="warn" role="alert">{{ error }}</p>
    </template></template
  >
  <Portrait v-else :data="data" @back="go(20)" @cloud="$emit('cloud')" />
</template>
