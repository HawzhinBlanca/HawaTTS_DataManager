# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**HawaTTS_DataManagar** is a Kurdish Sorani TTS dataset builder that converts long audio files (audiobooks, podcasts) into sentence-level WAV clips with metadata for TTS training. The pipeline runs entirely in-memory on Apple Silicon (optimized for M4 Max), loading models once and processing audio through VAD → ASR → segmentation → export.

## Common Commands

### Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Run Pipeline
```bash
python -m app.main -i "/path/to/audio.mp3" -o "./dataset_001" -c config.yaml
```

The pipeline is **resumable** — re-run the same command after interruption to continue from the last checkpoint.

### Output Structure
```
dataset_001/
  audio_clips/sentence_0001.wav
  metadata/metadata.csv
  metadata/metadata.json
  state/state.json
```

## Architecture

### Pipeline Flow (app/pipeline.py:10-76)

1. **Audio Loading** (`audio_io.py`): Load input → convert to mono/16kHz → peak normalize
2. **VAD** (`vad.py`): Silero VAD detects speech spans, merges close segments, splits chunks >30s
3. **ASR** (`asr.py`): faster-whisper processes each VAD span in-memory, returns local segments with timestamps
4. **Segmentation** (`segment.py`):
   - Groups adjacent ASR segments by time gap
   - Optionally restores punctuation (`punct.py`)
   - Splits on punctuation marks `[.؟?!]` and enforces duration/char length rules
5. **Export** (`export.py`): Slices audio, resamples to 22.05kHz, saves WAV clips + metadata (CSV/JSON)
6. **Resume** (`resume.py`): Checkpoint state tracks processed spans and next sentence index

### Key Design Principles

- **Single model load**: ASR, VAD, and punctuation models are loaded once and kept in memory
- **In-memory processing**: All audio operations use PyTorch tensors; no temporary files
- **Resume-safe**: `state/state.json` tracks `done_spans` and `next_sentence_index` for crash recovery
- **Apple Silicon optimized**: Uses `device=auto` for faster-whisper CT2 backend

### Configuration (config.yaml)

All pipeline parameters are in `config.yaml`:
- **ASR**: Model path, compute type (`int8_float16` recommended for M4), language detection
- **VAD**: Threshold, min speech/silence duration, chunk size limits
- **Segment**: Gap tolerance, duration/character limits, punctuation regex
- **Audio**: Working sample rate (16kHz), export sample rate (22.05kHz), normalization
- **Runtime**: Checkpoint frequency (default: every 25 sentences)

### Module Responsibilities

- `audio_io.py`: Load/normalize/resample/slice audio using torchaudio
- `vad.py`: Silero VAD wrapper; returns list of `(start_sec, end_sec)` tuples
- `asr.py`: WhisperModel wrapper (faster-whisper); `transcribe_chunk()` returns segments with local timestamps
- `segment.py`: Groups ASR segments, splits on punctuation, filters by duration/length rules
- `punct.py`: Optional punctuation restoration using deepmultilingualpunctuation
- `export.py`: Writes WAV clips and appends to metadata.csv/json
- `resume.py`: State management for checkpointing and resume
- `config.py`: Dataclass-based config loading from YAML

## Important Notes

- **Licensing**: For commercial use, ensure the Whisper model is Apache-2.0 compatible (e.g., `large-v3`)
- **Compute type**: Use `int8_float16` for speed/memory balance on Apple Silicon
- **Resume behavior**: Pipeline tracks which VAD spans have been processed; safe to interrupt and restart
- **Metadata format**: CSV is LJSpeech-compatible; JSON includes full timing information
