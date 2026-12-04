"""
Person 2 tests. Run:  docker compose exec api python -m pytest tests/test_chair_decisions.py -v
Reviews are seeded directly, so Person 1's code is not needed.
"""
import os
from datetime import date, datetime, timedelta

import bcrypt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models

_engine = create_engine(os.getenv("TEST_DATABASE_URL"))
_Session = sessionmaker(bind=_engine, autoflush=False)
PASSWORD = "Passw0rd!"


def make_user(role, email, name=None):
    db = _Session()
    try:
        u = models.User(
            name=name or email.split("@")[0], email=email, role=role, is_verified=True,
            password_hash=bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode(),
        )
        db.add(u); db.commit(); db.refresh(u)
        return u.id
    finally:
        db.close()


def make_conference(chair_id, name="Conf A"):
    db = _Session()
    try:
        c = models.Conference(
            name=name, start_date=date.today() + timedelta(days=60),
            end_date=date.today() + timedelta(days=62),
            submission_deadline=datetime.now() + timedelta(days=30),
            status="open", chairperson_id=chair_id,
        )
        db.add(c); db.commit(); db.refresh(c)
        return c.id
    finally:
        db.close()


def make_paper(conf_id, author_id, title="Paper One"):
    db = _Session()
    try:
        p = models.Paper(conference_id=conf_id, author_id=author_id, title=title,
                         abstract="abs", keywords="a", file_path="uploads/test.pdf")
        db.add(p); db.commit(); db.refresh(p)
        return p.id
    finally:
        db.close()


def seed_review(paper_id, reviewer_id, chair_id, status="submitted", rec="accept"):
    """Accepted assignment + a review row in the given status."""
    db = _Session()
    try:
        a = models.ReviewAssignment(paper_id=paper_id, reviewer_id=reviewer_id,
                                    assigned_by=chair_id, status="accepted")
        db.add(a); db.commit(); db.refresh(a)
        r = models.Review(
            assignment_id=a.id, paper_id=paper_id, reviewer_id=reviewer_id,
            comments="Looks good", recommendation=rec, status=status,
            submitted_at=datetime.utcnow() if status == "submitted" else None,
        )
        db.add(r); db.commit()
    finally:
        db.close()


def login(client, email):
    res = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture(autouse=True)
def sent(monkeypatch):
    box = []
    monkeypatch.setattr("app.routers.chair_decisions.send_author_decision_email",
                        lambda *args: box.append(args))
    return box


@pytest.fixture
def world():
    chair = make_user("chairperson", "chair@test.com")
    author = make_user("author", "author@test.com")
    rev1 = make_user("reviewer", "rev1@test.com", name="Reviewer 1")
    rev2 = make_user("reviewer", "rev2@test.com", name="Reviewer 2")
    conf = make_conference(chair)
    paper = make_paper(conf, author)
    return {"chair": chair, "author": author, "rev1": rev1, "rev2": rev2, "conf": conf, "paper": paper}


@pytest.fixture
def reviewed(world):
    """The paper with one submitted review."""
    seed_review(world["paper"], world["rev1"], world["chair"])
    return world


def decide(client, paper, value="accept", who="chair@test.com"):
    return client.post(f"/papers/{paper}/decision", json={"decision": value}, headers=login(client, who))


# ---- access control
@pytest.mark.parametrize("who", ["author@test.com", "rev1@test.com"])
def test_non_chair_is_blocked(client, reviewed, who):
    assert decide(client, reviewed["paper"], who=who).status_code == 403
    assert client.post(f"/papers/{reviewed['paper']}/announce", headers=login(client, who)).status_code == 403


def test_another_conference_chair_is_blocked(client, reviewed):
    other = make_user("chairperson", "chair2@test.com")
    make_conference(other, name="Conf B")
    h = login(client, "chair2@test.com")
    assert decide(client, reviewed["paper"], who="chair2@test.com").status_code == 403
    assert client.post(f"/papers/{reviewed['paper']}/announce", headers=h).status_code == 403
    assert client.get(f"/conferences/{reviewed['conf']}/review-progress", headers=h).status_code == 403
    assert client.get(f"/conferences/{reviewed['conf']}/papers/{reviewed['paper']}/reviews", headers=h).status_code == 403


# ---- decision rules
def test_decision_before_any_reviews_is_blocked(client, world):
    assert decide(client, world["paper"]).status_code == 400


def test_draft_review_does_not_count(client, world):
    seed_review(world["paper"], world["rev1"], world["chair"], status="draft")
    assert decide(client, world["paper"]).status_code == 400


def test_chair_can_save_a_decision(client, reviewed):
    res = decide(client, reviewed["paper"], "accept")
    assert res.status_code == 201
    assert res.json()["announced"] is False


def test_second_decision_is_blocked(client, reviewed):
    assert decide(client, reviewed["paper"], "accept").status_code == 201
    assert decide(client, reviewed["paper"], "reject").status_code == 409


def test_invalid_decision_value_is_rejected(client, reviewed):
    assert decide(client, reviewed["paper"], "maybe").status_code == 422


# ---- NFR11 hidden until announced
def test_decision_hidden_from_author_until_announced(client, reviewed):
    decide(client, reviewed["paper"], "accept")
    a = login(client, "author@test.com")
    assert client.get(f"/papers/{reviewed['paper']}/decision", headers=a).status_code == 404
    assert client.get("/papers/mine", headers=a).json()[0]["status"] == "submitted"

    client.post(f"/papers/{reviewed['paper']}/announce", headers=login(client, "chair@test.com"))
    res = client.get(f"/papers/{reviewed['paper']}/decision", headers=a)
    assert res.status_code == 200 and res.json()["decision"] == "accept"
    assert client.get("/papers/mine", headers=a).json()[0]["status"] == "accepted"


def test_announce_emails_the_author(client, reviewed, sent):
    decide(client, reviewed["paper"], "reject")
    res = client.post(f"/papers/{reviewed['paper']}/announce", headers=login(client, "chair@test.com"))
    assert res.status_code == 200
    assert len(sent) == 1 and sent[0][0] == "author@test.com"


def test_announce_needs_a_decision_and_only_works_once(client, reviewed):
    h = login(client, "chair@test.com")
    assert client.post(f"/papers/{reviewed['paper']}/announce", headers=h).status_code == 400
    decide(client, reviewed["paper"])
    assert client.post(f"/papers/{reviewed['paper']}/announce", headers=h).status_code == 200
    assert client.post(f"/papers/{reviewed['paper']}/announce", headers=h).status_code == 409


# ---- chair read endpoints
def test_progress_counts(client, world):
    seed_review(world["paper"], world["rev1"], world["chair"], status="submitted")
    seed_review(world["paper"], world["rev2"], world["chair"], status="draft")
    row = client.get(f"/conferences/{world['conf']}/review-progress",
                     headers=login(client, "chair@test.com")).json()[0]
    assert (row["assigned"], row["submitted"], row["outstanding"]) == (2, 1, 1)


def test_reviews_endpoint_returns_only_submitted(client, world):
    seed_review(world["paper"], world["rev1"], world["chair"], status="submitted")
    seed_review(world["paper"], world["rev2"], world["chair"], status="draft")
    res = client.get(f"/conferences/{world['conf']}/papers/{world['paper']}/reviews",
                     headers=login(client, "chair@test.com"))
    assert res.status_code == 200
    assert [r["reviewer_name"] for r in res.json()] == ["Reviewer 1"]