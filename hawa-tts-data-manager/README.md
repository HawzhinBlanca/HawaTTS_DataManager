# Kurdish TTS Data Manager (inaSpeech → Clips → (Optional) Gemini ASR)

## What it does
- Takes a long audio file and an inaSpeechSegmenter WebUI JSON.
- Cuts speech-only segments, merges small gaps, pads edges.
- Normalizes audio to **–23 LUFS (BS.1770)**, sample rate **22.05 kHz**.
- Quarantines low-quality clips (duration/SNR/peak) to `review/`.
- **Optional**: Transcribes each good clip with **Gemini 2.5 Flash** and Kurdish spell-normalizes.
- Writes `manifest.json` and **LJSpeech** `metadata.csv`.

## Install
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add key if using --with-asr
```

## Run (cut-only)
```bash
python tts_pipeline.py \
  -i samples/audio_example.mp3 \
  -s samples/segments_example.json \
  -o ./dataset \
  --cut-only
```

## Run (with ASR + spelling)
```bash
python tts_pipeline.py \
  -i samples/audio_example.mp3 \
  -s samples/segments_example.json \
  -o ./dataset \
  --with-asr --workers 4
```

## Output
```
dataset/
├─ audio_clips/
│  ├─ a1b2c3d4_clip_0001_speech.wav
│  └─ ...
├─ review/
│  ├─ a1b2c3d4_clip_0007_speech__lowSNR_14.2dB.wav
│  └─ ...
├─ manifest.ckpt.jsonl   # append-only checkpoints
├─ manifest.json         # merged view (safe to consume)
└─ metadata.csv          # LJSpeech: path|normalized|raw
```

## Notes
- Segments JSON can be `[{label,start,end}, ...]` or `[['speech',s,e], ...]`.
- Quality gates (override with flags):
  - duration: 1–15s
  - SNR ≥ 20 dB
  - peak < 0.95
- Resume: safe by default; uses manifest.json and manifest.ckpt.jsonl.
- Rate limits: global throttle across threads to reduce 429s.

## macOS (M-series)
- Uses librosa + soundfile and pure CPU; no special setup needed.
- Install ffmpeg (recommended by inaSpeech) with Homebrew if you segment locally.
