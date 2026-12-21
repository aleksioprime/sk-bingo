<script setup lang="ts">
import { ref } from "vue";
import { request, type User } from "./common";
defineProps<{ me: User }>();
const users = ref<User[]>([]),
  editing = ref<User>(),
  busy = ref(false),
  error = ref(""),
  notice = ref(""),
  password = ref("");
function edit(user?: User) {
  editing.value = user
    ? { ...user }
    : {
        id: 0,
        login: "",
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
        is_admin: row.is_admin,
      };
      if (row.id)
        await request("/api/users/" + row.id, {
          ...auth,
          is_active: row.is_active,
        });
      else await request("/api/users", { ...auth, login: row.login });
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
      <label
        >Логин<input
          required
          v-model.trim="editing.login"
          :disabled="!!editing.id"
          autocapitalize="none"
          autocomplete="off"
          pattern="[a-zA-Z0-9._\-]{3,40}"
          title="От 3 до 40 знаков. Латинские буквы, цифры, точка, дефис или подчёркивание"
      /></label>
      <label
        >{{ editing.id ? "Новый пароль" : "Пароль"
        }}<input
          type="password"
          v-model="password"
          :required="!editing.id"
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
      <p v-if="!editing.moderator_for">
        <label
          ><input type="checkbox" v-model="editing.is_admin" />
          Администратор</label
        >
      </p>
      <p v-if="editing.id">
        <label
          ><input type="checkbox" v-model="editing.is_active" /> Вход
          разрешён</label
        >
      </p>
      <div class="line">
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
      <strong>{{ user.login }}</strong> {{ user.id === me.id ? "· Вы" : "" }}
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
