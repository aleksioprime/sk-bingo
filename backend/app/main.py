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
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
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

    counts = [[0] * len(r["opts"]) for r in template["R"][:4] for _ in r["q"]]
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
    return JSONResponse({"detail": "Проверьте формат данных"}, 422)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Round(Input):
    title: str
    q: list[str] = Field(min_length=4, max_length=4)
    opts: list[str]


class Content(Input):
    R: list[Round] = Field(min_length=5, max_length=5)
    short: list[str] = Field(min_length=20, max_length=20)
    hints: list[str] = Field(min_length=4, max_length=4)
    seeds: list[str] = Field(min_length=1)
    themes: list[str] = Field(min_length=5, max_length=5)
    empty: list[str] = Field(min_length=5, max_length=5)
    stories: list[list[str]] = Field(min_length=20, max_length=20)
    reflection: str
    stem: str

    @field_validator("R")
    @classmethod
    def check_options(cls, value):
        if [len(r.opts) for r in value] != [5, 5, 5, 4, 3]:
            raise ValueError("Неверное количество вариантов")
        return value


class NewEvent(Input):
    content: Content | None = None
    code: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")


class Settings(Input):
    state: Literal["open", "closed", "archived"]
    published: bool


class Vote(Input):
    token: UUID
    answers: list[StrictInt] = Field(min_length=16, max_length=16)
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
                    text("SELECT content,state FROM events WHERE code=:code"), {"code": code}
                )
            ).first()
        )
        return {**row.content, "state": row.state}


@api.post("/events/{code}/vote")
async def vote(code: str, data: Vote):
    async with engine.execution_options(isolation_level="AUTOCOMMIT").connect() as conn:
        status = await conn.scalar(
            text("SELECT submit_vote(:code,:token,:answers,:phrase)"),
            {"code": code, **data.model_dump()},
        )
        if status != 200:
            raise HTTPException(
                status,
                {
                    404: "Мероприятие не найдено",
                    409: "Приём ответов закрыт",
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
                    text("""SELECT n,state,published,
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
