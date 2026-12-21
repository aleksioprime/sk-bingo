<script setup lang="ts">
import { ref } from "vue";
import { api, home, code, request, type Content } from "./common";
import Play from "./Play.vue";
import Results from "./Results.vue";
import Screen from "./Screen.vue";
import Admin from "./Admin.vue";
const admin = location.pathname.startsWith("/admin");
const screen = location.pathname.endsWith("/screen");
const view = ref(
  location.pathname.endsWith("/results")
    ? "Итоги"
    : screen
      ? "Ведущий"
      : "Моё бинго",
);
const data = ref<Content>();
const error = ref("");
const portrait = ref(false);
function go(name: string, summary = false) {
  view.value = name;
  portrait.value = summary;
  window.scrollTo(0, 0);
}
if (!admin)
  request<Content>(api)
    .then((result) => {
      data.value = result;
      document.title = result.labels.heading + " · СК Бинго";
    })
    .catch((e) => (error.value = e.message));
</script>
<template>
  <div class="demo" v-if="!admin && code === 'demo'">
    Репетиция · тестовые ответы сохраняются отдельно
  </div>
  <main>
    <header>
      <img src="/logo.png" alt="Международная гимназия Сколково" />
      <nav v-if="!admin">
        <button
          v-for="name in [screen ? 'Ведущий' : 'Моё бинго', 'Итоги', 'Облако']"
          :key="name"
          :class="{ on: view === name }"
          @click="go(name)"
        >
          {{ name }}
        </button>
      </nav>
      <a v-else href="/">К бинго</a>
    </header>
    <Admin v-if="admin" />
    <p v-else-if="error" role="alert">{{ error }}</p>
    <p v-else-if="!data">Загружаем бинго…</p>
    <template v-else>
      <Play
        v-if="view === 'Моё бинго'"
        :data="data"
        :portrait="portrait"
        @cloud="go('Облако')"
      />
      <Screen
        v-else-if="view === 'Ведущий'"
        :data="data"
        @cloud="go('Облако')"
      />
      <Results
        v-else
        :data="data"
        :cloud="view === 'Облако'"
        :screen="screen"
        @go="go"
      />
      <footer v-if="!screen" class="line foot">
        <a :href="home + '/screen'">Ведущий</a
        ><a :href="'/admin?event=' + encodeURIComponent(code)">Модерация</a>
      </footer>
    </template>
  </main>
  <img alt="" class="city" src="/city.webp" />
</template>
