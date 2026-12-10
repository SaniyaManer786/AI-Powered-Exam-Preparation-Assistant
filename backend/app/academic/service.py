import logging
import sqlite3
from datetime import datetime, timezone

from ..database import get_connection
from .schemas import AcademicProfileBase, AcademicProfileResponse

logger = logging.getLogger(__name__)


class AcademicProfileError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _row_to_response(row: sqlite3.Row) -> AcademicProfileResponse:
    return AcademicProfileResponse(
        id=row['id'],
        name=row['name'],
        branch_id=row['branch_id'],
        branch_label=row['branch_label'],
        year=row['year'],
        pattern=row['pattern'],
        semester=row['semester'],
        subject=row['subject'],
        created_at=row['created_at'],
        updated_at=row['updated_at'],
    )


def _values(payload: AcademicProfileBase, timestamp: str) -> tuple[str, ...]:
    return (
        payload.name,
        payload.branch_id,
        payload.branch_label or payload.branch_id,
        payload.year,
        payload.pattern,
        payload.semester,
        payload.subject,
        timestamp,
    )


def get_academic_profile(user_id: int) -> AcademicProfileResponse | None:
    try:
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT id, name, branch_id, branch_label, year, pattern, semester,
                       subject, created_at, updated_at
                FROM academic_profiles WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
    except sqlite3.Error:
        logger.exception('Failed to load academic profile')
        raise AcademicProfileError(500, 'Could not load academic profile.') from None
    return _row_to_response(row) if row is not None else None


def create_academic_profile(
    user_id: int, payload: AcademicProfileBase
) -> AcademicProfileResponse:
    timestamp = _utcnow().isoformat()
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO academic_profiles (
                    user_id, name, branch_id, branch_label, year, pattern,
                    semester, subject, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, *_values(payload, timestamp), timestamp),
            )
            row = connection.execute(
                """
                SELECT id, name, branch_id, branch_label, year, pattern, semester,
                       subject, created_at, updated_at
                FROM academic_profiles WHERE id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        logger.warning('Academic profile already exists for user %s', user_id)
        raise AcademicProfileError(
            409, 'An academic profile already exists. Update it instead.'
        ) from exc
    except sqlite3.Error:
        logger.exception('Failed to create academic profile')
        raise AcademicProfileError(500, 'Could not save academic profile.') from None
    return _row_to_response(row)


def update_academic_profile(
    user_id: int, payload: AcademicProfileBase
) -> AcademicProfileResponse | None:
    timestamp = _utcnow().isoformat()
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                UPDATE academic_profiles
                SET name = ?, branch_id = ?, branch_label = ?, year = ?, pattern = ?,
                    semester = ?, subject = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (*_values(payload, timestamp), user_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                """
                SELECT id, name, branch_id, branch_label, year, pattern, semester,
                       subject, created_at, updated_at
                FROM academic_profiles WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
    except sqlite3.Error:
        logger.exception('Failed to update academic profile')
        raise AcademicProfileError(500, 'Could not update academic profile.') from None
    return _row_to_response(row)
