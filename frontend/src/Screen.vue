<script setup lang="ts">
import { layout, options } from "./common";
import { computed, ref, onUnmounted } from "vue";
import QRCode from "qrcode";
import {
  api,
  code,
  home,
  colors,
  num,
  request,
  type Content,
  type Stats,
} from "./common";
import Intro from "./Intro.vue";
const props = defineProps<{ data: Content }>();
defineEmits(["cloud"]);
const url = location.origin + home;
const host = location.host;
const qr = ref(""),
  n = ref(0),
  state = ref(props.data.state),
  i = ref(-1);
QRCode.toDataURL(url, { width: 640 }).then((img) => (qr.value = img));
const { all, total } = layout(props.data);
const j = computed(() => all[i.value].j),
  r = computed(() => props.data.R[j.value]);
function keys(e: KeyboardEvent) {
  if (e.key === "ArrowRight" && i.value < total + 1) i.value++;
  if (e.key === "ArrowLeft" && i.value > -1) i.value--;
}
const ending = ref(false),
  error = ref("");
async function end() {
  if (
    ending.value ||
    !confirm(
      "Завершить сессию " +
        props.data.join_code +
        "? Код перестанет действовать. Результаты сохранятся.",
    )
  )
    return;
  ending.value = true;
  error.value = "";
  try {
    await request("/api/runs/" + code, { end: true });
    state.value = "closed";
    i.value = -1;
    poll();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    ending.value = false;
  }
}
function poll() {
  request<Stats>(api + "/stats")
    .then((d) => {
      if (d.revision !== props.data.revision) location.reload();
      else {
        n.value = d.n;
        if (d.state !== "open") state.value = d.state;
      }
    })
    .catch(() => {});
}
poll();
const timer = setInterval(poll, 5000);
window.addEventListener("keydown", keys);
onUnmounted(() => {
  clearInterval(timer);
  window.removeEventListener("keydown", keys);
});
</script>
<template>
  <div v-if="i < 0" class="wrap">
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
    <h2 class="big">{{ num(i) }}　{{ r.q[all[i].k] }}</h2>
    <div class="chips">
      <b v-for="(o, k) in options(r, all[i].k)" :key="k"
        >{{ k + 1 }} · {{ o }}</b
      >
    </div>
  </div>
  <div v-else class="box">
    <div class="over">Минута для себя</div>
    <h2>{{ i === total ? data.reflection : data.stem }}</h2>
    <p>
      {{
        i === total
          ? "Ответ оставьте себе. Обсудите в парах, что хотите сохранить и что готовы изменить."
          : "Завершите фразу на телефоне и отправьте ответы."
      }}
    </p>
  </div>
  <div class="line bottom">
    <button @click="i = -1">К началу</button
    ><b class="status">Анкет · {{ n }}</b
    ><button v-if="i >= 0" @click="i--">← Назад</button>
    <button v-if="i < total + 1" class="primary" @click="i++">
      {{ i < 0 ? "Начать →" : "Дальше →" }}</button><button
      v-else
      class="primary"
      @click="$emit('cloud')"
    >
      Облако →
    </button>
  </div>
  <div class="line bottom">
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
