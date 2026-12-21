<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from "vue";
import MoveControls from "./MoveControls.vue";
import {
  blankEvent,
  insertRound,
  changeRound,
  insertQuestion,
  changeQuestion,
  setCustom,
  changeOption,
  type OptionAction,
} from "./structure";
import { startOf, colors, num, options, request, type Content } from "./common";
import { cardPNG } from "./portrait";

const props = defineProps<{
  code: string;
  hasVotes: boolean;
  imported?: Content;
}>();
const emit = defineEmits<{ close: []; saved: [code: string] }>();
const data = ref<Content>();
const initial = ref(""),
  error = ref(""),
  busy = ref(false);
const j = ref(0),
  k = ref(0),
  v = ref(0);
const listed = ref(true);
const copy = ref(props.hasVotes || !props.code),
  newCode = ref("");
const index = computed(() => startOf(data.value!, j.value) + k.value);
const round = computed(() => data.value!.R[j.value]);
const opts = computed(() => options(round.value, k.value));
const dirty = computed(
  () => data.value && JSON.stringify(data.value) !== initial.value,
);
const labelFields = {
  heading: "Название бинго",
  occasion: "Мероприятие и период",
  subtitle: "Подзаголовок",
  instructions: "Подсказка на поле",
  screen: "Вводный вопрос ведущего",
};
const cardFields = {
  period: "Полугодие и год",
  cardTitle: "Заголовок карточки",
  cardSubtitle: "Подзаголовок карточки",
  fallbackTitle: "Заголовок без фразы",
  fallbackText: "Текст без фразы",
};
const custom = computed({
  get: () => !!round.value.custom[k.value],
  set: (yes: boolean) => {
    if (
      yes ||
      confirm(
        "Вернуть общие варианты? Тексты карточки сохранятся только для совпадающих ответов.",
      )
    ) {
      setCustom(data.value!, j.value, k.value, yes);
      v.value = 0;
    } else checkbox.value++;
  },
});
const checkbox = ref(0);
function roundAction(to: number | null) {
  const d = data.value!;
  if (
    to === null &&
    !confirm("Удалить раунд со всеми вопросами и текстами карточек?")
  )
    return;
  changeRound(d, j.value, to);
  selectRound(to ?? Math.min(j.value, d.R.length - 1));
}
function questionAction(to: number | null) {
  if (
    to === null &&
    !confirm("Удалить вопрос вместе с вариантами и текстами карточки?")
  )
    return;
  changeQuestion(data.value!, j.value, k.value, to);
  k.value = to ?? Math.min(k.value, round.value.q.length - 1);
  v.value = 0;
}
function optionAction(local: number | null, m: number, action: OptionAction) {
  if (
    action === "remove" &&
    !confirm(
      local === null
        ? "Удалить вариант и связанные тексты карточек во всех вопросах с общими вариантами?"
        : "Удалить вариант и его текст для карточки?",
    )
  )
    return;
  changeOption(data.value!, j.value, local, m, action);
  v.value = 0;
}
const showPhrase = ref(true);
const logo = new Image(),
  city = new Image(),
  preview = ref("");
logo.src = "/logo.png";
city.src = "/city.webp";
const ready = ref(false);
Promise.all([logo.decode(), city.decode()])
  .then(() => (ready.value = true))
  .catch(() => (error.value = "Проверьте загрузку изображений карточки."));
const sample = computed(
  () =>
    data.value?.themes.map((_, l) => {
      const d = data.value!;
      const selected = l === j.value;
      const story =
        d.stories[selected ? index.value : startOf(d, l)][
          selected ? v.value : d.R[l].bonus ? 1 : 0
        ];
      return { t: story || d.empty[l] };
    }) || [],
);
let timer: number;
watch(
  [ready, data, j, k, v, showPhrase],
  () => {
    clearTimeout(timer);
    timer = window.setTimeout(() => {
      if (ready.value && data.value)
        preview.value = cardPNG(
          data.value,
          sample.value,
          {
            tag: showPhrase.value ? data.value.seeds[0] || "" : "",
            hideBonus: false,
          },
          logo,
          city,
        );
    }, 180);
  },
  { deep: true },
);
function unload(e: BeforeUnloadEvent) {
  if (dirty.value) {
    e.preventDefault();
    e.returnValue = true;
  }
}
window.addEventListener("beforeunload", unload);
onUnmounted(() => {
  clearTimeout(timer);
  window.removeEventListener("beforeunload", unload);
});
function close() {
  if (!dirty.value || confirm("Выйти без сохранения изменений?")) emit("close");
}
function selectRound(l: number) {
  j.value = l;
  k.value = 0;
  v.value = data.value?.R[l]?.bonus ? 1 : 0;
}
function validate(d: Content) {
  if (d.R.every((r) => r.bonus)) return "Оставьте хотя бы один основной раунд.";
  for (const [l, r] of d.R.entries()) {
    if (
      !r.title.trim() ||
      !d.themes[l].trim() ||
      !d.empty[l].trim() ||
      !d.hints[l].trim()
    )
      return "Заполните все поля раунда " + num(l);
    if (r.opts.some((x) => !x.trim()) || !unique(r.opts))
      return "Проверьте общие варианты раунда " + num(l);
    for (const [m, q] of r.q.entries()) {
      const i = startOf(d, l) + m;
      if (!q.trim() || !d.short[i].trim())
        return "Заполните вопрос " + num(i) + " и его название";
      if (options(r, m).some((x) => !x.trim()) || !unique(options(r, m)))
        return "Нужны разные непустые варианты для вопроса " + num(i);
    }
  }
  if (
    !d.stem.trim() ||
    !d.reflection.trim() ||
    Object.values(d.labels).some((x) => !x.trim())
  )
    return "Заполните все поля в разделе «Оформление и финал»";
  if (
    d.seeds.some((t) => !/^[а-яё][а-яё –-]{1,43}$/iu.test(t.trim())) ||
    !unique(d.seeds)
  )
    return "Проверьте фразы для облака. Нужны разные фразы из 2–44 знаков кириллицей.";
  return "";
}
function unique(a: string[]) {
  return (
    new Set(a.map((t) => t.toLowerCase().trim().replace(/ +/g, " "))).size ===
    a.length
  );
}
async function save() {
  if (busy.value || !data.value) return;
  const { revision, state, ...content } = data.value;
  error.value = validate(data.value);
  if (error.value) return;
  if (
    copy.value &&
    newCode.value &&
    !/^[a-z0-9][a-z0-9-]{2,39}$/.test(newCode.value)
  ) {
    error.value =
      "Для адреса используйте 3–40 строчных латинских букв, цифр или дефисов.";
    return;
  }
  busy.value = true;
  try {
    let savedCode = props.code;
    if (copy.value) {
      const created = await request<{ code: string }>("/api/admin", {
        code: newCode.value || undefined,
        content,
        listed: listed.value,
      });
      savedCode = created.code;
    } else
      await request("/api/admin/" + props.code + "/content", {
        revision,
        content,
      });
    initial.value = JSON.stringify(data.value);
    emit("saved", savedCode);
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
if (props.imported) {
  data.value = props.imported;
} else if (!props.code) {
  data.value = blankEvent();
  initial.value = JSON.stringify(data.value);
} else
  request<Content>("/api/events/" + props.code)
    .then((d) => {
      data.value = d;
      initial.value = JSON.stringify(d);
    })
    .catch((e) => (error.value = e.message));
</script>
<template>
  <div class="line bottom">
    <h3>{{ code ? "Редактор · " + code : "Новое бинго" }}</h3>
    <button @click="close" :disabled="busy">Отмена</button>
  </div>
  <p v-if="!data" role="status">{{ error || "Загружаем вопросы…" }}</p>
  <fieldset v-else class="editor" :disabled="busy">
    <p class="status" v-if="imported">
      JSON проверен. {{ data.labels.heading }} ·
      {{
        code
          ? "Сохранение заменит содержимое «" + code + "»."
          : "Адрес и код входа создаются автоматически."
      }}
    </p>
    <p class="muted" v-if="hasVotes">
      Уже поступили анкеты. Сохраните изменения как копию, чтобы сохранить
      прежние вопросы и результаты.
    </p>
    <p class="muted" v-else-if="code">
      После сохранения участники с открытой анкетой должны будут начать заново.
      Можно сохранить отдельную копию.
    </p>
    <p v-else class="muted">
      Начните с одного вопроса. В каждом раунде можно задать от 2 до 20
      вариантов ответа и отдельно настроить любой вопрос.
    </p>
    <div class="line bottom">
      <b
        >Раунды · {{ data.R.length }} из 20　 Вопросы ·
        {{ data.short.length }} из 200</b
      >
      <button
        class="small"
        :disabled="data.R.length >= 20 || data.short.length >= 200"
        @click="
          insertRound(data);
          selectRound(data.R.length - 1);
        "
      >
        + Добавить раунд
      </button>
    </div>
    <div class="chips">
      <button
        v-for="(item, l) in data.R"
        :key="l"
        :style="colors(l)"
        :class="{ on: l === j }"
        @click="selectRound(l)"
      >
        {{ (item.bonus ? "Бонус " : "Раунд ") + num(l) }}
      </button>
      <button
        :class="{ on: j === data.R.length }"
        @click="selectRound(data.R.length)"
      >
        Оформление и финал
      </button>
    </div>
    <div class="workspace">
      <div v-if="j < data.R.length" :style="colors(j)" :key="j">
        <div class="box settings">
          <div class="line">
            <h3>{{ round.title }}</h3>
            <MoveControls
              :index="j"
              :count="data.R.length"
              :minimum="1"
              label="раунд"
              @up="roundAction(j - 1)"
              @down="roundAction(j + 1)"
              @remove="roundAction(null)"
            />
          </div>
          <label
            ><input type="checkbox" v-model="round.bonus" /> Бонусный раунд ·
            ответы остаются на устройстве</label
          >
          <details>
            <summary>Название, подсказки и раздел карточки</summary>
            <label
              >Название раунда<input v-model="round.title" maxlength="120"
            /></label>
            <label
              >Раздел персональной карточки<input
                v-model="data.themes[j]"
                maxlength="45"
            /></label>
            <label
              >Текст карточки, если нет подходящего примера<textarea
                v-model="data.empty[j]"
                maxlength="120"
              />
            </label>
            <label
              >Подсказка для обсуждения итогов<textarea
                v-model="data.hints[j]"
                maxlength="500"
              />
            </label>
          </details>
          <details>
            <summary>
              Общие варианты ответов раунда ({{ round.opts.length }})
            </summary>
            <p class="muted">
              Изменения применятся ко всем вопросам без отдельных вариантов.
            </p>
            <div class="option-row" v-for="(_, m) in round.opts" :key="m">
              <label
                >Вариант {{ m + 1
                }}<input v-model="round.opts[m]" maxlength="120"
              /></label>
              <MoveControls
                :index="m"
                :count="round.opts.length"
                :minimum="2"
                :label="'общий вариант ' + (m + 1)"
                @up="optionAction(null, m, 'up')"
                @down="optionAction(null, m, 'down')"
                @remove="optionAction(null, m, 'remove')"
              />
            </div>
            <button
              class="small"
              :disabled="round.opts.length >= 20"
              @click="optionAction(null, 0, 'add')"
            >
              + Добавить общий вариант
            </button>
          </details>
        </div>
        <div class="chips">
          <button
            v-for="(_, m) in round.q"
            :key="m"
            :class="{ on: k === m }"
            @click="
              k = m;
              v = 0;
            "
          >
            Вопрос {{ num(startOf(data, j) + m) }}
          </button>
          <button
            :disabled="data.short.length >= 200"
            @click="
              insertQuestion(data, j);
              k = round.q.length - 1;
              v = 0;
            "
          >
            + Добавить вопрос
          </button>
        </div>
        <div class="box" :key="index">
          <div class="line">
            <h3>Вопрос {{ num(index) }}</h3>
            <MoveControls
              :index="k"
              :count="round.q.length"
              :minimum="1"
              label="вопрос"
              @up="questionAction(k - 1)"
              @down="questionAction(k + 1)"
              @remove="questionAction(null)"
            />
          </div>
          <label
            >Название на поле<input v-model="data.short[index]" maxlength="40"
          /></label>
          <label
            >Текст вопроса<textarea v-model="round.q[k]" maxlength="500" />
          </label>
          <label
            ><input type="checkbox" :key="checkbox" v-model="custom" /> Свои
            варианты ответов для этого вопроса</label
          >
          <p class="muted" v-if="!custom">
            Используются общие варианты раунда. Их можно изменить выше.
          </p>
          <label v-if="!round.bonus"
            >Исключить из расчёта процентов
            <select v-model="round.excluded[k]">
              <option :value="null">Учитывать все ответы</option>
              <option v-for="(answer, m) in opts" :key="m" :value="m">
                {{ answer }}
              </option>
            </select></label
          >
          <label
            >Приоритет примеров во всём раунде
            <select v-model="round.priority">
              <option value="first">Сначала первые варианты</option>
              <option value="last">Сначала последние варианты</option>
              <option v-if="round.priority === 'winter'" value="winter">
                По правилам зимнего педсовета
              </option>
            </select></label
          >
          <p class="muted" v-if="round.priority === 'winter'">
            В этом раунде четвёртый вариант означает отказ от практики. На
            карточке он показывается один раз и только при отсутствии
            противоречащих ответов. Перестановка или удаление вопросов и
            изменение состава вариантов переключат приоритет на первые ответы.
          </p>
          <p class="muted">
            Оставьте текст для карточки пустым, чтобы пропустить этот ответ при
            подборе примера.
          </p>
          <div
            v-for="(opt, m) in opts"
            :key="m"
            class="answer"
            :class="{ selected: v === m }"
            @focusin="v = m"
          >
            <div class="line">
              <b>{{ m + 1 }} · {{ opt }}</b
              ><button class="small" :aria-pressed="v === m" @click="v = m">
                {{ v === m ? "На примере" : "Показать" }}
              </button>
            </div>
            <MoveControls
              v-if="custom"
              :index="m"
              :count="opts.length"
              :minimum="2"
              :label="'вариант ' + (m + 1)"
              @up="optionAction(k, m, 'up')"
              @down="optionAction(k, m, 'down')"
              @remove="optionAction(k, m, 'remove')"
            />
            <label v-if="round.custom[k]"
              >Вариант {{ m + 1
              }}<input v-model="round.custom[k]![m]" maxlength="120"
            /></label>
            <label
              >Текст для карточки<textarea
                v-model="data.stories[index][m]"
                maxlength="160"
                placeholder="Пропустить этот ответ"
              />
            </label>
          </div>
          <button
            class="bottom"
            v-if="custom"
            :disabled="opts.length >= 20"
            @click="optionAction(k, 0, 'add')"
          >
            + Добавить вариант ответа
          </button>
        </div>
      </div>
      <div v-else>
        <div class="box">
          <h3>Начальный экран</h3>
          <label v-for="(title, name) in labelFields" :key="name"
            >{{ title
            }}<textarea
              v-model="data.labels[name]"
              :maxlength="name === 'heading' || name === 'occasion' ? 120 : 500"
            />
          </label>
          <h3>Персональная карточка</h3>
          <label v-for="(title, name) in cardFields" :key="name"
            >{{ title
            }}<input
              v-model="data.labels[name]"
              :maxlength="name === 'fallbackText' ? 120 : 45"
          /></label>
        </div>
        <div class="box">
          <h3>Финал и облако</h3>
          <label
            >Вопрос для личной записи<textarea
              v-model="data.reflection"
              maxlength="500"
            />
          </label>
          <label
            >Начало общей фразы<input v-model="data.stem" maxlength="90"
          /></label>
          <p class="muted">
            Готовые продолжения попадают в облако без модерации. Используйте
            кириллицу, пробелы и дефис.
          </p>
          <div class="seed" v-for="(_, i) in data.seeds" :key="i">
            <input
              :aria-label="'Фраза ' + (i + 1)"
              v-model="data.seeds[i]"
              maxlength="44"
            /><button
              class="small"
              :disabled="data.seeds.length === 1"
              @click="data.seeds.splice(i, 1)"
            >
              Удалить
            </button>
          </div>
          <button
            @click="data.seeds.push('')"
            :disabled="data.seeds.length >= 50"
          >
            Добавить фразу
          </button>
        </div>
      </div>
      <aside>
        <h3>Пример карточки</h3>
        <p class="muted" v-if="j < data.R.length">
          Вопрос {{ num(index) }} · {{ opts[v]
          }}<span v-if="!data.stories[index][v]"> · запасной текст раунда</span>
        </p>
        <img
          v-if="preview"
          :src="preview"
          alt="Предпросмотр персональной карточки"
        />
        <label
          ><input type="checkbox" v-model="showPhrase" /> Показать фразу из
          облака</label
        >
      </aside>
    </div>
    <div class="actions">
      <p class="warn" role="alert" v-if="error">{{ error }}</p>
      <div class="line">
        <label v-if="code"
          ><input type="checkbox" :disabled="hasVotes" v-model="copy" />
          Сохранить как новое мероприятие</label
        >
        <label v-if="copy"
          ><input type="checkbox" v-model="listed" /> Показывать на
          главной</label
        >
        <input
          v-if="copy"
          :aria-label="code ? 'Адрес копии' : 'Адрес мероприятия'"
          placeholder="Адрес ссылки (необязательно)"
          maxlength="40"
          v-model.trim="newCode"
        />
        <button class="primary" :disabled="!copy && !dirty" @click="save">
          {{
            busy
              ? "Сохраняем…"
              : !code
                ? "Создать мероприятие"
                : copy
                  ? "Создать копию"
                  : "Сохранить изменения"
          }}
        </button>
      </div>
    </div>
  </fieldset>
</template>
<style scoped>
.option-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
}
.option-row label {
  flex: 1;
  min-width: 125px;
}
.editor select {
  display: block;
  width: 100%;
  margin: 6px 0 15px;
}
.chips {
  margin-top: 12px;
}

.editor label,
summary {
  display: block;
  color: var(--c);
  font-weight: bold;
  font-size: 15px;
}
summary {
  display: list-item;
  cursor: pointer;
  text-decoration: underline;
  padding: 10px 0;
}
input,
textarea {
  font-size: 16px;
  font-weight: 400;
  color: #281741;
}
.settings {
  padding-block: 14px;
}
.editor input,
.editor textarea {
  scroll-margin-bottom: 110px;
}
.workspace {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr);
  gap: 30px;
}
aside {
  position: sticky;
  align-self: start;
  top: 8px;
  text-align: center;
  padding: 10px 0;
  overflow-wrap: anywhere;
}
aside img {
  display: block;
  max-height: calc(100vh - 245px);
  max-width: 100%;
  margin: 12px auto;
  box-shadow: 0 6px 36px #38157418;
  border-radius: 12px;
}
.answer {
  border-radius: 16px;
  background: white;
  padding: 16px;
  margin-top: 12px;
  border: 2px solid transparent;
}
.answer.selected {
  border-color: var(--c);
}
.answer button {
  color: var(--c);
  background: var(--t) !important;
}
.actions {
  position: sticky;
  bottom: 0;
  background: white;
  box-shadow: 0 -6px 22px #38157410;
  padding: 12px 4px;
  z-index: 1;
}
.actions input:not([type="checkbox"]) {
  flex: 1;
  min-width: 135px;
  margin: 0;
}
.seed {
  display: flex;
  align-items: center;
  gap: 6px;
}
@media (max-width: 740px) {
  .workspace {
    display: block;
  }
  aside {
    position: static;
  }
  .actions {
    position: static;
  }
  .actions button {
    width: 100%;
  }
  .answer {
    padding: 10px;
  }
}
</style>
