"""
Person 3: script generation and chair approval. FR7.1, FR7.3, FR7.5.

  POST /papers/{id}/podcast/script           start generating the script (chair of that conference, or admin)
  POST /papers/{id}/podcast/script/approve   approve the draft script (video generation can start after this)
  GET  /papers/{id}/podcast                  current status and script (chair or admin)
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import models
from app.db import get_db
from app.dependencies import get_current_user
from app.services import script_gen

router = APIRouter(tags=["podcasts"])

STUCK_AFTER = timedelta(minutes=10)  # a job 'generating' for longer than this is treated as dead


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def chair_or_admin(user=Depends(get_current_user)):
    if user.get("role") not in ("chairperson", "admin"):
        raise HTTPException(status_code=403, detail="Permission denied")
    return user


def _paper_for(db: Session, paper_id: int, user):
    paper = db.get(models.Paper, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    conf = db.get(models.Conference, paper.conference_id)
    if user["role"] == "chairperson" and (conf is None or conf.chairperson_id != user["id"]):
        raise HTTPException(status_code=403, detail="This is not your conference")
    return paper


def _podcast_dict(paper_id, p):
    if p is None:
        return {"paper_id": paper_id, "script_status": "none", "script": None, "error": None, "status": None}
    return {
        "paper_id": paper_id,
        "script_status": p.script_status,
        "script": p.script,
        "error": p.error_message,
        "status": p.status,
    }


def script_is_approved(db: Session, paper_id: int) -> bool:
    """For Person 5: video generation must be blocked until this is True."""
    p = db.query(models.Podcast).filter(models.Podcast.paper_id == paper_id).first()
    return p is not None and p.script_status == "approved"


@router.post("/papers/{paper_id}/podcast/script", status_code=202)
def start_script(
    paper_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user=Depends(chair_or_admin),
):
    paper = _paper_for(db, paper_id, user)
    if paper.status != "accepted":
        raise HTTPException(status_code=400, detail="Only accepted papers can get a podcast script")

    podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper.id).with_for_update().first()
    if podcast is None:
        podcast = models.Podcast(paper_id=paper.id)
        db.add(podcast)
    elif podcast.script_status == "approved":
        raise HTTPException(status_code=409, detail="The script is already approved")
    elif podcast.script_status == "generating" and (_utcnow() - (podcast.updated_at or _utcnow())) < STUCK_AFTER:
        raise HTTPException(status_code=409, detail="The script is already being generated")

    podcast.script_status = "generating"
    podcast.error_message = None
    podcast.updated_at = _utcnow()
    try:
        db.commit()
    except IntegrityError:  # two clicks at once hit unique(paper_id)
        db.rollback()
        raise HTTPException(status_code=409, detail="The script is already being generated")
    db.refresh(podcast)

    # the background job opens its own session on the same database
    background_tasks.add_task(script_gen.generate_script, paper.id, sessionmaker(bind=db.get_bind()))
    return _podcast_dict(paper.id, podcast)


@router.post("/papers/{paper_id}/podcast/script/approve")
def approve_script(
    paper_id: int,
    db: Session = Depends(get_db),
    user=Depends(chair_or_admin),
):
    paper = _paper_for(db, paper_id, user)
    podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper.id).with_for_update().first()
    if podcast is not None and podcast.script_status == "approved":
        raise HTTPException(status_code=409, detail="The script is already approved")
    if podcast is None or podcast.script_status != "draft" or not podcast.script:
        raise HTTPException(status_code=400, detail="There is no draft script to approve")

    podcast.script_status = "approved"
    podcast.updated_at = _utcnow()
    db.commit()
    db.refresh(podcast)
    return _podcast_dict(paper.id, podcast)


@router.get("/papers/{paper_id}/podcast")
def get_podcast(
    paper_id: int,
    db: Session = Depends(get_db),
    user=Depends(chair_or_admin),
):
    paper = _paper_for(db, paper_id, user)
    podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper.id).first()
    return _podcast_dict(paper.id, podcast)
