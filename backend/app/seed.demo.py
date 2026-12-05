"""Demo data: 1 chair, 1 author, 1 reviewer, 1 conference, 1 paper.
Safe to run repeatedly. Run:  docker compose exec api python -m app.seed_demo
The admin account is NOT created here (use app.seed_admin)."""
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from passlib.context import CryptContext

from app.db import SessionLocal, Base, engine
from app import models

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
PASSWORD = "Test@1234"

USERS = [
    ("Chair One", "chair@test.com", "chairperson"),
    ("Author One", "author@test.com", "author"),
    ("Reviewer One", "rev1@test.com", "reviewer"),
]


def get_or_create_user(db, name, email, role):
    user = db.query(models.User).filter(models.User.email == email).first()
    if user:
        return user
    fields = dict(
        name=name, email=email, role=role,
        password_hash=pwd.hash(PASSWORD), is_verified=True,
    )
    if hasattr(models.User, "phone"):
        fields["phone"] = "03001234567"
    user = models.User(**fields)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def sample_pdf() -> str:
    """Use backend/sample/sample.pdf if it exists, else a tiny placeholder PDF."""
    uploads = Path("uploads")
    uploads.mkdir(exist_ok=True)
    target = uploads / f"{uuid.uuid4().hex}.pdf"
    src = Path("sample/sample.pdf")
    if src.exists():
        target.write_bytes(src.read_bytes())
    else:
        target.write_bytes(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF")
    return str(target)


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        users = {e: get_or_create_user(db, n, e, r) for n, e, r in USERS}

        conf = db.query(models.Conference).filter(
            models.Conference.name == "Demo Conference 2027").first()
        if not conf:
            conf = models.Conference(
                name="Demo Conference 2027",
                description="Local demo conference",
                start_date=date.today() + timedelta(days=90),
                end_date=date.today() + timedelta(days=92),
                submission_deadline=datetime.utcnow() + timedelta(days=60),
                status="open",
                chairperson_id=users["chair@test.com"].id,
            )
            db.add(conf)
            db.commit()
            db.refresh(conf)

        paper = db.query(models.Paper).filter(
            models.Paper.title == "Demo Paper: Transformer Pruning").first()
        if not paper:
            db.add(models.Paper(
                conference_id=conf.id,
                author_id=users["author@test.com"].id,
                title="Demo Paper: Transformer Pruning",
                abstract="A demo abstract about pruning transformers.",
                keywords="ai, pruning",
                file_path=sample_pdf(),
                status="submitted",
            ))
            db.commit()

        print("Demo data ready. Password for all three: " + PASSWORD)
        print("chair@test.com | author@test.com | rev1@test.com")
    finally:
        db.close()


if __name__ == "__main__":
    main()
