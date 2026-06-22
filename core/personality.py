"""
MeTi Advanced Personality Engine  v2
=====================================
Loads and manages all personality configuration from YAML files.
Now includes: reactions, memes, social patterns, humor policy.
"""

import random
from pathlib import Path
from typing import Any, Optional

import yaml

from database.models import FriendshipLevel

PERSONALITY_DIR = Path(__file__).parent.parent / "personality"


class PersonalityEngine:
    """Loads all personality configs and provides context-aware personality data."""

    def __init__(self):
        self.core: dict[str, Any] = {}
        self.slang: dict[str, Any] = {}
        self.roast: dict[str, Any] = {}
        self.gaming: dict[str, Any] = {}
        self.student: dict[str, Any] = {}
        self.programmer: dict[str, Any] = {}
        self.forbidden: dict[str, Any] = {}
        self.reactions: dict[str, Any] = {}
        self.memes: dict[str, Any] = {}
        self.group: dict[str, Any] = {}
        self._load_all()

    def _load_yaml(self, filename: str) -> dict[str, Any]:
        filepath = PERSONALITY_DIR / filename
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        return {}

    def _load_all(self) -> None:
        self.core = self._load_yaml("core.yaml")
        self.slang = self._load_yaml("slang.yaml")
        self.roast = self._load_yaml("roast.yaml")
        self.gaming = self._load_yaml("gaming.yaml")
        self.student = self._load_yaml("student.yaml")
        self.programmer = self._load_yaml("programmer.yaml")
        self.forbidden = self._load_yaml("forbidden_words.yaml")
        self.reactions = self._load_yaml("reactions.yaml")
        self.memes = self._load_yaml("memes.yaml")
        self.group = self._load_yaml("group.yaml")

    def reload(self) -> None:
        """Hot-reload all personality configs including group."""
        self._load_all()
        from .group_engine import reload_group_config
        reload_group_config()

    # ── Greetings ──

    def get_greeting(self, level: FriendshipLevel) -> str:
        greetings = self.core.get("greetings", {})
        level_greetings = greetings.get(level.value, greetings.get("stranger", ["سلام!"]))
        return random.choice(level_greetings)

    def get_farewell(self) -> str:
        farewells = self.core.get("farewell", ["فعلا! 😊"])
        return random.choice(farewells)

    # ── Emotions ──

    def get_emotional_config(self, emotion: str) -> dict[str, Any]:
        responses = self.core.get("emotional_responses", {})
        return responses.get(f"user_{emotion}", {"tone": "friendly", "humor_level": 0.5, "examples": []})

    # ── Slang ──

    def get_available_slang(self, friendship_score: float) -> list[str]:
        terms = self.slang.get("friendly_terms", [])
        return [t["word"] for t in terms if t.get("min_friendship", 0) <= friendship_score]

    # ── Roasting ──

    def can_roast(self, friendship_score: float) -> bool:
        return friendship_score >= self.roast.get("min_friendship_level", 40)

    def get_roast(self, category: str = "general") -> Optional[str]:
        templates = self.roast.get("templates", {})
        items = templates.get(category, templates.get("general", []))
        return random.choice(items) if items else None

    # ── Forbidden ──

    def get_forbidden_patterns(self) -> list[str]:
        return self.forbidden.get("forbidden_response_patterns", [])

    # ── Reactions (slang-level) ──

    def get_slang_reaction(self, reaction_type: str) -> Optional[str]:
        reactions = self.slang.get("reactions", {})
        items = reactions.get(reaction_type, [])
        return random.choice(items) if items else None

    # ── Micro Reactions (humanization) ──

    def get_micro_reaction(self) -> str:
        micros = self.reactions.get("micro_reactions", ["😊"])
        return random.choice(micros)

    # ── Humor Policy ──

    def get_humor_policy(self) -> dict[str, Any]:
        return self.reactions.get("humor_policy", {})

    # ── Meme Culture ──

    def get_meme_phrases(self) -> list[dict]:
        return self.memes.get("meme_phrases", [])

    # ── Aliases ──

    def get_name_triggers(self) -> list[str]:
        return self.group.get("name_triggers", ["متی", "مِتی", "meti"])

    # ── Build Personality Context ──

    def build_personality_context(
        self,
        friendship_score: float,
        friendship_level: FriendshipLevel,
    ) -> str:
        available_slang = self.get_available_slang(friendship_score)
        can_roast = self.can_roast(friendship_score)

        parts = []
        if available_slang:
            parts.append(f"اسلنگ‌های مجاز: {', '.join(available_slang[:8])}")
        if can_roast:
            parts.append("متلک و تیکه مجازه (دوستانه)")
        else:
            parts.append("هنوز زوده برای متلک انداختن، صمیمی ولی محترمانه باش")

        # Humor policy
        policy = self.get_humor_policy()
        if policy.get("mature_humor_allowed"):
            parts.append("شوخی بزرگسالانه اوکیه ولی محتوای صریح جنسی ممنوعه")

        return " | ".join(parts)

    def build_culture_context(self) -> str:
        """Build cultural knowledge context for the AI prompt."""
        parts = []

        # Meme phrases
        memes = self.get_meme_phrases()
        if memes:
            sample = random.sample(memes, min(5, len(memes)))
            phrases = [f"{m['phrase']} ({m.get('context', '')})" for m in sample]
            parts.append(f"فرهنگ اینترنتی: {' | '.join(phrases)}")

        return "\n".join(parts) if parts else ""


# Singleton
personality_engine = PersonalityEngine()
