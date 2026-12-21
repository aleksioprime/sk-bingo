<script setup lang="ts">
import { layout, options } from "./common";
import { computed, ref, onUnmounted } from "vue";
import QRCode from "qrcode";
import {
  api,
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
const qr = ref(""),
  n = ref(0),
  i = ref(-1);
QRCode.toDataURL(url, { width: 640 }).then((img) => (qr.value = img));
const { all, total } = layout(props.data);
const j = computed(() => all[i.value].j),
  r = computed(() => props.data.R[j.value]);
function keys(e: KeyboardEvent) {
  if (e.key === "ArrowRight" && i.value < total + 1) i.value++;
  if (e.key === "ArrowLeft" && i.value > -1) i.value--;
}
function poll() {
  request<Stats>(api + "/stats")
    .then((d) => {
      if (d.revision !== props.data.revision) location.reload();
      else n.value = d.n;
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
      <p>
        Откройте «Моё бинго» и выбирайте номер на экране. В финале отправьте
        ответы.
      </p>
      <a :href="url">{{ url }}</a>
    </div>
    <img v-if="qr" class="qr" :src="qr" alt="Вход по QR-коду" />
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
</template>
