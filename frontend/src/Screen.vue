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
      <progress
        :max="total"
        :value="shown.size"
        aria-label="Показано вопросов"
      />
    </div>
    <aside class="join-panel" v-if="state === 'open'">
      <span>Вход для участников</span>
      <button class="zoom" @click="go(-2)" aria-label="Увеличить QR-код">
        <img v-if="qr" class="qr" :src="qr" alt="" />
        <span>Увеличить QR-код</span>
      </button>
      <a href="/join" target="_blank" rel="noopener">{{ host }}/join</a>
      <strong class="join-code" aria-label="Код бинго">{{
        data.join_code
      }}</strong>
      <a class="open-player" :href="url" target="_blank" rel="noopener"
        >Поле участника ↗</a
      >
    </aside>
    <b v-else class="closed">Приём ответов закрыт</b>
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
        <a :href="url" target="_blank" rel="noopener"
          >Открыть поле участника ↗</a
        >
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
  <div v-else-if="i < total" class="box slide" :style="colors(j)">
    <div class="over">
      {{ r.bonus ? "Бонус · без статистики" : "Раунд " + num(j) }}　/　{{
        r.title
      }}
    </div>
    <h2 class="big" ref="slide" tabindex="-1">
      {{ num(i) }}　{{ r.q[all[i].k] }}
    </h2>
    <div class="answers">
      <b v-for="(o, k) in options(r, all[i].k)" :key="k"
        ><span>{{ k + 1 }}</span
        >{{ o }}</b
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
  margin: 14px 0;
  gap: 8px;
  font-size: 15px;
}
.management a {
  color: var(--p);
  text-underline-offset: 3px;
}
.management button {
  background: #fff0f3;
  color: #9e1b45;
}
.host-nav {
  padding-inline: max(3%, (100% - 1480px)/2);
}
.presenter {
  display: grid;
  grid-template-columns: minmax(0, 1fr) clamp(244px, 21vw, 322px);
  align-items: center;
  gap: clamp(10px, 1.8vh, 22px) 2.4vw;
  margin-top: clamp(12px, 2.4vh, 30px);
  overflow-wrap: anywhere;
}
.board-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.board-heading h2 {
  margin: 6px 0;
  color: var(--p);
  font-size: clamp(30px, min(3.7vw, 5.6vh), 58px);
}
.board-heading p {
  margin: 0;
  font-size: clamp(15px, 1.24vw, 19px);
}
progress {
  appearance: none;
  display: block;
  flex: none;
  width: min(12vw, 165px);
  height: 9px;
  border: none;
  border-radius: 20px;
  overflow: hidden;
  background: #eae3f8;
  color: var(--p);
}
progress::-webkit-progress-bar {
  background: #eae3f8;
}
progress::-webkit-progress-value {
  background: var(--p);
  border-radius: 20px;
}
progress::-moz-progress-bar {
  background: var(--p);
}
.join-panel,
.closed {
  grid-area: 1/2/3/3;
  background: var(--p);
  color: white;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  border-radius: 24px;
  text-align: center;
  padding: clamp(14px, 1.4vw, 22px);
  align-self: stretch;
  font-weight: bold;
}
@media (min-width: 1051px) {
  .join-panel,
  .closed {
    position: sticky;
    top: calc(var(--header-height) + 10px);
    max-height: max(
      490px,
      calc(100dvh - var(--header-height) - var(--bar-space) - 30px)
    );
  }
}
.join-panel > span {
  font-size: clamp(16px, 1.35vw, 22px);
}
.join-panel a {
  font-size: clamp(15px, 1.25vw, 20px);
  color: inherit;
  text-underline-offset: 4px;
}
.join-panel .open-player {
  font-size: 15px;
  font-weight: normal;
}
.zoom {
  background: white;
  color: var(--p);
  text-align: center;
  width: min(100%, 32vh);
  padding: 0 0 10px;
  border-radius: 16px;
  overflow: hidden;
  font-size: 14px;
  margin: 4px 0 8px;
}
.zoom .qr {
  display: block;
  width: 100%;
  aspect-ratio: 1;
}
.presenter :deep(.row) {
  grid-template-columns: 24% repeat(var(--cols), minmax(0, 1fr));
  margin: 0;
  gap: clamp(6px, 0.65vw, 12px);
}
.presenter :deep(.board) {
  display: grid;
  gap: clamp(7px, 1.1vh, 14px);
}
.presenter :deep(.label) {
  font-size: clamp(16px, 1.32vw, 21px);
}
.presenter :deep(.row button) {
  min-height: clamp(62px, 10.4vh, 116px);
  font-size: clamp(15px, 1.24vw, 22px);
  padding: 8px clamp(8px, 0.86vw, 16px);
}
.presenter :deep(.row button b) {
  margin-bottom: 5px;
  font-size: clamp(13px, 1.1vw, 18px);
}
.wrap,
.slide {
  overflow-wrap: anywhere;
}
.wrap {
  gap: 5%;
  min-height: calc(100dvh - var(--header-height) - var(--bar-space) - 85px);
}
.answers {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.answers b {
  display: flex;
  align-items: center;
  gap: 12px;
  background: white;
  padding: 14px 18px;
  font-size: clamp(17px, 1.6vw, 27px);
  border-radius: 16px;
  max-width: 100%;
  color: var(--c);
}
.answers span {
  display: grid;
  place-items: center;
  flex: none;
  width: 1.75em;
  height: 1.75em;
  border-radius: 50%;
  background: var(--t);
}
@media (min-width: 1051px) and (max-height: 800px) {
  .presenter {
    margin-top: 12px;
    row-gap: 10px;
  }
  .presenter :deep(.row button) {
    min-height: clamp(58px, 9.7vh, 74px);
  }
  .management {
    margin: 10px 0;
  }
}
@media (max-width: 1050px) {
  .presenter {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 16px;
  }
  .join-panel,
  .closed {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 4px 12px;
    padding: 12px;
    border-radius: 18px;
  }
  .join-panel > span {
    display: none;
  }
  .join-panel .join-code {
    font-size: clamp(31px, 6vw, 42px);
  }
  .zoom {
    grid-area: 1/2/4/3;
    width: 116px;
    padding-bottom: 5px;
    font-size: 11px;
    margin: 0;
  }
  .zoom .qr {
    width: 92px;
    margin: auto;
  }
  .board-heading p {
    font-size: 14px;
  }
  .presenter :deep(.row button) {
    min-height: 68px;
  }
}
@media (max-width: 740px) {
  .board-heading {
    display: block;
  }
  progress {
    width: 100%;
    margin-top: 12px;
    height: 6px;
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
    margin: 6px 0 2px;
  }
  .presenter :deep(.board) {
    gap: 14px;
  }
  .management {
    font-size: 14px;
    justify-content: center;
    gap: 16px;
  }
  .answers b {
    width: 100%;
    padding: 12px;
  }
}
@media (max-width: 520px) {
  .host-nav,
  .host-nav .actions-row {
    justify-content: center;
  }
  .join-panel a,
  .join-panel .open-player {
    font-size: 14px;
  }
  .join-panel {
    gap: 4px 6px;
    padding: 10px;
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
  width: min(39%, 48vh, 500px);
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
  font-size: clamp(36px, 3.5vw, 56px);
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
