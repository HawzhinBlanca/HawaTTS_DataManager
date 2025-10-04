from pathlib import Path
import json
from typing import Dict, Any, Optional
import logging
import fcntl  # For file locking
import os

class State:
    def __init__(self, base_dir, source_hash: Optional[str] = None):
        self.base = Path(base_dir) / "state"
        self.base.mkdir(parents=True, exist_ok=True)
        self.path = self.base / "state.jsonl"
        self.data = self._load_latest_state()
        self.source_hash = source_hash

        # Check source hash if provided
        if source_hash and 'source_file_hash' in self.data:
            if self.data['source_file_hash'] != source_hash:
                logging.getLogger("kurdish_tts_pipeline").warning(
                    "Source file hash mismatch! Input file may have changed.",
                    extra={
                        'expected_hash': self.data['source_file_hash'][:16] + '...',
                        'actual_hash': source_hash[:16] + '...'
                    }
                )

        # Update source hash in state
        if source_hash:
            self.data['source_file_hash'] = source_hash

    def _load_latest_state(self) -> Dict[str, Any]:
        """Load the latest valid state from JSONL file"""
        if not self.path.exists():
            return {"next_sentence_index": 1, "done_spans": []}

        latest_state = None
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        state = json.loads(line)
                        latest_state = state
                    except json.JSONDecodeError:
                        # Skip corrupted lines
                        continue

            if latest_state is None:
                return {"next_sentence_index": 1, "done_spans": []}

            return latest_state

        except Exception:
            # If file is completely corrupted, start fresh
            return {"next_sentence_index": 1, "done_spans": []}

    @property
    def next_index(self):
        return self.data["next_sentence_index"]

    def update_index(self, idx):
        self.data["next_sentence_index"] = idx
        return self

    def span_done(self, i):
        return i in set(self.data.get("done_spans", []))

    def mark_span_done(self, i):
        if "done_spans" not in self.data:
            self.data["done_spans"] = []
        if i not in self.data["done_spans"]:
            self.data["done_spans"].append(i)

    def save(self):
        """Append current state to JSONL file (append-only, crash-safe, with file locking)"""
        # SECURITY: Use file locking to prevent race conditions in concurrent access
        with open(self.path, 'a', encoding='utf-8') as f:
            try:
                # Acquire exclusive lock (blocks until available)
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)

                # Write state
                f.write(json.dumps(self.data, ensure_ascii=False) + '\n')
                f.flush()  # Ensure write to disk
                os.fsync(f.fileno())  # Force OS to write to physical disk

            finally:
                # Release lock
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
