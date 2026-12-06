from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Conference, Paper, Review, ReviewAssignment, User
from app.dependencies import require_role
from app.email_service import send_email

router = APIRouter(tags=["reviews"])

ALLOWED = {"accept", "minor_revision", "major_revision", "reject"}

def uid(user):
    return user["id"] if isinstance(user, dict) else user.id

class ReviewCreate(BaseModel):
    assignment_id: int
    comments: str = ""
    recommendation: str | None = None


class ReviewUpdate(BaseModel):
    comments: str
    recommendation: str | None = None


def check_recommendation(value):
    if value is not None and value not in ALLOWED:
        raise HTTPException(400, "Invalid recommendation")


def get_own_assignment(db, assignment_id, reviewer):
    assignment = db.get(ReviewAssignment, assignment_id)
    if not assignment or assignment.reviewer_id != uid(reviewer):
        raise HTTPException(404, "Assignment not found")
    return assignment


def get_own_review(db, review_id, reviewer):
    review = db.get(Review, review_id)
    if not review or review.reviewer_id != uid(reviewer):
        raise HTTPException(404, "Review not found")
    return review


def notify_chair(db, review):
    # An email failure must not block the review from being submitted.
    try:
        paper = db.get(Paper, review.paper_id)
        conference = db.get(Conference, paper.conference_id)
        chair = db.get(User, conference.chairperson_id)
        if chair:
            send_email(
                chair.email,
                "Review submitted",
                f"A review was submitted for paper: {paper.title}",
            )
    except Exception:
        pass


@router.get("/assignments/{assignment_id}/paper")
def get_paper(
    assignment_id: int,
    db: Session = Depends(get_db),
    reviewer=Depends(require_role("reviewer")),
):
    assignment = get_own_assignment(db, assignment_id, reviewer)
    if assignment.status != "accepted":
        raise HTTPException(403, "Accept the assignment to view the paper")
    paper = db.get(Paper, assignment.paper_id)
    return FileResponse(paper.file_path, media_type="application/pdf")


@router.get("/reviews/by-assignment/{assignment_id}")
def get_review_for_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    reviewer=Depends(require_role("reviewer")),
):
    assignment = get_own_assignment(db, assignment_id, reviewer)
    review = db.query(Review).filter(Review.assignment_id == assignment.id).first()
    if not review:
        raise HTTPException(404, "No review yet")
    return review


@router.post("/reviews", status_code=201)
def create_review(
    data: ReviewCreate,
    db: Session = Depends(get_db),
    reviewer=Depends(require_role("reviewer")),
):
    assignment = get_own_assignment(db, data.assignment_id, reviewer)
    if assignment.status != "accepted":
        raise HTTPException(400, "Accept the assignment before reviewing")
    existing = db.query(Review).filter(Review.assignment_id == assignment.id).first()
    if existing:
        raise HTTPException(409, "A review already exists for this assignment")
    check_recommendation(data.recommendation)
    review = Review(
        assignment_id=assignment.id,
        paper_id=assignment.paper_id,
        reviewer_id=uid(reviewer),
        comments=data.comments,
        recommendation=data.recommendation,
        status="draft",
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.put("/reviews/{review_id}")
def update_review(
    review_id: int,
    data: ReviewUpdate,
    db: Session = Depends(get_db),
    reviewer=Depends(require_role("reviewer")),
):
    review = get_own_review(db, review_id, reviewer)
    if review.status != "draft":
        raise HTTPException(400, "Submitted reviews cannot be changed")
    check_recommendation(data.recommendation)
    review.comments = data.comments
    review.recommendation = data.recommendation
    db.commit()
    db.refresh(review)
    return review


@router.post("/reviews/{review_id}/submit")
def submit_review(
    review_id: int,
    db: Session = Depends(get_db),
    reviewer=Depends(require_role("reviewer")),
):
    review = get_own_review(db, review_id, reviewer)
    if review.status == "submitted":
        raise HTTPException(400, "Review already submitted")
    if not review.comments.strip() or review.recommendation is None:
        raise HTTPException(400, "Add comments and a recommendation before submitting")
    review.status = "submitted"
    review.submitted_at = datetime.utcnow()
    db.commit()
    db.refresh(review)
    notify_chair(db, review)
    return review