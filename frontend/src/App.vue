<script setup lang="ts">
import { ref } from "vue";
import {
  api,
  home,
  code,
  request,
  HttpError,
  type Content,
  type User,
} from "./common";
import { useLive } from "./live";
import { beforeLeave } from "./dialog";
import ActionDialog from "./ActionDialog.vue";
import Play from "./Play.vue";
import Results from "./Results.vue";
import Screen from "./Screen.vue";
import Admin from "./Admin.vue";
import Catalog from "./Catalog.vue";
import Account from "./Account.vue";
import Users from "./Users.vue";
import Join from "./Join.vue";
const joinPage = /^\/join\/?$/.test(location.pathname);
const loginPage = /^\/login\/?$/.test(location.pathname);
if (joinPage) document.title = "Вход по коду · СК Бинго";
if (loginPage) document.title = "Вход организатора · СК Бинго";
const users = location.pathname === "/users";
const profile = location.pathname === "/profile";
const admin = /^\/admin\/?$/.test(location.pathname);
const catalog =
  location.pathname === "/" || location.pathname === "/index.html";
const event = /^\/e\/[a-z0-9][a-z0-9-]{2,39}(?:\/(screen|results))?\/?$/.test(
  location.pathname,
);
const screen = /\/screen\/?$/.test(location.pathname);
const restricted = loginPage || catalog || admin || users || profile || screen;
const user = ref<User>();
const checking = ref(restricted);
const view = ref(
  /\/results\/?$/.test(location.pathname)
    ? "Итоги"
    : screen
      ? "Ведущий"
      : "Моё бинго",
);
const data = ref<Content>();
const { stats, status, removed } = useLive(data);
const error = ref("");
const portrait = ref(false);
function go(name: string, summary = false) {
  view.value = name;
  portrait.value = summary;
  window.scrollTo(0, 0);
}
let retry: number | undefined,
  loading = false;
async function loadEvent() {
  if (loading || data.value || (screen && !user.value)) return;
  window.clearTimeout(retry);
  loading = true;
  try {
    data.value = await request<Content>(
      screen ? "/api/admin/" + code + "/screen" : api,
    );
    error.value = "";
    document.title = data.value.labels.heading + " · СК Бинго";
  } catch (e) {
    error.value = (e as Error).message;
    if (e instanceof HttpError && e.transient) {
      error.value = "Не удалось подключиться. Повторяем автоматически…";
      retry = window.setTimeout(loadEvent, 5000);
    }
  } finally {
    loading = false;
  }
}
if (event) window.addEventListener("online", loadEvent);
function signed(account: User) {
  user.value = account;
  error.value = "";
  if (account.moderator_for && !admin && !profile) {
    location.replace("/admin");
    return;
  }
  if (loginPage) location.replace("/");
  else if (screen && event) loadEvent();
}
function clear() {
  user.value = undefined;
  data.value = undefined;
  error.value = "";
  document.title = "СК Бинго";
}
async function navigate(event: MouseEvent) {
  if (
    !beforeLeave.value ||
    event.ctrlKey ||
    event.shiftKey ||
    event.metaKey ||
    event.altKey
  )
    return;
  const link = (event.target as Element).closest("a");
  if (!link) return;
  event.preventDefault();
  if (await beforeLeave.value()) location.assign(link.href);
}
async function logout() {
  if (beforeLeave.value && !(await beforeLeave.value())) return;
  try {
    await request("/api/logout", {});
    clear();
    location.replace("/");
  } catch (e) {
    error.value = (e as Error).message;
  }
}
if (restricted) {
  window.addEventListener("signed-out", clear);
  window.addEventListener("pageshow", (e) => {
    if (e.persisted) location.reload();
  });
  request<User>("/api/me")
    .then(signed)
    .catch((e) => {
      if (e.message !== "Войдите в учётную запись") error.value = e.message;
    })
    .finally(() => (checking.value = false));
} else if (event) loadEvent();
</script>
<template>
  <ActionDialog />
  <main>
    <header>
      <img src="/logo.png" alt="Международная гимназия Сколково" />
      <a v-if="joinPage" href="/login">Организаторам</a>
      <nav v-if="user && !screen" class="account" @click="navigate">
        <div class="links">
          <a v-if="!catalog && !user.moderator_for" href="/">Все бинго</a>
          <a v-if="!admin" href="/admin">Управление</a>
          <a v-if="user.is_admin && !users" href="/users">Пользователи</a>
        </div>
        <div class="identity">
          <a href="/profile" title="Сменить пароль">{{
            user.display_name || user.login
          }}</a>
          <button class="small" @click="logout">Выйти</button>
        </div>
      </nav>
      <span
        v-if="data"
        class="connection"
        role="status"
        :class="{ connected: status === 'На связи' }"
        >{{ status }}</span
      >
      <a v-if="event && (!screen || user)" href="/">Все бинго</a>
      <nav v-if="event && (!screen || user)">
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
    <p v-if="error" role="alert">
      {{ error }} <a v-if="event && !screen" href="/join">Ввести код сессии</a>
    </p>
    <section v-if="joinPage" class="participant">
      <h1>СК Бинго</h1>
      <Join />
    </section>
    <p v-else-if="checking || (loginPage && user)">Проверяем вход…</p>
    <Account v-else-if="restricted && !user" :join="catalog" @signed="signed" />
    <Account v-else-if="profile" profile :user="user" />
    <Users v-else-if="users && user?.is_admin" :me="user" />
    <p v-else-if="users">Нужен доступ администратора</p>
    <Catalog v-else-if="catalog && !user?.moderator_for" />
    <Admin v-else-if="admin && user" :user="user" />
    <p v-else-if="!event">
      Страница не найдена. <a href="/">Открыть список бинго</a>
    </p>

    <p v-else-if="!data && !error">Загружаем бинго…</p>
    <p v-else-if="removed" role="alert">
      Сессия удалена. <a href="/join">Ввести другой код</a>
    </p>
    <template v-else-if="data">
      <div v-if="!screen" v-show="view === 'Моё бинго'">
        <Play :data="data" :portrait="portrait" @cloud="go('Облако')" />
      </div>
      <Screen
        v-if="view === 'Ведущий'"
        :stats="stats"
        :data="data"
        @cloud="go('Облако')"
      />
      <Results
        v-if="view === 'Итоги' || view === 'Облако'"
        :stats="stats"
        :data="data"
        :cloud="view === 'Облако'"
        :screen="screen"
        @go="go"
      />
      <footer v-if="!screen" class="line foot">
        <a :href="home + '/screen'">Ведущий</a
        ><a :href="'/admin?session=' + encodeURIComponent(code)">Модерация</a>
      </footer>
    </template>
  </main>
  <img alt="" class="city" src="/city.webp" />
</template>

<style scoped>
.connection {
  font-size: 14px;
  color: #774701;
  font-weight: 600;
}
.connection::before {
  content: "";
  display: inline-block;
  width: 8px;
  height: 8px;
  background: currentColor;
  border-radius: 50%;
  margin-right: 6px;
}
.connected {
  color: #006e62;
}
@media print {
  .connection {
    display: none;
  }
}
.participant {
  max-width: 480px;
  margin: clamp(20px, 4vw, 48px) auto;
}
.participant h1 {
  font-size: clamp(36px, 5vw, 56px);
  margin-bottom: 20px;
  color: #281741;
}

.account {
  gap: 12px 24px;
  font-weight: bold;
  font-size: 16px;
}
.links,
.identity {
  display: flex;
  align-items: center;
  gap: 12px 18px;
  flex-wrap: wrap;
}
.identity {
  flex-wrap: nowrap;
  gap: 12px;
}
.identity button {
  flex: none;
}
.identity a {
  min-width: 0;
}
@media (max-width: 980px) {
  .account {
    width: 100%;
    justify-content: space-between;
  }
}
@media (max-width: 600px) {
  .links {
    gap: 10px 14px;
  }
  .account {
    font-size: 15px;
    gap: 10px;
  }
  .identity {
    width: 100%;
    justify-content: space-between;
  }
}
.account a {
  text-decoration: none;
}
.account a:hover {
  text-decoration: underline;
}
</style>
