import asyncio
import hashlib
import hmac
import secrets
import smtplib
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import authenticated_user
from app.config import settings
from app.db import get_session
from app.models import PasswordResetToken, User, utcnow

router = APIRouter(prefix="/auth", tags=["authentication"])
ACCESS_COOKIE = "rentpilot_access"
GOOGLE_STATE_COOKIE = "rentpilot_google_state"
ACCESS_TOKEN_SECONDS = 60 * 60
RESET_TOKEN_SECONDS = 60 * 60
PASSWORD_ITERATIONS = 310_000


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: str
    email: EmailStr
    name: str | None


def _password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "aud": settings.jwt_audience,
            "iss": "rentpilot-api",
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )


def _set_access_cookie(response: Response, user_id: str) -> None:
    secure = settings.frontend_url.startswith("https://")
    response.set_cookie(
        ACCESS_COOKIE,
        _access_token(user_id),
        max_age=ACCESS_TOKEN_SECONDS,
        httponly=True,
        secure=secure,
        samesite="none" if secure else "lax",
        path="/",
    )


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, name=user.name)


def _frontend_error(error: str) -> RedirectResponse:
    return RedirectResponse(f"{settings.frontend_url}/login?error={error}", status_code=303)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(
    body: Credentials,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    email = str(body.email).strip().lower()
    user = User(id=str(uuid.uuid4()), email=email, password_hash=_password_hash(body.password))
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    _set_access_cookie(response, user.id)
    return _user_out(user)


@router.post("/login", response_model=UserOut)
async def login(
    body: Credentials,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    user = await session.scalar(select(User).where(User.email == str(body.email).strip().lower()))
    if user is None or user.password_hash is None or not _verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect")
    _set_access_cookie(response, user.id)
    return _user_out(user)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(authenticated_user)) -> UserOut:
    return _user_out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> Response:
    response.delete_cookie(ACCESS_COOKIE, path="/", httponly=True, samesite="lax")
    return response


def _send_email(recipient: str, subject: str, body: str) -> None:
    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("Password reset email is not configured on the backend")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


@router.post("/password-reset")
async def request_password_reset(
    body: PasswordResetRequest,
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    if not settings.smtp_host or not settings.smtp_from_email:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Password reset email is not configured on the backend")

    email = str(body.email).strip().lower()
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        return {"message": "If an account exists for that email, a password reset link will be sent."}

    raw_token = secrets.token_urlsafe(32)
    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        expires_at=utcnow() + timedelta(seconds=RESET_TOKEN_SECONDS),
    )
    await session.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    session.add(reset)
    await session.commit()
    reset_url = f"{settings.frontend_url}/reset-password?token={raw_token}"
    try:
        await asyncio.to_thread(
            _send_email,
            email,
            "Reset your RentPilot password",
            f"Use this link within one hour to reset your password:\n\n{reset_url}\n",
        )
    except (OSError, smtplib.SMTPException, RuntimeError) as exc:
        await session.delete(reset)
        await session.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Could not send the password reset email") from exc
    return {"message": "If an account exists for that email, a password reset link will be sent."}


@router.post("/password-reset/confirm")
async def confirm_password_reset(
    body: PasswordResetConfirm,
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    token_hash = hashlib.sha256(body.token.encode()).hexdigest()
    reset = await session.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = utcnow()
    expires_at = reset.expires_at if reset else now
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if reset is None or reset.used_at is not None or expires_at <= now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This password reset link is invalid or has expired")

    user = await session.get(User, reset.user_id)
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This password reset link is invalid or has expired")
    user.password_hash = _password_hash(body.password)
    reset.used_at = now
    await session.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    await session.commit()
    return {"message": "Password updated. You can now sign in."}


@router.get("/google")
async def google_login() -> Response:
    if not settings.google_client_id or not settings.google_client_secret:
        return _frontend_error("google_not_configured")
    state = secrets.token_urlsafe(32)
    redirect_uri = f"{settings.backend_public_url}/api/v1/auth/google/callback"
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    redirect = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{query}", status_code=302)
    secure = settings.frontend_url.startswith("https://")
    redirect.set_cookie(
        GOOGLE_STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        secure=secure,
        samesite="none" if secure else "lax",
        path="/api/v1/auth/google",
    )
    return redirect


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> Response:
    expected_state = request.cookies.get(GOOGLE_STATE_COOKIE)
    if error or not code or not state or not expected_state or not hmac.compare_digest(state, expected_state):
        return _frontend_error("google_signin_failed")

    redirect_uri = f"{settings.backend_public_url}/api/v1/auth/google/callback"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            token_response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_response.raise_for_status()
            access_token = token_response.json().get("access_token")
            if not isinstance(access_token, str):
                return _frontend_error("google_signin_failed")
            profile_response = await client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            profile_response.raise_for_status()
            profile = profile_response.json()
    except (httpx.HTTPError, ValueError):
        return _frontend_error("google_signin_failed")

    subject = profile.get("sub")
    email = profile.get("email")
    email_verified = profile.get("email_verified") is True
    if not isinstance(subject, str) or not isinstance(email, str) or not email_verified:
        return _frontend_error("google_signin_failed")

    normalized_email = email.strip().lower()
    user = await session.scalar(select(User).where(User.google_subject == subject))
    if user is None:
        user = await session.scalar(select(User).where(User.email == normalized_email))
        if user is not None and user.google_subject not in (None, subject):
            return _frontend_error("google_signin_failed")
        if user is None:
            user = User(id=str(uuid.uuid4()), email=normalized_email, google_subject=subject)
            session.add(user)
        else:
            user.google_subject = subject
    user.name = profile.get("name") if isinstance(profile.get("name"), str) else user.name
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return _frontend_error("google_signin_failed")

    redirect = RedirectResponse(f"{settings.frontend_url}/auth/callback", status_code=303)
    _set_access_cookie(redirect, user.id)
    redirect.delete_cookie(GOOGLE_STATE_COOKIE, path="/api/v1/auth/google")
    return redirect
