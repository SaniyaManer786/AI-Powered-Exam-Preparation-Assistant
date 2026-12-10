from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from ..auth.dependencies import get_current_user
from ..auth.schemas import UserResponse
from .schemas import (
    AnswerGenerationItem,
    AnswerGenerationRequest,
    AnswerGenerationResult,
    AnswerGenerationStatus,
    AnswerQuestionList,
    AnswerUpdateRequest,
)
from .service import (
    AnswerGenerationError,
    get_asset_path,
    get_results,
    get_status,
    list_questions,
    regenerate_item,
    start_generation,
    update_answer,
)

router = APIRouter(prefix='/api/answer-generation', tags=['answer-generation'])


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


@router.get('/questions', response_model=AnswerQuestionList)
def read_questions(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> AnswerQuestionList:
    context = _context(branchId, year, pattern, semester, subject)
    try:
        return AnswerQuestionList(**list_questions(context, user.id))
    except AnswerGenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post('/generate', response_model=AnswerGenerationStatus)
def generate(
    payload: AnswerGenerationRequest,
    user: UserResponse = Depends(get_current_user),
) -> AnswerGenerationStatus:
    data = payload.model_dump()
    force = data.pop('force')
    question_ids = data.pop('questionIds')
    try:
        return AnswerGenerationStatus(
            **start_generation(data, user.id, question_ids, force=force)
        )
    except AnswerGenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get('/status', response_model=AnswerGenerationStatus)
def read_status(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> AnswerGenerationStatus:
    context = _context(branchId, year, pattern, semester, subject)
    return AnswerGenerationStatus(**get_status(context, user.id))


@router.get('/results', response_model=AnswerGenerationResult)
def read_results(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> AnswerGenerationResult:
    context = _context(branchId, year, pattern, semester, subject)
    result = get_results(context, user.id)
    if result is None:
        raise HTTPException(
            status_code=404, detail='No answer generation result found for this subject.'
        )
    return AnswerGenerationResult(**result)


@router.post('/items/{item_id}/regenerate', response_model=AnswerGenerationItem)
def regenerate(
    item_id: int,
    user: UserResponse = Depends(get_current_user),
) -> AnswerGenerationItem:
    try:
        return AnswerGenerationItem(**regenerate_item(item_id, user.id))
    except AnswerGenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch('/items/{item_id}', response_model=AnswerGenerationItem)
def edit_answer(
    item_id: int,
    payload: AnswerUpdateRequest,
    user: UserResponse = Depends(get_current_user),
) -> AnswerGenerationItem:
    try:
        return AnswerGenerationItem(
            **update_answer(item_id, user.id, payload.answer.model_dump())
        )
    except AnswerGenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get('/items/{item_id}/assets/{asset_index}')
def read_asset(
    item_id: int,
    asset_index: int,
    user: UserResponse = Depends(get_current_user),
):
    try:
        path = get_asset_path(item_id, user.id, asset_index)
    except AnswerGenerationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path)
