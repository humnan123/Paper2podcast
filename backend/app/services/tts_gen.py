"""Person 4: approved script -> one audio clip per turn -> one joined file (FR7.6, FR7.9).

Checkpoints: every finished clip is a file on disk and is skipped on a retry, and a
finished joined file is reused. A failed run resumes from the last finished clip.
Settings (optional, in backend/.env):
  TTS_VOICE_ALEX, TTS_VOICE_SAM, AUDIO_DIR
"""
import asyncio
import logging
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from app import models

log = logging.getLogger(__name__)

AUDIO_DIR = Path(os.getenv("AUDIO_DIR", "uploads/podcasts"))
VOICES = {
    "ALEX": os.getenv("TTS_VOICE_ALEX", "en-US-GuyNeural"),
    "SAM": os.getenv("TTS_VOICE_SAM", "en-US-JennyNeural"),
}
LINE_RE = re.compile(r"^(ALEX|SAM):\s*(.+)$")
RETRIES = 3
RETRY_DELAY = 2  # seconds, multiplied by the attempt number


class AudioError(Exception):
    """A problem we can explain to the chairperson in one sentence."""


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def split_turns(script):
    """'ALEX: hi' lines -> [('ALEX', 'hi'), ...]"""
    turns = []
    for line in (script or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = LINE_RE.match(line)
        if not m:
            raise AudioError("The approved script has a line that is not ALEX: or SAM:")
        turns.append((m.group(1), m.group(2).strip()))
    if not turns:
        raise AudioError("The approved script is empty")
    return turns


async def _edge_save(text, voice, out):
    import edge_tts
    await edge_tts.Communicate(text, voice).save(out)


def synthesize(text, voice, out):
    """Write one spoken clip to `out`. Tests replace this function."""
    asyncio.run(_edge_save(text, voice, str(out)))


def _make_clip(text, voice, clip):
    part = clip.with_suffix(".part")
    last = None
    for attempt in range(1, RETRIES + 1):
        try:
            synthesize(text, voice, part)
            if not part.exists() or part.stat().st_size == 0:
                raise RuntimeError("empty audio")
            part.replace(clip)  # only a finished clip gets its real name
            return
        except Exception as err:
            last = err
            log.warning("TTS attempt %s/%s failed for %s: %s", attempt, RETRIES, clip.name, err)
            time.sleep(RETRY_DELAY * attempt)
    raise AudioError(f"Voice synthesis failed after {RETRIES} tries: {last}")


def join_clips(clips, out):
    part = out.with_suffix(".part.mp3")
    ffmpeg = shutil.which("ffmpeg")
    done = False
    if ffmpeg:
        listing = out.with_suffix(".txt")
        listing.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in clips))
        res = subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(part)],
            capture_output=True,
        )
        done = res.returncode == 0
        if not done:
            log.warning("ffmpeg join failed, falling back to plain joining")
    if not done:  # mp3 files can simply be appended one after another
        with open(part, "wb") as f:
            for c in clips:
                f.write(c.read_bytes())
    part.replace(out)


def build_audio(turns, folder):
    """Make the clips and the joined file. Returns the joined file's path."""
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / "full.mp3"
    if final.exists() and final.stat().st_size > 0:  # checkpoint: audio already done
        return final
    clips = []
    for i, (speaker, text) in enumerate(turns, start=1):
        clip = folder / f"{i:03d}_{speaker}.mp3"
        if not (clip.exists() and clip.stat().st_size > 0):  # checkpoint: clip done
            _make_clip(text, VOICES[speaker], clip)
        clips.append(clip)
    join_clips(clips, final)
    return final


def _mark_failed(db, podcast, message):
    podcast.audio_status = "failed"
    podcast.audio_error = message[:500]
    podcast.updated_at = _utcnow()
    db.commit()


def generate_audio(paper_id, session_factory):
    """Background job. Always ends in 'ready' or 'failed', never stays 'generating'."""
    db = session_factory()
    try:
        podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper_id).first()
        if podcast is None or podcast.script_status != "approved":
            return
        try:
            final = build_audio(split_turns(podcast.script), AUDIO_DIR / str(paper_id))
        except AudioError as err:
            _mark_failed(db, podcast, str(err))
            return
        except Exception:
            log.exception("Unexpected error while making audio for paper %s", paper_id)
            _mark_failed(db, podcast, "Unexpected error while making the audio")
            return
        podcast.audio_path = str(final)
        podcast.audio_status = "ready"
        podcast.audio_error = None
        podcast.updated_at = _utcnow()
        db.commit()
    finally:
        db.close()
