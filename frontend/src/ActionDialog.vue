<script setup lang="ts">
import { ref, watch } from "vue";
import { question } from "./dialog";
import ChoiceSelect from "./ChoiceSelect.vue";
const modal = ref<HTMLDialogElement>();
const owner = ref("");
watch(
  question,
  (value) => {
    if (!value) return;
    owner.value = "";
    modal.value!.showModal();
  },
  { flush: "post" },
);
function finish() {
  const q = question.value;
  if (!q) return;
  question.value = null;
  q.resolve(
    modal.value?.returnValue === "accept"
      ? q.owners
        ? owner.value
        : "ok"
      : null,
  );
}
function backdrop(e: MouseEvent) {
  if (e.target !== modal.value) return;
  const r = modal.value.getBoundingClientRect();
  if (
    e.clientX < r.left ||
    e.clientX > r.right ||
    e.clientY < r.top ||
    e.clientY > r.bottom
  )
    modal.value.close("cancel");
}
</script>
<template>
  <dialog
    ref="modal"
    aria-labelledby="question-title"
    aria-describedby="question-text"
    @close="finish"
    @click="backdrop"
    @keydown.stop
    @cancel.prevent="modal?.close('cancel')"
  >
    <form v-if="question" method="dialog">
      <h3 id="question-title">{{ question.title }}</h3>
      <p id="question-text">{{ question.details }}</p>
      <template v-if="question.owners">
        <b>Новый владелец</b>
        <ChoiceSelect
          v-model="owner"
          label="Новый владелец"
          :options="question.owners"
        />
      </template>
      <div class="actions-row">
        <button autofocus type="submit" value="cancel">Отмена</button>
        <button
          class="primary"
          :class="{ danger: question.danger }"
          value="accept"
          :disabled="!!question.owners && !owner"
        >
          {{ question.action }}
        </button>
      </div>
    </form>
  </dialog>
</template>
<style scoped>
dialog {
  border: none;
  border-radius: 22px;
  width: min(480px, 92vw);
  max-width: 92vw;
  padding: clamp(20px, 4vw, 32px);
  color: inherit;
  overflow-wrap: anywhere;
  box-shadow: 0 12px 64px #28174133;
}
dialog::backdrop {
  background: #28174199;
}
h3 {
  margin: 0;
  line-height: 1.15;
}
p {
  margin: 14px 0 22px;
  white-space: pre-line;
}
form :deep(.choice) {
  margin-top: 8px;
}
.actions-row {
  margin-top: 24px;
  justify-content: flex-end;
}
.danger {
  --c: #a61940;
}
@media (max-width: 440px) {
  button {
    width: 100%;
  }
}
</style>
