import json
import platform
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

def parse_metrics_from_logs(log_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Parse metrics from JSON logs"""
    metrics = {
        'load_audio_duration': 0,
        'load_models_duration': 0,
        'asr_duration': 0,
        'segmentation_duration': 0,
        'export_duration': 0,
        'validation_duration': 0,
        'overall_rtf': 0,
        'pipeline_rtf': 0,
        'throughput_clips_per_sec': 0
    }

    for entry in log_data:
        msg = entry.get('message', '')

        if 'load_audio completed' in msg:
            metrics['load_audio_duration'] = entry.get('duration_s', 0)
        elif 'load_models completed' in msg:
            metrics['load_models_duration'] = entry.get('duration_s', 0)
        elif 'asr_processing completed' in msg:
            metrics['asr_duration'] = entry.get('duration_s', 0)
        elif 'ASR processing complete' in msg:
            metrics['overall_rtf'] = entry.get('overall_rtf', 0)
        elif 'segmentation completed' in msg:
            metrics['segmentation_duration'] = entry.get('duration_s', 0)
        elif 'export completed' in msg:
            metrics['export_duration'] = entry.get('duration_s', 0)
        elif 'quality_validation completed' in msg:
            metrics['validation_duration'] = entry.get('duration_s', 0)
        elif 'Pipeline complete' in msg:
            metrics['pipeline_rtf'] = entry.get('pipeline_rtf', 0)
            metrics['throughput_clips_per_sec'] = entry.get('throughput_clips_per_sec', 0)

    return metrics

def generate_report(
    input_file: str,
    output_dir: Path,
    config: Dict[str, Any],
    audio_duration: float,
    total_duration: float,
    clips_produced: int,
    metrics: Dict[str, Any]
) -> str:
    """
    Generate performance report in Markdown format

    Args:
        input_file: Path to input audio file
        output_dir: Output directory
        config: Configuration dictionary
        audio_duration: Duration of input audio in seconds
        total_duration: Total processing duration in seconds
        clips_produced: Number of clips produced
        metrics: Parsed metrics from logs

    Returns:
        Markdown report string
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rtf = audio_duration / total_duration if total_duration > 0 else 0

    # Get hardware info
    cpu_model = platform.processor() or platform.machine()
    cpu_count = platform.os.cpu_count() or 0

    report = f"""# Pipeline Performance Report

**Generated:** {timestamp}

## Input
- **File:** `{Path(input_file).name}`
- **Duration:** {audio_duration:.2f} seconds ({audio_duration/60:.2f} minutes)

## Output
- **Directory:** `{output_dir}`
- **Clips Produced:** {clips_produced}
- **Throughput:** {metrics.get('throughput_clips_per_sec', 0):.2f} clips/second

## Performance Metrics

### Overall
- **Total Processing Time:** {total_duration:.2f} seconds ({total_duration/60:.2f} minutes)
- **Real-Time Factor (RTF):** **{rtf:.2f}x** (higher is better)
  - *{audio_duration:.1f}s audio processed in {total_duration:.1f}s*

### Pipeline Stages

| Stage | Duration (s) | % of Total |
|-------|--------------|------------|
| Load Audio | {metrics.get('load_audio_duration', 0):.3f} | {(metrics.get('load_audio_duration', 0)/total_duration*100):.1f}% |
| Load Models | {metrics.get('load_models_duration', 0):.3f} | {(metrics.get('load_models_duration', 0)/total_duration*100):.1f}% |
| ASR Processing | {metrics.get('asr_duration', 0):.3f} | {(metrics.get('asr_duration', 0)/total_duration*100):.1f}% |
| Segmentation | {metrics.get('segmentation_duration', 0):.3f} | {(metrics.get('segmentation_duration', 0)/total_duration*100):.1f}% |
| Export | {metrics.get('export_duration', 0):.3f} | {(metrics.get('export_duration', 0)/total_duration*100):.1f}% |
| Validation | {metrics.get('validation_duration', 0):.3f} | {(metrics.get('validation_duration', 0)/total_duration*100):.1f}% |

### ASR Metrics
- **ASR RTF:** {metrics.get('overall_rtf', 0):.2f}x
- **ASR Processing Time:** {metrics.get('asr_duration', 0):.2f}s

## Configuration

### Model
- **Model Path:** `{config.get('asr', {}).get('model_path', 'N/A')}`
- **Compute Type:** `{config.get('asr', {}).get('compute_type', 'N/A')}`
- **Device:** `{config.get('asr', {}).get('device', 'N/A')}`

### Hardware
- **CPU:** {cpu_model}
- **CPU Cores:** {cpu_count}
- **Threads Used:** {config.get('runtime', {}).get('threads', 'N/A')}

### Audio Settings
- **Working Sample Rate:** {config.get('audio', {}).get('working_sr', 'N/A')} Hz
- **Export Sample Rate:** {config.get('audio', {}).get('export_sr', 'N/A')} Hz
- **Peak Headroom:** {config.get('audio', {}).get('peak_headroom_db', 'N/A')} dB

### Segmentation
- **Min Duration:** {config.get('segment', {}).get('min_dur_s', 'N/A')}s
- **Max Duration:** {config.get('segment', {}).get('max_dur_s', 'N/A')}s
- **Min Characters:** {config.get('segment', {}).get('min_chars', 'N/A')}
- **Max Characters:** {config.get('segment', {}).get('max_chars', 'N/A')}

## Summary
✓ Processed {audio_duration/60:.1f} minutes of audio in {total_duration/60:.1f} minutes
✓ Achieved {rtf:.1f}x real-time performance
✓ Generated {clips_produced} high-quality sentence clips

---
*Generated by Kurdish TTS Pipeline v{config.get('_version', '1.0.0')}*
"""

    return report

def write_report(
    report_content: str,
    output_dir: Path,
    timestamp: str = None
) -> Path:
    """Write report to file"""
    if timestamp is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    reports_dir = output_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    report_path = reports_dir / f"run_{timestamp}_report.md"
    report_path.write_text(report_content, encoding='utf-8')

    return report_path
