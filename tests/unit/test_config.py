import pytest
from pydantic import ValidationError
from app.config import ASRConfig, VADConfig, SegmentConfig, load_config

class TestConfiguration:
    def test_asr_config_validation(self):
        """Test ASR config validation"""
        # Valid config
        asr = ASRConfig(
            model_path="test",
            compute_type="int8_float16",
            device="auto",
            language="auto",
            beam_size=5,
            no_speech_threshold=0.6,
            temperature=0.0
        )
        assert asr.compute_type == "int8_float16"

    def test_asr_invalid_compute_type(self):
        """Test that invalid compute_type is rejected"""
        with pytest.raises(ValidationError):
            ASRConfig(
                model_path="test",
                compute_type="invalid_type",
                device="auto",
                language="auto",
                beam_size=5,
                no_speech_threshold=0.6,
                temperature=0.0
            )

    def test_vad_threshold_range(self):
        """Test VAD threshold must be 0-1"""
        with pytest.raises(ValidationError):
            VADConfig(
                threshold=2.0,  # Invalid
                min_speech_ms=300,
                min_silence_ms=300,
                pad_ms=50,
                max_chunk_s=30.0
            )

    def test_segment_duration_validation(self):
        """Test that min_dur must be < max_dur"""
        with pytest.raises(ValidationError):
            SegmentConfig(
                gap_s=0.5,
                min_dur_s=15.0,  # Greater than max!
                max_dur_s=12.0,
                min_chars=10,
                max_chars=220,
                punctuation_regex="[.?!]"
            )

    def test_load_config_from_yaml(self, tmp_path):
        """Test loading config from YAML file"""
        config_content = """
asr:
  model_path: "test-model"
  compute_type: "int8_float16"
  device: "auto"
  language: "auto"
  beam_size: 5
  no_speech_threshold: 0.6
  temperature: 0.0
  vad_filter: false

vad:
  threshold: 0.4
  min_speech_ms: 300
  min_silence_ms: 300
  pad_ms: 50
  max_chunk_s: 30.0

segment:
  gap_s: 0.5
  min_dur_s: 2.0
  max_dur_s: 12.0
  min_chars: 10
  max_chars: 220
  punctuation_regex: "[.?!]"

audio:
  working_sr: 16000
  export_sr: 22050
  pad_ms: 50
  peak_headroom_db: 1.0

punctuation:
  enabled: true

runtime:
  threads: 8
  checkpoint_every: 25
  resume: true
  out_dir: "output"
"""
        config_file = tmp_path / "test_config.yaml"
        config_file.write_text(config_content)

        cfg = load_config(str(config_file))
        assert cfg.asr.model_path == "test-model"
        assert cfg.runtime.threads == 8
