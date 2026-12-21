<script setup lang="ts">
import { ref } from "vue";
import { api, home, code, request, type Content } from "./common";
import Play from "./Play.vue";
import Results from "./Results.vue";
import Screen from "./Screen.vue";
import Admin from "./Admin.vue";
import Catalog from "./Catalog.vue";
const admin = /^\/admin\/?$/.test(location.pathname);
const catalog =
  location.pathname === "/" || location.pathname === "/index.html";
const event = /^\/e\/[a-z0-9][a-z0-9-]{2,39}(?:\/(screen|results))?\/?$/.test(
  location.pathname,
);
const screen = /\/screen\/?$/.test(location.pathname);
const view = ref(
  /\/results\/?$/.test(location.pathname)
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
if (event)
  request<Content>(api)
    .then((result) => {
      data.value = result;
      document.title = result.labels.heading + " · СК Бинго";
    })
    .catch((e) => (error.value = e.message));
</script>
<template>
  <div class="demo" v-if="event && code === 'demo'">
    Репетиция · тестовые ответы сохраняются отдельно
  </div>
  <main>
    <header>
      <img src="/logo.png" alt="Международная гимназия Сколково" />
      <a v-if="catalog" href="/admin">Управление</a>
      <a v-else href="/">Все бинго</a>
      <nav v-if="event">
        <button
          v-for="name in [screen ? 'Ведущий' : 'Моё бинго', 'Итоги', 'Облако']"
          :key="name"
          :class="{ on: view === name }"
          @click="go(name)"
        >
          {{ name }}
        </button>
      </nav>
    </header>
    <Catalog v-if="catalog" />
    <Admin v-else-if="admin" />
    <p v-else-if="!event">
      Страница не найдена. <a href="/">Открыть список бинго</a>
    </p>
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
