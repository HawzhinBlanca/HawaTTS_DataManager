import pytest
import torch
import tempfile
from pathlib import Path
from app.audio_io import load_to_mono_16k, peak_normalize, slice_seconds, save_clip

class TestAudioIO:
    def test_peak_normalize(self):
        """Test peak normalization"""
        # Low amplitude signal
        audio = torch.randn(1, 16000) * 0.1
        normalized = peak_normalize(audio, headroom_db=1.0)

        target_peak = 10 ** (-1.0 / 20.0)
        actual_peak = normalized.abs().max().item()

        assert abs(actual_peak - target_peak) < 0.001

    def test_peak_normalize_silent(self):
        """Test normalization of silent audio"""
        audio = torch.zeros(1, 16000)
        normalized = peak_normalize(audio, headroom_db=1.0)

        assert torch.all(normalized == 0)

    def test_slice_seconds_basic(self):
        """Test basic audio slicing"""
        sr = 16000
        audio = torch.randn(1, sr * 10)  # 10 seconds

        # Slice 2-5 seconds
        sliced = slice_seconds(audio, sr, 2.0, 5.0)

        expected_samples = 3 * sr  # 3 seconds
        assert sliced.size(1) == expected_samples

    def test_slice_seconds_with_padding(self):
        """Test audio slicing with padding"""
        sr = 16000
        audio = torch.randn(1, sr * 10)

        # Slice with 50ms padding
        sliced = slice_seconds(audio, sr, 2.0, 5.0, pad_ms=50)

        pad_samples = int(0.05 * sr)
        expected_samples = (3 * sr) + (2 * pad_samples)

        assert sliced.size(1) == expected_samples

    def test_slice_seconds_boundary_clamp(self):
        """Test that slicing clamps to audio boundaries"""
        sr = 16000
        audio = torch.randn(1, sr * 2)  # 2 seconds

        # Try to slice beyond boundaries with padding
        sliced = slice_seconds(audio, sr, 0.0, 1.0, pad_ms=500)

        # Should be clamped to available audio
        assert sliced.size(1) <= audio.size(1)

    def test_save_and_load_clip(self):
        """Test saving and loading audio clips"""
        sr = 22050
        audio = torch.randn(1, sr)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test.wav"
            save_clip(audio, sr, str(path))

            assert path.exists()

            # Load and verify
            loaded, loaded_sr = load_to_mono_16k(str(path), target_sr=sr)
            assert loaded_sr == sr
            assert loaded.size(1) == audio.size(1)
