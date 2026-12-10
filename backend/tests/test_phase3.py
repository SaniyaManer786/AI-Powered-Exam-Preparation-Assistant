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

TEST_ROOT = Path(tempfile.mkdtemp(prefix='examprep-phase3-tests-'))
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
Semester-III
Course Code  Course Name  Theory  Practical  Tutorial
310241  Database Management Systems  03  02  00
310242  Operating Systems  03  02  00

Semester-IV
Course Code  Course Name  Theory  Practical  Tutorial
310251  Computer Networks  03  02  00
310252  Web Technology  03  02  00
"""


def build_sources() -> None:
    shutil.rmtree(SOURCE_ROOT, ignore_errors=True)
    make_pdf(
        SYLLABUS_ROOT / 'COMP' / 'TE' / 'TE_COMP_2019.pdf',
        [SYLLABUS_TEXT],
    )
    # No syllabus for MECH/BE - PYQ should not make branch/year available.
    make_pdf(PYQ_ROOT / 'Computer Engineering' / 'TE' / '2019 Pattern' / 'Database Management Systems' / 'May_2024.pdf', ['Q1 Define DBMS.'])
    make_pdf(PYQ_ROOT / 'Computer Engineering' / 'TE' / '2019 Pattern' / 'Database Management Systems' / 'Nov_2024.pdf', ['Q1 Explain normalization.'])
    make_pdf(PYQ_ROOT / 'Mechanical Engineering' / 'BE' / '2019 Pattern' / 'Turbo Machinery' / 'May_2024.pdf', ['Q1 Turbine question.'])
    # Scanned syllabus - should be marked requires_ocr and not create catalog options.
    scanned = SYLLABUS_ROOT / 'CIVIL' / 'SE' / 'SE_CIVIL_2019.pdf'
    scanned.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    doc.new_page()
    doc.save(scanned)
    doc.close()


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
            'name': 'Phase Three User',
            'email': email,
            'password': 'secret123',
            'confirmPassword': 'secret123',
        },
    )
    assert signup.status_code == 201, signup.text
    login = client.post('/api/auth/login', json={'email': email, 'password': 'secret123'})
    assert login.status_code == 200, login.text
    return client


class Phase3IngestionTests(unittest.TestCase):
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

    def test_ingestion_requires_auth(self) -> None:
        client = new_client()
        self.assertEqual(client.post('/api/ingestion/syllabus').status_code, 401)
        self.assertEqual(client.get('/api/catalog/branches').status_code, 401)

    def test_syllabus_ingestion_drives_catalog_and_ignores_pyq_only_year(self) -> None:
        client = register_and_login('phase3@example.com')
        syllabus = client.post('/api/ingestion/syllabus')
        self.assertEqual(syllabus.status_code, 200, syllabus.text)
        payload = syllabus.json()['syllabus']
        self.assertEqual(payload['discovered'], 2)
        self.assertEqual(payload['failed'], 1)
        self.assertEqual(payload['requires_ocr'], 1)

        pyq = client.post('/api/ingestion/pyq')
        self.assertEqual(pyq.status_code, 200, pyq.text)
        self.assertEqual(pyq.json()['pyq']['discovered'], 3)

        branches = client.get('/api/catalog/branches').json()
        branch_ids = [item['id'] for item in branches]
        self.assertIn('COMP', branch_ids)
        self.assertNotIn('MECH', branch_ids)
        self.assertNotIn('CIVIL', branch_ids)

        years = client.get('/api/catalog/years', params={'branchId': 'COMP'}).json()
        self.assertEqual(years, ['TE'])
        patterns = client.get(
            '/api/catalog/patterns', params={'branchId': 'COMP', 'year': 'TE'}
        ).json()
        self.assertEqual(patterns, ['2019 Pattern'])
        semesters = client.get(
            '/api/catalog/semesters',
            params={'branchId': 'COMP', 'year': 'TE', 'pattern': '2019 Pattern'},
        ).json()
        self.assertEqual(semesters, ['Semester 5', 'Semester 6'])
        subjects = client.get(
            '/api/catalog/subjects',
            params={
                'branchId': 'COMP',
                'year': 'TE',
                'pattern': '2019 Pattern',
                'semester': 'Semester 5',
            },
        ).json()
        dbms = next(item for item in subjects if item['name'] == 'Database Management Systems')
        self.assertEqual(dbms['papers'], 2)

    def test_ingestion_is_idempotent(self) -> None:
        client = register_and_login('idempotent@example.com')
        first = client.post('/api/ingestion/all').json()
        second = client.post('/api/ingestion/all').json()
        self.assertGreater(first['syllabus']['ingested'], 0)
        self.assertEqual(second['syllabus']['ingested'], 0)
        self.assertGreater(second['syllabus']['skipped'], 0)

        with closing(sqlite3.connect(get_settings().database_path)) as connection:
            count = connection.execute('SELECT COUNT(*) FROM syllabus_documents').fetchone()[0]
            subject_count = connection.execute('SELECT COUNT(*) FROM syllabus_subjects').fetchone()[0]
            pyq_count = connection.execute('SELECT COUNT(*) FROM pyq_documents').fetchone()[0]
        self.assertEqual(count, 2)
        self.assertGreater(subject_count, 0)
        self.assertEqual(pyq_count, 3)


if __name__ == '__main__':
    unittest.main(verbosity=2)