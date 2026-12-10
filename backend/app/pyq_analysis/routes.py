from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth.dependencies import get_current_user
from ..auth.schemas import UserResponse
from .schemas import PyqAnalysisRequest, PyqAnalysisResult, PyqAnalysisStatus
from .service import analyse_subject, get_analysis_result

router = APIRouter(prefix='/api/pyq-analysis', tags=['pyq-analysis'])


@router.post('/run', response_model=PyqAnalysisResult)
def run_analysis(
    payload: PyqAnalysisRequest,
    user: UserResponse = Depends(get_current_user),
) -> PyqAnalysisResult:
    return PyqAnalysisResult(**analyse_subject(payload.model_dump(), user.id))


@router.get('/results', response_model=PyqAnalysisResult)
def read_results(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> PyqAnalysisResult:
    context = {
        'branchId': branchId,
        'year': year,
        'pattern': pattern,
        'semester': semester,
        'subject': subject,
    }
    result = get_analysis_result(context, user.id)
    if result is None:
        raise HTTPException(status_code=404, detail='No PYQ analysis found for this subject.')
    return PyqAnalysisResult(**result)


@router.get('/status', response_model=PyqAnalysisStatus)
def read_status(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    user: UserResponse = Depends(get_current_user),
) -> PyqAnalysisStatus:
    context = {
        'branchId': branchId,
        'year': year,
        'pattern': pattern,
        'semester': semester,
        'subject': subject,
    }
    result = get_analysis_result(context, user.id)
    if result is None:
        return PyqAnalysisStatus(status='not_started')
    return PyqAnalysisStatus(status='completed', summary=result['summary'])
