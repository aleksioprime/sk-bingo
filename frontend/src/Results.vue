<script setup lang="ts">
import { layout, options } from "./common";
import { computed, onUnmounted, ref } from "vue";
import {
  api,
  colors,
  num,
  palette,
  printPage,
  request,
  type Content,
  type Stats,
} from "./common";
import { sessionFor } from "./session";
const props = defineProps<{ data: Content; cloud: boolean; screen: boolean }>();
defineEmits(["go"]);
const { s } = sessionFor(props.data);
const stats = ref<Stats>(),
  idx = ref(0),
  page = ref(0),
  info = ref("Собираем ответы…");
const words = computed(() =>
  Object.entries(stats.value?.tags || {}).sort((a, b) => b[1] - a[1]),
);
const pages = computed(() => Math.max(1, Math.ceil(words.value.length / 18)));
const { publicQuestions: questions, mainRounds } = layout(props.data);
const current = computed(() => questions[idx.value]);
const j = computed(() => current.value.j);
const r = computed(() => current.value.r);
const offset = computed(() => idx.value - current.value.k);
const answers = computed(() => options(r.value, current.value.k));
const excluded = computed(() => r.value.excluded[current.value.k]);
const row = computed(() => stats.value?.rows?.[idx.value] || []);
const valid = computed(
  () =>
    (stats.value?.n || 0) -
    (excluded.value === null ? 0 : row.value[excluded.value]),
);
const percent = (k: number) =>
  valid.value ? Math.round((100 * row.value[k]) / valid.value) : 0;
function size(v: number) {
  const top = words.value[0][1];
  return (
    "clamp(16px," +
    (1.35 + 3.1 * Math.sqrt(v / (top + 2))) +
    "vw," +
    (17 + Math.round(34 * Math.sqrt((v - 1) / top))) +
    "px)"
  );
}
let polling = false;
async function refresh() {
  if (polling) return;
  polling = true;
  try {
    const fresh = await request<Stats>(api + "/stats");
    if (fresh.revision !== props.data.revision) {
      location.reload();
      return;
    }
    stats.value = fresh;
    page.value %= pages.value;
    info.value =
      "Обновлено в " +
      new Date().toLocaleTimeString("ru") +
      " · каждые 5 секунд";
  } catch {
    info.value = "Нет связи. Повторяем запрос…";
  } finally {
    polling = false;
  }
}
refresh();
const timer = setInterval(refresh, 5000);
onUnmounted(() => clearInterval(timer));
function csv() {
  const lines = [["Вопрос", "Ответ", "Количество"]];
  stats.value?.rows?.forEach((a, i) =>
    a.forEach((v, k) => {
      const { r: round, k: m } = questions[i];
      lines.push([round.q[m], options(round, m)[k], String(v)]);
    }),
  );
  words.value.forEach(([t, v]) => lines.push(["Облако", t, String(v)]));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        "\ufeff" +
          lines
            .map((l) =>
              l
                .map(
                  (t) =>
                    '"' +
                    (/^[=+@-]/.test(t) ? "'" + t : t).replaceAll('"', '""') +
                    '"',
                )
                .join(";"),
            )
            .join("\r\n"),
      ],
      { type: "text/csv;charset=utf-8" },
    ),
  );
  a.download = "Skolkovo.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
</script>
<template>
  <template v-if="stats">
    <div class="line bottom">
      <div class="over">
        Анкет · {{ stats.n }}　/　Фраз в облаке ·
        {{ words.reduce((a, b) => a + b[1], 0) }}
      </div>
      <button class="small" @click="printPage">Печать / PDF</button>
    </div>
    <p v-if="!stats.published">Организатор пока не открыл результаты.</p>
    <template v-else-if="cloud"
      ><h2>{{ data.stem }}</h2>
      <p v-if="s.sent && !screen" class="status">
        Ваша анкета принята. Новые авторские фразы появятся после проверки.
      </p>
      <button v-if="pages > 1" class="small" @click="page = (page + 1) % pages">
        Ещё фразы · {{ page + 1 }} / {{ pages }}
      </button>
      <div class="cloud">
        <strong
          v-for="([t, v], i) in words.slice(page * 18, page * 18 + 18)"
          :key="t"
          :style="{ fontSize: size(v), color: palette[i % 5][0] }"
          >{{ t }}<sup>{{ v }}</sup></strong
        >
        <span v-if="!words.length"
          >Здесь появятся первые фразы участников.</span
        >
      </div>
      <div class="line">
        <button class="primary" @click="$emit('go', 'Итоги')">
          Итоги раундов</button
        ><button
          v-if="s.sent && !screen"
          @click="$emit('go', 'Моё бинго', true)"
        >
          Мои итоги
        </button>
      </div></template
    >
    <template v-else
      ><h2>Итоги раундов</h2>
      <p v-if="!stats.rows">Распределение появится после первых 10 анкет.</p>
      <template v-else>
        <div class="chips">
          <button
            v-for="{ j: l, offset: first } in mainRounds"
            :key="l"
            :style="colors(l)"
            :class="{ on: l === j }"
            @click="idx = first"
          >
            Раунд {{ num(l) }}
          </button>
        </div>
        <div class="box" :style="colors(j)">
          <div class="line">
            <b>{{ r.title }}</b>
            <div class="chips">
              <button
                v-for="(_, k) in r.q"
                :key="k"
                :class="{ on: current.k === k }"
                @click="idx = offset + k"
              >
                {{ num(questions[offset + k].i) }}
              </button>
            </div>
          </div>
          <h3>{{ r.q[current.k] }}</h3>
          <div
            class="chart"
            v-show="k !== excluded"
            v-for="(o, k) in answers"
            :key="k"
          >
            <span>{{ o }}</span>
            <div class="track">
              <div :style="{ width: percent(k) + '%' }" />
            </div>
            <b>{{ row[k] }} · {{ valid ? percent(k) + "%" : "—" }}</b>
          </div>
          <small
            ><span v-if="excluded !== null"
              >{{ answers[excluded] }} — {{ stats.n - valid }} · </span
            >Доли рассчитаны по {{ valid }} из {{ stats.n }} анкет.</small
          >
          <p>{{ data.hints[j] }}</p>
        </div>
        <div class="line">
          <button
            @click="idx = (idx + questions.length - 1) % questions.length"
          >
            ← Назад</button
          ><button class="small" @click="csv">Сводка в CSV</button
          ><button class="primary" @click="idx = (idx + 1) % questions.length">
            Дальше →
          </button>
        </div>
      </template></template
    ></template
  >
  <p class="muted" role="status">{{ info }}</p>
</template>
