<script setup lang="ts">
import { ref } from "vue";
import { request, type Content } from "./common";
import { download } from "./download";
import example from "./event-template.json";

const props = defineProps<{
  code: string;
  canReplace: boolean;
}>();
const emit = defineEmits<{ import: [data: Content, replace: boolean] }>();
const source = ref(""),
  error = ref(""),
  message = ref(""),
  busy = ref(false);
const promptText = `Подготовь одно мероприятие для СК Бинго по моему описанию. Верни только валидный JSON в UTF-8 по образцу ниже. Не добавляй комментарии и пояснения. Сохрани имена полей и version 1. Замени все тексты и заголовки под тему. Не включай личные данные.

Правила:
- В rounds от 1 до 20 раундов, в каждом минимум один вопрос, всего до 200 вопросов. Личные раунды помечай bonus: true. Нужен хотя бы один основной раунд с bonus: false.
- title — название раунда, theme — заголовок его раздела на карточке, empty — текст при отсутствии примера, hint — вопрос для обсуждения. priority равен "first" для приоритета первых ответов или "last" для последних.
- options раунда содержит от 2 до 20 разных вариантов. Вопрос может задать собственный список options вместо общего. short — краткая подпись на поле, text — полный вопрос. В stories для каждого варианта дай одну реплику от первого лица в том же порядке, максимум 160 знаков. Пустая строка пропускает вариант при подборе примера. Для исключения ответа из процентов в exclude укажи его точный текст, иначе пропусти это поле.
- reflection — вопрос для личной заметки, stem — начало общей фразы, seeds — от 1 до 50 разных продолжений по 2–44 знака, только кириллица, пробелы и дефис.
- Вопросы, подсказки, reflection и вводные инструкции до 500 знаков. Заголовки и остальные подписи до 120 знаков. Для карточки используй короткие заголовки.

Образец:
${JSON.stringify(example, null, 2)}

Мероприятие, аудитория, темы и количество вопросов: `;
async function copyPrompt() {
  try {
    await navigator.clipboard.writeText(promptText);
    message.value =
      "Промпт с примером скопирован. Добавьте своё описание в конце.";
  } catch {
    message.value = "Выделите и скопируйте промпт ниже вручную.";
  }
}
async function fileChosen(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  input.value = "";
  busy.value = true;
  error.value = "";
  source.value = "";
  try {
    if (file.size > 5 * 1024 * 1024) {
      error.value = "Файл больше 5 МБ.";
      return;
    }
    source.value = new TextDecoder("utf-8", { fatal: true }).decode(
      await file.arrayBuffer(),
    );
    if (!source.value.trim()) error.value = "Файл пуст.";
  } catch {
    error.value = "Не удалось прочитать файл. Сохраните его в UTF-8.";
  } finally {
    busy.value = false;
  }
}
async function preview(replace: boolean) {
  if (!source.value.trim() || busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    const clean = await request<Omit<Content, "revision" | "state">>(
      "/api/admin/json/preview",
      source.value,
    );
    const current = replace
      ? await request<Content>("/api/admin/" + props.code + "/content")
      : { revision: 1, state: "open" };
    emit(
      "import",
      { ...clean, revision: current.revision, state: current.state },
      replace,
    );
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <details class="box exchange">
    <summary>Импорт JSON и шаблон для ChatGPT</summary>
    <p>
      Подготовьте описание в ChatGPT и вставьте полученный JSON или выберите
      файл. Сначала откроется редактор с примером карточки. Изменения попадут в
      базу только после сохранения.
    </p>
    <fieldset :disabled="busy">
      <div class="chips">
        <button @click="copyPrompt">Скопировать промпт для ChatGPT</button>
        <button @click="download('bingo-template.json', example)">
          Скачать шаблон JSON
        </button>
      </div>
      <p role="status" class="status">{{ message }}</p>
      <details>
        <summary>Посмотреть промпт с примером</summary>
        <textarea
          aria-label="Промпт для ChatGPT"
          readonly
          :value="promptText"
          rows="8"
          @focus="($event.target as HTMLTextAreaElement).select()"
        />
      </details>
      <label
        >Файл JSON · UTF-8, до 5 МБ<input
          type="file"
          accept=".json,application/json"
          @change="fileChosen"
      /></label>
      <label
        >Или вставьте JSON<textarea
          rows="7"
          spellcheck="false"
          v-model="source"
          placeholder='{"version": 1, …}'
          @input="error = ''"
        />
      </label>
      <p v-if="error" role="alert" class="warn">{{ error }}</p>
      <div class="chips">
        <button
          class="primary"
          :disabled="!source.trim()"
          @click="preview(false)"
        >
          Проверить и открыть как новое
        </button>
        <button
          v-if="canReplace"
          :disabled="!source.trim()"
          @click="preview(true)"
        >
          Открыть для замены «{{ code }}»
        </button>
      </div>
      <p class="muted">
        Замена шаблона не меняет ранее запущенные сессии. Перед сохранением
        проверьте готовые фразы для облака, они показываются без модерации.
      </p>
    </fieldset>
  </details>
</template>
<style scoped>
.exchange {
  padding-block: 18px;
}
.exchange > summary {
  padding: 4px 0;
}
.exchange > p {
  margin: 16px 0;
}
.chips {
  gap: 12px;
}
@media (max-width: 520px) {
  .chips button {
    width: 100%;
  }
}

summary {
  font-weight: bold;
  cursor: pointer;
  color: var(--p);
}
label,
details details {
  display: block;
  margin-top: 16px;
}
textarea {
  font: 14px/1.45 monospace;
  white-space: pre;
  overflow: auto;
  resize: vertical;
}
.warn {
  white-space: pre-wrap;
}
</style>
