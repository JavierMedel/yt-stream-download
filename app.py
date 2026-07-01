from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from downloader import (
    download_audio_only,
    download_both,
    download_selected_format,
    download_video_only,
    extract_video_metadata,
)
from utils import format_size, is_valid_youtube_url

st.set_page_config(page_title="YouTube Stream Downloader", page_icon="🎬", layout="centered")
st.title("YouTube Stream Downloader")
st.caption("Paste a YouTube URL, pick a quality, and download the video or audio locally.")

DOWNLOAD_DIR = Path(__file__).resolve().parent / "downloads"
DOWNLOAD_DIR.mkdir(exist_ok=True)

if "metadata" not in st.session_state:
    st.session_state.metadata = None
if "selected_quality" not in st.session_state:
    st.session_state.selected_quality = "best"
if "download_mode" not in st.session_state:
    st.session_state.download_mode = "video"


def _update_progress(event: dict[str, Any], progress_bar: Any, progress_text: Any) -> None:
    if event.get("status") != "downloading":
        return

    downloaded_bytes = event.get("downloaded_bytes") or 0
    total_bytes = event.get("total_bytes") or event.get("total_bytes_estimate") or 0
    if total_bytes:
        progress_bar.progress(min(downloaded_bytes / total_bytes, 1.0))
        progress_text.text(f"Downloaded {format_size(downloaded_bytes)} of {format_size(total_bytes)}")
    else:
        progress_bar.progress(0)
        progress_text.text(f"Downloaded {format_size(downloaded_bytes)}")


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_metadata(url: str) -> dict[str, Any]:
    return extract_video_metadata(url)


url = st.text_input(
    "YouTube URL",
    placeholder="https://www.youtube.com/watch?v=...",
    help="Supports standard YouTube video URLs and short links.",
)

col1, col2 = st.columns([1, 1])
with col1:
    fetch_button = st.button("Fetch Available Qualities", use_container_width=True)
with col2:
    download_button = st.button("Download", use_container_width=True, disabled=not st.session_state.metadata)

if fetch_button:
    if not url.strip():
        st.error("Please enter a YouTube URL.")
    elif not is_valid_youtube_url(url):
        st.error("The URL does not look like a valid YouTube URL.")
    else:
        with st.spinner("Fetching video details and available qualities..."):
            try:
                metadata = fetch_metadata(url)
                st.session_state.metadata = metadata
                st.session_state.selected_quality = metadata.get("best_format_id", "best")
                st.success("Video metadata loaded successfully.")
            except Exception as exc:  # pragma: no cover - UI handling path
                st.session_state.metadata = None
                st.error(f"Unable to fetch video details: {exc}")

metadata = st.session_state.metadata
if metadata:
    st.divider()
    title = metadata.get("title", "Unknown title")
    thumbnail = metadata.get("thumbnail")
    duration = metadata.get("duration")
    st.subheader(title)

    if thumbnail:
        st.image(thumbnail, caption="Video thumbnail")

    if duration:
        st.caption(f"Duration: {duration // 60}:{duration % 60:02d}")

    mode_labels = {
        "video": "Video only",
        "audio": "Audio only (MP3)",
        "both": "Both (Video + Audio)",
    }
    download_mode = st.radio(
        "Select download type",
        options=list(mode_labels.keys()),
        format_func=lambda key: mode_labels[key],
        horizontal=True,
        index=list(mode_labels.keys()).index(st.session_state.download_mode),
    )
    st.session_state.download_mode = download_mode

    quality_options = [("Best Quality", "best")]
    for fmt in metadata.get("formats", []):
        label = fmt["label"]
        quality_options.append((label, fmt["format_id"]))

    options = [value for _, value in quality_options]
    labels = [label for label, _ in quality_options]
    default_index = 0
    if st.session_state.selected_quality in options:
        default_index = options.index(st.session_state.selected_quality)

    selected_quality = st.selectbox(
        "Select quality",
        options=options,
        format_func=lambda value: labels[options.index(value)],
        index=default_index,
        disabled=download_mode == "audio",
    )
    st.session_state.selected_quality = selected_quality

    if download_mode == "audio":
        st.info("Resolution selection is ignored for audio-only downloads.")

    st.write("Available formats:")
    for fmt in metadata.get("formats", []):
        size_label = fmt.get("size_label") or "Unknown size"
        st.write(f"- {fmt['label']} • {size_label} • {'Audio included' if fmt.get('audio_included') else 'Audio separate'}")

    progress_bar = st.progress(0)
    progress_text = st.empty()

    if download_button:
        try:
            if download_mode == "audio":
                with st.spinner("Downloading audio as MP3..."):
                    output_path = download_audio_only(
                        url=url,
                        output_dir=str(DOWNLOAD_DIR),
                        progress_callback=lambda event: _update_progress(event, progress_bar, progress_text),
                    )
            elif download_mode == "both":
                with st.spinner("Downloading video and audio files..."):
                    output_path = download_both(
                        url=url,
                        selected_format_id=selected_quality,
                        output_dir=str(DOWNLOAD_DIR),
                        progress_callback=lambda event: _update_progress(event, progress_bar, progress_text),
                    )
            else:
                with st.spinner("Downloading video..."):
                    output_path = download_video_only(
                        url=url,
                        selected_format_id=selected_quality,
                        output_dir=str(DOWNLOAD_DIR),
                        progress_callback=lambda event: _update_progress(event, progress_bar, progress_text),
                    )

            st.success(f"Download complete. File(s) saved to: {output_path}")
        except Exception as exc:  # pragma: no cover - UI handling path
            st.error(f"Download failed: {exc}")
