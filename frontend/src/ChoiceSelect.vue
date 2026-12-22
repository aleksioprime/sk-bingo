<script setup lang="ts" generic="T extends string | number | null">
import { computed, nextTick, ref, useId, watch } from "vue";
defineOptions({ inheritAttrs: false });
const props = defineProps<{
  label: string;
  modelValue: T;
  options: readonly { value: T; text: string }[];
  disabled?: boolean;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: T];
  change: [value: T];
}>();
const id = useId();
const control = ref<HTMLButtonElement>();
const menu = ref<HTMLElement>();
const open = ref(false);
const target = ref<HTMLElement>(document.body);
const cursor = ref(0);
const selected = computed(() =>
  props.options.findIndex((o) => o.value === props.modelValue),
);
let typed = "",
  lastKey = 0;
function close() {
  open.value = false;
  typed = "";
}
function position() {
  const button = control.value,
    list = menu.value;
  if (!button || !list) return;
  const r = button.getBoundingClientRect();
  const height = document.documentElement.clientHeight;
  const width = document.documentElement.clientWidth;
  if (r.bottom < 0 || r.top > height) return close();
  const size = Math.min(width - 20, r.width);
  list.style.width = size + "px";
  const above = r.top - 16,
    below = height - r.bottom - 16;
  const flip = below < Math.min(320, list.scrollHeight + 2) && above > below;
  list.style.setProperty(
    "--c",
    getComputedStyle(button).getPropertyValue("--c"),
  );
  Object.assign(list.style, {
    left: Math.max(10, Math.min(width - size - 10, r.left)) + "px",
    maxHeight: Math.max(0, Math.min(320, flip ? above : below)) + "px",
    top: flip ? "auto" : r.bottom + 6 + "px",
    bottom: flip ? height - r.top + 6 + "px" : "auto",
  });
}
function outside(e: Event) {
  if (
    !control.value?.contains(e.target as Node) &&
    !menu.value?.contains(e.target as Node)
  )
    close();
}
watch(open, (visible, _, cleanup) => {
  if (!visible) return;
  document.addEventListener("pointerdown", outside, true);
  document.addEventListener("focusin", outside);
  window.addEventListener("resize", position);
  window.addEventListener("scroll", position, true);
  cleanup(() => {
    document.removeEventListener("pointerdown", outside, true);
    document.removeEventListener("focusin", outside);
    window.removeEventListener("resize", position);
    window.removeEventListener("scroll", position, true);
  });
});
function highlight(index: number) {
  cursor.value = Math.max(0, Math.min(index, props.options.length - 1));
  nextTick(() => {
    position();
    const list = menu.value;
    if (!list) return;
    const item = list.children[cursor.value] as HTMLElement;
    if (!item) return;
    if (item.offsetTop < list.scrollTop) list.scrollTop = item.offsetTop - 4;
    else if (
      item.offsetTop + item.offsetHeight >
      list.scrollTop + list.clientHeight
    )
      list.scrollTop =
        item.offsetTop + item.offsetHeight - list.clientHeight + 4;
  });
}
function expand() {
  target.value = control.value?.closest("dialog") ?? document.body;
  if (control.value?.matches(":disabled")) return;
  open.value = true;
  highlight(selected.value);
}
function choose(index: number) {
  const item = props.options[index];
  if (!item || control.value?.matches(":disabled")) return close();
  close();
  control.value?.focus({ preventScroll: true });
  if (item.value !== props.modelValue) {
    emit("update:modelValue", item.value);
    emit("change", item.value);
  }
}
function keys(e: KeyboardEvent) {
  if (e.ctrlKey || e.metaKey || e.isComposing) return;
  switch (e.key) {
    case "Tab":
      close();
      return;
    case "Escape":
      if (!open.value) return;
      close();
      break;
    case "Enter":
    case " ":
      if (open.value) choose(cursor.value);
      else expand();
      break;
    case "Home":
    case "End":
      expand();
      highlight(e.key === "Home" ? 0 : props.options.length - 1);
      break;
    case "ArrowUp":
    case "ArrowDown":
      if (open.value) highlight(cursor.value + (e.key === "ArrowUp" ? -1 : 1));
      else expand();
      break;
    default: {
      if (e.key.length !== 1 || e.altKey) return;
      const now = Date.now();
      typed = (now - lastKey < 800 ? typed : "") + e.key.toLowerCase();
      lastKey = now;
      const index = props.options.findIndex((o) =>
        o.text.toLowerCase().startsWith(typed),
      );
      if (index >= 0) {
        expand();
        highlight(index);
      }
    }
  }
  e.preventDefault();
  e.stopPropagation();
}
</script>
<template>
  <button
    v-bind="$attrs"
    ref="control"
    class="choice"
    type="button"
    role="combobox"
    aria-haspopup="listbox"
    :aria-label="label"
    :aria-expanded="open"
    :aria-controls="open ? id : undefined"
    :aria-activedescendant="open ? id + '-' + cursor : undefined"
    :disabled="disabled || !options.length"
    @click="open ? close() : expand()"
    @keydown="keys"
  >
    <span>{{ options[selected]?.text || "Выберите вариант" }}</span>
    <svg
      width="20"
      height="20"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="m5 8 5 5 5-5"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  </button>
  <Teleport :to="target">
    <ul
      v-if="open"
      ref="menu"
      :id="id"
      class="choice-list"
      role="listbox"
      :aria-label="label"
      @mousedown.prevent
    >
      <li
        v-for="(option, index) in options"
        :key="index"
        :id="id + '-' + index"
        role="option"
        :aria-selected="index === selected"
        :class="{ highlight: index === cursor }"
        @click="choose(index)"
      >
        {{ option.text }}
        <svg
          v-if="index === selected"
          width="18"
          height="18"
          viewBox="0 0 18 18"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="m3 9 4 4 8-8"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </li>
    </ul>
  </Teleport>
</template>
<style scoped>
.choice,
.choice-list {
  font:
    500 16px/1.35 Arial,
    sans-serif;
  text-align: left;
  border-radius: 13px;
  border: 1px solid #aa97c7;
  color: #281741;
  background: white;
  overflow-wrap: anywhere;
}
.choice,
.choice-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 14px;
  min-height: 46px;
}
.choice {
  width: 100%;
  min-width: 0;
  max-width: 100%;
}
.choice svg,
.choice-list svg {
  color: var(--c);
  flex: none;
}
.choice:hover,
.choice[aria-expanded="true"] {
  transform: none;
  border-color: var(--c);
  box-shadow: 0 0 0 1px var(--c);
}
.choice[aria-expanded="true"] svg {
  transform: rotate(180deg);
}
.choice:disabled {
  opacity: 1;
  cursor: default;
}
.choice:disabled svg {
  display: none;
}
.choice-list {
  position: fixed;
  z-index: 20;
  overflow-y: auto;
  overscroll-behavior: contain;
  margin: 0;
  padding: 5px;
  list-style: none;
  border-color: #d6c9eb;
  box-shadow:
    0 10px 32px #28174125,
    0 2px 6px #2817410d;
}
.choice-list li {
  border-radius: 9px;
  padding: 10px 12px;
  cursor: pointer;
}
.choice-list [aria-selected="true"] {
  font-weight: bold;
  color: var(--c);
}
.choice-list .highlight {
  background: #f2ecff;
}
@media (hover: hover) {
  .choice-list li:hover {
    background: #ece4fb;
  }
}
</style>
