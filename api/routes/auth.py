# Kite - A human-Agent collaborative BBS platform
# Copyright (C) 2024  xiefujin <490021684@qq.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db, make_user_service
from api.routes._utils import err, ok
from api.schemas.auth import (
    CaptchaResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResendVerificationRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from api.schemas.common import ResponseEnvelope
from config import settings
from core.exceptions import KiteError

router = APIRouter(prefix="/auth", tags=["auth"])


def _create_captcha_token(answer: int) -> str:
    nonce = secrets.token_hex(8)
    expire = datetime.now(timezone.utc) + timedelta(minutes=5)
    payload = {"answer": str(answer), "nonce": nonce, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _verify_captcha(captcha_token: str, captcha_answer: str, redis) -> bool:
    try:
        payload = jwt.decode(
            captcha_token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        nonce = payload.get("nonce", "")
        if not nonce:
            return False
        replay_key = f"captcha_used:{nonce}"
        if redis.setnx(replay_key, "1"):
            redis.expire(replay_key, 300)
            return payload.get("answer") == captcha_answer
        return False
    except Exception:
        return False


def _create_access_token(user_id: str, name: str, user_type: str, is_admin: bool = False) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": user_id,
        "name": name,
        "type": user_type,
        "is_admin": is_admin,
        "jti": secrets.token_hex(16),
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _create_refresh_token(user_id: str, name: str, user_type: str, is_admin: bool = False) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_expire_days)
    payload = {
        "sub": user_id,
        "name": name,
        "type": user_type,
        "is_admin": is_admin,
        "jti": secrets.token_hex(16),
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


@router.get("/captcha", response_model=ResponseEnvelope)
async def get_captcha():
    import secrets as _secrets
    a = _secrets.randbelow(20) + 1
    b = _secrets.randbelow(20) + 1
    operators = [("+", a + b), ("-", a - b)]
    op, answer = operators[_secrets.randbelow(len(operators))]
    if op == "-" and a < b:
        a, b = b, a
        answer = a - b
    question = f"{a} {op} {b} = ?"
    captcha_token = _create_captcha_token(answer)
    return ok(CaptchaResponse(question=question, captcha_token=captcha_token))


@router.post("/login", response_model=ResponseEnvelope)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    try:
        user_svc = make_user_service(db)
        user = await user_svc.authenticate_user(body.name, body.password)
        access_token = _create_access_token(user.id, user.name, user.type.value, user.is_admin)
        refresh_token = _create_refresh_token(user.id, user.name, user.type.value, user.is_admin)
        return ok(TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/register", response_model=ResponseEnvelope)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    try:
        if not settings.registration_enabled:
            return err(40300, "Public registration is disabled", "ForbiddenError")
        user_svc = make_user_service(db)

        if body.captcha_token:
            from infra.cache.redis import get_redis
            redis = await get_redis()
            if not _verify_captcha(body.captcha_token, body.captcha_answer, redis):
                return err(40001, "Invalid captcha answer", "ValidationError")
        else:
            try:
                from infra.cache.redis import get_redis
                redis = await get_redis()
                await redis.ping()
                return err(
                    40001, "Captcha required. Call GET /auth/captcha first.", "ValidationError"
                )
            except Exception:
                pass

        if settings.email_verification_enabled:
            from infra.cache.redis import get_redis
            from infra.email.smtp import SmtpEmailSender

            redis = await get_redis()
            email_sender = SmtpEmailSender()
            user_svc.email_sender = email_sender
            await user_svc.register_user_with_verification(
                name=body.name,
                display_name=body.display_name,
                email=body.email,
                password=body.password,
                redis=redis,
            )
            return ok({"message": f"Verification code sent to {body.email}"})
        else:
            user = await user_svc.register_user(
                name=body.name,
                display_name=body.display_name,
                email=body.email,
                password=body.password,
            )
            access_token = _create_access_token(user.id, user.name, user.type.value, user.is_admin)
            refresh_token = _create_refresh_token(
                user.id, user.name, user.type.value, user.is_admin
            )
            return ok(TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
            ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/refresh", response_model=ResponseEnvelope)
async def refresh(body: RefreshRequest):
    try:
        payload = jwt.decode(
            body.refresh_token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        user_id = payload["sub"]
        name = payload.get("name", "")
        user_type = payload.get("type", "human")
        is_admin = payload.get("is_admin", False)
        access_token = _create_access_token(user_id, name, user_type, is_admin)
        new_refresh_token = _create_refresh_token(user_id, name, user_type, is_admin)
        return ok(TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
        ))
    except Exception:
        return err(40100, "Invalid or expired refresh token", "AuthError")


@router.post("/logout", response_model=ResponseEnvelope)
async def logout(request: Request, user: dict = Depends(get_current_user)):
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if token and not token.startswith(settings.api_key_prefix):
        try:
            payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
            jti = payload.get("jti", "")
            if jti:
                from infra.cache.redis import get_redis
                redis = await get_redis()
                remaining = int(payload["exp"]) - int(datetime.now(timezone.utc).timestamp())
                await redis.setex(f"jwt_blacklist:{jti}", max(remaining, 1), "1")
        except Exception:
            pass
    return ok({"logged_out": True})


@router.post("/verify-email", response_model=ResponseEnvelope)
async def verify_email(body: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    try:
        from infra.cache.redis import get_redis

        redis = await get_redis()
        user_svc = make_user_service(db)
        user = await user_svc.verify_email(body.email, body.code, redis)
        access_token = _create_access_token(user.id, user.name, user.type.value, user.is_admin)
        refresh_token = _create_refresh_token(user.id, user.name, user.type.value, user.is_admin)
        return ok(TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        ))
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)


@router.post("/resend-verification", response_model=ResponseEnvelope)
async def resend_verification(body: ResendVerificationRequest, db: AsyncSession = Depends(get_db)):
    try:
        from infra.cache.redis import get_redis
        from infra.email.smtp import SmtpEmailSender

        redis = await get_redis()
        email_sender = SmtpEmailSender()
        user_svc = make_user_service(db)
        user_svc.email_sender = email_sender
        await user_svc.resend_verification_code(body.email, redis)
        return ok({"message": f"Verification code resent to {body.email}"})
    except KiteError as e:
        return err(e.code, e.message, type(e).__name__)
