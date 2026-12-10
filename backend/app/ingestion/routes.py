from fastapi import APIRouter, Depends, Query

from ..auth.dependencies import get_current_user
from ..auth.schemas import UserResponse
from .schemas import (
    CatalogBranch,
    CatalogReconciliation,
    CatalogSubject,
    IngestionRunResponse,
    IngestionStatusResponse,
    PyqDocument,
)
from .service import (
    get_catalog_reconciliation,
    get_ingestion_status,
    ingest_all,
    ingest_pyq,
    ingest_syllabus,
    list_catalog_branches,
    list_catalog_patterns,
    list_catalog_semesters,
    list_catalog_subjects,
    list_catalog_years,
    list_subject_documents,
)

router = APIRouter(prefix='/api', tags=['ingestion'])


@router.post('/ingestion/syllabus', response_model=IngestionRunResponse)
def run_syllabus_ingestion(
    force: bool = Query(default=False),
    _user: UserResponse = Depends(get_current_user),
) -> IngestionRunResponse:
    return IngestionRunResponse(syllabus=ingest_syllabus(force=force))


@router.post('/ingestion/pyq', response_model=IngestionRunResponse)
def run_pyq_ingestion(
    force: bool = Query(default=False),
    _user: UserResponse = Depends(get_current_user),
) -> IngestionRunResponse:
    return IngestionRunResponse(pyq=ingest_pyq(force=force))


@router.post('/ingestion/all', response_model=IngestionRunResponse)
def run_all_ingestion(
    force: bool = Query(default=False),
    _user: UserResponse = Depends(get_current_user),
) -> IngestionRunResponse:
    return IngestionRunResponse(**ingest_all(force=force))


@router.get('/ingestion/status', response_model=IngestionStatusResponse)
def ingestion_status(
    _user: UserResponse = Depends(get_current_user),
) -> IngestionStatusResponse:
    return IngestionStatusResponse(**get_ingestion_status())


@router.get('/catalog/branches', response_model=list[CatalogBranch])
def catalog_branches(_user: UserResponse = Depends(get_current_user)) -> list[CatalogBranch]:
    return [CatalogBranch(**row) for row in list_catalog_branches()]


@router.get('/catalog/years', response_model=list[str])
def catalog_years(
    branchId: str = Query(min_length=1),
    _user: UserResponse = Depends(get_current_user),
) -> list[str]:
    return list_catalog_years(branchId)


@router.get('/catalog/patterns', response_model=list[str])
def catalog_patterns(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    _user: UserResponse = Depends(get_current_user),
) -> list[str]:
    return list_catalog_patterns(branchId, year)


@router.get('/catalog/semesters', response_model=list[str])
def catalog_semesters(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    _user: UserResponse = Depends(get_current_user),
) -> list[str]:
    return list_catalog_semesters(branchId, year, pattern)


@router.get('/catalog/subjects', response_model=list[CatalogSubject])
def catalog_subjects(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    semester: str = Query(min_length=1),
    _user: UserResponse = Depends(get_current_user),
) -> list[CatalogSubject]:
    return [CatalogSubject(**row) for row in list_catalog_subjects(branchId, year, pattern, semester)]


@router.get('/catalog/subject-documents', response_model=list[PyqDocument])
def catalog_subject_documents(
    branchId: str = Query(min_length=1),
    year: str = Query(min_length=1),
    pattern: str = Query(min_length=1),
    subject: str = Query(min_length=1),
    _user: UserResponse = Depends(get_current_user),
) -> list[PyqDocument]:
    return [
        PyqDocument(**row)
        for row in list_subject_documents(branchId, year, pattern, subject)
    ]


@router.get('/catalog/reconciliation', response_model=CatalogReconciliation)
def catalog_reconciliation(
    _user: UserResponse = Depends(get_current_user),
) -> CatalogReconciliation:
    return CatalogReconciliation(**get_catalog_reconciliation())