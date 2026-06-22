"""
MeTi Brain v2.3 — Dual Agent Architecture
==========================================

Agent 1 (THINKER):
  - Lightweight/free model
  - Analyzes: should I respond? what tone? what memories?
  - Output: JSON analysis
  - Cost: ~0 (free tier models)

Agent 2 (RESPONDER):
  - Powerful model
  - Generates the actual response using Agent 1's analysis
  - Output: Natural Persian text
  - Cost: Only when needed (~10% of messages)

Both agents use the 4-key round-robin pool.
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import User, FriendshipLevel
from database.repositories import (
    ConversationRepository, TaskRepository, UserRepository,
)
from .memory import MemoryEngine
from .personality import personality_engine
from .friendship import FriendshipEngine
from .task_detector import TaskDetector
from .presence import PresenceEngine
from .social_learning import social_learner
from .api_pool import APIKeyPool

logger = logging.getLogger("meti.brain")

_PROMPT_DIR = Path(__file__).parent.parent / "prompts"

_private_prompt: Optional[str] = None
_group_prompt: Optional[str] = None
_pool: Optional[APIKeyPool] = None


def _get_private_prompt() -> str:
    global _private_prompt
    if _private_prompt is None:
        p = _PROMPT_DIR / "meti_system_prompt.txt"
        if not p.exists():
            raise FileNotFoundError(f"Missing: {p}")
        _private_prompt = p.read_text(encoding="utf-8")
    return _private_prompt


def _get_group_prompt() -> str:
    global _group_prompt
    if _group_prompt is None:
        p = _PROMPT_DIR / "meti_group_prompt.txt"
        if not p.exists():
            raise FileNotFoundError(f"Missing: {p}")
        _group_prompt = p.read_text(encoding="utf-8")
    return _group_prompt


def _get_pool() -> APIKeyPool:
    """Lazy-init the API key pool from settings."""
    global _pool
    if _pool is None:
        keys = list(settings.OPENROUTER_API_KEYS)
        _pool = APIKeyPool(
            keys=keys,
            base_url=settings.OPENROUTER_BASE_URL,
        )
    return _pool


# Backwards compat
PRIVATE_SYSTEM_PROMPT = None
GROUP_SYSTEM_PROMPT = None

def _ensure_prompts_loaded():
    global PRIVATE_SYSTEM_PROMPT, GROUP_SYSTEM_PROMPT
    PRIVATE_SYSTEM_PROMPT = _get_private_prompt()
    GROUP_SYSTEM_PROMPT = _get_group_prompt()


# ── Thinker prompt (Agent 1) ──
_THINKER_PROMPT = """تو یه تحلیلگر پیام هستی. پیام کاربر رو تحلیل کن و خروجی JSON بده.

اطلاعات کاربر:
{user_context}

پیام: "{message}"

خروجی JSON (فقط JSON، بدون توضیح):
{{
  "should_respond": true/false,
  "tone": "friendly/funny/sarcastic/supportive/excited/neutral",
  "response_type": "answer/joke/tease/reaction/support/info",
  "key_topics": ["topic1"],
  "use_memory": true/false,
  "memory_references": ["memory_key1"],
  "detected_emotion": "happy/sad/angry/neutral/excited/anxious",
  "extract_info": null or {{"category": "...", "key": "...", "value": "..."}}
}}"""


class Brain:
    """
    Dual-agent brain.
    Agent 1 (Thinker): lightweight analysis → JSON
    Agent 2 (Responder): powerful response generation
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.memory = MemoryEngine(session)
        self.friendship = FriendshipEngine(session)
        self.task_detector = TaskDetector(session)
        self.conv_repo = ConversationRepository(session)
        self.task_repo = TaskRepository(session)
        self.user_repo = UserRepository(session)
        self.presence = PresenceEngine(session)

    async def think(
        self,
        user: User,
        message_text: str,
        chat_id: int,
        is_group: bool = False,
        group_context: str = "",
    ) -> str:
        """Main entry point with dual-agent pipeline."""

        if settings.FEATURE_FRIENDSHIP:
            user = await self.friendship.process_interaction(user)
            user = await self.friendship.check_decay(user)
        await self.user_repo.increment_message_count(user.id)

        pool = _get_pool()

        # ── Build context ──
        memories_str = "حافظه غیرفعاله."
        if settings.FEATURE_MEMORY:
            memories_str = await self.memory.get_formatted_memories(
                user_id=user.id, chat_id=chat_id, limit=settings.MEMORY_RETRIEVAL_LIMIT
            )

        level = FriendshipLevel(user.friendship_level)
        level_label = FriendshipEngine.get_level_label(level)
        behavior = FriendshipEngine.get_behavior_config(level)

        tasks_str = "ندارد"
        if settings.FEATURE_TASKS:
            tasks = await self.task_repo.get_pending_for_user(user.id)
            if tasks:
                tasks_str = "\n".join(
                    f"- {t.title}" + (f" ({t.due_at.strftime('%m/%d %H:%M')})" if t.due_at else "")
                    for t in tasks[:5]
                )

        user_context = f"سطح رفاقت: {level_label} | حافظه: {memories_str[:200]}"

        # ══════════════════════════════════════
        #  AGENT 1: THINKER (lightweight model)
        #  Skip in private chat to save API calls
        # ══════════════════════════════════════
        default_analysis = {"should_respond": True, "tone": "friendly", "response_type": "answer", "detected_emotion": "neutral"}

        if settings.FEATURE_DUAL_AGENT and is_group:
            try:
                analysis = await self._run_thinker(pool, message_text, user_context, is_group)
            except Exception as e:
                logger.warning(f"Thinker agent failed: {e}")
                analysis = default_analysis
        else:
            analysis = default_analysis

        # ══════════════════════════════════════
        #  AGENT 2: RESPONDER (powerful model)
        # ══════════════════════════════════════
        system_prompt = await self._build_system_prompt(
            user=user, is_group=is_group, group_context=group_context,
            memories_str=memories_str, level_label=level_label,
            behavior=behavior, tasks_str=tasks_str, analysis=analysis,
        )

        messages = [{"role": "system", "content": system_prompt}]

        if is_group:
            messages.append({"role": "user", "content": message_text})
        else:
            history = await self.conv_repo.get_recent(
                user_id=user.id, chat_id=chat_id,
                limit=settings.MAX_CONVERSATION_HISTORY,
            )
            for msg in history:
                messages.append({"role": msg.role, "content": msg.content})
            messages.append({"role": "user", "content": message_text})

        max_tokens = settings.GROUP_MAX_RESPONSE_TOKENS if is_group else settings.AI_MAX_TOKENS
        try:
            raw_response = await pool.call_with_fallback(
                models=settings.effective_responder_models,
                messages=messages,
                max_tokens=max_tokens,
                temperature=settings.AI_TEMPERATURE,
            )
        except Exception as e:
            logger.error(f"Responder agent failed: {type(e).__name__}: {e}")
            raw_response = None

        if not raw_response:
            raw_response = "😐" if is_group else "یه لحظه هنگ کردم 😅 دوباره بگو؟"

        # ── Post-processing ──
        if settings.FEATURE_MEMORY:
            await self.memory.process_memory_updates(user.id, raw_response, chat_id=chat_id)

        if settings.FEATURE_TASKS:
            # First try AI-extracted task from response
            await self.task_detector.process_response(
                user_id=user.id, chat_id=chat_id, ai_response=raw_response,
            )
            # Also try dedicated Task Agent on user's original message
            # (catches cases where responder didn't output task JSON)
            task_keywords = ["یادم", "یادآوری", "امتحان", "کلاس", "جلسه", "قرار", "ساعت", "فردا"]
            if any(kw in message_text for kw in task_keywords):
                try:
                    ai_task = await self.task_detector.extract_with_ai(
                        pool, message_text, settings.THINKER_MODEL
                    )
                    if ai_task and ai_task.get("task_detected"):
                        await self.task_detector.process_response(
                            user_id=user.id, chat_id=chat_id,
                            ai_response=json.dumps(ai_task, ensure_ascii=False),
                        )
                except Exception as e:
                    logger.debug(f"Task Agent failed: {e}")

        if settings.FEATURE_SOCIAL_LEARNING:
            self._learn_from_message(message_text)

        clean = self.memory.clean_response(raw_response)
        clean = self.task_detector.clean_response(clean)
        clean = self._validate_response(clean)

        if not is_group:
            await self.conv_repo.add_message(user_id=user.id, chat_id=chat_id, role="user", content=message_text)
            await self.conv_repo.add_message(user_id=user.id, chat_id=chat_id, role="assistant", content=clean)
            await self.conv_repo.prune(user_id=user.id, chat_id=chat_id, keep=settings.MAX_CONVERSATION_HISTORY * 2)

        return clean

    async def _run_thinker(
        self, pool: APIKeyPool, message: str, user_context: str, is_group: bool,
    ) -> dict:
        """Agent 1: Analyze the message with a lightweight model."""
        prompt = _THINKER_PROMPT.format(
            user_context=user_context,
            message=message[:300],
        )

        try:
            result = await pool.call(
                model=settings.THINKER_MODEL,
                messages=[
                    {"role": "system", "content": "تو یه تحلیلگر پیام هستی. فقط JSON خروجی بده."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=200,
                temperature=0.3,
            )

            if result:
                # Extract JSON from response
                try:
                    # Try to find JSON in response
                    start = result.find("{")
                    end = result.rfind("}") + 1
                    if start >= 0 and end > start:
                        analysis = json.loads(result[start:end])
                        logger.debug(f"Thinker analysis: {analysis}")
                        return analysis
                except (json.JSONDecodeError, ValueError):
                    pass
        except Exception as e:
            logger.warning(f"Thinker failed: {e}")

        # Default analysis (always respond in private, use defaults)
        return {
            "should_respond": True,
            "tone": "friendly",
            "response_type": "answer",
            "detected_emotion": "neutral",
        }

    async def _build_system_prompt(
        self, user: User, is_group: bool, group_context: str,
        memories_str: str, level_label: str, behavior: dict,
        tasks_str: str, analysis: dict,
    ) -> str:
        """Build prompt enriched with Thinker's analysis."""

        # Inject thinker guidance
        tone = analysis.get("tone", "friendly")
        resp_type = analysis.get("response_type", "answer")
        emotion = analysis.get("detected_emotion", "neutral")

        thinker_hint = f"\n\n## راهنمای پاسخ (از تحلیل پیام)\nلحن: {tone} | نوع: {resp_type} | حال کاربر: {emotion}"

        if is_group:
            prompt = _get_group_prompt().format(
                memories=memories_str, friendship_level=level_label,
                friendship_score=f"{user.friendship_score:.0f}",
                group_context=group_context, active_tasks=tasks_str,
            )
            prompt += thinker_hint
        else:
            group_str = "این یه چت خصوصیه. راحت باش و مثل یه دوست صمیمی رفتار کن."
            personality_ctx = personality_engine.build_personality_context(
                friendship_score=user.friendship_score, friendship_level=FriendshipLevel(user.friendship_level),
            )
            culture_ctx = personality_engine.build_culture_context()

            presence_ctx = ""
            if settings.FEATURE_PRESENCE:
                presence_ctx = await self.presence.build_presence_context(user)

            prompt = _get_private_prompt().format(
                memories=memories_str, friendship_level=level_label,
                friendship_score=f"{user.friendship_score:.0f}",
                group_context=group_str, active_tasks=tasks_str,
            )
            prompt += f"\n\n## تنظیمات رفتاری\nشوخی: {behavior['humor']:.0%} | کنایه: {behavior['sarcasm']:.0%} | اسلنگ: {behavior['slang_level']:.0%}\n"
            prompt += personality_ctx
            if culture_ctx:
                prompt += f"\n\n## فرهنگ اینترنتی\n{culture_ctx}"
            if presence_ctx:
                prompt += presence_ctx
            prompt += thinker_hint

        return prompt

    def _learn_from_message(self, text: str) -> None:
        found = social_learner.extract_patterns_from_text(text)
        for phrase, tag in found:
            social_learner.learn_phrase(phrase, tag)

    def _validate_response(self, text: str) -> str:
        forbidden = personality_engine.get_forbidden_patterns()
        for pattern in forbidden:
            if pattern.lower() in text.lower():
                text = re.sub(re.escape(pattern), "", text, flags=re.IGNORECASE)
        text = re.sub(r'\n{3,}', '\n\n', text).strip()
        return text if text else "😊"
