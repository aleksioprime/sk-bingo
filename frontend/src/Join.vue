<script setup lang="ts">
import { ref } from "vue";
import { request } from "./common";
const digits = ref(""),
  error = ref(""),
  busy = ref(false);
function edit(event: Event) {
  const field = event.target as HTMLInputElement;
  digits.value = field.value.replace(/\D/g, "").slice(0, 6);
  field.value = digits.value;
  error.value = "";
}
async function join() {
  if (busy.value || digits.value.length !== 6) return;
  busy.value = true;
  error.value = "";
  try {
    const result = await request<{ code: string }>("/api/join", {
      join_code: digits.value,
    });
    location.assign("/e/" + encodeURIComponent(result.code));
  } catch (e) {
    error.value = (e as Error).message;
    busy.value = false;
  }
}
</script>
<template>
  <form class="box join" @submit.prevent="join">
    <h2>Участникам</h2>
    <p>
      Введите 6 цифр с экрана ведущего или отсканируйте QR-код камерой телефона.
    </p>
    <label for="join-code">Код бинго</label>
    <input
      id="join-code"
      :value="digits"
      @input="edit"
      type="text"
      inputmode="numeric"
      autocomplete="off"
      enterkeyhint="go"
      pattern="[0-9]{6}"
      placeholder="000000"
      :readonly="busy"
      required
    />
    <p v-if="error" role="alert">{{ error }}</p>
    <button class="primary" :disabled="busy || digits.length !== 6">
      {{ busy ? "Открываем…" : "Присоединиться" }}
    </button>
  </form>
</template>
<style scoped>
.join {
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  overflow: hidden;
  background: var(--p);
  color: white;
  margin: 0;
}
.join::before {
  content: "";
  position: absolute;
  right: -84px;
  top: -84px;
  width: 168px;
  height: 168px;
  border-radius: 50%;
  background: repeating-radial-gradient(
    circle,
    #e2fb60 0 7px,
    transparent 7px 15px,
    #b491fa 15px 22px,
    transparent 22px 30px
  );
  pointer-events: none;
}
.join h2 {
  font-size: clamp(26px, 3.3vw, 38px);
  color: white;
  margin: 0 0 8px;
  position: relative;
}
.join p {
  max-width: 380px;
  margin: 6px 0 22px;
}
.join label {
  font-weight: bold;
}
.join input {
  font-size: clamp(30px, 5vw, 46px);
  font-weight: bold;
  letter-spacing: 0.18em;
  text-indent: 0.18em;
  font-variant-numeric: tabular-nums;
  color: #341562;
  text-align: center;
  padding: 12px 0;
  border: none;
  margin: 8px 0 18px;
}
.join input::placeholder {
  color: #aca0c2;
}
.join input:focus-visible,
.join button:focus-visible {
  outline: 3px solid #e2fb60;
  outline-offset: 3px;
}
.join button {
  background: #e2fb60;
  color: #371168;
  font-size: 18px;
}
.join button:disabled {
  opacity: 0.78;
  cursor: default;
}
.join button:not(:disabled):hover {
  background: #f0ff9d;
}
.join p[role="alert"] {
  margin: 0 0 14px;
  color: #fff4ba;
  font-weight: bold;
}
@media (max-width: 520px) {
  .join::before {
    transform: scale(0.75);
  }
  .join p {
    margin: 2px 0 14px;
  }
}
</style>
