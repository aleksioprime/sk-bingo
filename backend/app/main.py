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
    Field,
    StrictInt,
    field_validator,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.content import Content, Input, Labels
from app.exchange import decode_event, export_event

engine = create_async_engine(
    os.environ["DATABASE_URL"], pool_size=12, max_overflow=4, pool_pre_ping=True
)
admin = os.environ["ADMIN_KEY"]
moderator = os.environ["MODERATOR_KEY"]
if min(len(admin), len(moderator)) < 12 or admin == moderator:
    raise RuntimeError("Укажите два разных секрета длиной от 12 символов")


async def create(code, template, listed):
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
            text("""INSERT INTO events(code,content,counts,listed)
            VALUES (:code,cast(:content as jsonb),cast(:counts as jsonb),:listed)
            ON CONFLICT DO NOTHING RETURNING code"""),
            {
                "code": code,
                "content": json.dumps(template),
                "counts": json.dumps(counts),
                "listed": listed,
            },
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


class Edit(Input):
    content: Content
    revision: int = Field(ge=1)


class NewEvent(Input):
    listed: bool = True
    content: Content | None = None
    code: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")


class Settings(Input):
    listed: bool | None = None
    make_current: bool | None = None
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


# The organizer's selection wins. Otherwise prefer the newest open event over demo.
CURRENT = """
WITH active AS (
    SELECT code FROM events CROSS JOIN catalog
    WHERE listed AND state='open'
    ORDER BY (code=selected) DESC NULLS LAST, (code='demo'), created_at DESC, code
    LIMIT 1
)
"""
TITLE = "COALESCE(content->'labels'->>'heading', :heading)"


@api.get("/events")
async def directory():
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                CURRENT
                + f"""
            SELECT code, state, published, {TITLE} AS title,
              coalesce(content->'labels'->>'occasion', :occasion) AS occasion,
              coalesce(content->'labels'->>'subtitle', :subtitle) AS subtitle,
              jsonb_array_length(content->'R') AS rounds,
              jsonb_array_length(content->'short') AS questions,
              code IN (SELECT code FROM active) AS current
            FROM events WHERE listed AND state IN ('open','closed')
            ORDER BY current DESC, (state='open') DESC, (code='demo'), created_at DESC, code
        """
            ),
            Labels().model_dump(),
        )
        return rows.mappings().all()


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


@api.get("/admin/{code}/export", dependencies=[Depends(manager)])
async def download(code: str):
    async with engine.connect() as conn:
        raw = require(
            await conn.scalar(text("SELECT content FROM events WHERE code=:code"), {"code": code})
        )
    return JSONResponse(
        export_event(Content.model_validate(raw)),
        headers={"Content-Disposition": f'attachment; filename="bingo-{code}.json"'},
    )


@api.post("/admin/json/preview", dependencies=[Depends(manager)])
async def preview(request: Request):
    raw = await request.body()
    try:
        return decode_event(raw)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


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
            text(
                CURRENT
                + f"""SELECT code,state,published,n,listed,{TITLE} AS title,
        code IN (SELECT code FROM active) AS current,
        coalesce(code=(SELECT selected FROM catalog),false) AS pinned
        FROM events ORDER BY current DESC, (state='archived'), created_at DESC,code"""
            ),
            Labels().model_dump(),
        )
        return {"role": role, "events": rows.mappings().all()}


@api.post("/admin", dependencies=[Depends(manager)])
async def add(data: NewEvent):
    if not await create(
        data.code, data.content.model_dump() if data.content else None, data.listed
    ):
        raise HTTPException(409, "Такой код уже используется")
    return {"code": data.code}


@api.post("/admin/{code}", dependencies=[Depends(manager)])
async def settings(code: str, data: Settings):
    async with engine.begin() as conn:
        listed = require(
            await conn.scalar(
                text("""UPDATE events SET state=:state,published=:published,
                listed=coalesce(:listed,listed) WHERE code=:code RETURNING listed"""),
                {"code": code, **data.model_dump()},
            )
        )
        if data.make_current:
            if not listed or data.state != "open":
                raise HTTPException(409, "Текущим можно сделать только открытое бинго на главной.")
            await conn.execute(text("UPDATE catalog SET selected=:code"), {"code": code})
        elif data.make_current is False or not listed or data.state != "open":
            await conn.execute(
                text("UPDATE catalog SET selected=NULL WHERE selected=:code"), {"code": code}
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
