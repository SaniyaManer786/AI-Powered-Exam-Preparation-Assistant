import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.academic.routes import router as academic_router
from app.answer_generation.routes import router as answer_generation_router
from app.auth.routes import router as auth_router
from app.ingestion.routes import router as ingestion_router
from app.pyq_analysis.routes import router as pyq_analysis_router
from app.question_selection.routes import router as question_selection_router
from app.section_b.routes import router as section_b_router
from app.config import get_settings
from app.database import initialize_database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s: %(message)s',
)

settings = get_settings()
initialize_database()

app = FastAPI(
    title='ExamPrep AI Local API',
    description='Local ExamPrep AI APIs for ingestion, PYQ analysis, Section B, and answer generation.',
    version='0.4.0',
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
    allow_headers=['*'],
)

app.include_router(auth_router)
app.include_router(academic_router)
app.include_router(ingestion_router)
app.include_router(pyq_analysis_router)
app.include_router(section_b_router)
app.include_router(question_selection_router)
app.include_router(answer_generation_router)


@app.get('/api/health')
def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.get('/')
def home():
    return {
        'message': 'AI-Powered Exam Preparation Assistant',
        'status': 'running',
        'version': '0.4.0',
        'health': '/api/health',
        'documentation': '/docs'
    }
