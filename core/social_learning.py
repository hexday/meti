"""
MeTi Social Learning v2.4
===========================
- Deep tagging for model training
- Frequency-weighted patterns
- Auto-save with deduplication
- Export for training datasets
"""

import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("meti.social_learning")

_PATTERNS_FILE = Path(__file__).parent.parent / "data" / "social_patterns.json"
_MAX_PATTERNS = 500


class SocialLearningEngine:
    def __init__(self):
        self._patterns: list[dict] = []
        self._index: dict[str, int] = {}
        self._dirty = False  # track unsaved changes
        self._load()

    def _load(self):
        try:
            if _PATTERNS_FILE.exists():
                with open(_PATTERNS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._patterns = data.get("patterns", [])
        except Exception as e:
            logger.error(f"Failed to load patterns: {e}")
            self._patterns = []
        self._rebuild_index()

    def _rebuild_index(self):
        self._index = {p.get("phrase", "").lower(): i for i, p in enumerate(self._patterns)}

    def _save(self):
        if not self._dirty:
            return
        try:
            _PATTERNS_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "_description": "Social language patterns for cultural adaptation. No personal data.",
                "_version": "2.4",
                "patterns": self._patterns,
            }
            with open(_PATTERNS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self._dirty = False
        except Exception as e:
            logger.error(f"Save failed: {e}")

    def learn_phrase(self, phrase: str, tag: str, sub_tag: str = "") -> bool:
        """Record or reinforce a pattern. sub_tag for granular training labels."""
        phrase = phrase.strip()
        if not phrase or len(phrase) < 2 or len(phrase) > 50:
            return False

        key = phrase.lower()
        if key in self._index:
            idx = self._index[key]
            self._patterns[idx]["weight"] = round(self._patterns[idx].get("weight", 1.0) + 0.1, 2)
            if sub_tag and not self._patterns[idx].get("sub_tag"):
                self._patterns[idx]["sub_tag"] = sub_tag
            self._dirty = True
            # Batch save every 10 reinforcements
            if self._patterns[idx].get("weight", 0) % 1.0 < 0.15:
                self._save()
            return False

        if len(self._patterns) >= _MAX_PATTERNS:
            self._patterns.sort(key=lambda x: x.get("weight", 0))
            self._patterns.pop(0)
            self._rebuild_index()

        entry = {"phrase": phrase, "tag": tag, "weight": 1.0}
        if sub_tag:
            entry["sub_tag"] = sub_tag
        self._patterns.append(entry)
        self._index[key] = len(self._patterns) - 1
        self._dirty = True
        self._save()
        return True

    def get_patterns_by_tag(self, tag: str, limit: int = 10) -> list[str]:
        matches = [p["phrase"] for p in self._patterns if p.get("tag") == tag]
        matches.sort(key=lambda x: self._get_weight(x), reverse=True)
        return matches[:limit]

    def get_top_patterns(self, limit: int = 20) -> list[dict]:
        return sorted(self._patterns, key=lambda x: x.get("weight", 0), reverse=True)[:limit]

    def get_all_tags(self) -> list[str]:
        return list(set(p.get("tag", "") for p in self._patterns if p.get("tag")))

    def _get_weight(self, phrase: str) -> float:
        idx = self._index.get(phrase.lower())
        return self._patterns[idx].get("weight", 0) if idx is not None else 0

    def extract_patterns_from_text(self, text: str) -> list[tuple[str, str]]:
        found = []
        text_lower = text.lower()
        for p in self._patterns:
            phrase = p.get("phrase", "")
            if len(phrase) >= 2 and phrase.lower() in text_lower:
                found.append((phrase, p.get("tag", "unknown")))
        return found

    def export_training_data(self) -> list[dict]:
        """Export patterns with tags for model training."""
        return [{
            "text": p.get("phrase", ""),
            "label": p.get("tag", "unknown"),
            "sub_label": p.get("sub_tag", ""),
            "weight": p.get("weight", 1.0),
        } for p in sorted(self._patterns, key=lambda x: x.get("weight", 0), reverse=True)]

    def count(self) -> int:
        return len(self._patterns)


social_learner = SocialLearningEngine()
