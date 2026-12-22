<script setup lang="ts">
import { computed, ref } from "vue";
import { request, type User } from "./common";
const props = defineProps<{ user: User }>();
const emit = defineEmits<{ updated: [user: User] }>();
const name = ref(props.user.display_name),
  login = ref(props.user.login),
  confirmation = ref("");
const current = ref(""),
  password = ref(""),
  repeat = ref("");
const saving = ref(false),
  changing = ref(false),
  saved = ref(false);
const detailsError = ref(""),
  passwordError = ref("");
const role = computed(() =>
  props.user.is_admin
    ? "Администратор"
    : props.user.moderator_for
      ? "Модератор"
      : "Организатор",
);
const initials = computed(() =>
  (props.user.display_name || props.user.login)
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => Array.from(s)[0])
    .join("")
    .toUpperCase(),
);
const loginChanged = computed(
  () =>
    props.user.is_admin &&
    login.value.trim().toLowerCase() !== props.user.login,
);
const dirty = computed(
  () => loginChanged.value || name.value.trim() !== props.user.display_name,
);
async function save() {
  if (!dirty.value || saving.value) return;
  saving.value = true;
  detailsError.value = "";
  saved.value = false;
  try {
    const result = await request<User>("/api/profile", {
      display_name:
        name.value.trim() !== props.user.display_name
          ? name.value.trim()
          : undefined,
      login: loginChanged.value ? login.value.trim() : undefined,
      previous: loginChanged.value ? confirmation.value : undefined,
    });
    name.value = result.display_name;
    login.value = result.login;
    emit("updated", result);
    saved.value = true;
  } catch (e) {
    detailsError.value = (e as Error).message;
  } finally {
    confirmation.value = "";
    saving.value = false;
  }
}
async function change() {
  if (changing.value) return;
  if (password.value !== repeat.value) {
    passwordError.value = "Новые пароли не совпадают.";
    return;
  }
  changing.value = true;
  passwordError.value = "";
  try {
    await request("/api/password", {
      previous: current.value,
      password: password.value,
    });
    location.replace("/login?changed");
  } catch (e) {
    passwordError.value = (e as Error).message;
    current.value = "";
    changing.value = false;
  }
}
</script>
<template>
  <section class="profile">
    <h1>Мой профиль</h1>
    <div class="summary">
      <span class="avatar" aria-hidden="true">{{ initials }}</span>
      <div>
        <b>{{ user.display_name || user.login }}</b><span
          v-if="user.display_name"
          >{{ user.login }}</span
        >
      </div>
      <strong>{{ role }}</strong>
    </div>
    <div class="panels">
      <form
        class="box"
        @submit.prevent="save"
        @input="
          saved = false;
          detailsError = '';
        "
      >
        <h2>Личные данные</h2>
        <fieldset :disabled="saving || changing">
          <label
            >Имя и фамилия<input
              v-model="name"
              autocomplete="name"
              maxlength="100"
          /></label>
          <label
            >Логин<input
              v-model="login"
              :readonly="!user.is_admin"
              required
              maxlength="40"
              autocapitalize="none"
              autocomplete="username"
              @input="confirmation = ''"
          /></label>
          <p class="muted" v-if="!user.is_admin">
            Для смены логина обратитесь к администратору.
          </p>
          <template v-else-if="loginChanged">
            <label
              >Пароль для подтверждения логина<input
                type="password"
                v-model="confirmation"
                autocomplete="current-password"
                maxlength="256"
                required
            /></label>
            <p class="muted">
              После изменения логина на других устройствах потребуется войти
              заново.
            </p>
          </template>
        </fieldset>
        <p class="status" role="status">
          {{ saved && !dirty ? "Данные сохранены" : "" }}
        </p>
        <p v-if="detailsError" role="alert" class="warn">{{ detailsError }}</p>
        <button class="primary" :disabled="!dirty || saving || changing">
          {{ saving ? "Сохраняем…" : "Сохранить" }}
        </button>
      </form>
      <form class="box" @submit.prevent="change" @input="passwordError = ''">
        <h2>Смена пароля</h2>
        <fieldset :disabled="changing || saving">
          <input type="hidden" autocomplete="username" :value="user.login" />
          <label
            >Текущий пароль<input
              type="password"
              required
              autocomplete="current-password"
              v-model="current"
              maxlength="256"
          /></label>
          <label
            >Новый пароль<input
              type="password"
              required
              autocomplete="new-password"
              v-model="password"
              minlength="12"
              maxlength="256"
              placeholder="Не менее 12 символов"
          /></label>
          <label
            >Повторите новый пароль<input
              type="password"
              required
              autocomplete="new-password"
              v-model="repeat"
              minlength="12"
              maxlength="256"
          /></label>
        </fieldset>
        <p class="muted password-hint" aria-live="polite">
          <span :class="{ inactive: dirty }"
            >После смены пароля войдите заново на всех устройствах.</span
          >
          <span :class="{ inactive: !dirty }"
            >Сначала сохраните личные данные или верните прежние значения.</span
          >
        </p>
        <p v-if="passwordError" role="alert" class="warn">
          {{ passwordError }}
        </p>
        <button
          class="primary"
          :disabled="
            dirty || saving || changing || !current || !password || !repeat
          "
        >
          {{ changing ? "Сохраняем…" : "Сменить пароль" }}
        </button>
      </form>
    </div>
  </section>
</template>
<style scoped>
.profile {
  max-width: 980px;
  margin: clamp(20px, 4vw, 48px) auto;
}
h1 {
  font-size: clamp(34px, 4vw, 52px);
  color: inherit;
  margin: 0 0 22px;
}
.summary {
  display: flex;
  align-items: center;
  gap: 12px 18px;
  flex-wrap: wrap;
  background: var(--p);
  color: white;
  border-radius: 22px;
  padding: 24px;
}
.avatar {
  display: grid;
  place-items: center;
  flex: none;
  width: 62px;
  height: 62px;
  border-radius: 50%;
  background: #e2fb60;
  color: #371168;
  font-size: 23px;
  font-weight: bold;
}
.summary div {
  flex: 1 1 200px;
  min-width: 0;
  overflow-wrap: anywhere;
}
.summary b {
  display: block;
  font-size: clamp(20px, 2.4vw, 27px);
}
.summary div span {
  display: block;
  margin-top: 3px;
  color: #efe9ff;
}
strong {
  background: #ffffff24;
  padding: 7px 14px;
  border-radius: 18px;
  font-size: 15px;
}
.panels {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  margin-top: 20px;
}
form.box {
  margin: 0;
  display: flex;
  flex-direction: column;
  padding: clamp(18px, 2.4vw, 28px);
}
h2 {
  font-size: 26px;
  margin: 0 0 22px;
}
label {
  display: block;
  font-weight: bold;
}
label + label {
  margin-top: 9px;
}
input {
  font-weight: normal;
}
input:read-only {
  background: #f8f6fc;
  color: #625775;
  border-color: #cfc5e4;
}
button {
  margin-top: auto;
  align-self: start;
}
.status {
  min-height: 1lh;
}
.password-hint {
  display: grid;
}
.password-hint span {
  grid-area: 1 / 1;
}
.password-hint .inactive {
  visibility: hidden;
}
form > p:last-of-type {
  margin: 4px 0 20px;
}
fieldset {
  padding-bottom: 8px;
}
@media (max-width: 740px) {
  .panels {
    grid-template-columns: 1fr;
    gap: 14px;
    margin-top: 14px;
  }
  .summary {
    padding: 18px;
    gap: 12px;
  }
  .avatar {
    width: 46px;
    height: 46px;
    font-size: 19px;
  }
  .summary div {
    flex-basis: 160px;
    font-size: 14px;
  }
  button {
    width: 100%;
  }
}
</style>
