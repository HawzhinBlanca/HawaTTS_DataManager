# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Streamlit web UI wrapper for inaSpeechSegmenter, a CNN-based toolkit for audio segmentation, voice activity detection, and speaker gender classification. The application communicates with an external inaSpeechSegmenter API service via a Python client library.

## Architecture

- **Web UI**: Streamlit app (`src/app.py`) that provides file upload and audio recording interfaces
- **API Integration**: Uses `inaSpeechSegmenter-client` library to communicate with the API service
- **Docker Services**: Two containers orchestrated via docker-compose:
  - `webui`: Streamlit application (port 8501)
  - `api`: inaSpeechSegmenter API service (port 8888, from ghcr.io/danand/inaspeechsegmenter-api)

Key data flow:
1. User uploads/records audio file in Streamlit UI
2. Audio bytes sent to API via `SegmenterClient.get_segments()`
3. API returns `GetSegmentsResponse` with segment data (labels, start/end times)
4. Helper function `get_gendered_segments_overall()` calculates duration ratios per label
5. Results displayed as metrics and expandable JSON details

## Project Structure

```
src/
├── app.py                                      # Main Streamlit application
└── inaSpeechSegmenter_webui/
    ├── helpers/
    │   └── helpers.py                          # get_gendered_segments_overall()
    └── models/
        └── overall_item.py                     # OverallItem Pydantic model
```

## Development Commands

### Run locally with Docker Compose
```bash
docker-compose up
```
Access at http://localhost:8501

### Build Docker image manually
```bash
docker build -t ina-speech-segmenter-webui:latest .
```

### Run Streamlit directly (requires API service running)
```bash
# Set environment variables
export INA_SPEECH_SEGMENTER_API_URL=http://127.0.0.1:8888
export INA_SPEECH_SEGMENTER_WEBUI_LOG_LEVEL=DEBUG

# Install dependencies
pip install -r requirements.txt

# Run Streamlit
streamlit run src/app.py
```

## Environment Variables

- `INA_SPEECH_SEGMENTER_API_URL`: API endpoint URL (default: `http://127.0.0.1:8888`)
- `INA_SPEECH_SEGMENTER_WEBUI_LOG_LEVEL`: Logging level (default: `DEBUG`)

## Dependencies

External packages from related repositories:
- `inaSpeechSegmenter-api-models==0.1.3`: Shared Pydantic models (GetSegmentsResponse, etc.)
- `inaSpeechSegmenter-client==0.1.1`: API client library (SegmenterClient)
- `streamlit==1.41.0`: Web UI framework
- `pydantic==2.10.4`: Data validation models

## Key Implementation Details

- Supported audio formats: mp3, wav, m4a, ogg, amr
- Excluded segment labels in calculations: "noEnergy", "noise" (see `SEGMENT_EXCLUDE_LABELS` in helpers.py:11-14)
- Logging configured with detailed format including filename, line number, and function name (app.py:19-23)
