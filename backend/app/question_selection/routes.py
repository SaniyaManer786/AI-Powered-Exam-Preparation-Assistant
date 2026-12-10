from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth.dependencies import get_current_user
from ..auth.schemas import UserResponse
from .schemas import SaveSelectionRequest, SelectionResult
from .service import SelectionError, get_selection, save_selection

router = APIRouter(prefix='/api/question-selection', tags=['question-selection'])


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


@router.get('', response_model=SelectionResult)
def read_selection(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> SelectionResult:
    return SelectionResult(
        **get_selection(_context(branchId, year, pattern, semester, subject), user.id)
    )


@router.put('', response_model=SelectionResult)
def write_selection(
    payload: SaveSelectionRequest,
    user: UserResponse = Depends(get_current_user),
) -> SelectionResult:
    data = payload.model_dump()
    question_ids = data.pop('questionIds')
    try:
        return SelectionResult(**save_selection(data, user.id, question_ids))
    except SelectionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
