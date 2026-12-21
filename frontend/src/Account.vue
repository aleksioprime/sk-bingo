<script setup lang="ts">
import { ref } from "vue";
import { request, type User } from "./common";
import Join from "./Join.vue";
const props = defineProps<{ profile?: boolean; user?: User; join?: boolean }>();
const emit = defineEmits<{ signed: [user: User] }>();
const login = ref(props.user?.login ?? ""),
  name = ref(props.user?.display_name ?? ""),
  password = ref(""),
  previous = ref(""),
  error = ref(""),
  busy = ref(false);
async function submit() {
  busy.value = true;
  error.value = "";
  try {
    if (props.profile) {
      await request("/api/password", {
        previous: previous.value,
        login: props.user?.is_admin ? login.value : undefined,
        display_name: name.value,
        password: password.value,
      });
      location.replace("/login?changed");
    } else {
      const user = await request<User>("/api/login", {
        login: login.value,
        password: password.value,
      });
      emit("signed", user);
    }
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
    password.value = "";
    previous.value = "";
  }
}
const changed = new URLSearchParams(location.search).has("changed");
</script>
<template>
  <h1 v-if="join" class="brand">СК Бинго</h1>
  <section :class="{ both: join }">
    <Join v-if="join" />
    <div v-else>
      <div class="over">СК Бинго</div>
      <h1>{{ profile ? "Смена пароля" : "Вход для организаторов" }}</h1>
      <p v-if="profile">
        После смены пароля войдите заново на всех устройствах.
      </p>
      <p v-else>
        Участвуете в бинго?
        <a href="/join">Введите код с экрана ведущего</a> или отсканируйте
        QR-код.
      </p>
    </div>
    <form class="box" @submit.prevent="submit">
      <h2 v-if="join">Организаторам</h2>
      <p v-if="changed && !profile" role="status">
        Пароль изменён. Войдите с новым паролем.
      </p>
      <template v-if="profile">
        <label
          >Имя и фамилия<input
            v-model.trim="name"
            maxlength="100"
            autocomplete="name"
        /></label>
        <label
          >Логин<input
            v-model.trim="login"
            :readonly="!user?.is_admin"
            autocomplete="username"
            required
            maxlength="40"
            autocapitalize="none"
        /></label>
      </template>
      <label v-if="profile"
        >Текущий пароль<input
          required
          type="password"
          autocomplete="current-password"
          maxlength="256"
          v-model="previous"
      /></label>
      <label v-else
        >Логин<input
          required
          name="login"
          autocapitalize="none"
          autocomplete="username"
          maxlength="40"
          v-model.trim="login"
      /></label>
      <label
        >{{ profile ? "Новый пароль" : "Пароль"
        }}<input
          required
          type="password"
          :autocomplete="profile ? 'new-password' : 'current-password'"
          :minlength="profile ? 12 : 1"
          maxlength="256"
          v-model="password"
      /></label>
      <p v-if="profile">Не менее 12 символов</p>
      <p v-if="error" role="alert" class="warn">{{ error }}</p>
      <button class="primary" :disabled="busy">
        {{ profile ? "Сменить пароль" : "Войти" }}
      </button>
    </form>
  </section>
</template>
<style scoped>
.brand {
  max-width: 980px;
  margin: clamp(20px, 4vw, 48px) auto 22px;
  color: #281741;
}
section.both {
  gap: 20px;
  align-items: stretch;
  margin-top: 0;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.both h2 {
  font-size: clamp(26px, 3.3vw, 38px);
  margin: 0 0 24px;
}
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
  .brand {
    max-width: 480px;
    margin-bottom: 16px;
  }
  .both h2 {
    margin-bottom: 16px;
  }
  section,
  section.both {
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
