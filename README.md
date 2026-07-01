# yt-stream-download

yt-stream-download is a clean Streamlit web app that lets you paste a YouTube video URL, inspect the available video qualities, and download the selected version locally to a downloads folder.

## Features

- Validate YouTube URLs before processing
- Fetch video metadata such as title and thumbnail
- List available video qualities such as 144p, 360p, 720p, 1080p, and best available options
- Download selected videos into the local downloads folder
- Show progress feedback directly in the Streamlit interface
- Save downloaded files with sanitized, filesystem-safe names

## Project structure

- app.py — Streamlit entry point and user interface
- downloader.py — Core download logic and metadata extraction
- utils.py — URL validation, filename sanitization, and formatting helpers
- requirements.txt — Python dependencies
- downloads/ — Output folder for downloaded videos

## Requirements

The app uses:

- Python 3.9+
- Streamlit
- yt-dlp

## Installation

1. Open a terminal in the project folder.
2. Create and activate a virtual environment (optional but recommended):

```bash
python -m venv .venv
.venv\Scripts\activate
```

3. Install the dependencies:

```bash
pip install -r requirements.txt
```

## Run the app

Start the Streamlit app with:

```bash
streamlit run app.py
```

Then open the local URL shown in the terminal, usually:

```text
http://localhost:8501
```

## Usage

1. Paste a YouTube video URL into the input field.
2. Click Fetch Available Qualities.
3. Choose a resolution from the dropdown.
4. Click Download Video.
5. The video will be saved in the downloads folder.

## Notes

- Some videos may be restricted or unavailable for download depending on YouTube policies.
- If a requested quality is not available, the app will show an error message.
- The download folder is created automatically when needed.
