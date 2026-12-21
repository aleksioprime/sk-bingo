import json
import os
import re
import secrets
from collections import deque
from contextlib import asynccontextmanager
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
    field_validator,
    model_validator,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

engine = create_async_engine(
    os.environ["DATABASE_URL"], pool_size=12, max_overflow=4, pool_pre_ping=True
)
admin = os.environ["ADMIN_KEY"]
moderator = os.environ["MODERATOR_KEY"]
if min(len(admin), len(moderator)) < 12 or admin == moderator:
    raise RuntimeError("Укажите два разных секрета длиной от 12 символов")


async def create(code, template):
    if template is None:
        async with engine.connect() as conn:
            template = await conn.scalar(text("SELECT content FROM events WHERE code='demo'"))
        if not template:
            raise HTTPException(409, "Сначала загрузите шаблон репетиции")

    content = Content.model_validate(template)
    counts = content.counters()
    template = content.model_dump()
    async with engine.begin() as conn:
        return await conn.scalar(
            text("""INSERT INTO events(code,content,counts)
            VALUES (:code,cast(:content as jsonb),cast(:counts as jsonb))
            ON CONFLICT DO NOTHING RETURNING code"""),
            {"code": code, "content": json.dumps(template), "counts": json.dumps(counts)},
        )


@asynccontextmanager
async def lifespan(app):
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
api = APIRouter(prefix="/api")
failures = deque()


def access(authorization: str = Header(default="")):
    now = monotonic()
    while failures and failures[0] < now - 60:
        failures.popleft()
    if len(failures) >= 20:
        raise HTTPException(429, "Повторите вход через минуту")
    for secret, role in [(admin, "admin"), (moderator, "moderator")]:
        if secrets.compare_digest(authorization.encode(), f"Bearer {secret}".encode()):
            return role
    failures.append(now)
    raise HTTPException(401, "Проверьте код доступа")


def manager(role: Annotated[str, Depends(access)]):
    if role != "admin":
        raise HTTPException(403, "Нужен доступ организатора")


@app.middleware("http")
async def restrict(request: Request, call_next):
    if request.method == "POST" and (
        request.headers.get("sec-fetch-site") == "cross-site"
        or request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return JSONResponse({"detail": "Запрос отклонён"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    detail = "Проверьте формат данных"
    first = exc.errors()[0]
    if first["type"] == "value_error":
        detail = str(first["ctx"]["error"])
    return JSONResponse({"detail": detail}, 422)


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


class Edit(Input):
    content: Content
    revision: int = Field(ge=1)


class NewEvent(Input):
    content: Content | None = None
    code: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")


class Settings(Input):
    state: Literal["open", "closed", "archived"]
    published: bool


class Vote(Input):
    revision: int = Field(default=1, ge=1)
    token: UUID
    answers: list[Annotated[StrictInt, Field(ge=0, le=19)]] = Field(min_length=1, max_length=200)
    phrase: str = Field(default="", max_length=44)

    @field_validator("phrase")
    @classmethod
    def normalize(cls, value):
        value = re.sub(" +", " ", value.strip().lower())
        if value and not re.fullmatch("[а-яё][а-яё –-]+", value):
            raise ValueError("Недопустимая фраза")
        return value


class Decision(Input):
    phrase: str = Field(max_length=44)
    approve: bool


@api.get("/health")
async def health():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1 FROM events LIMIT 1"))
    return {"ok": True}


def require(row):
    if row is None:
        raise HTTPException(404, "Мероприятие не найдено")
    return row


@api.get("/events/{code}")
async def event(code: str):
    async with engine.connect() as conn:
        row = require(
            (
                await conn.execute(
                    text("SELECT content,state,revision FROM events WHERE code=:code"),
                    {"code": code},
                )
            ).first()
        )
        return {
            **Content.model_validate(row.content).model_dump(),
            "state": row.state,
            "revision": row.revision,
        }


@api.post("/admin/{code}/content", dependencies=[Depends(manager)])
async def edit_content(code: str, data: Edit):
    async with engine.begin() as conn:
        current = require(
            (
                await conn.execute(
                    text("SELECT revision,n FROM events WHERE code=:code FOR UPDATE"),
                    {"code": code},
                )
            ).first()
        )
        if current.n:
            raise HTTPException(409, "Уже есть анкеты. Сохраните изменения как новое мероприятие.")
        if current.revision != data.revision:
            raise HTTPException(
                409, "Коллега уже изменил вопросы. Откройте редактор заново или сохраните копию."
            )
        await conn.execute(
            text("""UPDATE events SET content=cast(:content AS jsonb),
            counts=cast(:counts as jsonb), revision=revision+1 WHERE code=:code"""),
            {
                "code": code,
                "content": data.content.model_dump_json(),
                "counts": json.dumps(data.content.counters()),
            },
        )
    return {"revision": data.revision + 1}


@api.post("/events/{code}/vote")
async def vote(code: str, data: Vote):
    async with engine.execution_options(isolation_level="AUTOCOMMIT").connect() as conn:
        status = await conn.scalar(
            text("""WITH locked AS MATERIALIZED
                (SELECT revision FROM events WHERE code=:code FOR UPDATE)
                SELECT CASE WHEN revision=:revision THEN submit_vote(:code,:token,:answers,:phrase)
                ELSE 412 END FROM locked"""),
            {"code": code, **data.model_dump()},
        )
        require(status)
        if status != 200:
            raise HTTPException(
                status,
                {
                    404: "Мероприятие не найдено",
                    409: "Приём ответов закрыт",
                    412: "Вопросы изменились. Обновите страницу и заполните новую анкету.",
                    422: "Недопустимый вариант ответа",
                }[status],
            )
    return {"accepted": True}


@api.get("/events/{code}/stats")
async def stats(code: str):
    async with engine.connect() as conn:
        row = require(
            (
                await conn.execute(
                    text("""SELECT n,state,published,revision,
            CASE WHEN published AND n>=10 THEN counts END AS rows,
            CASE WHEN published THEN (SELECT jsonb_object_agg(phrase,amount) FROM phrases
                WHERE event=:code AND approved) END AS tags
            FROM events WHERE code=:code"""),
                    {"code": code},
                )
            ).first()
        )
        return {
            "n": row.n,
            "revision": row.revision,
            "state": row.state,
            "published": row.published,
            "rows": row.rows,
            "tags": row.tags or {},
        }


@api.get("/admin")
async def events(role: Annotated[str, Depends(access)]):
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT code,state,published,n FROM events ORDER BY created_at DESC")
        )
        return {"role": role, "events": rows.mappings().all()}


@api.post("/admin", dependencies=[Depends(manager)])
async def add(data: NewEvent):
    if not await create(data.code, data.content.model_dump() if data.content else None):
        raise HTTPException(409, "Такой код уже используется")
    return {"code": data.code}


@api.post("/admin/{code}", dependencies=[Depends(manager)])
async def settings(code: str, data: Settings):
    async with engine.begin() as conn:
        require(
            await conn.scalar(
                text(
                    "UPDATE events SET state=:state,published=:published WHERE code=:code RETURNING code"
                ),
                dict(code=code, **data.model_dump()),
            )
        )
    return {"ok": True}


@api.get("/admin/{code}/queue", dependencies=[Depends(access)])
async def queue(code: str):
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT phrase,amount FROM phrases WHERE event=:code AND NOT approved ORDER BY phrase"
            ),
            {"code": code},
        )
        return result.mappings().all()


@api.post("/admin/{code}/queue", dependencies=[Depends(access)])
async def decide(code: str, data: Decision):
    action = "UPDATE phrases SET approved=true" if data.approve else "DELETE FROM phrases"
    async with engine.begin() as conn:
        result = await conn.execute(
            text(action + " WHERE event=:code AND phrase=:phrase AND NOT approved"),
            {"code": code, "phrase": data.phrase},
        )
        if not result.rowcount:
            raise HTTPException(409, "Фраза уже обработана. Обновите список")
    return {"ok": True}


app.include_router(api)
