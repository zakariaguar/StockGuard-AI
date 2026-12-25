"""Opaque browser sessions. Only token digests are persisted."""
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from threading import BoundedSemaphore
from typing import Literal

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field, SecretStr, field_validator
from sqlalchemy import Column, DateTime, ForeignKey, Integer, MetaData, String, Table, delete, select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.exc import IntegrityError

from src import database as db
from .schemas import RequestModel

production = os.getenv("STOCKGUARD_ENV", "local") == "production"
cookie = "__Host-sg" if production else "sg_session"
lifetime = timedelta(hours=8)
hasher = PasswordHasher(type=Type.ID, memory_cost=65536, time_cost=3, parallelism=2)
dummy_hash = hasher.hash(secrets.token_hex(24))
slots = BoundedSemaphore(2)
metadata = MetaData()
sessions = Table("web_sessions", metadata,
                 Column("digest", String(64), primary_key=True),
                 Column("user_id", db.User.id.type, ForeignKey(db.User.id, ondelete="CASCADE"), nullable=False, index=True),
                 Column("expires", DateTime, nullable=False, index=True))
attempts = Table("web_attempts", metadata,
                 Column("bucket", String(64), primary_key=True),
                 Column("until", DateTime, nullable=False, index=True),
                 Column("hits", Integer, nullable=False))


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Login(RequestModel):
    email: str = Field(max_length=254)
    password: SecretStr = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        import re
        email = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email):
            raise ValueError("email")
        return email


class Signup(Login):
    full_name: str = Field(min_length=1, max_length=150)
    store_name: str = Field(min_length=1, max_length=150)
    confirmation: SecretStr = Field(max_length=256)
    currency: Literal["MAD", "EUR", "USD", "GBP", "CAD", "XOF", "TND"]


def browser_request(request: Request):
    if request.headers.get("x-stockguard-request") != "1" or (production and not request.headers.get("origin")):
        raise HTTPException(403, "request_rejected")


def check_rate(sf, request, email, signup):
    peer = request.client.host if request.client else "unknown"
    keys = [(digest("signup:"+peer), 12)] if signup else [
        (digest("ip:"+peer), 60), (digest("login:"+email), 8)]
    start = now()
    with sf.begin() as s:
        s.execute(delete(attempts).where(attempts.c.until <= start))
        s.execute(delete(sessions).where(sessions.c.expires <= start))
        for key, limit in keys:
            stmt = insert(attempts).values(bucket=key, until=start+timedelta(minutes=15), hits=1)
            s.execute(stmt.on_duplicate_key_update(hits=attempts.c.hits+1))
            count = s.scalar(select(attempts.c.hits).where(attempts.c.bucket == key).with_for_update())
            if count > limit:
                raise HTTPException(429, "wait_before_retry")


def token_key(request):
    return digest(request.cookies.get(cookie, ""))


def current_store(request, sf):
    if request.method not in ("GET", "HEAD"):
        browser_request(request)
    if request.headers.get("x-stockguard-workspace") is not None:
        raise HTTPException(403, "server_scope_only")
    with sf() as s:
        stmt = (select(db.Store.code).select_from(sessions)
                .join(db.User, sessions.c.user_id == db.User.id)
                .join(db.Store, db.Store.owner_user_id == db.User.id)
                .where(sessions.c.digest == token_key(request), sessions.c.expires > now(),
                       db.User.is_active.is_(True), db.Store.id == db.User.default_store_id,
                       db.Store.is_demo.is_(False)))
        code = s.scalar(stmt)
        if not code:
            raise HTTPException(401, "sign_in")
        return code


def routes(factory):
    router = APIRouter(prefix="/auth", dependencies=[Depends(browser_request)])

    @router.post("/register", status_code=201)
    def register(data: Signup, request: Request, sf=Depends(factory)):
        password = data.password.get_secret_value()
        if len(password) < 12 or not password.strip() or password != data.confirmation.get_secret_value():
            raise HTTPException(422, "password_check")
        if not data.full_name.strip() or not data.store_name.strip():
            raise HTTPException(422, "invalid_name")
        check_rate(sf, request, data.email, True)
        with slots:
            hashed = hasher.hash(password)
        try:
            with sf.begin() as s:
                user = db.User(email=data.email, full_name=data.full_name.strip(), password_hash=hashed)
                s.add(user)
                s.flush()
                shop = db.Store(code="SG-"+secrets.token_hex(16), owner_user_id=user.id,
                                name=data.store_name.strip(), currency=data.currency, is_demo=False)
                s.add(shop)
                s.flush()
                user.default_store_id = shop.id
        except IntegrityError:
            raise HTTPException(409, "account_unavailable") from None
        return {"created": True}

    @router.post("/login")
    def login(data: Login, request: Request, response: Response, sf=Depends(factory)):
        check_rate(sf, request, data.email, False)
        token = secrets.token_urlsafe(32)
        with sf.begin() as s:
            user = s.scalar(select(db.User).join(db.Store, db.Store.owner_user_id == db.User.id)
                            .where(db.User.email == data.email, db.User.is_active.is_(True),
                                   db.Store.id == db.User.default_store_id, db.Store.is_demo.is_(False)))
            with slots:
                try:
                    hasher.verify(user.password_hash if user else dummy_hash, data.password.get_secret_value())
                except (VerificationError, InvalidHashError):
                    raise HTTPException(401, "invalid_login") from None
            if not user:
                raise HTTPException(401, "invalid_login")
            s.execute(delete(attempts).where(attempts.c.bucket == digest("login:"+data.email)))
            s.execute(delete(sessions).where(sessions.c.digest == token_key(request)))
            s.execute(sessions.insert().values(digest=digest(token), user_id=user.id, expires=now()+lifetime))
        response.set_cookie(cookie, token, max_age=int(lifetime.total_seconds()), httponly=True,
                            secure=production, samesite="strict", path="/")
        return {"signed_in": True, "expires_in": int(lifetime.total_seconds())}

    @router.post("/logout")
    def logout(request: Request, response: Response, sf=Depends(factory)):
        with sf.begin() as s:
            s.execute(delete(sessions).where(sessions.c.digest == token_key(request)))
        response.delete_cookie(cookie, path="/", secure=production, httponly=True, samesite="strict")
        return {"signed_out": True}

    return router
