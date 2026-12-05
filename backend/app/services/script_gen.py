"""Person 3: turn an accepted paper's PDF into a two-host podcast script (FR7.1, FR7.5).

Settings (put them in .env, never on GitHub):
  LLM_API_URL  full URL of an OpenAI-style chat completions endpoint
  LLM_API_KEY  your key
  LLM_MODEL    the model name
"""
import logging
import os
import re
from datetime import datetime, timezone

import httpx
from pypdf import PdfReader

from app import models

log = logging.getLogger(__name__)

MAX_CHARS = 24000   # limit on how much paper text we send to the LLM
MIN_TURNS = 4       # a script needs at least this many lines
LINE_RE = re.compile(r"^\W*(ALEX|SAM)\s*:\W*\s*(.+)$", re.IGNORECASE)

# Person 4 splits the script on these two speaker names, one turn per line.
SYSTEM_PROMPT = """You write scripts for a short two-host podcast that explains a research paper.
The hosts are ALEX (asks the questions and keeps things simple) and SAM (explains the paper).

Rules:
1. Use ONLY information that appears in the paper text given by the user. Do not invent facts, numbers, results, names, quotes or citations.
2. If the paper does not say something, do not say it. Never mention a reference unless it appears in the text.
3. Keep it friendly and clear for a general audience, about 10 to 16 turns.
4. Output ONLY the dialogue. Every line must start with ALEX: or SAM: and hold one speaker turn. No headings, no stage directions, no markdown."""


class ScriptError(Exception):
    """A problem we can explain to the chairperson in one sentence."""


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def extract_text(path, max_chars=MAX_CHARS):
    try:
        reader = PdfReader(path)
        parts, total = [], 0
        for page in reader.pages:
            chunk = page.extract_text() or ""
            parts.append(chunk)
            total += len(chunk)
            if total >= max_chars:
                break
    except FileNotFoundError:
        raise ScriptError("The paper's PDF file could not be found")
    except Exception:
        log.exception("Could not read the PDF %s", path)
        raise ScriptError("The paper's PDF could not be read")

    text = " ".join(" ".join(parts).split())
    if not text:
        raise ScriptError("No readable text was found in the PDF (it may be a scanned image)")
    return text[:max_chars]


def build_messages(title, abstract, text):
    user = f"Paper title: {title}\n\nAbstract:\n{abstract}\n\nPaper text:\n{text}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def call_llm(messages):
    url = os.getenv("LLM_API_URL")
    key = os.getenv("LLM_API_KEY")
    model = os.getenv("LLM_MODEL")
    if not (url and key and model):
        raise ScriptError("The LLM is not set up (LLM_API_URL, LLM_API_KEY and LLM_MODEL are missing in .env)")
    try:
        res = httpx.post(
            url,
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": messages, "temperature": 0.4},
            timeout=120,
        )
        res.raise_for_status()
        content = res.json()["choices"][0]["message"]["content"]
    except Exception:
        log.exception("The LLM request failed")
        raise ScriptError("The LLM request failed. Please try again")
    if not content or not content.strip():
        raise ScriptError("The LLM returned an empty script")
    return content


def validate_script(raw):
    """Every line must be 'ALEX: ...' or 'SAM: ...'. Returns the cleaned script."""
    turns = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        m = LINE_RE.match(line)
        if not m:
            raise ScriptError("The LLM did not return a valid two-host script")
        turns.append(f"{m.group(1).upper()}: {m.group(2).strip()}")
    if len(turns) < MIN_TURNS:
        raise ScriptError("The LLM script was too short")
    return "\n".join(turns)


def _mark_failed(db, podcast, message):
    podcast.script_status = "failed"
    podcast.error_message = message[:500]
    podcast.updated_at = _utcnow()
    db.commit()


def generate_script(paper_id, session_factory):
    """Runs in the background. Always ends in 'draft' or 'failed', never stays 'generating'."""
    db = session_factory()
    try:
        podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper_id).first()
        paper = db.get(models.Paper, paper_id)
        if podcast is None or paper is None:
            return
        try:
            text = extract_text(paper.file_path)
            raw = call_llm(build_messages(paper.title, paper.abstract, text))
            script = validate_script(raw)
        except ScriptError as err:
            _mark_failed(db, podcast, str(err))
            return
        except Exception:
            log.exception("Unexpected error while generating the script for paper %s", paper_id)
            _mark_failed(db, podcast, "Unexpected error while generating the script")
            return

        podcast.script = script
        podcast.script_status = "draft"
        podcast.error_message = None
        podcast.updated_at = _utcnow()
        db.commit()
    finally:
        db.close()
