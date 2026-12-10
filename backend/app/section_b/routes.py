from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth.dependencies import get_current_user
from ..auth.schemas import UserResponse
from .schemas import SectionBRequest, SectionBResult, SectionBStatus
from .service import get_results, get_status, start_generation

router = APIRouter(prefix='/api/section-b', tags=['section-b'])


def _context(
    branchId: str,
    year: str,
    pattern: str,
    semester: str,
    subject: str,
) -> dict:
    return {
        'branchId': branchId,
        'year': year,
        'pattern': pattern,
        'semester': semester,
        'subject': subject,
    }


@router.post('/generate', response_model=SectionBStatus)
def generate(
    payload: SectionBRequest,
    user: UserResponse = Depends(get_current_user),
) -> SectionBStatus:
    data = payload.model_dump()
    force = data.pop('force')
    return SectionBStatus(**start_generation(data, user.id, force=force))


@router.get('/status', response_model=SectionBStatus)
def read_status(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> SectionBStatus:
    return SectionBStatus(
        **get_status(_context(branchId, year, pattern, semester, subject), user.id)
    )


@router.get('/results', response_model=SectionBResult)
def read_results(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> SectionBResult:
    result = get_results(
        _context(branchId, year, pattern, semester, subject), user.id
    )
    if result is None:
        raise HTTPException(
            status_code=404, detail='No completed Section B result found for this subject.'
        )
    return SectionBResult(**result)
