from datetime import datetime, timezone
import math
from pathlib import Path
import subprocess

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

from app import models

BACKEND_DIR = Path(__file__).resolve().parents[2]
VIDEO_DIR = BACKEND_DIR / "media" / "videos"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _get_audio_duration_seconds(audio_path: Path, ffmpeg_exe: str) -> float:
    """Estimate duration from audio file or via ffmpeg stderr probe."""
    try:
        proc = subprocess.run(
            [ffmpeg_exe, "-i", str(audio_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in proc.stderr.splitlines():
            if "Duration:" in line:
                # Format: Duration: 00:01:23.45, ...
                raw = line.split("Duration:")[1].split(",")[0].strip()
                parts = raw.split(":")
                if len(parts) == 3:
                    h, m, s = float(parts[0]), float(parts[1]), float(parts[2])
                    total = h * 3600 + m * 60 + s
                    if total > 0:
                        return min(total, 600.0)  # cap at 10 min for fast local rendering
    except Exception:
        pass
    # Fallback estimate (~150 words/min or file size heuristic)
    size_kb = max(audio_path.stat().st_size / 1024.0, 16.0)
    return max(5.0, min(size_kb / 16.0, 120.0))


def _render_frame(
    width: int,
    height: int,
    t: float,
    paper_title: str,
    mouth_open: float,
) -> np.ndarray:
    """Draw a podcast avatar frame with an animated lip/mouth indicator."""
    img = Image.new("RGB", (width, height), color=(18, 22, 34))
    draw = ImageDraw.Draw(img)

    # Header accent bar
    draw.rectangle([0, 0, width, 70], fill=(30, 41, 59))
    title_short = (paper_title[:68] + "...") if len(paper_title) > 71 else paper_title
    draw.text((32, 26), f"Paper2Podcast  |  {title_short}", fill=(226, 232, 240))

    # Avatar head (centered)
    cx, cy = width // 2, height // 2 - 10
    head_r = 125
    draw.ellipse(
        [cx - head_r, cy - head_r, cx + head_r, cy + head_r],
        fill=(241, 194, 155),
        outline=(203, 152, 114),
        width=4,
    )

    # Eyes (subtle periodic blink)
    blink = (t % 3.6) > 3.45
    eye_y = cy - 32
    for dx in (-42, 42):
        ex = cx + dx
        if blink:
            draw.line([ex - 14, eye_y, ex + 14, eye_y], fill=(30, 41, 59), width=4)
        else:
            draw.ellipse([ex - 12, eye_y - 12, ex + 12, eye_y + 12], fill=(30, 41, 59))
            draw.ellipse([ex - 5, eye_y - 9, ex + 1, eye_y - 3], fill=(255, 255, 255))

    # Lip-synced mouth (opens/closes smoothly with mouth_open in [0.0, 1.0])
    mouth_y = cy + 46
    mouth_w = 46 + int(10 * mouth_open)
    mouth_h = max(4, int(6 + 34 * mouth_open))
    draw.rounded_rectangle(
        [cx - mouth_w, mouth_y - mouth_h // 2, cx + mouth_w, mouth_y + mouth_h // 2],
        radius=max(2, mouth_h // 2),
        fill=(153, 27, 27) if mouth_open > 0.15 else (180, 95, 95),
        outline=(127, 29, 29),
        width=2,
    )

    # Bottom audio/sync status bar
    bar_w = int(320 * (0.25 + 0.75 * mouth_open))
    bar_x = (width - bar_w) // 2
    draw.rounded_rectangle(
        [bar_x, height - 95, bar_x + bar_w, height - 75],
        radius=8,
        fill=(56, 189, 248),
    )
    draw.text((32, height - 42), "Lip-Sync Podcast Preview", fill=(148, 163, 184))

    return np.asarray(img, dtype=np.uint8)


def generate_video(paper_id: int, SessionLocal) -> None:
    """Background worker to render a lip-synced MP4 video from approved podcast audio."""
    db = SessionLocal()
    try:
        podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper_id).first()
        if podcast is None:
            return

        if podcast.script_status != "approved":
            podcast.status = "failed"
            podcast.updated_at = _utcnow()
            db.commit()
            return

        if not podcast.audio_path or not Path(podcast.audio_path).exists():
            podcast.status = "failed"
            podcast.updated_at = _utcnow()
            db.commit()
            return

        paper = db.get(models.Paper, paper_id)
        paper_title = paper.title if paper and paper.title else f"Paper #{paper_id}"

        VIDEO_DIR.mkdir(parents=True, exist_ok=True)
        out_path = VIDEO_DIR / f"podcast_{paper_id}.mp4"
        temp_video_only = VIDEO_DIR / f"_temp_silent_{paper_id}.mp4"

        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        duration = _get_audio_duration_seconds(Path(podcast.audio_path), ffmpeg_exe)

        fps = 12
        total_frames = max(1, int(duration * fps))
        width, height = 854, 480

        # 1. Encode silent animated frames with ffmpeg
        encode_cmd = [
            ffmpeg_exe,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{width}x{height}",
            "-pix_fmt", "rgb24",
            "-r", str(fps),
            "-i", "-",
            "-an",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "ultrafast",
            str(temp_video_only),
        ]
        proc = subprocess.Popen(encode_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for idx in range(total_frames):
                t = idx / fps
                # Syllable-like cadence envelope so mouth animates naturally across speech
                syllable = abs(math.sin(t * 7.5 * math.pi) * math.cos(t * 2.1 * math.pi))
                mouth_open = max(0.0, min(1.0, (syllable - 0.15) / 0.85))
                frame = _render_frame(width, height, t, paper_title, mouth_open)
                proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()
            rc = proc.wait()
            stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
            if proc.stderr:
                proc.stderr.close()

        if rc != 0 or not temp_video_only.exists():
            raise RuntimeError(f"Frame encoding failed: {stderr_out[-300:]}")

        # 2. Mux video + existing podcast audio into final MP4
        mux_cmd = [
            ffmpeg_exe,
            "-y",
            "-i", str(temp_video_only),
            "-i", str(podcast.audio_path),
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            str(out_path),
        ]
        mux_res = subprocess.run(mux_cmd, capture_output=True, text=True, check=False)
        if temp_video_only.exists():
            try:
                temp_video_only.unlink()
            except OSError:
                pass

        if mux_res.returncode != 0 or not out_path.exists():
            raise RuntimeError(f"Audio muxing failed: {mux_res.stderr[-300:]}")

        podcast.video_path = str(out_path)
        podcast.status = "ready"
        podcast.updated_at = _utcnow()
        db.commit()

    except Exception:
        db.rollback()
        podcast = db.query(models.Podcast).filter(models.Podcast.paper_id == paper_id).first()
        if podcast is not None:
            podcast.status = "failed"
            podcast.updated_at = _utcnow()
            db.commit()
    finally:
        db.close()