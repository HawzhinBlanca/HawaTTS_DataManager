from pathlib import Path
import torchaudio, torch
from typing import Tuple
import logging

# MEMORY SAFETY: Maximum audio duration to prevent RAM exhaustion
MAX_AUDIO_DURATION_HOURS = 3
MAX_AUDIO_DURATION_SECONDS = MAX_AUDIO_DURATION_HOURS * 3600

def load_to_mono_16k(path: str, target_sr: int = 16000) -> Tuple[torch.Tensor, int]:
    """
    Load audio to mono at target sample rate.

    MEMORY WARNING: Loads entire file into RAM. For files >3 hours,
    consider chunked processing to avoid memory exhaustion.

    Args:
        path: Audio file path
        target_sr: Target sample rate (default: 16000)

    Returns:
        (wav_tensor, sample_rate) tuple

    Raises:
        MemoryError: If file is too large (>3 hours)
    """
    log = logging.getLogger("kurdish_tts_pipeline")

    # Check file duration before loading
    info = torchaudio.info(path)
    duration_seconds = info.num_frames / info.sample_rate

    # Memory safety check
    if duration_seconds > MAX_AUDIO_DURATION_SECONDS:
        estimated_mb = (duration_seconds * target_sr * 4) / (1024 * 1024)  # float32 = 4 bytes
        raise MemoryError(
            f"Audio file too large ({duration_seconds/3600:.1f} hours, ~{estimated_mb:.0f}MB RAM required). "
            f"Maximum supported: {MAX_AUDIO_DURATION_HOURS} hours. "
            f"Split the file into smaller chunks or increase system RAM."
        )

    # Warn if file is large (>1 hour)
    if duration_seconds > 3600:
        estimated_mb = (duration_seconds * target_sr * 4) / (1024 * 1024)
        log.warning(
            f"Large audio file detected ({duration_seconds/3600:.1f} hours, ~{estimated_mb:.0f}MB RAM). "
            f"Processing may be slow. Consider splitting into smaller files.",
            extra={'duration_hours': duration_seconds/3600, 'estimated_ram_mb': estimated_mb}
        )

    # Load audio
    wav, sr = torchaudio.load(path)

    # Convert to mono
    if wav.size(0) > 1:
        wav = wav.mean(dim=0, keepdim=True)

    # Resample if needed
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
