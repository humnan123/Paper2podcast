"""
Person 2: chair reviews progress, saves a decision, announces it.
FR6.2, FR6.4, FR6.5, NFR11.

  GET  /conferences/{id}/papers/{paper_id}/reviews   submitted reviews (chair only)
  GET  /conferences/{id}/review-progress             assigned / submitted / outstanding per paper
  POST /papers/{id}/decision                         save decision as draft (not announced)
  POST /papers/{id}/announce                         release it + email the author
  GET  /papers/{id}/decision                         author view, 404 until announced (NFR11)
"""
import logging
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.db import get_db
from app.dependencies import require_role
from app.email_service import send_author_decision_email

log = logging.getLogger(__name__)
router = APIRouter(tags=["chair-decisions"])

ACTIVE_STATUSES = ("assigned", "accepted")  # declined reviewers don't count


# ----------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(value):
    return value.isoformat() if value is not None else None


def _own_conference(db: Session, conference_id: int, user_id: int):
    conf = db.get(models.Conference, conference_id)
    if conf is None:
        raise HTTPException(status_code=404, detail="Conference not found")
    if conf.chairperson_id != user_id:
        raise HTTPException(status_code=403, detail="This is not your conference")
    return conf


def _paper_for_chair(db: Session, paper_id: int, user_id: int):
    paper = db.get(models.Paper, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    conf = _own_conference(db, paper.conference_id, user_id)
    return paper, conf


def _submitted_count(db: Session, paper_id: int) -> int:
    return (
        db.query(models.Review)
        .filter(models.Review.paper_id == paper_id, models.Review.status == "submitted")
        .count()
    )


def _decision_dict(d) -> dict:
    return {
        "id": d.id,
        "paper_id": d.paper_id,
        "decision": d.decision,
        "announced": d.announced,
        "announced_at": _iso(d.announced_at),
    }


class DecisionBody(BaseModel):
    decision: Literal["accept", "reject"]


# ------------------------------------------------------------------ chair
@router.get("/conferences/{conference_id}/papers/{paper_id}/reviews")
def paper_reviews(
    conference_id: int,
    paper_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("chairperson")),
):
    _own_conference(db, conference_id, user["id"])
    paper = db.get(models.Paper, paper_id)
    if paper is None or paper.conference_id != conference_id:
        raise HTTPException(status_code=404, detail="Paper not found in this conference")

    rows = (
        db.query(models.Review, models.User)
        .join(models.User, models.User.id == models.Review.reviewer_id)
        .filter(models.Review.paper_id == paper_id, models.Review.status == "submitted")
        .order_by(models.Review.id)
        .all()
    )
    return [
        {
            "id": r.id,
            "reviewer_name": u.name,  # chair may see reviewer identity (FR5.4)
            "comments": r.comments,
            "recommendation": r.recommendation,
            "submitted_at": _iso(r.submitted_at),
        }
        for r, u in rows
    ]


@router.get("/conferences/{conference_id}/review-progress")
def review_progress(
    conference_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("chairperson")),
):
    _own_conference(db, conference_id, user["id"])
    papers = (
        db.query(models.Paper)
        .filter(models.Paper.conference_id == conference_id)
        .order_by(models.Paper.id)
        .all()
    )
    result = []
    for p in papers:
        assigned = (
            db.query(models.ReviewAssignment)
            .filter(
                models.ReviewAssignment.paper_id == p.id,
                models.ReviewAssignment.status.in_(ACTIVE_STATUSES),
            )
            .count()
        )
        submitted = _submitted_count(db, p.id)
        d = db.query(models.Decision).filter(models.Decision.paper_id == p.id).first()
        result.append(
            {
                "paper_id": p.id,
                "title": p.title,
                "assigned": assigned,
                "submitted": submitted,
                "outstanding": max(assigned - submitted, 0),
                "decision": d.decision if d else None,
                "announced": d.announced if d else False,
            }
        )
    return result


@router.post("/papers/{paper_id}/decision", status_code=201)
def save_decision(
    paper_id: int,
    body: DecisionBody,
    db: Session = Depends(get_db),
    user=Depends(require_role("chairperson")),
):
    paper, _ = _paper_for_chair(db, paper_id, user["id"])

    if _submitted_count(db, paper.id) == 0:
        raise HTTPException(status_code=400, detail="Cannot decide: this paper has no submitted reviews")

    if db.query(models.Decision).filter(models.Decision.paper_id == paper.id).first():
        raise HTTPException(status_code=409, detail="A decision already exists for this paper")

    d = models.Decision(paper_id=paper.id, decision=body.decision, decided_by=user["id"], announced=False)
    db.add(d)
    try:
        db.commit()
    except IntegrityError:  # two clicks at once hit unique(paper_id)
        db.rollback()
        raise HTTPException(status_code=409, detail="A decision already exists for this paper")
    db.refresh(d)
    return _decision_dict(d)


@router.post("/papers/{paper_id}/announce")
def announce(
    paper_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("chairperson")),
):
    paper, conf = _paper_for_chair(db, paper_id, user["id"])

    d = (
        db.query(models.Decision)
        .filter(models.Decision.paper_id == paper.id)
        .with_for_update()  # lock the row so a double click can't announce twice
        .first()
    )
    if d is None:
        raise HTTPException(status_code=400, detail="Save a decision before announcing")
    if d.announced:
        raise HTTPException(status_code=409, detail="This decision was already announced")

    d.announced = True
    d.announced_at = _utcnow()
    paper.status = "accepted" if d.decision == "accept" else "rejected"  # only changes here (NFR11)
    db.commit()
    db.refresh(d)

    author = db.get(models.User, paper.author_id)
    if author is not None:
        try:  # an email problem must not undo the announcement
            send_author_decision_email(author.email, author.name, paper.title, conf.name, d.decision)
        except Exception:
            log.exception("Could not send the decision email to %s", author.email)

    return _decision_dict(d)


# ----------------------------------------------------------------- author
@router.get("/papers/{paper_id}/decision")
def author_decision(
    paper_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("author")),
):
    paper = db.get(models.Paper, paper_id)
    if paper is None or paper.author_id != user["id"]:
        raise HTTPException(status_code=404, detail="Paper not found")
    d = db.query(models.Decision).filter(models.Decision.paper_id == paper.id).first()
    if d is None or not d.announced:  # hidden until announced
        raise HTTPException(status_code=404, detail="No decision available yet")
    return _decision_dict(d)