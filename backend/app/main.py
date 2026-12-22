import json
import re
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import (
    Field,
    StrictInt,
    field_validator,
)
from sqlalchemy import text

from app.auth import (
    Login,
    Organizer,
    User,
    administrator,
    engine,
    manager,
    optional_access,
    owner,
    permitted,
    router,
    template_owner,
)
from app.content import Content, Input, Labels, Option
from app.exchange import decode_event, export_event
from app.live import invalidate, stream


async def create(code, template: Content, listed, owner_id):
    async with engine.begin() as conn:
        created = await conn.scalar(
            text("""INSERT INTO templates(code,content,listed,owner_id)
            VALUES (:code,cast(:content as jsonb),:listed,:owner_id)
            ON CONFLICT DO NOTHING RETURNING code"""),
            {
                "code": code,
                "content": template.model_dump_json(),
                "listed": listed,
                "owner_id": owner_id,
            },
        )
        if not created:
            raise HTTPException(409, "Этот идентификатор шаблона уже используется")
        return {"code": created}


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


class TemplateSettings(Input):
    listed: bool = True
    code: str = Field(
        default_factory=lambda: "b-" + secrets.token_hex(8), pattern=r"^[a-z0-9][a-z0-9-]{2,39}$"
    )


class NewEvent(TemplateSettings):
    content: Content


class CopyTemplate(TemplateSettings):
    heading: Option | None = None


class Join(Input):
    join_code: str = Field(pattern=r"^[0-9]{6}$")


@api.post("/join")
async def join(data: Join):
    async with engine.connect() as conn:
        code = await conn.scalar(
            text(
                "SELECT code FROM events WHERE join_code=:number AND state='open' AND template_code IS NOT NULL"
            ),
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


class RunSettings(Input):
    end: bool = False
    published: bool | None = None


class DeleteRun(Input):
    confirm_join_code: str = Field(pattern=r"^[0-9]{6}$")
    expected_n: StrictInt = Field(ge=0)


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
        await conn.execute(text("SELECT 1 FROM templates LIMIT 1"))
    return {"ok": True}


def require(row):
    if row is None:
        raise HTTPException(404, "Мероприятие не найдено")
    return row


# The organizer's selection wins. Otherwise prefer the newest open template.
CURRENT = """
WITH active AS (
    SELECT code FROM templates JOIN users ON users.id=:uid
    WHERE listed AND state='open' AND (users.is_admin OR templates.owner_id=:uid)
    ORDER BY (code=selected) DESC NULLS LAST, created_at DESC, code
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
              (SELECT count(*) FROM events r WHERE r.template_code=templates.code) AS runs,
              (SELECT count(*) FROM events r WHERE r.template_code=templates.code AND r.state='open') AS active_count,
              (SELECT r.code FROM events r WHERE r.template_code=templates.code AND r.state='open'
               ORDER BY r.created_at DESC LIMIT 1) AS active_code,
              code IN (SELECT code FROM active) AS current
            FROM templates WHERE listed AND state IN ('open','closed') AND (:all OR owner_id=:uid)
            ORDER BY current DESC, (state='open') DESC, created_at DESC, code
        """
            ),
            Labels().model_dump() | {"uid": user.id, "all": user.is_admin},
        )
        return rows.mappings().all()


@api.get("/events/{code}")
async def event(code: str, viewer: Annotated[dict | None, Depends(optional_access)]):
    return await questionnaire(code, screen=False, viewer=viewer)


async def questionnaire(code: str, *, screen: bool, viewer=None):
    async with engine.connect() as conn:
        row = require(
            (
                await conn.execute(
                    text(
                        """SELECT content,state,revision,join_code,template_code,owner_id
                        FROM events WHERE code=:code AND template_code IS NOT NULL"""
                    ),
                    {"code": code},
                )
            ).first()
        )
        can_manage = (
            viewer and not viewer.moderator_for and (viewer.is_admin or viewer.id == row.owner_id)
        )
        return {
            **Content.model_validate(row.content).model_dump(),
            "state": row.state,
            "revision": row.revision,
            **({"can_manage": True} if can_manage else {}),
            **({"join_code": row.join_code, "template_code": row.template_code} if screen else {}),
        }


@api.get("/admin/{code}/screen", dependencies=[Depends(owner)])
async def projector(code: str):
    return await questionnaire(code, screen=True)


@api.get("/admin/{code}/content", dependencies=[Depends(template_owner)])
async def template_content(code: str):
    async with engine.connect() as conn:
        row = require(
            (
                await conn.execute(
                    text("SELECT content,state,revision FROM templates WHERE code=:code"),
                    {"code": code},
                )
            ).first()
        )
        return {
            **Content.model_validate(row.content).model_dump(),
            "state": row.state,
            "revision": row.revision,
        }


@api.get("/admin/{code}/export", dependencies=[Depends(template_owner)])
async def download(code: str):
    async with engine.connect() as conn:
        raw = require(
            await conn.scalar(
                text("SELECT content FROM templates WHERE code=:code"), {"code": code}
            )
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


@api.post("/admin/{code}/content", dependencies=[Depends(template_owner)])
async def edit_content(code: str, data: Edit):
    async with engine.begin() as conn:
        current = require(
            (
                await conn.execute(
                    text("SELECT revision FROM templates WHERE code=:code FOR UPDATE"),
                    {"code": code},
                )
            ).first()
        )
        if current.revision != data.revision:
            raise HTTPException(
                409, "Коллега уже изменил вопросы. Откройте редактор заново или сохраните копию."
            )
        await conn.execute(
            text(
                """UPDATE templates SET content=cast(:content AS jsonb), revision=revision+1 WHERE code=:code"""
            ),
            {
                "code": code,
                "content": data.content.model_dump_json(),
            },
        )
    return {"revision": data.revision + 1}


@api.post("/events/{code}/vote")
async def vote(code: str, data: Vote):
    async with engine.execution_options(isolation_level="AUTOCOMMIT").connect() as conn:
        status = await conn.scalar(
            text("""WITH locked AS MATERIALIZED
                (SELECT revision FROM events WHERE code=:code AND template_code IS NOT NULL FOR UPDATE)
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
            FROM events WHERE code=:code AND template_code IS NOT NULL"""),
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


@api.get("/events/{code}/stream")
async def live(code: str):
    return StreamingResponse(
        stream(code, stats),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )


class Launch(Input):
    request_id: UUID | None = None
    expected_active: StrictInt | None = Field(default=None, ge=0)


@api.post("/admin/{code}/runs", dependencies=[Depends(template_owner)])
async def launch(code: str, data: Launch | None = None):
    data = data or Launch()
    async with engine.begin() as conn:
        template = require(
            (
                await conn.execute(
                    text("""SELECT content,state
            FROM templates WHERE code=:code FOR UPDATE"""),
                    {"code": code},
                )
            ).first()
        )
        # A retry derives the same immutable run key. The template lock also
        # serializes launches from different tabs with the same active count.
        session = None
        if data.request_id:
            session = "s-" + uuid5(NAMESPACE_URL, f"sk-bingo/{code}/{data.request_id}").hex
            previous = (
                (
                    await conn.execute(
                        text("""
                SELECT code,join_code FROM events WHERE code=:session AND template_code=:code
            """),
                        {"session": session, "code": code},
                    )
                )
                .mappings()
                .first()
            )
            if previous:
                return dict(previous)
        if data.expected_active is not None:
            active = await conn.scalar(
                text("""
                SELECT count(*) FROM events WHERE template_code=:code AND state='open'
            """),
                {"code": code},
            )
            if active != data.expected_active:
                raise HTTPException(
                    409, "Список сессий изменился. Обновите страницу перед запуском."
                )
        if template.state != "open":
            raise HTTPException(409, "Шаблон недоступен для запуска")
        counts = Content.model_validate(template.content).counters()
        for _ in range(12):
            values = {
                "session": session or "s-" + secrets.token_hex(12),
                "join": str(100000 + secrets.randbelow(900000)),
                "template": code,
                "counts": json.dumps(counts),
            }
            created = await conn.scalar(
                text("""INSERT INTO events
                (code,join_code,template_code,content,revision,counts,owner_id,published,listed)
                SELECT :session,:join,code,content,revision,cast(:counts as jsonb),owner_id,published,false
                FROM templates WHERE code=:template ON CONFLICT DO NOTHING RETURNING code"""),
                values,
            )
            if created:
                return {"code": created, "join_code": values["join"]}
        raise HTTPException(503, "Не удалось подобрать код входа. Повторите запуск.")


@api.post("/runs/{code}", dependencies=[Depends(owner)])
async def update_run(code: str, data: RunSettings):
    async with engine.begin() as conn:
        require(
            await conn.scalar(
                text("""UPDATE events SET
            published=coalesce(:published,published),
            state=CASE WHEN :finish AND state='open' THEN 'closed' ELSE state END,
            ended_at=CASE WHEN :finish AND state='open' THEN now() ELSE ended_at END
            WHERE code=:code AND template_code IS NOT NULL RETURNING code"""),
                {"code": code, "published": data.published, "finish": data.end},
            )
        )
    await invalidate(code)
    return {"ok": True}


@api.post("/runs/{code}/delete", dependencies=[Depends(owner)])
async def delete_run(code: str, data: DeleteRun):
    async with engine.begin() as conn:
        params = {"code": code}
        run = require(
            (
                await conn.execute(
                    text("""SELECT state,join_code,n FROM events
                WHERE code=:code AND template_code IS NOT NULL FOR UPDATE"""),
                    params,
                )
            ).first()
        )
        if run.state not in ("closed", "archived"):
            raise HTTPException(409, "Сначала завершите сессию.")
        if run.join_code != data.confirm_join_code or run.n != data.expected_n:
            raise HTTPException(
                409, "Данные сессии изменились. Обновите историю и повторите удаление."
            )
        await conn.execute(text("DELETE FROM submissions WHERE event=:code"), params)
        await conn.execute(text("DELETE FROM phrases WHERE event=:code"), params)
        await conn.execute(text("DELETE FROM events WHERE code=:code"), params)
    await invalidate(code)
    return {"ok": True}


@api.get("/admin")
async def events(
    user: User, event: str | None = None, session: str | None = None, overview: bool = False
):
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                CURRENT
                + f"""SELECT code,state,published,listed,{TITLE} AS title,
                code IN (SELECT code FROM active) AS current,
                coalesce(code=(SELECT selected FROM users WHERE id=:uid),false) AS pinned,
                (SELECT login FROM users WHERE id=owner_id) AS owner,
                CASE WHEN :overview THEN (
                    SELECT to_jsonb(count(*)) FROM events r WHERE r.template_code=templates.code
                ) ELSE coalesce((SELECT jsonb_agg(jsonb_build_object(
                    'code',r.code,'join_code',r.join_code,'state',r.state,'n',r.n,
                    'published',r.published,'started',r.created_at,'ended',r.ended_at,
                    'revision',r.revision,'title',r.content->'labels'->>'heading')
                    ORDER BY r.created_at DESC) FROM events r WHERE r.template_code=templates.code),'[]') END AS runs
                FROM templates WHERE (:all OR owner_id=:scope)
                AND (cast(:event AS text) IS NULL OR code=:event)
                AND (cast(:session AS text) IS NULL OR code=(
                    SELECT template_code FROM events WHERE code=:session
                ))
                ORDER BY current DESC, (state='archived'), created_at DESC,code"""
            ),
            Labels().model_dump()
            | {
                "uid": user.id,
                "all": user.is_admin,
                "scope": user.moderator_for or user.id,
                "session": session,
                "event": event,
                "overview": overview,
            },
        )
        return {"events": rows.mappings().all()}


@api.post("/admin")
async def add(data: NewEvent, user: Organizer):
    return await create(data.code, data.content, data.listed, user.id)


@api.post("/admin/{code}/copy")
async def copy_template(code: str, data: CopyTemplate, user: Organizer):
    async with engine.connect() as conn:
        source = await conn.scalar(
            text("""SELECT content FROM templates
                    WHERE code=:code AND (owner_id=:uid OR :admin)"""),
            {"code": code, "uid": user.id, "admin": user.is_admin},
        )
    if source is None:
        raise HTTPException(403, "Нет доступа к этому шаблону")
    content = Content.model_validate(source)
    if data.heading is not None:
        content.labels.heading = data.heading
    return await create(data.code, content, data.listed, user.id)


class Transfer(Input):
    owner: Login
    expected_owner: Login


@api.post("/admin/{code}/owner", dependencies=[Depends(administrator)])
async def transfer(code: str, data: Transfer, user: User):
    async with engine.begin() as conn:
        current = require(
            await conn.scalar(
                text("""
            SELECT owner_id FROM templates WHERE code=:code FOR UPDATE
        """),
                {"code": code},
            )
        )
        if not await conn.scalar(
            text("""
            SELECT 1 FROM users WHERE id=:uid AND is_admin AND is_active FOR SHARE
        """),
            {"uid": user.id},
        ):
            raise HTTPException(403, "Нужен доступ администратора")
        if not await conn.scalar(
            text("""
            SELECT 1 FROM users WHERE id=:uid AND login=:login FOR SHARE
        """),
            {"uid": current, "login": data.expected_owner},
        ):
            raise HTTPException(409, "Владелец изменился. Обновите страницу.")
        target = await conn.scalar(
            text("""
            SELECT id FROM users WHERE login=:login AND is_active AND moderator_for IS NULL FOR SHARE
        """),
            {"login": data.owner},
        )
        if not target:
            raise HTTPException(422, "Выберите действующего организатора")
        if await conn.scalar(
            text("SELECT 1 FROM events WHERE template_code=:code LIMIT 1"), {"code": code}
        ):
            raise HTTPException(409, "Передавать можно только шаблоны без истории сессий")
        await conn.execute(
            text("UPDATE templates SET owner_id=:uid WHERE code=:code"),
            {"uid": target, "code": code},
        )
        await conn.execute(
            text("""
            UPDATE users SET selected=NULL WHERE selected=:code AND id=:uid AND NOT is_admin AND id<>:target
        """),
            {"code": code, "uid": current, "target": target},
        )
    return {"ok": True}


@api.post("/admin/{code}", dependencies=[Depends(template_owner)])
async def settings(code: str, data: Settings, user: Organizer):
    async with engine.begin() as conn:
        listed = require(
            await conn.scalar(
                text("""UPDATE templates SET state=:state,published=:published,
                listed=coalesce(:listed,listed) WHERE code=:code RETURNING listed"""),
                {"code": code, **data.model_dump()},
            )
        )
        if data.state != "open" and await conn.scalar(
            text("SELECT 1 FROM events WHERE template_code=:code AND state='open' LIMIT 1"),
            {"code": code},
        ):
            raise HTTPException(409, "Сначала завершите открытые сессии этого шаблона")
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
    await invalidate(code)
    return {"ok": True}


app.include_router(api)
