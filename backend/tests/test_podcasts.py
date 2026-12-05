import os
from datetime import datetime, timedelta

import bcrypt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models
from app.routers import podcasts as podcasts_router
from app.services import script_gen

_engine = create_engine(os.getenv("TEST_DATABASE_URL"))
_Session = sessionmaker(bind=_engine, autoflush=False)

PASSWORD = "Passw0rd!"
GOOD_SCRIPT = (
    "ALEX: Welcome! Today we look at a paper about sleep and memory.\n"
    "SAM: Right. The authors studied how sleep affects what we remember.\n"
    "ALEX: What did they find?\n"
    "SAM: They report that people who slept remembered more."
)


def make_pdf(text):
    """A tiny but valid one-page PDF that contains `text`."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def make_user(role, email):
    db = _Session()
    hashed = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode()
    user = models.User(name=role, email=email, password_hash=hashed, role=role, is_verified=True)
    db.add(user)
    db.commit()
    uid = user.id
    db.close()
    return uid


def setup_paper(tmp_path, paper_status="accepted", pdf_text="Sleep helps memory"):
    """A chairperson, another chairperson, an author, an admin, and one paper."""
    chair = make_user("chairperson", "chair@test.com")
    make_user("chairperson", "otherchair@test.com")
    author = make_user("author", "author@test.com")
    make_user("admin", "admin@test.com")

    pdf = tmp_path / "paper.pdf"
    pdf.write_bytes(make_pdf(pdf_text))

    db = _Session()
    conf = models.Conference(
        name="Conf",
        start_date=(datetime.utcnow() + timedelta(days=60)).date(),
        submission_deadline=datetime.utcnow() + timedelta(days=30),
        status="open",
        chairperson_id=chair,
    )
    db.add(conf)
    db.commit()
    paper = models.Paper(
        conference_id=conf.id, author_id=author, title="Sleep and memory",
        abstract="An abstract", file_path=str(pdf), status=paper_status,
    )
    db.add(paper)
    db.commit()
    paper_id = paper.id
    db.close()
    return paper_id


def auth(client, email):
    res = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def fake_llm(monkeypatch):
    monkeypatch.setattr(script_gen, "call_llm", lambda messages: GOOD_SCRIPT)


def generate(client, email, paper_id):
    return client.post(f"/papers/{paper_id}/podcast/script", headers=auth(client, email))


def podcast(client, email, paper_id):
    return client.get(f"/papers/{paper_id}/podcast", headers=auth(client, email)).json()


# ---------------------------------------------------------------- who can do what
def test_author_cannot_generate(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    assert generate(client, "author@test.com", pid).status_code == 403


def test_chair_of_another_conference_is_blocked(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    assert generate(client, "otherchair@test.com", pid).status_code == 403


def test_paper_that_is_not_accepted_is_blocked(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path, paper_status="submitted")
    assert generate(client, "chair@test.com", pid).status_code == 400


def test_unknown_paper_returns_404(client, tmp_path, fake_llm):
    setup_paper(tmp_path)
    assert generate(client, "chair@test.com", 9999).status_code == 404


# ---------------------------------------------------------------- generation
def test_chair_generates_a_draft_script(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    res = generate(client, "chair@test.com", pid)
    assert res.status_code == 202
    data = podcast(client, "chair@test.com", pid)
    assert data["script_status"] == "draft"
    assert data["script"].startswith("ALEX:")


def test_admin_can_generate_and_approve(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    assert generate(client, "admin@test.com", pid).status_code == 202
    res = client.post(f"/papers/{pid}/podcast/script/approve", headers=auth(client, "admin@test.com"))
    assert res.status_code == 200
    assert res.json()["script_status"] == "approved"


def test_failed_llm_call_leaves_status_failed(client, tmp_path, monkeypatch):
    def broken(messages):
        raise script_gen.ScriptError("The LLM request failed. Please try again")
    monkeypatch.setattr(script_gen, "call_llm", broken)
    pid = setup_paper(tmp_path)
    generate(client, "chair@test.com", pid)
    data = podcast(client, "chair@test.com", pid)
    assert data["script_status"] == "failed"
    assert data["error"]


def test_unexpected_llm_crash_also_leaves_status_failed(client, tmp_path, monkeypatch):
    def crash(messages):
        raise RuntimeError("boom")
    monkeypatch.setattr(script_gen, "call_llm", crash)
    pid = setup_paper(tmp_path)
    generate(client, "chair@test.com", pid)
    assert podcast(client, "chair@test.com", pid)["script_status"] == "failed"


def test_script_in_the_wrong_format_is_rejected(client, tmp_path, monkeypatch):
    monkeypatch.setattr(script_gen, "call_llm", lambda m: "Here is your podcast! Enjoy.")
    pid = setup_paper(tmp_path)
    generate(client, "chair@test.com", pid)
    assert podcast(client, "chair@test.com", pid)["script_status"] == "failed"


def test_missing_pdf_file_fails(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    (tmp_path / "paper.pdf").unlink()
    generate(client, "chair@test.com", pid)
    data = podcast(client, "chair@test.com", pid)
    assert data["script_status"] == "failed"
    assert "PDF" in data["error"]


def test_failed_script_can_be_generated_again(client, tmp_path, monkeypatch):
    pid = setup_paper(tmp_path)
    monkeypatch.setattr(script_gen, "call_llm", lambda m: "nonsense")
    generate(client, "chair@test.com", pid)
    assert podcast(client, "chair@test.com", pid)["script_status"] == "failed"
    monkeypatch.setattr(script_gen, "call_llm", lambda m: GOOD_SCRIPT)
    assert generate(client, "chair@test.com", pid).status_code == 202
    assert podcast(client, "chair@test.com", pid)["script_status"] == "draft"


def test_second_click_while_generating_is_blocked(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    db = _Session()
    db.add(models.Podcast(paper_id=pid, script_status="generating", updated_at=datetime.utcnow()))
    db.commit()
    db.close()
    assert generate(client, "chair@test.com", pid).status_code == 409


def test_prompt_stays_grounded_in_the_paper():
    messages = script_gen.build_messages("My title", "My abstract", "Sleep helps memory a lot.")
    system, user = messages[0]["content"], messages[1]["content"]
    assert "Do not invent" in system
    assert "citations" in system
    assert "Sleep helps memory a lot." in user
    assert "My title" in user


def test_pdf_text_is_extracted_and_limited(tmp_path):
    pdf = tmp_path / "p.pdf"
    pdf.write_bytes(make_pdf("Sleep helps memory"))
    assert "Sleep helps memory" in script_gen.extract_text(str(pdf))
    assert len(script_gen.extract_text(str(pdf), max_chars=5)) == 5


# ---------------------------------------------------------------- approval
def test_nothing_to_approve_before_generation(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    res = client.post(f"/papers/{pid}/podcast/script/approve", headers=auth(client, "chair@test.com"))
    assert res.status_code == 400


def test_chair_approves_and_video_gate_opens(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    db = _Session()
    try:
        assert podcasts_router.script_is_approved(db, pid) is False  # blocked until approved
        generate(client, "chair@test.com", pid)
        db.expire_all()
        assert podcasts_router.script_is_approved(db, pid) is False  # a draft is not enough
        res = client.post(f"/papers/{pid}/podcast/script/approve", headers=auth(client, "chair@test.com"))
        assert res.status_code == 200
        db.expire_all()
        assert podcasts_router.script_is_approved(db, pid) is True
    finally:
        db.close()


def test_other_chair_cannot_approve(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    generate(client, "chair@test.com", pid)
    res = client.post(f"/papers/{pid}/podcast/script/approve", headers=auth(client, "otherchair@test.com"))
    assert res.status_code == 403


def test_approved_script_cannot_be_approved_or_regenerated(client, tmp_path, fake_llm):
    pid = setup_paper(tmp_path)
    generate(client, "chair@test.com", pid)
    client.post(f"/papers/{pid}/podcast/script/approve", headers=auth(client, "chair@test.com"))
    again = client.post(f"/papers/{pid}/podcast/script/approve", headers=auth(client, "chair@test.com"))
    assert again.status_code == 409
    assert generate(client, "chair@test.com", pid).status_code == 409


def test_status_is_none_before_generation(client, tmp_path):
    pid = setup_paper(tmp_path)
    assert podcast(client, "chair@test.com", pid)["script_status"] == "none"
