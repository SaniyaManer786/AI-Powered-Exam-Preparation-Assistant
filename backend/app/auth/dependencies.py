from fastapi import HTTPException, Request

from ..config import get_settings
from .schemas import UserResponse
from .service import get_session_user


def get_current_user(request: Request) -> UserResponse:
    token = request.cookies.get(get_settings().cookie_name)
    user = get_session_user(token)
    if user is None:
        raise HTTPException(status_code=401, detail='Authentication required.')
    return user
