from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

import yt_dlp

from utils import build_unique_output_path, format_size, sanitize_filename


def extract_video_metadata(url: str) -> dict[str, Any]:
    """Extract title, thumbnail, duration, and a simplified list of video formats."""
    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    if not info:
        raise ValueError("No metadata was returned for the provided URL.")

    if info.get("_type") == "playlist":
        entries = info.get("entries") or []
        first_entry = next((entry for entry in entries if entry), None)
        if not first_entry:
            raise ValueError("The playlist did not contain a usable video.")
        info = first_entry

    formats: list[dict[str, Any]] = []
    best_by_height: dict[int, dict[str, Any]] = {}

    for fmt in info.get("formats", []):
        if fmt.get("vcodec") == "none" or fmt.get("height") is None:
            continue

        height = int(fmt["height"])
        candidate = {
            "format_id": fmt.get("format_id"),
            "height": height,
            "resolution": fmt.get("resolution") or f"{height}p",
            "label": f"{height}p ({fmt.get('ext') or 'mp4'})",
            "ext": fmt.get("ext") or "mp4",
            "filesize": fmt.get("filesize") or fmt.get("filesize_approx"),
            "size_label": format_size(fmt.get("filesize") or fmt.get("filesize_approx")),
            "audio_included": fmt.get("acodec") != "none",
            "format_note": fmt.get("format_note"),
            "tbr": fmt.get("tbr") or 0,
        }

        current = best_by_height.get(height)
        if current is None or candidate["tbr"] > current["tbr"]:
            best_by_height[height] = candidate

    for height in sorted(best_by_height, reverse=True):
        fmt = best_by_height[height]
        formats.append(
            {
                **fmt,
                "label": f"{fmt['resolution']} ({fmt['ext'].upper()})",
            }
        )

    best_format = formats[0] if formats else None
    best_format_id = best_format["format_id"] if best_format else "best"

    return {
        "title": info.get("title") or "Unknown title",
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "formats": formats,
        "best_format_id": best_format_id,
    }


def _resolve_selected_format(info: dict[str, Any], selected_format_id: str) -> Optional[dict[str, Any]]:
    if selected_format_id == "best":
        return None

    for fmt in info.get("formats", []):
        if fmt.get("format_id") == selected_format_id:
            return fmt
    return None


def _download_with_yt_dlp(
    url: str,
    output_path: Path,
    format_selector: str,
    output_dir: str,
    progress_callback: Optional[Callable[[dict[str, Any]], None]] = None,
    postprocessors: Optional[list[dict[str, Any]]] = None,
) -> str:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    def progress_hook(event: dict[str, Any]) -> None:
        if progress_callback is not None:
            progress_callback(event)

    ydl_opts: dict[str, Any] = {
        "format": format_selector,
        "outtmpl": str(output_path.with_suffix(".%(ext)s")),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "progress_hooks": [progress_hook] if progress_callback else [],
    }

    if postprocessors:
        ydl_opts["postprocessors"] = postprocessors

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(url, download=True)
    except Exception as exc:
        if "ffmpeg" in str(exc).lower():
            raise RuntimeError("FFmpeg is required for audio conversion. Please install FFmpeg and try again.") from exc
        raise RuntimeError(f"Download failed: {exc}") from exc

    if output_path.exists():
        return str(output_path)

    matching_files = sorted(Path(output_dir).glob(f"{output_path.stem}.*"))
    if matching_files:
        return str(matching_files[0])

    return str(output_path)


def download_video_only(
    url: str,
    selected_format_id: str,
    output_dir: str,
    progress_callback: Optional[Callable[[dict[str, Any]], None]] = None,
) -> str:
    """Download a video stream to the output directory and return the saved path."""
    info = extract_video_metadata(url)
    title = sanitize_filename(info.get("title", "video"))
    selected_format = _resolve_selected_format(info, selected_format_id)

    if selected_format is None and selected_format_id != "best":
        raise ValueError("The requested quality is not available.")

    if selected_format_id == "best":
        format_selector = "bestvideo+bestaudio/best"
        resolution_label = "best"
        ext = "mp4"
    else:
        format_selector = selected_format["format_id"]
        if selected_format.get("audio_included") is False:
            format_selector = f"{selected_format['format_id']}+bestaudio/best"
        resolution_label = selected_format.get("resolution") or f"{selected_format.get('height')}p"
        ext = selected_format.get("ext") or "mp4"

    output_path = build_unique_output_path(output_dir, f"{title}_{resolution_label}", ext)
    return _download_with_yt_dlp(url, output_path, format_selector, output_dir, progress_callback)


def download_audio_only(
    url: str,
    output_dir: str,
    progress_callback: Optional[Callable[[dict[str, Any]], None]] = None,
) -> str:
    """Download audio from a YouTube video as an MP3 file."""
    info = extract_video_metadata(url)
    title = sanitize_filename(info.get("title", "video"))
    output_path = build_unique_output_path(output_dir, f"{title}_audio", "mp3")
    postprocessors = [
        {
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "0",
        }
    ]
    return _download_with_yt_dlp(
        url,
        output_path,
        "bestaudio/best",
        output_dir,
        progress_callback,
        postprocessors=postprocessors,
    )


def download_both(
    url: str,
    selected_format_id: str,
    output_dir: str,
    progress_callback: Optional[Callable[[dict[str, Any]], None]] = None,
) -> list[str]:
    """Download separate video and audio files for the selected quality."""
    info = extract_video_metadata(url)
    title = sanitize_filename(info.get("title", "video"))
    selected_format = _resolve_selected_format(info, selected_format_id)

    if selected_format is None and selected_format_id != "best":
        raise ValueError("The requested quality is not available.")

    if selected_format_id == "best":
        resolution_label = "best"
        video_format_selector = "bestvideo"
        ext = "mp4"
    else:
        resolution_label = selected_format.get("resolution") or f"{selected_format.get('height')}p"
        video_format_selector = selected_format["format_id"]
        ext = selected_format.get("ext") or "mp4"

    video_output_path = build_unique_output_path(output_dir, f"{title}_{resolution_label}_video", ext)
    audio_output_path = build_unique_output_path(output_dir, f"{title}_audio", "mp3")
    video_path = _download_with_yt_dlp(
        url,
        video_output_path,
        video_format_selector,
        output_dir,
        progress_callback,
    )
    audio_path = _download_with_yt_dlp(
        url,
        audio_output_path,
        "bestaudio/best",
        output_dir,
        progress_callback,
        postprocessors=[
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "0",
            }
        ],
    )
    return [video_path, audio_path]


def download_selected_format(
    url: str,
    selected_format_id: str,
    output_dir: str,
    progress_callback: Optional[Callable[[dict[str, Any]], None]] = None,
    download_type: str = "video",
) -> str | list[str]:
    """Backwards-compatible wrapper for the standard video download flow."""
    if download_type == "audio":
        return download_audio_only(url, output_dir, progress_callback)
    if download_type == "both":
        return download_both(url, selected_format_id, output_dir, progress_callback)
    return download_video_only(url, selected_format_id, output_dir, progress_callback)
