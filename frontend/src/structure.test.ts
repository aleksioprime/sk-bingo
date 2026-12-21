import { test, expect } from "vitest";
import {
  blankEvent,
  insertRound,
  insertQuestion,
  changeRound,
  changeQuestion,
  changeOption,
  setCustom,
} from "./structure";
import { layout } from "./common";
test("Перестановки сохраняют связи вопросов с карточками и бонусами", () => {
  const d = blankEvent();
  insertQuestion(d, 0);
  d.stories[1][1] = "text";
  insertRound(d);
  d.R[1].bonus = true;
  changeRound(d, 1, 0);
  changeQuestion(d, 1, 1, 0);
  expect(layout(d).publicQuestions.map((q) => q.i)).toEqual([1, 2]);
  expect(d.stories[1][1]).toBe("text");
  changeRound(d, 0, null);
  changeQuestion(d, 0, 1, null);
  expect(d.stories).toEqual([["", "text"]]);
  expect(d.short).toEqual(["Вопрос 2"]);
});
test("Свои варианты не меняются при правке общих ответов", () => {
  const d = blankEvent();
  insertQuestion(d, 0);
  setCustom(d, 0, 1, true);
  d.R[0].excluded = [1, 1];
  d.stories = [
    ["a", "b"],
    ["c", "d"],
  ];
  changeOption(d, 0, null, 0, "add");
  changeOption(d, 0, null, 1, "up");
  expect(d.stories).toEqual([
    ["b", "a", ""],
    ["c", "d"],
  ]);
  expect(d.R[0].excluded).toEqual([0, 1]);
  setCustom(d, 0, 1, false);
  expect(d.stories[1]).toEqual(["d", "c", ""]);
  expect(d.R[0].excluded[1]).toBe(0);
  changeOption(d, 0, null, 0, "remove");
  expect(d.R[0].excluded).toEqual([null, null]);
  expect(d.stories).toEqual([
    ["a", ""],
    ["c", ""],
  ]);
});
