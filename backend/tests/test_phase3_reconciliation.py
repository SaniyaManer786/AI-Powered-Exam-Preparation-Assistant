import os
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import initialize_database
from app.ingestion.metadata import match_subject_name

TEST_ROOT = Path(tempfile.mkdtemp(prefix='examprep-phase3-reconcile-'))
SOURCE_ROOT = TEST_ROOT / 'sources'
SYLLABUS_ROOT = SOURCE_ROOT / 'Syllabus'
PYQ_ROOT = SOURCE_ROOT / 'University Question Papers'
ENV_KEYS = ('EXAMPREP_DB_PATH', 'EXAMPREP_SYLLABUS_DIR', 'EXAMPREP_PYQ_DIR')
CLIENTS: list[TestClient] = []
OLD_ENV: dict[str, str | None] = {}


def make_pdf(path: Path, pages: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()


SYLLABUS_TEXT = """Savitribai Phule Pune University
Semester-VII
Course Code  Course Name  Theory  Practical  Tutorial
414441  Information Storage and Retrieval  03  00  00
414442  Software Project Management  03  00  00
414443  Deep Learning  03  00  00
"""


def build_sources() -> None:
    shutil.rmtree(SOURCE_ROOT, ignore_errors=True)
    make_pdf(SYLLABUS_ROOT / 'IT' / 'BE' / 'IT_BE_2019.pdf', [SYLLABUS_TEXT])
    subject_dir = (
        PYQ_ROOT / 'IT Engineering' / 'BE' / '2019 Pattern' / 'Information & Storage Retrieval'
    )
    first_text = (
        'Q1 Explain information retrieval and storage architecture in detail. '
        'Q2 Describe indexing, precision, recall and relevance feedback. '
        'Q3 Compare vector space and probabilistic retrieval models with examples. '
    )
    first_path = subject_dir / 'Paper_01.pdf'
    make_pdf(first_path, [first_text])
    for index in range(2, 14):
        make_pdf(
            subject_dir / f'Paper_{index:02d}.pdf',
            [
                f'Q1 Information retrieval question {index}. '
                'Explain indexing, ranking and evaluation metrics. '
                'Describe the complete retrieval pipeline with a suitable example. '
            ],
        )
    shutil.copyfile(first_path, subject_dir / 'Duplicate_Paper_01.pdf')
    scanned_path = (
        PYQ_ROOT / 'IT Engineering' / 'BE' / '2019 Pattern' / 'Software Project Management'
        / 'Scanned_May_2024.pdf'
    )
    scanned_path.parent.mkdir(parents=True, exist_ok=True)
    scanned = pymupdf.open()
    scanned.new_page()
    scanned.save(scanned_path)
    scanned.close()

    elective_dir = (
        PYQ_ROOT / 'IT Engineering' / 'BE' / '2019 Pattern' / 'Enterprise Analytics - Ele V'
    )
    for index in range(1, 11):
        make_pdf(
            elective_dir / f'Elective_{index:02d}.pdf',
            [
                f'Q1 Enterprise analytics elective question {index}. '
                'Explain data pipelines and dashboard evaluation in detail. '
            ],
        )


def new_client() -> TestClient:
    import main

    client = TestClient(main.app)
    CLIENTS.append(client)
    return client


def register_and_login(email: str) -> TestClient:
    client = new_client()
    signup = client.post(
        '/api/auth/signup',
        json={
            'name': 'Reconciliation User',
            'email': email,
            'password': 'secret123',
            'confirmPassword': 'secret123',
        },
    )
    assert signup.status_code == 201, signup.text
    login = client.post('/api/auth/login', json={'email': email, 'password': 'secret123'})
    assert login.status_code == 200, login.text
    return client


class Phase3ReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        global OLD_ENV
        OLD_ENV = {key: os.environ.get(key) for key in ENV_KEYS}
        os.environ['EXAMPREP_DB_PATH'] = str(TEST_ROOT / 'examprep.db')
        os.environ['EXAMPREP_SYLLABUS_DIR'] = str(SYLLABUS_ROOT)
        os.environ['EXAMPREP_PYQ_DIR'] = str(PYQ_ROOT)
        get_settings.cache_clear()
        build_sources()
        initialize_database()

    def tearDown(self) -> None:
        for client in CLIENTS:
            client.close()
        CLIENTS.clear()
        with closing(sqlite3.connect(get_settings().database_path)) as connection:
            for table in (
                'syllabus_subjects',
                'syllabus_document_text',
                'syllabus_documents',
                'pyq_document_text',
                'pyq_documents',
                'academic_profiles',
                'sessions',
                'users',
            ):
                connection.execute(f'DELETE FROM {table}')
            connection.commit()

    @classmethod
    def tearDownClass(cls) -> None:
        for key in ENV_KEYS:
            value = OLD_ENV.get(key)
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        get_settings.cache_clear()
        shutil.rmtree(TEST_ROOT, ignore_errors=True)

    def test_subject_aliases_and_typos_are_matched(self) -> None:
        self.assertEqual(
            match_subject_name('Data Structures & Algorithms', ['Data structures']),
            'Data structures',
        )
        self.assertEqual(
            match_subject_name(
                'Comp. Aided Design of Ele. Machines',
                ['Computer Aided Design of Electrical'],
            ),
            'Computer Aided Design of Electrical',
        )
        self.assertEqual(
            match_subject_name('Power System - II', ['Power System']),
            'Power System',
        )
        self.assertEqual(
            match_subject_name(
                'Object Oriented Programming',
                ['Object Oriented Programming (OOP)'],
            ),
            'Object Oriented Programming (OOP)',
        )
        self.assertEqual(
            match_subject_name(
                'Data Minning And Warehouse',
                ['Data Mining & Warehousing'],
            ),
            'Data Mining & Warehousing',
        )
        self.assertEqual(
            match_subject_name(
                'Basic Electronics Engineering',
                ['Basic Electrical Engineering', 'Basic Electrical Engineering / Basic Electronics Engineering'],
            ),
            'Basic Electrical Engineering / Basic Electronics Engineering',
        )
        self.assertEqual(
            match_subject_name(
                'Engineering Chemistry',
                ['Engineering Physics / Engineering Chemistry'],
            ),
            'Engineering Physics / Engineering Chemistry',
        )
        self.assertEqual(
            match_subject_name(
                'Virtual Reality & Augmented Reality',
                ['Elective II- Augmented and Virtual Reality'],
            ),
            'Elective II- Augmented and Virtual Reality',
        )

    def test_confusable_and_indexed_subjects_do_not_merge(self) -> None:
        self.assertIsNone(
            match_subject_name('Basic Electronics Engineering', ['Basic Electrical Engineering'])
        )
        self.assertIsNone(
            match_subject_name('Electrical Circuits', ['Electronic Circuits'])
        )
        self.assertIsNone(
            match_subject_name('Engineering Mathematics II', ['Engineering Mathematics III'])
        )
        self.assertIsNone(
            match_subject_name('Deep Learning - Honors', ['Deep Learning'])
        )

    def test_it_information_storage_count_reconciles_to_unique_pdfs(self) -> None:
        client = register_and_login('reconcile@example.com')
        syllabus = client.post('/api/ingestion/syllabus')
        self.assertEqual(syllabus.status_code, 200, syllabus.text)

        first = client.post('/api/ingestion/pyq')
        self.assertEqual(first.status_code, 200, first.text)
        payload = first.json()['pyq']
        self.assertEqual(payload['discovered'], 25)
        self.assertEqual(payload['ingested'], 25)
        self.assertEqual(payload['unique_papers'], 24)
        self.assertEqual(payload['duplicate_copies'], 1)
        self.assertEqual(payload['requires_ocr'], 1)
        self.assertEqual(payload['missing_source'], 0)

        subjects = client.get(
            '/api/catalog/subjects',
            params={
                'branchId': 'IT',
                'year': 'BE',
                'pattern': '2019 Pattern',
                'semester': 'Semester 7',
            },
        ).json()
        subject = next(
            item for item in subjects if item['name'] == 'Information Storage and Retrieval'
        )
        self.assertEqual(subject['papers'], 13)
        project_management = next(
            item for item in subjects if item['name'] == 'Software Project Management'
        )
        self.assertEqual(project_management['papers'], 1)

        second = client.post('/api/ingestion/pyq')
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()['pyq']['ingested'], 0)
        self.assertEqual(second.json()['pyq']['skipped'], 25)

        status = client.get('/api/ingestion/status').json()
        self.assertEqual(status['pyq']['discovered'], 25)
        self.assertEqual(status['pyq']['unique_papers'], 24)
        self.assertEqual(status['pyq']['duplicate_copies'], 1)
        self.assertEqual(status['pyq']['requires_ocr'], 1)

    def test_pyq_only_subject_is_available_and_documents_accessible(self) -> None:
        client = register_and_login('pyq-only@example.com')
        self.assertEqual(client.post('/api/ingestion/syllabus').status_code, 200)
        self.assertEqual(client.post('/api/ingestion/pyq').status_code, 200)

        params = {
            'branchId': 'IT',
            'year': 'BE',
            'pattern': '2019 Pattern',
            'semester': 'Semester 7',
        }
        subjects = client.get('/api/catalog/subjects', params=params).json()
        elective = next(
            item for item in subjects if item['name'] == 'Enterprise Analytics - Ele V'
        )
        self.assertEqual(elective['papers'], 10)
        self.assertFalse(elective['hasSyllabus'])
        self.assertEqual(elective['source'], 'pyq')

        documents = client.get(
            '/api/catalog/subject-documents',
            params={
                'branchId': 'IT',
                'year': 'BE',
                'pattern': '2019 Pattern',
                'subject': 'Enterprise Analytics - Ele V',
            },
        ).json()
        self.assertEqual(len(documents), 10)
        self.assertEqual(len({item['fileHash'] for item in documents}), 10)
        self.assertTrue(all(item['sourceSubject'] == 'Enterprise Analytics - Ele V' for item in documents))

        isr_documents = client.get(
            '/api/catalog/subject-documents',
            params={
                'branchId': 'IT',
                'year': 'BE',
                'pattern': '2019 Pattern',
                'subject': 'Information Storage and Retrieval',
            },
        ).json()
        self.assertEqual(len(isr_documents), 13)

        reconciliation = client.get('/api/catalog/reconciliation').json()
        self.assertEqual(reconciliation['sourcePyqPdfs'], 25)
        self.assertEqual(reconciliation['uniquePyqPapers'], 24)
        self.assertEqual(reconciliation['inCatalog']['rows'], 25)
        self.assertEqual(reconciliation['inCatalog']['matchedRows'], 15)
        self.assertEqual(reconciliation['inCatalog']['pyqOnlyRows'], 10)
        self.assertEqual(reconciliation['inCatalog']['pyqOnlySubjectCount'], 1)
        self.assertEqual(reconciliation['outsideCatalog']['rows'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
