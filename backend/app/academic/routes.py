from fastapi import APIRouter, Depends, HTTPException

from ..auth.dependencies import get_current_user
from ..auth.schemas import UserResponse
from .schemas import AcademicProfileBase, AcademicProfileResponse
from .service import (
    AcademicProfileError,
    create_academic_profile,
    get_academic_profile,
    update_academic_profile,
)

router = APIRouter(prefix='/api/academic', tags=['academic'])


def _handle_profile_error(exc: AcademicProfileError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get('/profile', response_model=AcademicProfileResponse)
def read_profile(user: UserResponse = Depends(get_current_user)) -> AcademicProfileResponse:
    try:
        profile = get_academic_profile(user.id)
    except AcademicProfileError as exc:
        raise _handle_profile_error(exc) from exc
    if profile is None:
        raise HTTPException(status_code=404, detail='No academic profile has been saved yet.')
    return profile


@router.post('/profile', response_model=AcademicProfileResponse, status_code=201)
def create_profile(
    payload: AcademicProfileBase, user: UserResponse = Depends(get_current_user)
) -> AcademicProfileResponse:
    try:
        return create_academic_profile(user.id, payload)
    except AcademicProfileError as exc:
        raise _handle_profile_error(exc) from exc


@router.put('/profile', response_model=AcademicProfileResponse)
def update_profile(
    payload: AcademicProfileBase, user: UserResponse = Depends(get_current_user)
) -> AcademicProfileResponse:
    try:
        profile = update_academic_profile(user.id, payload)
    except AcademicProfileError as exc:
        raise _handle_profile_error(exc) from exc
    if profile is None:
        raise HTTPException(status_code=404, detail='No academic profile has been saved yet.')
    return profile
