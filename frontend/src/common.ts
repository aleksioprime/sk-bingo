export const palette = [
  ["#6320bf", "#f2ebff"],
  ["#006e71", "#dbf6f1"],
  ["#775000", "#fff1b1"],
  ["#41610a", "#edf7c4"],
  ["#ae2050", "#ffe9ef"],
];
export const num = (i: number) => String(i + 1).padStart(2, "0");
export const colors = (i: number) => ({
  "--c": palette[i][0],
  "--t": palette[i][1],
});
export interface Round {
  title: string;
  q: string[];
  opts: string[];
  custom: (string[] | null)[];
}
export function options(r: Round, i: number) {
  return r.custom[i % 4] ?? r.opts;
}
export interface Content {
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
export interface Stats {
  revision: number;
  n: number;
  published: boolean;
  rows: number[][] | null;
  tags: Record<string, number>;
  state: string;
}
export const code = globalThis.location?.pathname.split("/")[2] || "demo";
export const home = "/e/" + encodeURIComponent(code);
export const api = "/api/events/" + encodeURIComponent(code);
export async function request<T>(
  path: string,
  body?: object,
  key?: string,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (key) headers.Authorization = "Bearer " + key;
  if (body) headers["Content-Type"] = "application/json";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(path, {
      headers,
      method: body ? "POST" : "GET",
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Ошибка сервера");
    return result;
  } catch (e) {
    if (e instanceof Error && e.name === "Error") throw e;
    throw new Error(
      "Нет связи с сервером. Проверьте сеть и повторите попытку.",
    );
  } finally {
    clearTimeout(timer);
  }
}
export const printPage = () => window.print();
