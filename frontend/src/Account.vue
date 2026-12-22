<script setup lang="ts">
import { ref } from "vue";
import { request, type User } from "./common";

const emit = defineEmits<{ signed: [user: User] }>();
const login = ref(""),
  password = ref(""),
  error = ref(""),
  busy = ref(false);
async function submit() {
  busy.value = true;
  error.value = "";
  try {
    const user = await request<User>("/api/login", {
      login: login.value,
      password: password.value,
    });
    emit("signed", user);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
    password.value = "";
  }
}
const changed = new URLSearchParams(location.search).has("changed");
</script>
<template>
  <section>
    <div>
      <div class="over">Бинго</div>
      <h1>Вход для организаторов</h1>
      <p>
        Участвуете в бинго?
        <a href="/join">Введите код с экрана ведущего</a> или отсканируйте
        QR-код.
      </p>
    </div>
    <form class="box" @submit.prevent="submit">
      <p v-if="changed" role="status">
        Пароль изменён. Войдите с новым паролем.
      </p>
      <label
        >Логин<input
          required
          name="login"
          autocapitalize="none"
          autocomplete="username"
          maxlength="40"
          v-model.trim="login"
      /></label>
      <label
        >Пароль<input
          required
          type="password"
          autocomplete="current-password"
          maxlength="256"
          v-model="password"
      /></label>

      <p v-if="error" role="alert" class="warn">{{ error }}</p>
      <button class="primary" :disabled="busy">Войти</button>
    </form>
  </section>
</template>
<style scoped>
section {
  display: grid;
  grid-template-columns: 1fr 0.9fr;
  gap: 7%;
  align-items: center;
  margin: clamp(28px, 6vw, 80px) auto;
  max-width: 980px;
}
h1 {
  font-size: clamp(33px, 4.7vw, 58px);
  overflow-wrap: anywhere;
}
section > div p {
  max-width: 440px;
  font-size: 18px;
  margin-top: 22px;
}
form {
  margin: 0;
}
label {
  display: block;
  font-weight: bold;
}
input {
  font-weight: normal;
  margin-bottom: 18px;
}
button {
  width: 100%;
  margin-top: 5px;
}
@media (max-width: 780px) {
  section {
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    max-width: 480px;
  }
  section > div p {
    font-size: 16px;
    margin-top: 10px;
  }
}
</style>
