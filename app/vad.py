import torch
import torchaudio
from typing import List, Tuple

def _load_model():
    """Load Silero VAD model via torch.hub"""
    model, utils = torch.hub.load(
        repo_or_dir='snakers4/silero-vad',
        model='silero_vad',
        force_reload=False,
        onnx=False
    )
    return model, utils

def detect_spans(wav, sr, cfg) -> List[Tuple[float, float]]:
    model, utils = _load_model()
    get_speech_timestamps = utils[0]
    if sr != 16000:
        wav = torchaudio.functional.resample(wav, sr, 16000)
        sr = 16000
    ts = get_speech_timestamps(wav, model,
                               threshold=cfg.threshold,
                               min_speech_duration_ms=cfg.min_speech_ms,
                               min_silence_duration_ms=cfg.min_silence_ms)
    pad = cfg.pad_ms/1000.0
    segs = []
    for t in ts:
        s = max(0,(t["start"]/sr) - pad)
        e = (t["end"]/sr) + pad
        segs.append([s,e])
    merged = []
    for seg in segs:
        if not merged: merged.append(seg); continue
        if seg[0]-merged[-1][1] < 0.5:
            merged[-1][1] = max(merged[-1][1], seg[1])
        else:
            merged.append(seg)
    out = []
    for s,e in merged:
        dur = e-s
        if dur <= cfg.max_chunk_s:
            out.append((s,e))
        else:
            n = int(dur//cfg.max_chunk_s)+1
            step = dur/n
            for i in range(n):
                out.append((s+i*step, min(e, s+(i+1)*step)))
    return out
