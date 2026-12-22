export const palette = [
  ["#6320bf", "#f2ebff"],
  ["#006e71", "#dbf6f1"],
  ["#775000", "#fff1b1"],
  ["#41610a", "#edf7c4"],
  ["#ae2050", "#ffe9ef"],
];
export const num = (i: number) => String(i + 1).padStart(2, "0");
export const colors = (i: number) => ({
  "--c": palette[i % palette.length][0],
  "--t": palette[i % palette.length][1],
});
export interface Round {
  bonus: boolean;
  priority: "first" | "last" | "winter";
  excluded: (number | null)[];
  title: string;
  q: string[];
  opts: string[];
  custom: (string[] | null)[];
}
export function options(r: Round, i: number) {
  return r.custom[i] ?? r.opts;
}
// The original staff meeting uses a legacy route key, not a public label.
export const templateLabel = (code: string) => (code === "demo" ? "" : code);
export interface TemplateInfo<Runs> {
  owner: string;
  runs: Runs;
  title: string;
  current: boolean;
  pinned: boolean;
  listed: boolean;
  code: string;
  state: string;
  published: boolean;
}
export interface BingoRun {
  code: string;
  join_code: string;
  state: string;
  published: boolean;
  n: number;
  revision: number;
  title: string;
  started: string;
  ended: string | null;
}
export interface Content {
  can_manage?: boolean;
  join_code?: string;
  revision: number;
  labels: Record<
    | "heading"
    | "occasion"
    | "subtitle"
    | "instructions"
    | "screen"
    | "period"
    | "cardTitle"
    | "cardSubtitle"
    | "fallbackTitle"
    | "fallbackText",
    string
  >;
  themes: string[];
  empty: string[];
  stories: string[][];
  reflection: string;
  stem: string;
  R: Round[];
  seeds: string[];
  short: string[];
  hints: string[];
  state: string;
}
export interface User {
  display_name: string;
  id: number;
  login: string;
  is_admin: boolean;
  is_active: boolean;
  moderator_for: number | null;
}
export interface Stats {
  revision: number;
  n: number;
  published: boolean;
  rows: number[][] | null;
  tags: Record<string, number>;
  state: string;
}
export const code = globalThis.location?.pathname.split("/")[2] || "";
export const home = "/e/" + encodeURIComponent(code);
export const api = "/api/events/" + encodeURIComponent(code);
export class HttpError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
  get transient() {
    return (
      this.status === 0 ||
      this.status === 408 ||
      this.status === 429 ||
      this.status >= 500
    );
  }
}
export function randomId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
}
export async function request<T>(
  path: string,
  body?: object | string,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (body) headers["Content-Type"] = "application/json";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(path, {
      headers,
      method: body ? "POST" : "GET",
      body: typeof body === "string" ? body : JSON.stringify(body),
      signal: controller.signal,
    });
    if (response.status === 413)
      throw new HttpError(413, "Слишком большой файл. Максимум 5 МБ.");
    const result = response.ok
      ? await response.json()
      : await response.json().catch(() => ({}));
    if (
      response.status === 401 &&
      path !== "/api/login" &&
      path !== "/api/password"
    )
      window.dispatchEvent(new Event("signed-out"));
    if (!response.ok)
      throw new HttpError(response.status, result.detail || "Ошибка сервера");
    return result;
  } catch (e) {
    if (e instanceof HttpError) throw e;
    throw new HttpError(
      0,
      "Нет связи с сервером. Проверьте сеть и повторите попытку.",
    );
  } finally {
    clearTimeout(timer);
  }
}
export const printPage = () => window.print();

export function layout(data: Content) {
  let i = 0;
  const starts: number[] = [];
  const all = data.R.flatMap((r, j) => {
    starts.push(i);
    return r.q.map((_, k) => ({ r, j, k, i: i++ }));
  });
  const publicQuestions = all.filter((q) => !q.r.bonus);
  const mainRounds = publicQuestions.flatMap(({ j, k }, offset) =>
    k === 0 ? [{ j, offset }] : [],
  );
  return {
    starts,
    all,
    publicQuestions,
    mainRounds,
    total: all.length,
    hasBonus: all.length !== publicQuestions.length,
  };
}
export function startOf(data: Content, j: number) {
  return data.R.slice(0, j).reduce((n, r) => n + r.q.length, 0);
}
