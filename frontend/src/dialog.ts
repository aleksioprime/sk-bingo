import { shallowRef } from "vue";

interface Question {
  title: string;
  details: string;
  action: string;
  danger?: boolean;
  input?: { label: string; value: string; limit: number };
  owners?: { text: string; value: string }[];
}
export const question = shallowRef<
  (Question & { resolve: (value: string | null) => void }) | null
>(null);

export function ask(options: Question) {
  if (question.value) return Promise.resolve(null);
  return new Promise<string | null>((resolve) => {
    question.value = { ...options, resolve };
  });
}

export function confirmEnd(code: string) {
  return ask({
    title: "Завершить сессию " + code + "?",
    details:
      "Код перестанет действовать. Приём ответов прекратится, результаты сохранятся в истории.",
    action: "Завершить сессию",
    danger: true,
  });
}

export const beforeLeave = shallowRef<() => Promise<boolean>>();
