import { defineStore } from "pinia";
import { ref, watch } from "vue";
import { code, type Content } from "./common";
export const blank = (size: number) => ({
  a: Array<number | null>(size).fill(null),
  note: "",
  tag: "",
  step: -1,
  pending: false,
  sent: false,
  token: "",
  choice: {} as Record<number, number>,
  hideBonus: false,
});

export function sessionFor({ revision, short }: Content) {
  const size = short.length;
  const key = "sk-bingo-v1:" + code + (revision === 1 ? "" : ":" + revision);
  return defineStore(key, () => {
    const s = ref(blank(size)),
      storage = ref(true);

    try {
      const saved = JSON.parse(localStorage.getItem(key) || "null");
      if (saved?.a?.length === size) s.value = { ...blank(size), ...saved };
    } catch {
      storage.value = false;
    }
    watch(
      s,
      () => {
        try {
          localStorage.setItem(key, JSON.stringify(s.value));
        } catch {
          storage.value = false;
        }
      },
      { deep: true, flush: "sync" },
    );
    return { s, storage };
  })();
}
