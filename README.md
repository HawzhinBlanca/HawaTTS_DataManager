# Kurdish Sorani TTS Dataset Builder (macOS M4 Max Ready)

**What it does:** Converts long Kurdish audio (audiobooks/podcasts) into **sentence-level WAV clips**
(`sentence_0001.wav`, …) plus `metadata.csv/json` for TTS training. Runs in-memory: loads models once,
uses Silero VAD + faster-whisper + optional punctuation restoration.

## Install (Python 3.11+)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

> On Apple Silicon you can use `device=auto` in config; `faster-whisper` will choose the best backend.

## Run
```bash
python -m app.main -i "/path/long_audio.mp3" -o "./dataset_001" -c config.yaml
```

### Outputs
```
dataset_001/
  audio_clips/sentence_0001.wav
  metadata/metadata.csv
  metadata/metadata.json
  state/state.json
```

## Notes
- For **commercial** projects use an **Apache-2.0** (or similar) Whisper model or multilingual `large-v3`.
- Throughput on M4 Max depends on model size and config; adjust `compute_type`.
