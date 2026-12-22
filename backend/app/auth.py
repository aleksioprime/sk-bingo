import asyncio
import hashlib
import os
import secrets
from collections import deque
from time import monotonic
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from app.content import Input

engine = create_async_engine(
    os.environ["DATABASE_URL"], pool_size=12, max_overflow=4, pool_pre_ping=True
)
router = APIRouter()
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe(32))
workers = asyncio.Semaphore(2)
attempts = deque()
cookie = "bingo_session"
fields = "id,login,is_admin,is_active,moderator_for,display_name"
Login = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=40,
        pattern=r"^(?:[a-zA-Z0-9._-]{3,40}|[a-zA-Z0-9._+-]+@[a-zA-Z0-9-]+(?:[.][a-zA-Z0-9-]+)+)$",
    ),
]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Password = Annotated[str, Field(min_length=12, max_length=256)]


class Credentials(Input):
    login: Login
    password: str = Field(min_length=1, max_length=256)


class NewUser(Input):
    display_name: DisplayName = ""
    login: Login
    password: Password
    is_admin: bool = False


class Identity(Input):
    login: Login | None = None
    display_name: DisplayName | None = None


class Change(Identity):
    make_organizer: bool = False
    is_active: bool
    is_admin: bool
    password: Password | None = None


class ProfileChange(Identity):
    previous: str | None = Field(default=None, min_length=1, max_length=256)


class PasswordChange(Identity):
    previous: str = Field(min_length=1, max_length=256)
    password: Password


def digest(request):
    return hashlib.sha256(request.cookies.get(cookie, "").encode()).hexdigest()


async def optional_access(request: Request):
    if not request.cookies.get(cookie):
        return None
    async with engine.connect() as conn:
        return (
            (
                await conn.execute(
                    text(f"""SELECT {fields} FROM users JOIN sessions ON user_id=id
        WHERE digest=:token AND expires_at>now() AND is_active"""),
                    {"token": digest(request)},
                )
            )
            .mappings()
            .first()
        )


async def access(request: Request):
    user = await optional_access(request)
    if not user:
        raise HTTPException(401, "Войдите в учётную запись")
    return user


User = Annotated[dict, Depends(access)]


def manager(user: User):
    if user.moderator_for:
        raise HTTPException(403, "Нужен доступ организатора")
    return user


Organizer = Annotated[dict, Depends(manager)]


def administrator(user: User):
    if not user.is_admin:
        raise HTTPException(403, "Нужен доступ администратора")


async def permitted(code: str, user: User):
    async with engine.connect() as conn:
        if not await conn.scalar(
            text("""SELECT 1 FROM events WHERE template_code IS NOT NULL AND code=:code
                AND (:all OR owner_id=:uid)"""),
            {"code": code, "all": user.is_admin, "uid": user.moderator_for or user.id},
        ):
            raise HTTPException(403, "Нет доступа к этой сессии")


async def template_owner(user: Organizer, code: str):
    if user.is_admin:
        return
    async with engine.connect() as conn:
        if not await conn.scalar(
            text("SELECT 1 FROM templates WHERE code=:code AND owner_id=:uid"),
            {"code": code, "uid": user.id},
        ):
            raise HTTPException(403, "Нет доступа к этому шаблону")


async def owner(user: Organizer, code: str):
    await permitted(code, user)


async def verify(login, password):
    now = monotonic()
    while attempts and attempts[0][0] < now - 60:
        attempts.popleft()
    if len(attempts) >= 60 or sum(name == login for _, name in attempts) >= 10:
        raise HTTPException(429, "Повторите вход через минуту")
    attempts.append((now, login))
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT id,password_hash FROM users WHERE login=:login AND is_active"),
                {"login": login},
            )
        ).first()
    async with workers:
        try:
            await asyncio.to_thread(hasher.verify, row.password_hash if row else dummy, password)
        except VerifyMismatchError:
            raise HTTPException(401, "Проверьте логин и пароль") from None
    if not row:
        raise HTTPException(401, "Проверьте логин и пароль")
    if (now, login) in attempts:
        attempts.remove((now, login))
    return row


async def encode(password):
    async with workers:
        return await asyncio.to_thread(hasher.hash, password)


@router.post("/login")
async def login(data: Credentials, request: Request, response: Response):
    row = await verify(data.login, data.password)
    token = secrets.token_urlsafe(32)
    async with engine.begin() as conn:
        user = (
            (
                await conn.execute(
                    text(f"""SELECT {fields} FROM users WHERE id=:id AND
            is_active AND password_hash=:password_hash FOR UPDATE"""),
                    dict(row._mapping),
                )
            )
            .mappings()
            .first()
        )
        if not user:
            raise HTTPException(401, "Войдите заново")
        await conn.execute(
            text("DELETE FROM sessions WHERE expires_at<=now() OR digest=:old"),
            {"old": digest(request)},
        )
        await conn.execute(
            text("INSERT INTO sessions(digest,user_id) VALUES (:token,:id)"),
            {"token": hashlib.sha256(token.encode()).hexdigest(), "id": row.id},
        )
    response.set_cookie(
        cookie,
        token,
        max_age=43200,
        httponly=True,
        samesite="lax",
        secure=request.url.hostname not in ("localhost", "127.0.0.1", "testserver", "::1"),
    )
    return user


@router.get("/me")
async def me(user: User):
    return user


@router.post("/logout")
async def logout(request: Request, response: Response):
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM sessions WHERE digest=:token"), {"token": digest(request)}
        )
    response.delete_cookie(cookie)
    return {"ok": True}


async def update_identity(conn, uid, data: Identity):
    if data.login is None and data.display_name is None:
        return
    try:
        await conn.execute(
            text("""
            UPDATE users SET login=coalesce(:login,login),display_name=coalesce(:name,display_name)
            WHERE id=:uid"""),
            {"uid": uid, "login": data.login, "name": data.display_name},
        )
    except IntegrityError as exc:
        if exc.orig.sqlstate == "23505":
            raise HTTPException(409, "Этот логин занят") from exc
        raise


@router.post("/profile")
async def save_profile(data: ProfileChange, user: User, request: Request):
    if data.login is not None:
        if not user.is_admin:
            raise HTTPException(403, "Логин меняет администратор")
        if not data.previous:
            raise HTTPException(422, "Подтвердите изменение логина текущим паролем")
        try:
            verified = await verify(user.login, data.previous)
        except HTTPException as exc:
            if exc.status_code == 401:
                raise HTTPException(403, "Проверьте текущий пароль") from exc
            raise
        if verified.id != user.id:
            raise HTTPException(409, "Войдите заново")
    async with engine.begin() as conn:
        current = (
            await conn.execute(
                text("""
            SELECT password_hash, is_admin FROM users JOIN sessions ON user_id=id
            WHERE id=:uid AND digest=:token AND expires_at>now() AND is_active
            FOR UPDATE OF users
        """),
                {"uid": user.id, "token": digest(request)},
            )
        ).first()
        if not current:
            raise HTTPException(401, "Войдите заново")
        if data.login is not None:
            if not current.is_admin or current.password_hash != verified.password_hash:
                raise HTTPException(409, "Войдите заново")
            await conn.execute(
                text("DELETE FROM sessions WHERE user_id=:uid AND digest<>:token"),
                {"uid": user.id, "token": digest(request)},
            )
        await update_identity(conn, user.id, data)
        return (
            (
                await conn.execute(
                    text(f"SELECT {fields} FROM users WHERE id=:uid"), {"uid": user.id}
                )
            )
            .mappings()
            .one()
        )


@router.post("/password")
async def password(data: PasswordChange, user: User):
    if data.login is not None and not user.is_admin:
        raise HTTPException(403, "Логин меняет администратор")
    row = await verify(user.login, data.previous)
    hashed = await encode(data.password)
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                """UPDATE users SET password_hash=:new WHERE id=:id AND password_hash=:old AND is_active"""
            ),
            {"id": user.id, "new": hashed, "old": row.password_hash},
        )
        if not result.rowcount:
            raise HTTPException(409, "Войдите заново")
        await update_identity(conn, user.id, data)
        await conn.execute(text("DELETE FROM sessions WHERE user_id=:id"), {"id": user.id})
    return {"ok": True}


@router.get("/users", dependencies=[Depends(administrator)])
async def users():
    async with engine.connect() as conn:
        return (
            (await conn.execute(text(f"SELECT {fields} FROM users ORDER BY login")))
            .mappings()
            .all()
        )


@router.post("/users", dependencies=[Depends(administrator)])
async def add_user(data: NewUser):
    hashed = await encode(data.password)
    async with engine.begin() as conn:
        uid = await conn.scalar(
            text("""INSERT INTO users(login,password_hash,is_admin,display_name)
            VALUES(:login,:hash,:admin,:name) ON CONFLICT DO NOTHING RETURNING id"""),
            {
                "login": data.login,
                "hash": hashed,
                "admin": data.is_admin,
                "name": data.display_name,
            },
        )
        if not uid:
            raise HTTPException(409, "Этот логин занят")
    return {"id": uid}


@router.post("/users/{uid}", dependencies=[Depends(administrator)])
async def change_user(uid: int, data: Change, user: User):
    if uid == user.id:
        raise HTTPException(409, "Измените свой пароль через профиль. Менять свои права нельзя.")
    if data.make_organizer and (not data.password or data.is_admin):
        raise HTTPException(422, "Для перевода модератора в организаторы задайте новый пароль")
    hashed = await encode(data.password) if data.password else None
    async with engine.begin() as conn:
        await conn.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
        if not await conn.scalar(
            text("SELECT 1 FROM users WHERE id=:uid AND is_admin AND is_active"), {"uid": user.id}
        ):
            raise HTTPException(403, "Нужен доступ администратора")
        result = await conn.execute(
            text("""UPDATE users SET is_active=:active,is_admin=:admin,
            password_hash=coalesce(:hash,password_hash),
            moderator_for=CASE WHEN :convert THEN NULL ELSE moderator_for END
            WHERE id=:uid AND (moderator_for IS NULL OR NOT :admin)
            AND (NOT :convert OR moderator_for IS NOT NULL)"""),
            {
                "active": data.is_active,
                "admin": data.is_admin,
                "hash": hashed,
                "uid": uid,
                "convert": data.make_organizer,
            },
        )
        if not result.rowcount:
            raise HTTPException(404, "Проверьте пользователя и его роль")
        await update_identity(conn, uid, data)
        await conn.execute(text("DELETE FROM sessions WHERE user_id=:uid"), {"uid": uid})
    return {"ok": True}
