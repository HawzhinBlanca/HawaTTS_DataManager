from pathlib import Path
import torchaudio, torch
from typing import Tuple

def load_to_mono_16k(path: str, target_sr: int = 16000) -> Tuple[torch.Tensor, int]:
    wav, sr = torchaudio.load(path)
    if wav.size(0) > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != target_sr:
        wav = torchaudio.functional.resample(wav, sr, target_sr)
        sr = target_sr
    return wav, sr

def peak_normalize(wav: torch.Tensor, headroom_db: float = 1.0) -> torch.Tensor:
    peak = wav.abs().max()
    if peak > 0:
        target_peak = 10 ** (-headroom_db / 20.0)
        wav = wav * (target_peak / peak)
    return wav

def slice_seconds(wav: torch.Tensor, sr: int, start_s: float, end_s: float, pad_ms: int = 0) -> torch.Tensor:
    """Slice audio with optional padding on both edges"""
    pad_samples = int((pad_ms / 1000.0) * sr)

    i0 = max(0, int(start_s * sr) - pad_samples)
    i1 = min(wav.size(1), int(end_s * sr) + pad_samples)

    return wav[:, i0:i1].contiguous()

def save_clip(wav: torch.Tensor, sr: int, path_out: str):
    Path(path_out).parent.mkdir(parents=True, exist_ok=True)
    torchaudio.save(path_out, wav, sr)
