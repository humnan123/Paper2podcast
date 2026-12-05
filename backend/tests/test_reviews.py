import os
import tempfile
from datetime import datetime, date

import bcrypt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models

_engine = create_engine(os.getenv("TEST_DATABASE_URL"))
_Session = sessionmaker(bind=_engine, autoflush=False)

PASSWORD = "Passw0rd!"


def make_user(role, email):
    db = _Session()
    hashed = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode()
    user = models.User(
        name=role,
        email=email,
        password_hash=hashed,
        role=role,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    user_id = user.id
    db.close()
    return user_id


def get_token(client, email):
    res = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def setup(status="accepted"):
    author_id = make_user("author", "author@test.com")
    chair_id = make_user("chairperson", "chair@test.com")
    reviewer_id = make_user("reviewer", "reviewer@test.com")
    make_user("reviewer", "other@test.com")

    db = _Session()
    conference = models.Conference(
        name="Review Conf",
        start_date=date(2027, 3, 1),
        end_date=date(2027, 3, 3),
        submission_deadline=datetime(2027, 2, 1),
        status="open",
        chairperson_id=chair_id,
    )
    db.add(conference)
    db.commit()
    db.refresh(conference)

    pdf = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    pdf.write(b"%PDF-1.4 test paper")
    pdf.close()

    paper = models.Paper(
        conference_id=conference.id,
        author_id=author_id,
        title="Test Paper",
        abstract="Abstract",
        keywords="test",
        file_path=pdf.name,
        status="under_review",
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)

    assignment = models.ReviewAssignment(
        paper_id=paper.id,
        reviewer_id=reviewer_id,
        assigned_by=chair_id,
        status=status,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    assignment_id = assignment.id
    db.close()
    return assignment_id


def create_draft(client, token, assignment_id):
    res = client.post(
        "/reviews",
        json={"assignment_id": assignment_id},
        headers=auth_header(token),
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_assigned_reviewer_creates_draft(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    review = create_draft(client, token, assignment_id)
    assert review["status"] == "draft"


def test_review_blocked_before_accepting(client):
    assignment_id = setup(status="assigned")
    token = get_token(client, "reviewer@test.com")
    res = client.post(
        "/reviews",
        json={"assignment_id": assignment_id},
        headers=auth_header(token),
    )
    assert res.status_code == 400


def test_other_reviewer_cannot_create_review(client):
    assignment_id = setup()
    token = get_token(client, "other@test.com")
    res = client.post(
        "/reviews",
        json={"assignment_id": assignment_id},
        headers=auth_header(token),
    )
    assert res.status_code == 404


def test_invalid_recommendation_rejected(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    review = create_draft(client, token, assignment_id)
    res = client.put(
        f"/reviews/{review['id']}",
        json={"comments": "Good", "recommendation": "maybe"},
        headers=auth_header(token),
    )
    assert res.status_code == 400


def test_draft_can_be_saved(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    review = create_draft(client, token, assignment_id)
    res = client.put(
        f"/reviews/{review['id']}",
        json={"comments": "Solid work", "recommendation": "accept"},
        headers=auth_header(token),
    )
    assert res.status_code == 200
    assert res.json()["recommendation"] == "accept"


def test_submit_requires_recommendation(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    review = create_draft(client, token, assignment_id)
    res = client.post(
        f"/reviews/{review['id']}/submit",
        headers=auth_header(token),
    )
    assert res.status_code == 400


def test_submitted_review_cannot_be_edited(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    review = create_draft(client, token, assignment_id)
    client.put(
        f"/reviews/{review['id']}",
        json={"comments": "Good", "recommendation": "accept"},
        headers=auth_header(token),
    )
    submit = client.post(
        f"/reviews/{review['id']}/submit",
        headers=auth_header(token),
    )
    assert submit.status_code == 200
    edit = client.put(
        f"/reviews/{review['id']}",
        json={"comments": "Changed", "recommendation": "reject"},
        headers=auth_header(token),
    )
    assert edit.status_code == 400


def test_review_cannot_be_submitted_twice(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    review = create_draft(client, token, assignment_id)
    client.put(
        f"/reviews/{review['id']}",
        json={"comments": "Good", "recommendation": "accept"},
        headers=auth_header(token),
    )
    client.post(f"/reviews/{review['id']}/submit", headers=auth_header(token))
    second = client.post(f"/reviews/{review['id']}/submit", headers=auth_header(token))
    assert second.status_code == 400


def test_assigned_reviewer_can_download_paper(client):
    assignment_id = setup()
    token = get_token(client, "reviewer@test.com")
    res = client.get(
        f"/assignments/{assignment_id}/paper",
        headers=auth_header(token),
    )
    assert res.status_code == 200
    assert res.content.startswith(b"%PDF")


def test_other_reviewer_cannot_download_paper(client):
    assignment_id = setup()
    token = get_token(client, "other@test.com")
    res = client.get(
        f"/assignments/{assignment_id}/paper",
        headers=auth_header(token),
    )
    assert res.status_code == 404


def test_paper_blocked_before_accepting(client):
    assignment_id = setup(status="assigned")
    token = get_token(client, "reviewer@test.com")
    res = client.get(
        f"/assignments/{assignment_id}/paper",
        headers=auth_header(token),
    )
    assert res.status_code == 403