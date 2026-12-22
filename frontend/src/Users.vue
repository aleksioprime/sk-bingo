<script setup lang="ts">
import { ref } from "vue";
import { request, type User } from "./common";
defineProps<{ me: User }>();
const users = ref<User[]>([]),
  editing = ref<User>(),
  busy = ref(false),
  error = ref(""),
  notice = ref(""),
  password = ref(""),
  convert = ref(false);
function edit(user?: User) {
  convert.value = false;
  editing.value = user
    ? { ...user }
    : {
        id: 0,
        login: "",
        display_name: "",
        is_active: true,
        is_admin: false,
        moderator_for: null,
      };
  password.value = "";
  error.value = notice.value = "";
  window.scrollTo(0, 0);
}
async function load(save = false) {
  if (busy.value) return;
  const row = editing.value;
  busy.value = true;
  error.value = "";
  try {
    if (save && row) {
      const auth = {
        password: password.value || undefined,
        login: row.login,
        display_name: row.display_name,
        is_admin: row.is_admin,
      };
      if (row.id)
        await request("/api/users/" + row.id, {
          ...auth,
          is_active: row.is_active,
          make_organizer: convert.value,
        });
      else await request("/api/users", auth);
      notice.value =
        (row.id ? "Изменения сохранены · " : "Пользователь создан · ") +
        row.login;
      editing.value = undefined;
      password.value = "";
    }
    users.value = await request<User[]>("/api/users");
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
load();
</script>
<template>
  <div class="line intro">
    <h2>Пользователи</h2>
    <button class="primary" :disabled="busy" @click="edit()">
      Добавить пользователя
    </button>
  </div>
  <form v-if="editing" class="box" @submit.prevent="load(true)">
    <fieldset :disabled="busy">
      <h3>{{ editing.id ? "Изменить пользователя" : "Новый пользователь" }}</h3>
      <div class="identity-fields">
        <label
          >Логин<input
            required
            v-model.trim="editing.login"
            maxlength="40"
            minlength="3"
            autocapitalize="none"
            autocomplete="off"
            title="Укажите почту или логин от 3 до 40 знаков"
        /></label>
        <label
          >Имя и фамилия<input
            v-model.trim="editing.display_name"
            maxlength="100"
            autocomplete="off"
        /></label>
      </div>
      <label v-if="editing.moderator_for"
        ><input type="checkbox" v-model="convert" /> Перевести модератора в
        организаторы с новым паролем</label
      >
      <label
        >{{ editing.id ? "Новый пароль" : "Пароль"
        }}<input
          type="password"
          v-model="password"
          :required="!editing.id || convert"
          minlength="12"
          maxlength="256"
          autocomplete="new-password"
      /></label>
      <small
        >Не менее 12 символов.
        {{
          editing.id
            ? "Оставьте поле пустым, чтобы сохранить прежний пароль. Сохранение завершит активные сеансы пользователя."
            : ""
        }}</small
      >
      <div class="actions-row permissions">
        <template v-if="!editing.moderator_for">
          <label
            ><input type="checkbox" v-model="editing.is_admin" />
            Администратор</label
          >
        </template>
        <template v-if="editing.id">
          <label
            ><input type="checkbox" v-model="editing.is_active" /> Вход
            разрешён</label
          >
        </template>
      </div>
      <div class="actions-row">
        <button class="primary">
          {{ editing.id ? "Сохранить" : "Создать пользователя" }}
        </button>
        <button
          type="button"
          @click="
            editing = undefined;
            password = error = '';
          "
        >
          Отмена
        </button>
      </div>
    </fieldset>
  </form>
  <p v-if="notice" role="status">{{ notice }}</p>
  <p v-if="error" role="alert" class="warn">{{ error }}</p>
  <div v-for="user in users" :key="user.id" class="box line">
    <div>
      <strong>{{ user.display_name || user.login }}</strong><span
        v-if="user.display_name"
      >
        · {{ user.login }}</span
      >
      {{ user.id === me.id ? "· Вы" : "" }}
      <p>
        {{
          user.is_admin
            ? "Администратор"
            : user.moderator_for
              ? "Модератор"
              : "Организатор"
        }}
        {{ user.is_active ? "" : "· Вход отключён" }}
      </p>
    </div>
    <a v-if="user.id === me.id" href="/profile">Сменить пароль</a>
    <button v-else :disabled="busy" @click="edit(user)">Изменить</button>
  </div>
</template>
<style scoped>
.identity-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
  gap: 16px;
}
fieldset > h3 {
  margin: 0 0 20px;
}
fieldset label {
  display: block;
  font-weight: bold;
}
fieldset label:has(input[type="checkbox"]) {
  display: flex;
  font-weight: normal;
}
fieldset > label {
  margin-top: 16px;
}
fieldset input:not([type="checkbox"]) {
  display: block;
  margin: 7px 0 0;
  font-weight: normal;
}
fieldset small {
  display: block;
  margin-top: 8px;
}
.permissions {
  margin: 16px 0 20px;
  gap: 8px 24px;
}
.box.line p {
  margin: 6px 0 0;
}
</style>
