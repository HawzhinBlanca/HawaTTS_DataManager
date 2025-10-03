from pathlib import Path
import csv
import json
from typing import List, Dict, Any, Optional

def write_metadata(rows: List[Dict], out_dir: Path, reproducibility_info: Optional[Dict[str, Any]] = None):
    """
    Write metadata with reproducibility information

    Args:
        rows: List of metadata rows (file, text, start, end, duration)
        out_dir: Output directory for metadata files
        reproducibility_info: Optional dict with source_hash, config_hash, model_info, pipeline_version
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Add reproducibility fields to each row if provided
    if reproducibility_info:
        for r in rows:
            r.update({
                'source_file_hash': reproducibility_info.get('source_hash', ''),
                'config_hash': reproducibility_info.get('config_hash', ''),
                'model_path': reproducibility_info.get('model_info', {}).get('model_path', ''),
                'model_compute_type': reproducibility_info.get('model_info', {}).get('compute_type', ''),
                'pipeline_version': reproducibility_info.get('pipeline_version', '')
            })

    # CSV output
    csv_path = out_dir / "metadata.csv"
    write_header = not csv_path.exists()
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if write_header:
            if reproducibility_info:
                w.writerow([
                    "audio_file", "text", "start_s", "end_s", "duration_s",
                    "source_file_hash", "config_hash", "model_path",
                    "model_compute_type", "pipeline_version"
                ])
            else:
                w.writerow(["audio_file", "text", "start_s", "end_s", "duration_s"])

        for r in rows:
            if reproducibility_info:
                w.writerow([
                    r["file"], r["text"],
                    f"{r['start']:.3f}", f"{r['end']:.3f}", f"{r['duration']:.3f}",
                    r.get('source_file_hash', ''),
                    r.get('config_hash', ''),
                    r.get('model_path', ''),
                    r.get('model_compute_type', ''),
                    r.get('pipeline_version', '')
                ])
            else:
                w.writerow([
                    r["file"], r["text"],
                    f"{r['start']:.3f}", f"{r['end']:.3f}", f"{r['duration']:.3f}"
                ])

    # JSON output
    json_path = out_dir / "metadata.json"
    existing = []
    if json_path.exists():
        try:
            existing = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    existing.extend(rows)
    json_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
