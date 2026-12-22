<script setup lang="ts">
import BottomBar from "./BottomBar.vue";
import { confirmEnd } from "./dialog";
import { layout, options } from "./common";
import { computed, ref, onUnmounted, nextTick } from "vue";
import QRCode from "qrcode";
import {
  code,
  home,
  colors,
  num,
  request,
  type Content,
  type Stats,
} from "./common";
import BingoBoard from "./BingoBoard.vue";
import Intro from "./Intro.vue";
const props = defineProps<{ data: Content; stats?: Stats }>();
defineEmits(["cloud"]);
const url = location.origin + home;
const host = location.host;
const qr = ref(""),
  n = computed(() => props.stats?.n ?? 0),
  ended = ref(false),
  state = computed(() => (ended.value ? "closed" : props.data.state)),
  i = ref(-1);
QRCode.toDataURL(url, { width: 640 }).then((img) => (qr.value = img));
const { all, total } = layout(props.data);
const j = computed(() => all[i.value].j),
  r = computed(() => props.data.R[j.value]);
// The projector tracks shown questions separately from participant answers.
const board = ref<HTMLElement>();
const storageKey = "sk-bingo-presented:" + code;
const shown = ref(new Set<number>());
try {
  const saved = JSON.parse(sessionStorage.getItem(storageKey) || "[]");
  for (const value of saved)
    if (Number.isInteger(value) && value >= 0 && value < total)
      shown.value.add(value);
} catch {
  /* The board also works without storage. */
}
const remaining = computed(() => all.findIndex((q) => !shown.value.has(q.i)));
const slide = ref<HTMLElement>();
let lastQuestion = -1;
async function go(index: number) {
  if (index >= 0 && index < total) {
    lastQuestion = index;
    shown.value.add(index);
    try {
      sessionStorage.setItem(storageKey, JSON.stringify([...shown.value]));
    } catch {
      /* memory only */
    }
  }
  i.value = index;
  await nextTick();
  if (index === -1 && lastQuestion >= 0) {
    const cell =
      board.value?.querySelectorAll<HTMLButtonElement>(".row button")[
        lastQuestion
      ];
    cell?.focus({ preventScroll: true });
    cell?.scrollIntoView({ block: "nearest" });
  } else {
    window.scrollTo(0, 0);
    slide.value?.focus({ preventScroll: true });
  }
}
function keys(e: KeyboardEvent) {
  if (e.defaultPrevented || e.metaKey || e.altKey || e.ctrlKey) return;
  if (e.key === "ArrowRight" && i.value < total + 1) go(i.value + 1);
  else if (e.key === "ArrowLeft" && i.value >= 0) go(i.value - 1);
  else if (e.key === "Escape" && i.value !== -1) go(-1);
  else return;
  e.preventDefault();
}
const ending = ref(false),
  error = ref("");
async function end() {
  if (ending.value || !(await confirmEnd(props.data.join_code!))) return;
  ending.value = true;
  error.value = "";
  try {
    await request("/api/runs/" + code, { end: true });
    ended.value = true;
    i.value = -1;
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    ending.value = false;
  }
}
window.addEventListener("keydown", keys);
onUnmounted(() => {
  window.removeEventListener("keydown", keys);
});
</script>
<template>
  <section v-if="i === -1" ref="board" class="presenter">
    <div class="board-heading">
      <div>
        <div class="over">
          Поле бинго · Показано {{ shown.size }} из {{ total }}
        </div>
        <h2>{{ data.labels.heading }}</h2>
        <p class="muted">
          Выберите любой вопрос. Участники отвечают на своих телефонах.
        </p>
      </div>
      <div class="join-panel" v-if="state === 'open'">
        <div>
          <a href="/join" target="_blank" rel="noopener">{{ host }}/join</a>
          <strong class="join-code" aria-label="Код бинго">{{
            data.join_code
          }}</strong>
          <a :href="url" target="_blank" rel="noopener">Поле участника ↗</a>
        </div>
        <button class="zoom" @click="go(-2)" aria-label="Увеличить QR-код">
          <img v-if="qr" class="qr" :src="qr" alt="" />Увеличить
        </button>
      </div>
      <b v-else>Приём ответов закрыт</b>
    </div>
    <BingoBoard :data="data" :marked="(index) => shown.has(index)" @pick="go" />
  </section>
  <div v-else-if="i === -2" class="wrap">
    <div>
      <Intro :labels="data.labels" />
      <h3>{{ data.labels.screen }}</h3>
      <template v-if="state === 'open'">
        <p>
          Отсканируйте QR-код или откройте <a href="/join">{{ host }}/join</a> и
          введите код бинго.
        </p>
        <a :href="url">{{ url }}</a>
      </template>
      <h3 v-else>Приём ответов закрыт</h3>
    </div>
    <aside v-if="state === 'open'" class="entry">
      <img v-if="qr" class="qr" :src="qr" alt="Вход по QR-коду" />
      <div class="address">{{ host }}/join</div>
      <strong class="join-code" aria-label="Код бинго">{{
        data.join_code
      }}</strong>
    </aside>
  </div>
  <div v-else-if="i < total" class="box" :style="colors(j)">
    <div class="over">
      {{ r.bonus ? "Бонус · без статистики" : "Раунд " + num(j) }}　/　{{
        r.title
      }}
    </div>
    <h2 class="big" ref="slide" tabindex="-1">
      {{ num(i) }}　{{ r.q[all[i].k] }}
    </h2>
    <div class="chips">
      <b v-for="(o, k) in options(r, all[i].k)" :key="k"
        >{{ k + 1 }} · {{ o }}</b
      >
    </div>
  </div>
  <div v-else class="box">
    <div class="over">Минута для себя</div>
    <h2 ref="slide" tabindex="-1">
      {{ i === total ? data.reflection : data.stem }}
    </h2>
    <p>
      {{
        i === total
          ? "Ответ оставьте себе. Обсудите в парах, что хотите сохранить и что готовы изменить."
          : "Завершите фразу на телефоне и отправьте ответы."
      }}
    </p>
  </div>
  <BottomBar class="line host-nav">
    <b class="status">Анкет · {{ n }}</b>
    <div class="actions-row">
      <template v-if="i === -1">
        <button v-if="remaining >= 0" @click="go(total)">К финалу</button>
        <button class="primary" @click="go(remaining < 0 ? total : remaining)">
          {{
            remaining < 0
              ? "К финалу →"
              : shown.size
                ? "Следующий вопрос →"
                : "Первый вопрос →"
          }}
        </button>
      </template>
      <template v-else>
        <button :class="{ primary: i === -2 }" @click="go(-1)">
          ← Всё поле
        </button>
        <button v-if="i > 0" @click="go(i - 1)">← Назад</button>
        <button
          v-if="i >= 0 && i < total + 1"
          class="primary"
          @click="go(i + 1)"
        >
          Дальше →
        </button>
        <button
          v-else-if="i === total + 1"
          class="primary"
          @click="$emit('cloud')"
        >
          Облако →
        </button>
      </template>
    </div>
  </BottomBar>
  <div class="line management">
    <a :href="'/admin?session=' + code + '#history'">История и модерация</a>
    <button
      class="small"
      v-if="state === 'open'"
      @click="end"
      :disabled="ending"
    >
      Завершить сессию
    </button>
    <b v-else>Сессия завершена</b>
  </div>
  <p v-if="error" role="alert" class="warn">{{ error }}</p>
</template>

<style scoped>
.management {
  margin-top: 16px;
}
@media (max-width: 520px) {
  .host-nav {
    justify-content: center;
  }
  .host-nav .actions-row {
    justify-content: center;
  }
}

.board-heading,
.join-panel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.board-heading {
  margin: 18px 0;
  overflow-wrap: anywhere;
}
.board-heading h2 {
  color: var(--p);
  margin: 8px 0;
}
.board-heading p {
  margin: 0;
  font-size: 16px;
}
.join-panel {
  padding: 10px 10px 10px 20px;
  border-radius: 20px;
  background: var(--p);
  color: white;
  flex: none;
  text-align: center;
}
.join-panel a {
  font-size: 15px;
  color: inherit;
  text-underline-offset: 3px;
}
.join-panel .join-code {
  font-size: clamp(34px, 3vw, 44px);
}
.zoom {
  display: grid;
  place-items: center;
  gap: 2px;
  background: white;
  color: var(--p);
  font-size: 12px;
  padding: 3px 4px 6px;
}
.zoom .qr {
  width: 90px;
  display: block;
}
.presenter :deep(.row button) {
  min-height: clamp(64px, 9vh, 92px);
}
.presenter :deep(.row button b) {
  margin-bottom: 5px;
}
@media (min-width: 741px) and (max-height: 800px) {
  .presenter :deep(.row) {
    margin: 7px 0;
  }
  .presenter :deep(.row button) {
    padding: 8px 10px;
  }
  .board-heading {
    margin: 12px 0;
  }
}
@media (max-width: 740px) {
  .board-heading {
    align-items: stretch;
    flex-direction: column;
  }
  .join-panel {
    justify-content: space-around;
    gap: 8px;
    padding: 10px;
  }
  .join-panel a {
    font-size: 14px;
  }
  .presenter :deep(.row) {
    grid-template-columns: repeat(auto-fit, minmax(min(126px, 100%), 1fr));
    gap: 7px;
  }
  .presenter :deep(.row button) {
    font-size: 14px;
    padding: 10px;
  }
  .presenter :deep(.row .label) {
    margin: 4px 0;
  }
}

.entry {
  margin-top: 18px;
  text-align: center;
  border-radius: 22px;
  overflow: hidden;
  background: var(--p);
  color: white;
  padding: 10px 10px 12px;
  width: min(34%, 310px);
  min-width: min(240px, 100%);
  font-weight: bold;
}
.entry .qr {
  display: block;
  width: 100%;
  border-radius: 14px;
  margin-bottom: 10px;
}
.address {
  font-size: clamp(16px, 1.7vw, 22px);
  overflow-wrap: anywhere;
}
.join-code {
  display: block;
  font-size: clamp(40px, 4.4vw, 54px);
  color: #e2fb60;
  letter-spacing: 0.07em;
  padding-left: 0.07em;
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
}
@media (max-width: 650px) {
  .entry {
    width: 240px;
    max-width: 100%;
  }
  .wrap {
    flex-direction: column;
    align-items: center;
  }
}
</style>
