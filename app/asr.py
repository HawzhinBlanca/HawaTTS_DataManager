from faster_whisper import WhisperModel
import numpy as np

class ASR:
    def __init__(self, cfg, cpu_threads: int = 4):
        self.model = WhisperModel(
            cfg.model_path,
            device=cfg.device,
            compute_type=cfg.compute_type,
            cpu_threads=cpu_threads
        )
        self.cfg = cfg

    def transcribe_chunk(self, wav_chunk, sr):
        chunk = wav_chunk.squeeze(0).numpy().astype("float32")
        segments, info = self.model.transcribe(
            audio=chunk,
            language=None if self.cfg.language=="auto" else self.cfg.language,
            beam_size=self.cfg.beam_size,
            no_speech_threshold=self.cfg.no_speech_threshold,
            temperature=self.cfg.temperature,
            vad_filter=self.cfg.vad_filter
        )
        out = []
        for seg in segments:
            out.append({
                "start": float(seg.start),
                "end": float(seg.end),
                "text": seg.text.strip()
            })
        return out
