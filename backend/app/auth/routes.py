from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, Response

from ..config import get_settings
from .schemas import AuthResponse, LoginRequest, MessageResponse, SignupRequest
from .service import AuthError, authenticate_user, get_session_user, register_user, revoke_session


router = APIRouter(prefix='/api/auth', tags=['authentication'])


def _handle_auth_error(exc: AuthError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


def _set_session_cookie(response: Response, token: str, expires_at: datetime, remember: bool) -> None:
    max_age = int((expires_at - datetime.now(timezone.utc)).total_seconds())
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=max_age if remember else None,
        httponly=True,
        samesite='lax',
        secure=False,
        path='/',
    )


def _clear_session_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.cookie_name,
        path='/',
        samesite='lax',
    )


@router.post('/signup', response_model=AuthResponse, status_code=201)
def signup(payload: SignupRequest) -> AuthResponse:
    try:
        user = register_user(payload)
    except AuthError as exc:
        raise _handle_auth_error(exc) from exc
    return AuthResponse(user=user, message='Account created. Please log in.')


@router.post('/login', response_model=AuthResponse)
def login(payload: LoginRequest, response: Response) -> AuthResponse:
    try:
        user, token, expires_at = authenticate_user(payload)
    except AuthError as exc:
        raise _handle_auth_error(exc) from exc
    _set_session_cookie(response, token, expires_at, payload.remember)
    return AuthResponse(user=user, message='Signed in.')


@router.post('/logout', response_model=MessageResponse)
def logout(request: Request, response: Response) -> MessageResponse:
    settings = get_settings()
    revoke_session(request.cookies.get(settings.cookie_name))
    _clear_session_cookie(response)
    return MessageResponse(message='Signed out.')


@router.get('/me', response_model=AuthResponse)
def me(request: Request, response: Response) -> AuthResponse:
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    user = get_session_user(token)
    if user is None:
        _clear_session_cookie(response)
        raise HTTPException(status_code=401, detail='No active session.')
    return AuthResponse(user=user, message='Session active.')
