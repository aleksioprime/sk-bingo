import json
import re
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import (
    Field,
    StrictInt,
    field_validator,
)
from sqlalchemy import text

from app.auth import Organizer, User, engine, manager, owner, permitted, router
from app.content import Content, Input, Labels
from app.exchange import decode_event, export_event


async def create(code, template, listed, owner_id):
    if template is None:
        async with engine.connect() as conn:
            template = await conn.scalar(text("SELECT content FROM events WHERE code='demo'"))
        if not template:
            raise HTTPException(409, "Сначала загрузите шаблон репетиции")

    content = Content.model_validate(template)
    values = {
        "code": code,
        "content": content.model_dump_json(),
        "counts": json.dumps(content.counters()),
        "listed": listed,
        "owner_id": owner_id,
    }
    async with engine.begin() as conn:
        for _ in range(12):
            values["join_code"] = str(100000 + secrets.randbelow(900000))
            created = await conn.scalar(
                text("""INSERT INTO events(code,content,counts,listed,owner_id,join_code)
                VALUES (:code,cast(:content as jsonb),cast(:counts as jsonb),:listed,:owner_id,:join_code)
                ON CONFLICT DO NOTHING RETURNING code"""),
                values,
            )
            if created:
                return {"code": created, "join_code": values["join_code"]}
            if await conn.scalar(text("SELECT 1 FROM events WHERE code=:code"), {"code": code}):
                raise HTTPException(409, "Этот адрес уже используется")
        raise HTTPException(503, "Не удалось подобрать код входа. Повторите создание.")


@asynccontextmanager
async def lifespan(app):
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
api = APIRouter(prefix="/api")
api.include_router(router)


@app.middleware("http")
async def restrict(request: Request, call_next):
    if request.method == "POST" and (
        request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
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
    code: str = Field(
        default_factory=lambda: "b-" + secrets.token_hex(8), pattern=r"^[a-z0-9][a-z0-9-]{2,39}$"
    )


class Join(Input):
    join_code: str = Field(pattern=r"^[0-9]{6}$")


@api.post("/join")
async def join(data: Join):
    async with engine.connect() as conn:
        code = await conn.scalar(
            text("SELECT code FROM events WHERE join_code=:number AND state='open'"),
            {"number": data.join_code},
        )
    if not code:
        raise HTTPException(404, "Проверьте код у ведущего. Возможно, приём ответов уже закрыт.")
    return {"code": code}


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
    SELECT code FROM events JOIN users ON users.id=:uid
    WHERE listed AND state='open' AND (users.is_admin OR events.owner_id=:uid)
    ORDER BY (code=selected) DESC NULLS LAST, (code='demo'), created_at DESC, code
    LIMIT 1
)
"""
TITLE = "COALESCE(content->'labels'->>'heading', :heading)"


@api.get("/events")
async def directory(user: Organizer):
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
            FROM events WHERE listed AND state IN ('open','closed') AND (:all OR owner_id=:uid)
            ORDER BY current DESC, (state='open') DESC, (code='demo'), created_at DESC, code
        """
            ),
            Labels().model_dump() | {"uid": user.id, "all": user.is_admin},
        )
        return rows.mappings().all()


@api.get("/events/{code}")
async def event(code: str):
    return await questionnaire(code, screen=False)


async def questionnaire(code: str, *, screen: bool):
    async with engine.connect() as conn:
        row = require(
            (
                await conn.execute(
                    text("SELECT content,state,revision,join_code FROM events WHERE code=:code"),
                    {"code": code},
                )
            ).first()
        )
        return {
            **Content.model_validate(row.content).model_dump(),
            "state": row.state,
            "revision": row.revision,
            **({"join_code": row.join_code} if screen else {}),
        }


@api.get("/admin/{code}/screen", dependencies=[Depends(owner)])
async def projector(code: str):
    return await questionnaire(code, screen=True)


@api.get("/admin/{code}/export", dependencies=[Depends(owner)])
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


@api.post("/admin/{code}/content", dependencies=[Depends(owner)])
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
async def events(user: User):
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                CURRENT
                + f"""SELECT code,state,published,n,listed,join_code,{TITLE} AS title,
        code IN (SELECT code FROM active) AS current,
        coalesce(code=(SELECT selected FROM users WHERE id=:uid),false) AS pinned, (SELECT login FROM users WHERE id=owner_id) AS owner
        FROM events WHERE :all OR owner_id=:scope ORDER BY current DESC, (state='archived'), created_at DESC,code"""
            ),
            Labels().model_dump()
            | {"uid": user.id, "all": user.is_admin, "scope": user.moderator_for or user.id},
        )
        return {"events": rows.mappings().all()}


@api.post("/admin")
async def add(data: NewEvent, user: Organizer):
    return await create(data.code, data.content, data.listed, user.id)


@api.post("/admin/{code}", dependencies=[Depends(owner)])
async def settings(code: str, data: Settings, user: Organizer):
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
            await conn.execute(
                text("UPDATE users SET selected=:code WHERE id=:uid"),
                {"code": code, "uid": user.id},
            )
        elif not listed or data.state != "open":
            await conn.execute(
                text("UPDATE users SET selected=NULL WHERE selected=:code"), {"code": code}
            )
        elif data.make_current is False:
            await conn.execute(
                text("UPDATE users SET selected=NULL WHERE selected=:code AND id=:uid"),
                {"code": code, "uid": user.id},
            )
    return {"ok": True}


@api.get("/admin/{code}/queue", dependencies=[Depends(permitted)])
async def queue(code: str):
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT phrase,amount FROM phrases WHERE event=:code AND NOT approved ORDER BY phrase"
            ),
            {"code": code},
        )
        return result.mappings().all()


@api.post("/admin/{code}/queue", dependencies=[Depends(permitted)])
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
