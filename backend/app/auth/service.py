import sqlite3
from datetime import datetime, timedelta, timezone

from ..config import get_settings
from ..database import get_connection
from .schemas import LoginRequest, SignupRequest, UserResponse
from .security import (
    create_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _expires_at(remember: bool) -> datetime:
    settings = get_settings()
    if remember:
        return _utcnow() + timedelta(days=settings.remember_ttl_days)
    return _utcnow() + timedelta(hours=settings.session_ttl_hours)


def _user_response(row: sqlite3.Row) -> UserResponse:
    return UserResponse(id=row['id'], name=row['name'], email=row['email'])


def register_user(payload: SignupRequest) -> UserResponse:
    with get_connection() as connection:
        try:
            cursor = connection.execute(
                'INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)',
                (
                    payload.name.strip(),
                    payload.email.strip().lower(),
                    hash_password(payload.password),
                    _utcnow().isoformat(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise AuthError(409, 'An account with this email already exists.') from exc
        row = connection.execute(
            'SELECT id, name, email FROM users WHERE id = ?',
            (cursor.lastrowid,),
        ).fetchone()
    return _user_response(row)


def authenticate_user(payload: LoginRequest) -> tuple[UserResponse, str, datetime]:
    with get_connection() as connection:
        row = connection.execute(
            'SELECT id, name, email, password_hash FROM users WHERE email = ? COLLATE NOCASE',
            (payload.email,),
        ).fetchone()

    if row is None or not verify_password(payload.password, row['password_hash']):
        raise AuthError(401, 'Invalid email or password.')

    token = create_session_token()
    expires_at = _expires_at(payload.remember)
    with get_connection() as connection:
        connection.execute(
            'INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)',
            (
                hash_session_token(token),
                row['id'],
                _utcnow().isoformat(),
                expires_at.isoformat(),
            ),
        )
    return _user_response(row), token, expires_at


def get_session_user(token: str | None) -> UserResponse | None:
    if not token:
        return None

    now = _utcnow()
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT u.id, u.name, u.email, s.expires_at, s.revoked_at
            FROM sessions AS s
            JOIN users AS u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (hash_session_token(token),),
        ).fetchone()

        if row is None or row['revoked_at']:
            return None

        try:
            expires_at = datetime.fromisoformat(row['expires_at'])
        except (TypeError, ValueError):
            connection.execute(
                'DELETE FROM sessions WHERE token_hash = ?',
                (hash_session_token(token),),
            )
            return None

        if expires_at <= now:
            connection.execute(
                'DELETE FROM sessions WHERE token_hash = ?',
                (hash_session_token(token),),
            )
            return None

    return UserResponse(id=row['id'], name=row['name'], email=row['email'])


def revoke_session(token: str | None) -> None:
    if not token:
        return
    with get_connection() as connection:
        connection.execute(
            'UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL',
            (_utcnow().isoformat(), hash_session_token(token)),
        )
