from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings
import yaml
import pathlib
import json
from typing import Optional

class ASRConfig(BaseModel):
    model_config = {'protected_namespaces': ()}

    model_path: str = Field(..., description="Path to Whisper model or model name")
    compute_type: str = Field(..., description="Compute type for CTranslate2")
    device: str = Field(..., description="Device: auto/cpu/cuda")
    language: str = Field(..., description="Language code or 'auto'")
    beam_size: int = Field(..., gt=0, le=10, description="Beam size for decoding")
    no_speech_threshold: float = Field(..., ge=0.0, le=1.0, description="No speech threshold")
    temperature: float = Field(..., ge=0.0, le=1.0, description="Sampling temperature")
    vad_filter: bool = Field(False, description="Use internal VAD filter")

    @field_validator('compute_type')
    @classmethod
    def validate_compute_type(cls, v: str) -> str:
        valid = ['int8', 'int8_float16', 'int8_float32', 'float16', 'float32']
        if v not in valid:
            raise ValueError(f"compute_type must be one of {valid}")
        return v

    @field_validator('device')
    @classmethod
    def validate_device(cls, v: str) -> str:
        if v not in ['auto', 'cpu', 'cuda', 'mps']:
            raise ValueError("device must be one of: auto, cpu, cuda, mps")
        return v

class VADConfig(BaseModel):
    threshold: float = Field(..., ge=0.0, le=1.0, description="VAD threshold")
    min_speech_ms: int = Field(..., gt=0, description="Minimum speech duration in ms")
    min_silence_ms: int = Field(..., gt=0, description="Minimum silence duration in ms")
    pad_ms: int = Field(..., ge=0, description="Padding in ms")
    max_chunk_s: float = Field(..., gt=0, description="Maximum chunk size in seconds")

class SegmentConfig(BaseModel):
    gap_s: float = Field(..., ge=0.0, description="Gap threshold in seconds")
    min_dur_s: float = Field(..., gt=0, description="Minimum duration in seconds")
    max_dur_s: float = Field(..., gt=0, description="Maximum duration in seconds")
    min_chars: int = Field(..., gt=0, description="Minimum character count")
    max_chars: int = Field(..., gt=0, description="Maximum character count")
    punctuation_regex: str = Field(..., description="Regex pattern for punctuation")

    @model_validator(mode='after')
    def validate_duration_range(self):
        if self.min_dur_s >= self.max_dur_s:
            raise ValueError("min_dur_s must be less than max_dur_s")
        return self

    @model_validator(mode='after')
    def validate_chars_range(self):
        if self.min_chars >= self.max_chars:
            raise ValueError("min_chars must be less than max_chars")
        return self

class AudioConfig(BaseModel):
    working_sr: int = Field(..., gt=0, description="Working sample rate")
    export_sr: int = Field(..., gt=0, description="Export sample rate")
    pad_ms: int = Field(..., ge=0, description="Padding in ms for export")
    peak_headroom_db: float = Field(..., gt=0, description="Peak headroom in dB")

class PunctConfig(BaseModel):
    enabled: bool = Field(..., description="Enable punctuation restoration")

class RuntimeConfig(BaseModel):
    threads: int = Field(..., gt=0, le=64, description="Number of CPU threads")
    checkpoint_every: int = Field(..., gt=0, description="Checkpoint frequency (sentences)")
    resume: bool = Field(..., description="Enable resume capability")
    out_dir: str = Field(..., description="Output directory")

class AppConfig(BaseModel):
    asr: ASRConfig
    vad: VADConfig
    segment: SegmentConfig
    audio: AudioConfig
    punctuation: PunctConfig
    runtime: RuntimeConfig

    def to_dict(self):
        """Convert config to dictionary"""
        return self.model_dump()

    def to_json_schema(self) -> str:
        """Generate JSON schema for validation"""
        return json.dumps(self.model_json_schema(), indent=2)

def load_config(path: str) -> AppConfig:
    """Load and validate configuration from YAML file"""
    config_path = pathlib.Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    data = yaml.safe_load(config_path.read_text())

    # Validate and return using Pydantic
    return AppConfig(
        asr=ASRConfig(**data["asr"]),
        vad=VADConfig(**data["vad"]),
        segment=SegmentConfig(**data["segment"]),
        audio=AudioConfig(**data["audio"]),
        punctuation=PunctConfig(**data["punctuation"]),
        runtime=RuntimeConfig(**data["runtime"])
    )

def generate_schema(output_path: str = "config.schema.json"):
    """Generate JSON schema file for configuration"""
    schema = AppConfig.model_json_schema()
    pathlib.Path(output_path).write_text(json.dumps(schema, indent=2))
    return output_path
