"""Questionnaire content shared by the API, editor and portable files."""

import re
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Option = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Story = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


Choices = Annotated[list[Option], Field(min_length=2, max_length=20)]


class Round(Input):
    title: Option
    q: list[Text] = Field(min_length=1, max_length=200)
    opts: Choices
    custom: list[Choices | None]
    bonus: bool = False
    priority: Literal["first", "last", "winter"] = "first"
    excluded: list[Annotated[int, Field(ge=0)] | None]

    @model_validator(mode="before")
    @classmethod
    def defaults(cls, value):
        if not isinstance(value, dict) or not isinstance(value.get("q"), list):
            return value
        return {"custom": [None] * len(value["q"]), "excluded": [None] * len(value["q"]), **value}

    @model_validator(mode="after")
    def check_options(self):
        if len(self.q) != len(self.custom) or len(self.q) != len(self.excluded):
            raise ValueError("Для каждого вопроса нужны настройки ответов.")
        for group in [self.opts, *self.custom]:
            if group and len({o.casefold() for o in group}) != len(group):
                raise ValueError("Варианты ответа не должны повторяться.")
        for k, excluded in enumerate(self.excluded):
            if excluded is not None and excluded >= len(self.custom[k] or self.opts):
                raise ValueError("Проверьте исключённый вариант ответа.")
        return self


class Labels(Input):
    heading: Option = "Я ПРИ ЧЁМ?"
    occasion: Option = "Педсовет　/　Первое полугодие"
    subtitle: Text = "Мои 100 дней в культурном коде гимназии"
    instructions: Text = (
        "Вспомните первое полугодие. В первых четырёх раундах можно выбрать «Вне моей роли»."
    )
    screen: Text = "Наша среда и культурный код. Трансформация или стабильность?"
    period: Option = "I ПОЛУГОДИЕ    /    2026"
    cardTitle: Option = "МОИ 100 ДНЕЙ"
    cardSubtitle: Option = "в культурном коде гимназии"
    fallbackTitle: Option = "МОЙ СЛЕДУЮЩИЙ ШАГ"
    fallbackText: Option = "Что я хочу сохранить и что попробую изменить?"


class Content(Input):
    R: list[Round] = Field(min_length=1, max_length=20)
    short: list[Option] = Field(min_length=1, max_length=200)
    hints: list[Text] = Field(min_length=1, max_length=20)
    seeds: list[Option] = Field(min_length=1, max_length=50)
    themes: list[Option] = Field(min_length=1, max_length=20)
    empty: list[Option] = Field(min_length=1, max_length=20)
    stories: list[list[Story]] = Field(min_length=1, max_length=200)
    reflection: Text
    stem: Option
    labels: Labels = Field(default_factory=Labels)

    @field_validator("seeds")
    @classmethod
    def normalize_seeds(cls, seeds):
        result = [re.sub(" +", " ", s.lower()) for s in seeds]
        if any(not re.fullmatch("[а-яё][а-яё –-]{1,43}", s) for s in result):
            raise ValueError("Для облака нужны фразы из 2–44 знаков кириллицей, без пунктуации.")
        if len(set(result)) != len(result):
            raise ValueError("Уберите повторяющиеся фразы для облака.")
        return result

    @model_validator(mode="before")
    @classmethod
    def legacy(cls, value):
        # Original winter questionnaires stored no round roles and no hint for the bonus.
        if not isinstance(value, dict):
            return value
        rounds = value.get("R")
        if (
            isinstance(rounds, list)
            and len(rounds) == 5
            and all(
                isinstance(r, dict)
                and "bonus" not in r
                and isinstance(r.get("q"), list)
                and len(r["q"]) == 4
                for r in rounds
            )
            and isinstance(value.get("hints"), list)
            and len(value["hints"]) == 4
        ):
            return {
                **value,
                "hints": [*value["hints"], "Обсудите примеры."],
                "R": [
                    {
                        **r,
                        "bonus": j == 4,
                        "priority": "winter" if j == 2 else "last" if j == 4 else "first",
                        "excluded": [[4, 4, 4, 3, None][j]] * 4,
                    }
                    for j, r in enumerate(rounds)
                ],
            }
        return value

    @model_validator(mode="after")
    def check_shape(self):
        if all(r.bonus for r in self.R):
            raise ValueError("Нужен хотя бы один основной раунд.")
        if not len(self.R) == len(self.themes) == len(self.hints) == len(self.empty):
            raise ValueError("Проверьте подписи раундов.")
        sizes = [len(group or r.opts) for r in self.R for group in r.custom]
        if len(self.short) != len(sizes) or list(map(len, self.stories)) != sizes:
            raise ValueError("Проверьте названия вопросов и тексты для каждого варианта.")
        return self

    def counters(self):
        return [[0] * len(group or r.opts) for r in self.R if not r.bonus for group in r.custom]
