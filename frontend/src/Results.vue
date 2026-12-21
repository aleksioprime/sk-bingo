<script setup lang="ts">
import { options } from "./common";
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
const { s } = sessionFor(props.data.revision);
const stats = ref<Stats>(),
  idx = ref(0),
  page = ref(0),
  info = ref("Собираем ответы…");
const words = computed(() =>
  Object.entries(stats.value?.tags || {}).sort((a, b) => b[1] - a[1]),
);
const pages = computed(() => Math.max(1, Math.ceil(words.value.length / 18)));
const j = computed(() => Math.floor(idx.value / 4)),
  r = computed(() => props.data.R[j.value]);
const row = computed(() => stats.value?.rows?.[idx.value] || []);
const valid = computed(
  () => (stats.value?.n || 0) - row.value[row.value.length - 1],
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
      const round = props.data.R[i >> 2];
      lines.push([round.q[i % 4], options(round, i)[k], String(v)]);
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
      ><h2>Гимназия в ответах</h2>
      <p v-if="!stats.rows">Распределение появится после первых 10 анкет.</p>
      <template v-else>
        <div class="chips">
          <button
            v-for="(_, l) in data.R.slice(0, 4)"
            :key="l"
            :style="colors(l)"
            :class="{ on: l === j }"
            @click="idx = l * 4"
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
                :class="{ on: idx % 4 === k }"
                @click="idx = j * 4 + k"
              >
                {{ num(j * 4 + k) }}
              </button>
            </div>
          </div>
          <h3>{{ r.q[idx % 4] }}</h3>
          <div
            class="chart"
            v-for="(o, k) in options(r, idx).slice(0, -1)"
            :key="k"
          >
            <span>{{ o }}</span>
            <div class="track">
              <div :style="{ width: percent(k) + '%' }" />
            </div>
            <b>{{ row[k] }} · {{ valid ? percent(k) + "%" : "—" }}</b>
          </div>
          <small
            >{{ options(r, idx).at(-1) }} — {{ stats.n - valid }}　·　Доли
            рассчитаны по {{ valid }} из {{ stats.n }} анкет.</small
          >
          <p>{{ data.hints[j] }}</p>
        </div>
        <div class="line">
          <button @click="idx = (idx + 15) % 16">← Назад</button
          ><button class="small" @click="csv">Сводка в CSV</button
          ><button class="primary" @click="idx = (idx + 1) % 16">
            Дальше →
          </button>
        </div>
      </template></template
    ></template
  >
  <p class="muted" role="status">{{ info }}</p>
</template>
