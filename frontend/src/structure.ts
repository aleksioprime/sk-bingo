import { startOf, type Content, type Round } from "./common";

export function newRound(n: number): Round {
  return {
    title: "Раунд " + n,
    bonus: false,
    priority: "first",
    opts: ["Да", "Нет"],
    q: ["Новый вопрос"],
    custom: [null],
    excluded: [null],
  };
}
export function blankEvent(): Content {
  return {
    R: [newRound(1)],
    short: ["Вопрос 1"],
    hints: ["Обсудите результаты."],
    themes: ["Раунд 1"],
    empty: ["Мой итог раунда"],
    stories: [["", ""]],
    revision: 1,
    state: "open",
    labels: {
      heading: "Новое бинго",
      occasion: "Встреча",
      subtitle: "Мои итоги",
      instructions: "Выберите номер вопроса и отметьте свой ответ.",
      screen: "Что мы узнали друг о друге?",
      period: String(new Date().getFullYear()),
      cardTitle: "МОИ ИТОГИ",
      cardSubtitle: "Что я беру с собой",
      fallbackTitle: "МОЙ СЛЕДУЮЩИЙ ШАГ",
      fallbackText: "Что я хочу попробовать?",
    },
    seeds: ["обменяться опытом", "начать новый проект"],
    stem: "Мой следующий шаг…",
    reflection: "Что я хочу сохранить и что изменить?",
  };
}

// Keep the per-question text and per-option card fragments together on every move.
function move<T>(a: T[], from: number, to: number) {
  a.splice(to, 0, a.splice(from, 1)[0]);
}
export function insertRound(d: Content) {
  const n = d.R.length + 1;
  d.R.push(newRound(n));
  d.themes.push("Раунд " + n);
  d.hints.push("Обсудите результаты.");
  d.empty.push("Мой итог раунда");
  d.short.push("Вопрос " + (d.short.length + 1));
  d.stories.push(["", ""]);
}
export function changeRound(d: Content, j: number, to: number | null) {
  const start = startOf(d, j),
    count = d.R[j].q.length;
  const labels = d.short.splice(start, count),
    stories = d.stories.splice(start, count);
  for (const a of [d.themes, d.hints, d.empty]) {
    if (to === null) a.splice(j, 1);
    else move(a, j, to);
  }
  if (to === null) d.R.splice(j, 1);
  else {
    move(d.R, j, to);
    const target = startOf(d, to);
    d.short.splice(target, 0, ...labels);
    d.stories.splice(target, 0, ...stories);
  }
}
export function insertQuestion(d: Content, j: number) {
  const r = d.R[j],
    idx = startOf(d, j) + r.q.length;
  r.q.push("Новый вопрос");
  r.custom.push(null);
  r.excluded.push(null);
  d.short.splice(idx, 0, "Вопрос " + (idx + 1));
  d.stories.splice(
    idx,
    0,
    r.opts.map(() => ""),
  );
}
export function changeQuestion(
  d: Content,
  j: number,
  k: number,
  to: number | null,
) {
  const r = d.R[j],
    base = startOf(d, j);
  function apply<T>(a: T[], offset = 0) {
    if (to === null) a.splice(offset + k, 1);
    else move(a, offset + k, offset + to);
  }
  apply(r.q);
  apply(r.custom);
  apply(r.excluded);
  apply(d.short, base);
  apply(d.stories, base);
  if (r.priority === "winter") r.priority = "first";
}
export function setCustom(d: Content, j: number, k: number, on: boolean) {
  const r = d.R[j],
    i = startOf(d, j) + k;
  if (on) r.custom[k] = [...r.opts];
  else {
    const current = r.custom[k]!;
    const matches = r.opts.map((t) => current.indexOf(t));
    d.stories[i] = matches.map((m) => d.stories[i][m] ?? "");
    const x = matches.indexOf(r.excluded[k] ?? -2);
    r.excluded[k] = x < 0 ? null : x;
    r.custom[k] = null;
  }
}
export type OptionAction = "add" | "remove" | "up" | "down";
export function changeOption(
  d: Content,
  j: number,
  local: number | null,
  m: number,
  action: OptionAction,
) {
  const r = d.R[j],
    base = startOf(d, j);
  const list = local === null ? r.opts : r.custom[local]!;
  const to = m + (action === "up" ? -1 : 1);
  if (action === "add") {
    let n = list.length + 1;
    while (list.includes("Вариант " + n)) n++;
    list.push("Вариант " + n);
  } else if (action === "remove") list.splice(m, 1);
  else move(list, m, to);
  r.q.forEach((_, k) => {
    if (local === null ? r.custom[k] !== null : k !== local) return;
    const stories = d.stories[base + k],
      excluded = r.excluded[k];
    if (action === "add") stories.push("");
    else if (action === "remove") {
      stories.splice(m, 1);
      if (excluded !== null)
        r.excluded[k] =
          excluded === m ? null : excluded > m ? excluded - 1 : excluded;
    } else {
      move(stories, m, to);
      if (excluded === m) r.excluded[k] = to;
      else if (excluded === to) r.excluded[k] = m;
    }
  });
  if (r.priority === "winter") r.priority = "first";
}
