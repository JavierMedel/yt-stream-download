from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


def is_valid_youtube_url(url: str) -> bool:
    """Validate whether a string looks like a supported YouTube URL."""
    if not url or not isinstance(url, str):
        return False

    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    if not parsed.scheme or not parsed.netloc:
        return False

    allowed_hosts = {
        "www.youtube.com",
        "youtube.com",
        "m.youtube.com",
        "youtu.be",
        "www.youtu.be",
        "www.youtube-nocookie.com",
        "youtube-nocookie.com",
    }

    if host not in allowed_hosts:
        return False

    if host in {"youtu.be", "www.youtu.be"}:
        return bool(parsed.path.strip("/"))

    query = parse_qs(parsed.query)
    if "v" in query and query["v"]:
        return True

    return parsed.path.startswith("/watch") or parsed.path.startswith("/shorts/")


def sanitize_filename(name: str) -> str:
    """Create a filesystem-safe filename from a user-provided title."""
    cleaned = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "", name or "video")
    cleaned = cleaned.strip().rstrip(".")
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned[:120] or "video"


def build_unique_output_path(output_dir: str | Path, filename_base: str, extension: str) -> Path:
    """Create a unique output path for a download, avoiding overwrites."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    ext = extension.lstrip(".")
    safe_base = sanitize_filename(filename_base)
    candidate = output_path / f"{safe_base}.{ext}"
    if not candidate.exists():
        return candidate

    counter = 1
    while True:
        candidate = output_path / f"{safe_base}_{counter}.{ext}"
        if not candidate.exists():
            return candidate
        counter += 1


def format_size(size_bytes: Any) -> str:
    """Convert bytes to human-readable size labels."""
    if size_bytes is None:
        return "Unknown size"

    try:
        size = float(size_bytes)
    except (TypeError, ValueError):
        return "Unknown size"

    units = ["B", "KB", "MB", "GB", "TB"]
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} {unit}"
        size /= 1024

    return f"{size:.1f} TB"
