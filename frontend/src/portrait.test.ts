import { test, expect } from "vitest";
import { stories } from "./portrait";
import type { Content } from "./common";
const data = {
  stories: Array.from({ length: 20 }, (_, i) =>
    i >= 16 ? ["", "one", "two"] : ["yes", "sometimes", "no", "never", ""],
  ),
  empty: Array(5).fill("empty"),
} as Content;
test("При равном приоритете выбирается последний пример", () => {
  const a = Array(20).fill(0);
  expect(stories(a, 0, data)[0].i).toBe(3);
  expect(stories(a, 4, data)[0].i).toBe(-1);
  a[17] = 2;
  a[19] = 1;
  expect(stories(a, 4, data)[0].i).toBe(17);
});
test("Исключены ответы вне роли и противоречивый вариант", () => {
  const a = Array(20).fill(4);
  expect(stories(a, 0, data)[0].t).toBe("empty");
  a[8] = 0;
  a[9] = 3;
  expect(stories(a, 2, data)).toHaveLength(1);
});
