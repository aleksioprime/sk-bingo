import { defineStore } from "pinia";
import { ref, watch } from "vue";
import { code } from "./common";
export const blank = () => ({
  a: Array<number | null>(20).fill(null),
  note: "",
  tag: "",
  sent: false,
  token: "",
  choice: {} as Record<number, number>,
  hideBonus: false,
});
export const useSession = defineStore("session", () => {
  const s = ref(blank()),
    storage = ref(true);
  const key = "sk-bingo-v1:" + code;
  try {
    const saved = JSON.parse(localStorage.getItem(key) || "null");
    if (saved?.a?.length === 20) s.value = { ...blank(), ...saved };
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
});
