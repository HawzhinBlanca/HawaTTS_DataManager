from pathlib import Path
from typing import List, Dict
from .log import setup_logging, get_logger, log_step, timed_operation, set_context
from .config import AppConfig
from . import audio_io, vad as vad_mod, segment as seg_mod, export as export_mod, resume as resume_mod, validation as val_mod, reporting
from .asr import ASR
from .punct import PunctRestorer
from .hashing import compute_file_hash, compute_config_hash, get_model_info
from .__version__ import __version__
import torchaudio
import time

def process(input_path: str, out_dir: str, cfg: AppConfig):
    setup_logging()
    log = get_logger()
    out = Path(out_dir)
    (out / "audio_clips").mkdir(parents=True, exist_ok=True)
    (out / "metadata").mkdir(parents=True, exist_ok=True)

    pipeline_start = time.time()

    # Compute reproducibility hashes
    source_hash = compute_file_hash(input_path)
    config_hash = compute_config_hash(cfg.to_dict())
    model_info = get_model_info(cfg.asr.model_path, cfg.asr.compute_type, cfg.asr.device)

    reproducibility_info = {
        'source_hash': source_hash,
        'config_hash': config_hash,
        'model_info': model_info,
        'pipeline_version': __version__
    }

    log.info(
        "Reproducibility info computed",
        extra={
            'source_hash': source_hash[:16] + '...',
            'config_hash': config_hash[:16] + '...',
            'pipeline_version': __version__
        }
    )

    # Load audio with timing
    with log_step("load_audio", log):
        wav, sr = audio_io.load_to_mono_16k(input_path, cfg.audio.working_sr)
        audio_duration = wav.size(1) / sr
        # Don't normalize here - will normalize per-clip during export
        log.info("Audio loaded", extra={'audio_duration_s': audio_duration, 'sample_rate': sr})

    # Load models
    with log_step("load_models", log):
        spans = vad_mod.detect_spans(wav, sr, cfg.vad)
        asr = ASR(cfg.asr, cpu_threads=cfg.runtime.threads)
        punct = PunctRestorer(cfg.punctuation.enabled)
        log.info("Models loaded", extra={'span_count': len(spans), 'vad_spans': len(spans)})

    state = resume_mod.State(out_dir, source_hash=source_hash)
    sentence_idx = state.next_index

    # ASR processing with metrics
    all_segments: List[Dict] = []
    asr_total_duration = 0
    asr_audio_duration = 0

    with log_step("asr_processing", log, total_spans=len(spans)):
        for i, (s, e) in enumerate(spans):
            if state.span_done(i):
                continue

            set_context(span_id=i)
            chunk = audio_io.slice_seconds(wav, sr, s, e)
            chunk_duration = (e - s)

            span_start_time = time.time()
            try:
                local = asr.transcribe_chunk(chunk, sr)
                span_processing_time = time.time() - span_start_time
                asr_total_duration += span_processing_time
                asr_audio_duration += chunk_duration

                rtf = chunk_duration / span_processing_time if span_processing_time > 0 else 0
                log.info(
                    f"ASR span {i} processed",
                    extra={
                        'span_id': i,
                        'span_duration_s': chunk_duration,
                        'processing_time_s': span_processing_time,
                        'rtf': rtf,
                        'segments_found': len(local)
                    }
                )

                for seg in local:
                    all_segments.append({"start": s + seg["start"], "end": s + seg["end"], "text": seg["text"]})
                state.mark_span_done(i)
                state.save()
            except Exception as ex:
                log.error(f"ASR failed on span {i}", extra={'span_id': i, 'error': str(ex)})
                continue

    overall_rtf = asr_audio_duration / asr_total_duration if asr_total_duration > 0 else 0
    log.info(
        "ASR processing complete",
        extra={
            'total_segments': len(all_segments),
            'asr_duration_s': asr_total_duration,
            'audio_duration_s': asr_audio_duration,
            'overall_rtf': overall_rtf
        }
    )

    # Segmentation
    with log_step("segmentation", log):
        groups = seg_mod.group_adjacent(all_segments, cfg.segment.gap_s)
        sentences = []
        for g in groups:
            text = punct.restore(g["text"])
            sentences.extend(seg_mod.split_on_punct_and_rules(g, text, cfg.segment))
        log.info("Segmentation complete", extra={'sentence_count': len(sentences), 'groups': len(groups)})

    # Export
    with log_step("export", log, total_sentences=len(sentences)):
        rows = []
        for s in sentences:
            fname = f"sentence_{sentence_idx:04d}.wav"
            out_wav = str(out / "audio_clips" / fname)
            clip = audio_io.slice_seconds(wav, sr, s["start"], s["end"], pad_ms=cfg.audio.pad_ms)

            # Normalize each clip independently
            clip = audio_io.peak_normalize(clip, cfg.audio.peak_headroom_db)

            # Resample for export
            if sr != cfg.audio.export_sr:
                clip = torchaudio.functional.resample(clip, sr, cfg.audio.export_sr)

            audio_io.save_clip(clip, cfg.audio.export_sr, out_wav)
            rows.append({
                "file": fname,
                "text": s["text"],
                "start": s["start"],
                "end": s["end"],
                "duration": s["end"] - s["start"]
            })
            sentence_idx += 1
            if sentence_idx % cfg.runtime.checkpoint_every == 0:
                export_mod.write_metadata(rows, out / "metadata", reproducibility_info)
                rows = []
                state.update_index(sentence_idx).save()
        if rows:
            export_mod.write_metadata(rows, out / "metadata", reproducibility_info)
            state.update_index(sentence_idx).save()

    # Quality validation and outlier detection
    with log_step("quality_validation", log):
        outliers = val_mod.detect_outliers(sentences, cfg.segment, wav, sr)
        samples = val_mod.sample_for_qa(sentences, sample_size=20)
        qa_manifest_path = val_mod.write_qa_manifest(samples, outliers, out)

        log.info(
            "Quality validation complete",
            extra={
                'outlier_count': outliers['outlier_count'],
                'qa_sample_count': len(samples),
                'qa_manifest': str(qa_manifest_path)
            }
        )

    pipeline_duration = time.time() - pipeline_start
    pipeline_rtf = audio_duration / pipeline_duration if pipeline_duration > 0 else 0
    clips_produced = sentence_idx - 1

    log.info(
        "Pipeline complete",
        extra={
            'total_duration_s': pipeline_duration,
            'audio_duration_s': audio_duration,
            'pipeline_rtf': pipeline_rtf,
            'clips_produced': clips_produced,
            'throughput_clips_per_sec': clips_produced / pipeline_duration if pipeline_duration > 0 else 0
        }
    )

    # Generate performance report
    config_dict = cfg.to_dict()
    config_dict['_version'] = __version__

    metrics = {
        'load_audio_duration': 0,  # Would be extracted from logs in real scenario
        'load_models_duration': 0,
        'asr_duration': asr_total_duration,
        'overall_rtf': overall_rtf,
        'segmentation_duration': 0,
        'export_duration': 0,
        'validation_duration': 0,
        'pipeline_rtf': pipeline_rtf,
        'throughput_clips_per_sec': clips_produced / pipeline_duration if pipeline_duration > 0 else 0
    }

    report_content = reporting.generate_report(
        input_file=input_path,
        output_dir=out,
        config=config_dict,
        audio_duration=audio_duration,
        total_duration=pipeline_duration,
        clips_produced=clips_produced,
        metrics=metrics
    )

    report_path = reporting.write_report(report_content, out)
    log.info(f"Performance report generated", extra={'report_path': str(report_path)})
