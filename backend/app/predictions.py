"""Read-only attendance risk for an authenticated student/offering selection."""

from datetime import datetime, time, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app import schema as s
from app.attendance_risk import AttendanceEvent, RiskExampleRequest, build_example
from app.auth import current_user
from app.db import get_db
from app.generator import LOCAL
from app.risk_model import load_model, probability

router = APIRouter(prefix="/api/v1/risk", tags=["attendance-risk"])


def frozen_edition(db, edition_id):
    row = db.execute(select(s.edition).where(
        s.edition.c.id == edition_id, s.edition.c.frozen_at.is_not(None),
    )).mappings().first()
    if not row:
        raise HTTPException(404, "Frozen dataset not found")
    return row


@router.get("/students")
def students(
    edition_id: UUID, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
    actor=Depends(current_user), db: Session = Depends(get_db),
):
    frozen_edition(db, edition_id)
    predicate = s.student.c.edition_id == edition_id
    query = select(s.student.c.id, s.student.c.synthetic_label).where(predicate)
    rows = db.execute(query.order_by(s.student.c.synthetic_label, s.student.c.id)
                      .limit(limit).offset(offset)).mappings().all()
    return {"edition_id": edition_id, "items": [dict(r) for r in rows],
            "total": db.scalar(select(func.count()).select_from(s.student).where(predicate)),
            "limit": limit, "offset": offset}


@router.get("/offerings")
def offerings(
    edition_id: UUID, student_id: UUID, actor=Depends(current_user), db: Session = Depends(get_db),
):
    frozen_edition(db, edition_id)
    pupil = db.execute(select(s.student).where(
        s.student.c.edition_id == edition_id, s.student.c.id == student_id,
    )).mappings().first()
    if not pupil:
        raise HTTPException(404, "Student not found in this edition")
    query = select(s.offering.c.id, s.course.c.code, s.course.c.required_room_kind,
                   s.term.c.start_date, s.term.c.end_date).join(s.course, and_(
                       s.course.c.edition_id == edition_id, s.course.c.id == s.offering.c.course_id,
                   )).join(s.term, and_(
                       s.term.c.edition_id == edition_id, s.term.c.id == s.offering.c.term_id,
                   )).where(s.offering.c.edition_id == edition_id,
                            s.offering.c.section_id == pupil["section_id"])
    return {"edition_id": edition_id, "student_id": student_id,
            "items": [dict(r) for r in db.execute(query.order_by(s.course.c.code, s.offering.c.id))
                      .mappings().all()]}


def trusted_model():
    try:
        return load_model()
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Prediction model unavailable") from None


@router.get("/model")
def model_info(actor=Depends(current_user)):
    model, checksum = trusted_model()
    return {"model_version": model.model_version, "artifact_sha256": checksum,
            "available_from": model.available_from, "policy": model.policy,
            "training_edition_id": model.training_edition_id,
            "training_edition_hash": model.training_edition_hash, "synthetic_data_only": True}


@router.get("/prediction")
def predict(
    edition_id: UUID, student_id: UUID, offering_id: UUID, cutoff: AwareDatetime,
    actor=Depends(current_user), db: Session = Depends(get_db),
):
    model, checksum = trusted_model()
    if cutoff < model.available_from:
        raise HTTPException(422, "Cutoff precedes model training/validation availability")
    edition = db.execute(select(s.edition).where(
        s.edition.c.id == edition_id, s.edition.c.frozen_at.is_not(None),
    )).mappings().first()
    if not edition:
        raise HTTPException(404, "Frozen dataset not found")
    if edition["generator_version"] != model.generator_version:
        raise HTTPException(422, "Unsupported dataset generator version")
    offering = db.execute(select(s.offering).where(
        s.offering.c.edition_id == edition_id, s.offering.c.id == offering_id,
    )).mappings().first()
    student = db.execute(select(s.student).where(
        s.student.c.edition_id == edition_id, s.student.c.id == student_id,
    )).mappings().first()
    if not offering or not student or student["section_id"] != offering["section_id"]:
        raise HTTPException(404, "Student/offering not found in this edition and section")
    term = db.execute(select(s.term).where(
        s.term.c.edition_id == edition_id, s.term.c.id == offering["term_id"],
    )).mappings().one()
    if not datetime.combine(term["start_date"], time(), LOCAL) <= cutoff < datetime.combine(
        term["end_date"], time(), LOCAL,
    ):
        raise HTTPException(422, "Cutoff outside offering term")
    history_start = cutoff - timedelta(days=model.policy.history_days)
    query = select(
        s.class_session, s.attendance.c.status.label("attendance"), s.attendance.c.recorded_at,
    ).outerjoin(s.attendance, and_(
        s.attendance.c.edition_id == edition_id,
        s.attendance.c.session_id == s.class_session.c.id,
        s.attendance.c.student_id == student_id,
        s.attendance.c.recorded_at <= cutoff,
    )).where(
        s.class_session.c.edition_id == edition_id,
        s.class_session.c.offering_id == offering_id,
        s.class_session.c.starts_at >= history_start, s.class_session.c.ends_at <= cutoff,
    ).limit(1001)
    rows = db.execute(query).mappings().all()
    if len(rows) > 1000:
        raise HTTPException(422, "Historical session limit exceeded")
    example = build_example(RiskExampleRequest(
        cutoff=cutoff, policy=model.policy, events=tuple(AttendanceEvent(
            session_id=str(r["id"]), starts_at=r["starts_at"], ends_at=r["ends_at"],
            status=r["status"], status_recorded_at=r["status_recorded_at"],
            attendance=r["attendance"], recorded_at=r["recorded_at"],
        ) for r in rows),
    ))
    score = probability(model, example.features) if example.features else None
    return {
        "synthetic_data_only": True, "status": example.status,
        "edition_id": edition_id, "edition_hash": edition["logical_content_hash"],
        "student_id": student_id, "offering_id": offering_id, "cutoff": cutoff,
        "horizon_end": cutoff + timedelta(days=model.policy.horizon_days),
        "model_version": model.model_version, "artifact_sha256": checksum,
        "model_available_from": model.available_from,
        "training_edition_id": model.training_edition_id,
        "training_edition_hash": model.training_edition_hash,
        "policy": model.policy, "threshold": model.threshold,
        "risk_probability": score, "at_risk": score >= model.threshold if score is not None else None,
        "features": example.features, "history_coverage": example.history_coverage,
        "observed_sessions": example.observed_history_sessions,
        "expected_sessions": example.expected_history_sessions,
        "notice": "Synthetic forecast, not a confirmed outcome; robustness limits apply.",
    }
