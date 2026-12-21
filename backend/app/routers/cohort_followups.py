"""Mentor -> batch follow-ups: a mentor sends one follow-up message to every student of a cohort they teach.

Each student receives it like any other message from their mentor: it appears under the student's mentor messages.
Only mentors send these, and only to students they can already see. There is no admin-to-student messaging.
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db
from ..models import Cohort, CohortFollowUp, Student, StudentFeedback, User
from ..rbac import scope_condition
from ..security import current_user

router = APIRouter(prefix="/api/cohorts", tags=["cohort-followups"])


class BatchFollowUpIn(BaseModel):
    message: str = Field(min_length=1, max_length=1500)


def mentor_only(user: User = Depends(current_user)) -> User:
    if user.role != "mentor":
        raise HTTPException(403, "Only a mentor can send a follow-up to a batch.")
    return user


def _recipients(db: Session, user: User, cohort_id: int) -> list:
    """The students of this cohort that this mentor may see (same rule as everywhere else), without students who left."""
    q = select(Student).where(Student.cohort_id == cohort_id, scope_condition(db, user), Student.status.notin_(("left", "archived")))
    return list(db.scalars(q).all())


def _cohort_for(db: Session, user: User, cid: int) -> Cohort:
    c = db.get(Cohort, cid)
    # the same answer for "missing" and "not yours"
    if c is None or c.status == "archived" or not _recipients(db, user, cid):
        raise HTTPException(404, "Cohort not found")
    return c


def _out(f: CohortFollowUp) -> dict:
    return {"id": f.id, "message": f.message, "recipients": f.recipients, "created_at": f.created_at.isoformat(timespec="minutes")}


@router.get("/{cid}/follow-ups")
def list_batch_followups(cid: int, db: Session = Depends(get_db), user: User = Depends(mentor_only)):
    """What this mentor already sent to the batch, newest first, plus how many students a new message would reach."""
    c = _cohort_for(db, user, cid)
    rows = db.scalars(select(CohortFollowUp).where(CohortFollowUp.cohort_id == cid, CohortFollowUp.mentor_id == user.id)
                      .order_by(CohortFollowUp.id.desc()).limit(50)).all()
    return {"cohort": c.name, "recipients_now": len(_recipients(db, user, cid)), "items": [_out(f) for f in rows]}


@router.post("/{cid}/follow-ups")
def send_batch_followup(cid: int, body: BatchFollowUpIn, db: Session = Depends(get_db), user: User = Depends(mentor_only)):
    c = _cohort_for(db, user, cid)
    text = body.message.strip()
    if not text:
        raise HTTPException(422, "Write a message first.")
    recent = db.scalar(select(CohortFollowUp.id).where(
        CohortFollowUp.cohort_id == cid, CohortFollowUp.mentor_id == user.id, CohortFollowUp.message == text,
        CohortFollowUp.created_at > datetime.utcnow() - timedelta(minutes=2)))
    if recent:
        raise HTTPException(409, "You already sent this exact message to the batch a moment ago.")
    students = _recipients(db, user, cid)
    ids = [s.student_id for s in students]
    for sid in ids:
        db.add(StudentFeedback(student_id=sid, author_id=user.id, author_name=user.full_name, message=text))
    rec = CohortFollowUp(cohort_id=cid, mentor_id=user.id, mentor_name=user.full_name, message=text, recipients=len(ids))
    db.add(rec)
    db.commit()
    audit.log(db, user, "cohort_followup_sent", "cohort", cid, {"cohort": c.name, "recipients": len(ids)})
    return _out(rec)