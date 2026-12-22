"""Portable, versioned authoring format. Never serialize runtime state."""

import json
import re
from typing import Literal

from pydantic import Field, StrictBool, ValidationError, model_validator

from app.content import Choices, Content, Input, Labels, Option, Story, Text


class Question(Input):
    short: Option
    text: Text
    options: Choices | None = None
    stories: list[Story] = Field(min_length=2, max_length=20)
    exclude: Option | None = None


class Section(Input):
    title: Option
    theme: Option
    empty: Option
    hint: Text
    bonus: StrictBool = False
    priority: Literal["first", "last", "winter"] = "first"
    options: Choices
    questions: list[Question] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def check_answers(self):
        for i, q in enumerate(self.questions, 1):
            choices = q.options or self.options
            if len(q.stories) != len(choices):
                raise ValueError(
                    f"Вопрос {i}. Вариантов {len(choices)}, а текстов stories {len(q.stories)}. Добавьте по тексту на каждый вариант, пустая строка допустима."
                )
            if q.exclude is not None and q.exclude not in choices:
                raise ValueError(
                    f"Вопрос {i}. В exclude укажите точный текст одного варианта или null."
                )
            if len({x.casefold() for x in choices}) != len(choices):
                raise ValueError(f"Вопрос {i}. Варианты ответа не должны повторяться.")
        return self


class EventFile(Input):
    version: Literal[1]
    labels: Labels
    rounds: list[Section] = Field(min_length=1, max_length=20)
    reflection: Text
    stem: Option
    seeds: list[Option] = Field(min_length=1, max_length=50)

    def content(self) -> Content:
        rounds = []
        questions = [q for r in self.rounds for q in r.questions]
        if len(questions) > 200:
            raise ValueError("В мероприятии допустимо не более 200 вопросов.")
        for r in self.rounds:
            rounds.append(
                {
                    "title": r.title,
                    "priority": r.priority,
                    "bonus": r.bonus,
                    "opts": r.options,
                    "q": [q.text for q in r.questions],
                    "custom": [q.options for q in r.questions],
                    "excluded": [
                        (q.options or r.options).index(q.exclude) if q.exclude is not None else None
                        for q in r.questions
                    ],
                }
            )
        return Content(
            R=rounds,
            labels=self.labels,
            reflection=self.reflection,
            stem=self.stem,
            seeds=self.seeds,
            themes=[r.theme for r in self.rounds],
            hints=[r.hint for r in self.rounds],
            empty=[r.empty for r in self.rounds],
            short=[q.short for q in questions],
            stories=[q.stories for q in questions],
        )


def export_event(content: Content) -> dict:
    rounds = []
    index = 0
    for j, r in enumerate(content.R):
        questions = []
        for k, text in enumerate(r.q):
            excluded = r.excluded[k]
            choices = r.custom[k] or r.opts
            questions.append(
                Question(
                    short=content.short[index],
                    text=text,
                    options=r.custom[k],
                    stories=content.stories[index],
                    exclude=choices[excluded] if excluded is not None else None,
                )
            )
            index += 1
        rounds.append(
            Section(
                title=r.title,
                theme=content.themes[j],
                hint=content.hints[j],
                empty=content.empty[j],
                bonus=r.bonus,
                priority=r.priority,
                options=r.opts,
                questions=questions,
            )
        )
    return EventFile(
        version=1,
        labels=content.labels,
        rounds=rounds,
        reflection=content.reflection,
        stem=content.stem,
        seeds=content.seeds,
    ).model_dump(exclude_none=True)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Повторяется поле «{key[:60]}». Оставьте одно значение.")
        result[key] = value
    return result


def describe(err):
    loc = "".join(
        f"[{part + 1}]" if isinstance(part, int) else "." + part for part in err["loc"]
    ).lstrip(".")
    context = err.get("ctx", {})
    kind = err["type"]
    message = {
        "missing": "обязательное поле отсутствует",
        "extra_forbidden": "неизвестное поле",
        "string_type": "нужна строка",
        "list_type": "нужен массив",
        "bool_type": "нужно true или false",
        "string_too_short": "заполните текст",
        "string_too_long": f"не более {context.get('max_length')} знаков",
        "too_short": f"минимум элементов: {context.get('min_length')}",
        "too_long": f"максимум элементов: {context.get('max_length')}",
        "literal_error": f"допустимые значения: {context.get('expected')}",
        "value_error": str(context.get("error")),
    }.get(kind, "проверьте структуру поля")
    return f"{loc[:120]} — {message}" if loc else message


def decode_event(raw: bytes) -> Content:
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("Файл больше 5 МБ.")
    try:
        source = raw.decode("utf-8-sig").strip()
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", source, re.IGNORECASE | re.DOTALL)
        parsed = json.loads(fenced[1] if fenced else source, object_pairs_hook=unique_keys)
        if not isinstance(parsed, dict):
            raise ValueError("Ожидается один JSON-объект мероприятия.")  # noqa: TRY004
        if "R" in parsed and "version" not in parsed:
            content = Content.model_validate(parsed)
        else:
            if type(parsed.get("version")) is not int or parsed["version"] != 1:
                raise ValueError('Укажите "version": 1 и используйте структуру примера JSON.')
            event = EventFile.model_validate(parsed)
            missing = Labels.model_fields.keys() - event.labels.model_fields_set
            if missing:
                raise ValueError("Заполните поля labels. Пропущены " + ", ".join(sorted(missing)))
            content = event.content()
        if "\\u0000" in content.model_dump_json():
            raise ValueError("Удалите нулевые символы из текста.")
        return content
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Проверьте кодировку UTF-8 и вложенность JSON.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Ошибка JSON. Строка {exc.lineno}, столбец {exc.colno}. Проверьте кавычки, скобки и запятые."
        ) from exc
    except ValidationError as exc:
        errors = exc.errors(include_input=False)
        details = [describe(e) for e in errors[:6]]
        if len(errors) > 6:
            details.append(f"Ещё ошибок: {len(errors) - 6}.")
        raise ValueError("\n".join(details)) from exc
