import pytest
from app.segment import group_adjacent, split_on_punct_and_rules
from app.config import SegmentConfig

class TestSegmentation:
    @pytest.fixture
    def config(self):
        return SegmentConfig(
            gap_s=0.5,
            min_dur_s=2.0,
            max_dur_s=12.0,
            min_chars=10,
            max_chars=220,
            punctuation_regex="[.؟?!]"
        )

    def test_group_adjacent_basic(self):
        """Test grouping adjacent segments"""
        segments = [
            {"start": 0.0, "end": 1.0, "text": "First"},
            {"start": 1.1, "end": 2.0, "text": "Second"},  # Close gap
            {"start": 3.0, "end": 4.0, "text": "Third"},   # Large gap
        ]

        groups = group_adjacent(segments, gap=0.5)

        assert len(groups) == 2  # Should create 2 groups
        assert groups[0]["text"] == "First Second"
        assert groups[1]["text"] == "Third"

    def test_tail_merging(self, config):
        """Test that short tails are merged"""
        group = {
            "start": 0.0,
            "end": 10.0,
            "text": "This is a longer sentence. ok"
        }

        result = split_on_punct_and_rules(group, group["text"], config)

        # "ok" should be merged with previous
        assert len(result) == 1
        assert "ok" in result[0]["text"]

    def test_duration_filtering(self, config):
        """Test duration-based filtering"""
        group = {
            "start": 0.0,
            "end": 2.0,  # Very short duration
            "text": "Short. Another one."
        }

        result = split_on_punct_and_rules(group, group["text"], config)

        # Segments below min_dur_s should be filtered/merged
        assert all(s["end"] - s["start"] >= config.min_dur_s for s in result)
