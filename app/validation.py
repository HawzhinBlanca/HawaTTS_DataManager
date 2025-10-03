import random
import torch
import json
from pathlib import Path
from typing import List, Dict, Any
from .log import get_logger

def estimate_snr(audio: torch.Tensor, sr: int) -> float:
    """
    Estimate Signal-to-Noise Ratio (simplified)

    Uses energy-based estimation:
    - Signal: high energy frames
    - Noise: low energy frames
    """
    # Calculate frame energy
    frame_length = int(0.025 * sr)  # 25ms frames
    hop_length = int(0.010 * sr)    # 10ms hop

    audio_1d = audio.squeeze()
    frames = []

    for i in range(0, len(audio_1d) - frame_length, hop_length):
        frame = audio_1d[i:i+frame_length]
        energy = (frame ** 2).mean().item()
        frames.append(energy)

    if not frames:
        return 0.0

    frames_sorted = sorted(frames)

    # Bottom 20% = noise estimate
    # Top 60% = signal estimate
    noise_threshold_idx = max(1, int(len(frames_sorted) * 0.2))
    signal_start_idx = int(len(frames_sorted) * 0.4)

    noise_energy = sum(frames_sorted[:noise_threshold_idx]) / noise_threshold_idx
    signal_energy = sum(frames_sorted[signal_start_idx:]) / (len(frames_sorted) - signal_start_idx)

    if noise_energy <= 0:
        return 100.0  # Extremely clean

    snr_db = 10 * torch.log10(torch.tensor(signal_energy / noise_energy))
    return snr_db.item()

def detect_outliers(sentences: List[Dict], segment_cfg, audio_tensor: torch.Tensor, sr: int) -> Dict[str, Any]:
    """
    Detect outlier sentences based on duration, character count, and SNR

    Args:
        sentences: List of sentence dictionaries
        segment_cfg: SegmentConfig object (not full AppConfig)
        audio_tensor: Full audio tensor for SNR calculation
        sr: Sample rate

    Returns:
        Dict with outlier info and warnings
    """
    logger = get_logger()

    outliers = []
    warnings = []

    # Define outlier thresholds
    dur_upper = 1.5 * segment_cfg.max_dur_s
    dur_lower = 0.7 * segment_cfg.min_dur_s
    chars_upper = 1.3 * segment_cfg.max_chars
    chars_lower = 0.8 * segment_cfg.min_chars
    snr_threshold = 10.0  # dB

    for idx, s in enumerate(sentences):
        duration = s["end"] - s["start"]
        char_count = len(s["text"])

        # Extract audio clip for SNR
        start_sample = int(s["start"] * sr)
        end_sample = int(s["end"] * sr)
        clip = audio_tensor[:, start_sample:end_sample]
        snr = estimate_snr(clip, sr)

        is_outlier = False
        reasons = []

        # Check duration outliers
        if duration > dur_upper:
            is_outlier = True
            reasons.append(f"duration_too_long ({duration:.2f}s > {dur_upper:.2f}s)")

        if duration < dur_lower:
            is_outlier = True
            reasons.append(f"duration_too_short ({duration:.2f}s < {dur_lower:.2f}s)")

        # Check character count outliers
        if char_count > chars_upper:
            is_outlier = True
            reasons.append(f"chars_too_many ({char_count} > {int(chars_upper)})")

        if char_count < chars_lower:
            is_outlier = True
            reasons.append(f"chars_too_few ({char_count} < {int(chars_lower)})")

        # Check SNR outliers
        if snr < snr_threshold:
            is_outlier = True
            reasons.append(f"low_snr ({snr:.1f}dB < {snr_threshold}dB)")

        if is_outlier:
            outlier_info = {
                'sentence_idx': idx,
                'duration_s': duration,
                'char_count': char_count,
                'snr_db': snr,
                'text': s["text"][:50] + "..." if len(s["text"]) > 50 else s["text"],
                'reasons': reasons
            }
            outliers.append(outlier_info)

            warning_msg = f"Outlier detected at sentence {idx}: {', '.join(reasons)}"
            warnings.append(warning_msg)
            logger.warning(warning_msg, extra={
                'sentence_idx': idx,
                'outlier_reasons': reasons,
                'duration_s': duration,
                'char_count': char_count,
                'snr_db': snr
            })

    return {
        'outlier_count': len(outliers),
        'outliers': outliers,
        'warnings': warnings
    }

def sample_for_qa(sentences: List[Dict], sample_size: int = 20) -> List[Dict]:
    """
    Randomly sample sentences for manual QA

    Returns:
        List of sampled sentences with indices
    """
    sample_size = min(sample_size, len(sentences))

    if sample_size == 0:
        return []

    sampled_indices = sorted(random.sample(range(len(sentences)), sample_size))

    samples = []
    for idx in sampled_indices:
        samples.append({
            'sentence_idx': idx,
            **sentences[idx]
        })

    return samples

def write_qa_manifest(samples: List[Dict], outliers: Dict[str, Any], out_dir: Path):
    """Write QA manifest with samples and outliers"""
    manifest = {
        'sample_count': len(samples),
        'samples': samples,
        'outlier_count': outliers['outlier_count'],
        'outliers': outliers['outliers']
    }

    manifest_path = out_dir / "qa_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))

    return manifest_path
