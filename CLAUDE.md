# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

HawaTTS Dataset Builder is a Kurdish Sorani TTS dataset creation pipeline that converts long audio files (audiobooks, podcasts) into sentence-level WAV clips with transcriptions for TTS model training. The project includes:

1. **CLI Pipeline** (`app/`): Core processing engine for audio → dataset conversion
2. **Web UI** (FastAPI + WebSocket): Real-time browser interface with glassmorphism design
3. **inaSpeechSegmenter WebUI** (`inaSpeechSegmenter-webui/`): Streamlit wrapper for pre-segmentation

## Core Architecture

### Processing Pipeline Flow
```
Input Audio → VAD (Silero) → ASR (faster-whisper) → Punctuation Restoration →
Sentence Segmentation → Quality Validation → Export (WAV + metadata)
```

**Key Components:**
- **app/pipeline.py**: Orchestrates the entire processing flow
- **app/vad.py**: Voice activity detection using Silero VAD
- **app/asr.py**: Transcription using faster-whisper (CTranslate2)
- **app/punct.py**: Optional punctuation restoration (deepmultilingualpunctuation)
- **app/segment.py**: Sentence-level splitting, gap merging, duration filtering
- **app/audio_io.py**: Audio I/O, resampling, normalization, per-clip LUFS
- **app/validation.py**: Quality checks (duration, character count, outliers)
- **app/resume.py**: JSONL checkpoint system for crash-safe resume
- **app/export.py**: WAV export + metadata.csv/json generation
- **app/hashing.py**: SHA256 reproducibility tracking (source, config, models)
- **app/log.py**: Structured JSON logging (python-json-logger)

### Configuration System
- **config.yaml**: Single YAML file with Pydantic validation (app/config.py)
- **config.schema.json**: JSON schema for validation
- Sections: `asr`, `vad`, `segment`, `audio`, `punctuation`, `runtime`

### Web API Architecture
- **app/web_api.py**: FastAPI server with WebSocket for real-time progress
- **web/**: Static HTML/CSS/JS with glassmorphism Apple-grade UI
- Single-user localhost deployment (127.0.0.1:8000)
- Background task processing with live log streaming

## Common Development Commands

### Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### Run CLI Pipeline
```bash
python -m app.main -i "audio.mp3" -o "./dataset_001" -c config.yaml
```

### Run Web UI
```bash
./run_web_ui.sh
# Or manually:
python3 -m uvicorn app.web_api:app --host 127.0.0.1 --port 8000 --reload
```
Access at http://localhost:8000

### Run Tests
```bash
# Always use 'python3 -m pytest' for proper imports
python3 -m pytest
python3 -m pytest tests/unit/test_audio_io.py  # Single test file
python3 -m pytest -k test_load_to_mono_16k      # Single test

# With coverage
python3 -m pytest --cov=app --cov-report=term-missing --cov-report=html
```

### Run inaSpeechSegmenter WebUI (Pre-segmentation)
```bash
cd inaSpeechSegmenter-webui
docker-compose up
```
Access at http://localhost:8501

## Key Technical Details

### Audio Processing
- **Working sample rate**: 16 kHz (ASR/VAD)
- **Export sample rate**: 22.05 kHz (TTS training standard)
- **Normalization**: Per-clip LUFS -23.0 (BS.1770), headroom 1.0 dB
- **Quality gates**: duration (2-12s), char count (10-220), outlier detection

### ASR Configuration (faster-whisper)
- Recommended for M4 Max: `compute_type: int8`, `device: auto`
- Models: `large-v3` (multilingual) or custom Sorani fine-tune (CTranslate2 format)
- Language: `ckb` (Kurdish Sorani) or `auto`
- External VAD used (Silero), not faster-whisper internal VAD

### Resume & Crash Safety
- **state/state.json**: Tracks processed spans, next sentence index
- **metadata/metadata.jsonl**: Append-only checkpoint (every 25 clips)
- **metadata/metadata.json**: Final merged output
- Pipeline can resume mid-processing by detecting existing files

### Reproducibility
- SHA256 hashes for: source audio, config, model info
- All metadata includes: `source_hash`, `config_hash`, `pipeline_version`
- Tool version in **app/\_\_version\_\_.py**

### Logging
- Structured JSON logs (python-json-logger)
- Context fields: `span_id`, `sentence_id`, `stage`
- Timed operations with `@timed_operation` decorator
- Progress tracking for WebSocket real-time updates

### Validation & Quality
- Outlier detection for duration and char count
- Clips exceeding thresholds moved to `review/` subfolder
- Quality metrics in `metadata/report.json`

## Testing Strategy

**Unit Tests** (tests/unit/):
- `test_audio_io.py`: Audio loading, resampling, normalization (96% coverage)
- `test_config.py`: Pydantic config validation, YAML parsing (88% coverage)
- `test_segment.py`: Gap merging, duration filtering (91% coverage)

**E2E Testing**:
- Real audio file processing (28s input)
- ZIP download verification
- Performance metrics (RTF, throughput)

**Coverage**: 88-96% on tested modules (audio_io, config, segment)

## Integration with inaSpeechSegmenter

1. **Pre-segmentation** (optional workflow):
   - Upload long audio to inaSpeechSegmenter WebUI
   - Download `segments.json` (speech/male/female/music/noise timeline)
   - Use as input to main pipeline for pre-filtered speech regions

2. **Direct processing** (current default):
   - Main pipeline uses Silero VAD internally
   - No pre-segmentation required

## Output Format

```
dataset_001/
├── audio_clips/
│   ├── sentence_0001.wav  # 22.05kHz, -23 LUFS normalized
│   ├── sentence_0002.wav
│   └── ...
├── metadata/
│   ├── metadata.csv       # LJSpeech format: path|text|original
│   ├── metadata.json      # Full metadata with hashes, timestamps
│   ├── metadata.jsonl     # Checkpoint file (resume)
│   └── report.json        # Quality metrics, outliers
└── state/
    └── state.json         # Resume state (spans, index)
```

## Blueprint Notes

The **Blueprint.md** contains an alternative single-script design (`tts_pipeline.py`) using:
- inaSpeechSegmenter JSON as input (not Silero VAD)
- Gemini 2.5 Flash for ASR (not faster-whisper)
- Optional spell normalization
- Simpler threading model

This is a **design reference**, not the production implementation. The actual codebase uses the modular `app/` architecture described above.

## Platform Notes

**macOS Apple Silicon (M4 Max)**:
- Use `device: auto` in config.yaml for optimal backend selection
- `compute_type: int8` (not int8_float16 - unsupported on macOS)
- No CUDA; faster-whisper uses CPU or CoreML

**Security**:
- Web UI restricted to localhost (127.0.0.1) only
- Single-user deployment model
- No external network exposure
