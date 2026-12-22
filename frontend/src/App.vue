<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from "vue";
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
import SessionUnavailable from "./SessionUnavailable.vue";
import Play from "./Play.vue";
import Results from "./Results.vue";
import Screen from "./Screen.vue";
import Admin from "./Admin.vue";
import Settings from "./Settings.vue";
import Catalog from "./Catalog.vue";
import Account from "./Account.vue";
import Profile from "./Profile.vue";
import Users from "./Users.vue";
import Join from "./Join.vue";
const joinPage = /^\/join\/?$/.test(location.pathname);
const loginPage = /^\/login\/?$/.test(location.pathname);
if (joinPage) document.title = "Вход по коду · Бинго";
if (loginPage) document.title = "Вход организатора · Бинго";
const users = location.pathname === "/users";
const profile = location.pathname === "/profile";
const management = /^\/admin\/?$/.test(location.pathname);
const query = new URLSearchParams(location.search);
const settingsPath = /^\/settings\/([a-z0-9][a-z0-9-]{2,39})\/?$/.exec(
  location.pathname,
);
const settings =
  !!settingsPath ||
  (management && (query.has("event") || query.has("session")));
const admin = management && !settings;
if (profile) document.title = "Мой профиль · Бинго";
if (admin) document.title = "Управление · Бинго";
if (settings) document.title = "Настройки · Бинго";
const catalog =
  location.pathname === "/" || location.pathname === "/index.html";
if (catalog) document.title = "Мои бинго · Бинго";
const event = /^\/e\/[a-z0-9][a-z0-9-]{2,39}(?:\/(screen|results))?\/?$/.test(
  location.pathname,
);
const screen = event && /\/screen\/?$/.test(location.pathname);
const restricted =
  loginPage || catalog || admin || settings || users || profile || screen;
const header = ref<HTMLElement>();
const measureHeader = new ResizeObserver(([entry]) => {
  document.documentElement.style.setProperty(
    "--header-height",
    entry.target.getBoundingClientRect().height + "px",
  );
});
onMounted(() => measureHeader.observe(header.value!));
onUnmounted(() => measureHeader.disconnect());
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
const waiting = computed(
  () =>
    checking.value ||
    (loginPage && !!user.value) ||
    (catalog && !user.value && !error.value) ||
    (!!user.value?.moderator_for && !admin && !settings && !profile),
);
const showProgress = ref(false);
const inaccessible = ref(false);
const unavailable = computed(() => removed.value || inaccessible.value);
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
    inaccessible.value = false;
    error.value = "";
    document.title = data.value.labels.heading + " · Бинго";
  } catch (e) {
    inaccessible.value =
      e instanceof HttpError && [403, 404].includes(e.status);
    if (inaccessible.value) document.title = "Сессия недоступна · Бинго";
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
  if (account.moderator_for && !admin && !settings && !profile) {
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
  document.title = "Бинго";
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
    location.replace("/login");
  } catch (e) {
    error.value = (e as Error).message;
  }
}
if (restricted) {
  window.addEventListener("signed-out", () => {
    clear();
    if (catalog) location.replace("/login");
  });
  window.addEventListener("pageshow", (e) => {
    if (e.persisted) location.reload();
  });
  const delay = window.setTimeout(() => (showProgress.value = true), 600);
  onUnmounted(() => window.clearTimeout(delay));
  request<User>("/api/me")
    .then(signed)
    .catch((e) => {
      if (e.message !== "Войдите в учётную запись") error.value = e.message;
    })
    .finally(() => {
      window.clearTimeout(delay);
      showProgress.value = false;
      checking.value = false;
    });
} else if (event) {
  loadEvent();
  document.addEventListener("visibilitychange", async () => {
    const current = data.value;
    if (document.hidden || !current?.can_manage || removed.value) return;
    try {
      current.can_manage = (await request<Content>(api)).can_manage;
    } catch {
      current.can_manage = false;
    }
  });
}
</script>
<template>
  <ActionDialog />
  <main
    :class="{ fallback: unavailable, projector: screen && data && !removed }"
  >
    <header
      v-show="!waiting"
      ref="header"
      :class="{ pinned: data || (user && !screen) }"
    >
      <a
        class="brand"
        :href="event && !screen && !data?.can_manage ? '/join' : '/'"
        aria-label="На главную"
        @click="navigate"
      >
        <img src="/logo.png" alt="Международная гимназия Сколково" />
      </a>
      <a v-if="joinPage" href="/login">Организаторам</a>
      <nav v-if="user && !screen" class="account" @click="navigate">
        <div class="links">
          <a
            v-if="!user.moderator_for"
            href="/"
            :aria-current="catalog ? 'page' : undefined"
            >Мои бинго</a
          >
          <a
            href="/admin"
            :aria-current="settings ? 'location' : admin ? 'page' : undefined"
            >Управление</a
          >
          <a
            v-if="user.is_admin"
            href="/users"
            :aria-current="users ? 'page' : undefined"
            >Пользователи</a
          >
        </div>
        <div class="identity">
          <a
            href="/profile"
            title="Мой профиль"
            :aria-current="profile ? 'page' : undefined"
            >{{ user.display_name || user.login }}</a
          >
          <button class="small" @click="logout">Выйти</button>
        </div>
      </nav>
      <span
        v-if="data && !removed"
        class="connection"
        role="status"
        :class="{ connected: status === 'На связи' }"
        >{{ status }}</span
      >
      <a v-if="data && !removed && (data.can_manage || user)" href="/"
        >Мои бинго</a
      >
      <nav v-if="data && !removed">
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
    <p v-if="error && !unavailable" role="alert">
      {{ error }} <a v-if="event && !screen" href="/join">Ввести код сессии</a>
    </p>
    <section v-if="joinPage" class="participant">
      <h1>Бинго</h1>
      <Join />
    </section>
    <template v-else-if="waiting">
      <progress
        v-if="showProgress"
        class="opening"
        aria-label="Загрузка страницы"
      />
    </template>
    <Account v-else-if="restricted && !user" @signed="signed" />
    <Profile
      v-else-if="profile && user"
      :user="user"
      @updated="user = $event"
    />
    <Users v-else-if="users && user?.is_admin" :me="user" />
    <p v-else-if="users">Нужен доступ администратора</p>
    <Catalog v-else-if="catalog && !user?.moderator_for" />
    <Settings
      v-else-if="settings && user"
      :user="user"
      :template-code="settingsPath?.[1] ?? query.get('event')"
      :session-code="query.get('session')"
    />
    <Admin v-else-if="admin && user" :user="user" />
    <p v-else-if="!event">
      Страница не найдена. <a href="/">Открыть список бинго</a>
    </p>

    <p v-else-if="!data && !error">Загружаем бинго…</p>
    <SessionUnavailable
      v-else-if="unavailable"
      :screen="screen"
      :removed="removed"
    />
    <template v-else-if="data">
      <div
        v-if="!screen"
        v-show="view === 'Моё бинго'"
        :class="{ hiddenPlay: view !== 'Моё бинго' }"
      >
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
    </template>
  </main>
  <div v-if="data && !screen && !removed" class="player-base">
    <footer v-if="data.can_manage" class="line foot">
      <a :href="home + '/screen'">Ведущий</a
      ><a :href="'/admin?session=' + encodeURIComponent(code)">Модерация</a>
    </footer>
    <img alt="" class="city" src="/city.webp" />
  </div>
  <img
    v-else-if="!waiting && (!screen || !data || removed)"
    alt=""
    class="city"
    src="/city.webp"
  />
</template>

<style scoped>
.opening {
  position: fixed;
  inset: 0 0 auto;
  width: 100%;
  height: 4px;
  border: none;
  accent-color: var(--p);
}
.brand {
  display: flex;
  border-radius: 6px;
}
.fallback {
  display: flex;
  flex-direction: column;
  gap: clamp(24px, 4vh, 52px);
}
.fallback header {
  padding-block: 12px;
}
.fallback header img {
  width: 152px;
}
.projector {
  width: min(1480px, 94%);
}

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
.account a:hover,
.account a[aria-current] {
  text-decoration: underline;
  text-underline-offset: 4px;
}
.account a[aria-current] {
  color: #38146d;
  text-decoration-color: var(--p);
  text-decoration-thickness: 3px;
}
@media screen {
  .player-base {
    position: fixed;
    bottom: var(--bar-space, 0px);
    inset-inline: 0;
    background: white;
    z-index: 3;
  }
  .player-base .city {
    height: var(--city-height);
    margin: 0 auto;
    object-fit: contain;
    object-position: center bottom;
  }
  .player-base .foot {
    width: min(1120px, 94%);
    margin: auto;
    height: 38px;
    padding: 0;
  }

  .pinned {
    position: sticky;
    top: 0;
    z-index: 6;
    background: white;
    padding-block: 10px;
    box-shadow:
      0 -1px 0 white,
      0 6px 12px -12px #28174166;
  }
  .pinned img {
    width: 152px;
  }
  .pinned .identity a {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: min(28vw, 320px);
  }
}
@media screen and (max-width: 980px) {
  .pinned:has(.account) {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    row-gap: 8px;
  }
  .pinned .account {
    display: contents;
  }
  .pinned .identity {
    grid-area: 1/2;
    justify-content: flex-end;
    gap: 8px;
  }
  .pinned .identity a {
    max-width: 100%;
  }
  .pinned .links {
    grid-area: 2/1/3/3;
    gap: 8px 14px;
  }
  .pinned .links:empty {
    display: none;
  }
}
@media screen and (max-width: 740px) {
  .pinned {
    padding-block: 7px;
    gap: 6px 10px;
  }
  .pinned img {
    width: 104px;
  }
  .pinned .links {
    font-size: 14px;
    gap: 6px 12px;
  }
  .pinned .identity {
    font-size: 14px;
  }
  .pinned .identity button {
    padding: 9px;
  }
  .pinned .connection,
  .pinned > a {
    font-size: 13px;
  }
  .pinned nav:not(.account) {
    flex: 1 0 auto;
    justify-content: center;
  }
  .pinned nav:not(.account) button {
    flex: 1;
    min-height: 38px;
  }
}
@media screen and (max-height: 480px) {
  .pinned {
    position: static;
  }
}
</style>
