<script setup lang="ts">
import ChoiceSelect from "./ChoiceSelect.vue";
import { layout, options as answerLabels } from "./common";
import { computed, ref } from "vue";
import { stories, cardPNG } from "./portrait";
import { colors, num, printPage, type Content } from "./common";
import { sessionFor } from "./session";
const props = defineProps<{ data: Content }>();
defineEmits(["back", "cloud"]);
const { starts, hasBonus } = layout(props.data);
const { s } = sessionFor(props.data);
const options = computed(() =>
  props.data.themes.map((_, j) => stories(s.a as number[], j, props.data)),
);
const lines = computed(() =>
  options.value.map(
    (opts, j) => opts.find((o) => o.i === s.choice[j]) || opts[0],
  ),
);
const logo = new Image(),
  city = new Image(),
  ready = ref(false);
logo.src = "/logo.png";
city.src = "/city.webp";
Promise.all([logo.decode(), city.decode()])
  .then(() => (ready.value = true))
  .catch(() => (ready.value = true));
const png = computed(() =>
  ready.value ? cardPNG(props.data, lines.value, s, logo, city) : "",
);
</script>
<template>
  <div class="line bottom">
    <h2>Мои итоги</h2>
    <button class="small" @click="$emit('back')">Назад</button>
  </div>
  <div class="portrait">
    <div>
      <img
        v-if="png"
        id="pic"
        :src="png"
        :alt="
          lines
            .filter((_, j) => !s.hideBonus || !data.R[j].bonus)
            .map((x) => x.t)
            .join(' ')
        "
      />
    </div>
    <div>
      <a v-if="png" id="download" :href="png" download="Moi_100_dney.png"
        >Сохранить карточку · PNG</a
      >
      <p class="muted">
        Если картинка открылась в новой вкладке, удерживайте её, чтобы сохранить
        в фото.
      </p>
      <label v-if="hasBonus"
        ><input type="checkbox" style="width: auto" v-model="s.hideBonus" />
        Скрыть бонус</label
      >
      <div
        v-for="(t, j) in data.themes"
        :key="j"
        class="picker"
        :style="colors(j)"
      >
        {{ t }}
        <ChoiceSelect
          :label="t"
          :model-value="lines[j].i"
          :disabled="options[j].length < 2"
          :options="
            options[j].map((o) => ({
              value: o.i,
              text:
                o.i < 0 ? 'Итог раунда' : num(o.i) + ' · ' + data.short[o.i],
            }))
          "
          @update:model-value="s.choice[j] = $event"
        />
      </div>
      <p class="muted">
        Личная заметка в картинку не входит. Выбор фраз не меняет ответы для
        общей статистики.
      </p>
      <button class="primary" @click="s.sent ? $emit('cloud') : $emit('back')">
        {{ s.sent ? "К общему облаку" : "К отправке ответов" }}
      </button>
    </div>
  </div>
  <details class="original">
    <summary>Все мои ответы и личная заметка</summary>
    <button class="small" @click="printPage">Печать / PDF</button>
    <div v-for="(r, j) in data.R" :key="j" class="box" :style="colors(j)">
      <h3>{{ r.title }}</h3>
      <p v-for="(t, k) in r.q" :key="k">
        {{ num(starts[j] + k) }} · {{ t }}<br /><b>{{
          answerLabels(r, k)[s.a[starts[j] + k]!]
        }}</b>
      </p>
    </div>
    <p>{{ s.note }}</p>
    <p>{{ s.tag }}</p>
  </details>
</template>
