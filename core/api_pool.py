"""
MeTi API Key Pool v2.4
=======================
- Round-robin across 4 keys
- Adaptive cooldown (increases on repeated failures)
- Per-key stats for admin
- Smart retry with backoff
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Optional

import httpx

logger = logging.getLogger("meti.api_pool")


@dataclass
class KeyState:
    key: str
    calls: int = 0
    failures: int = 0
    last_used: float = 0.0
    cooldown_until: float = 0.0
    consecutive_fails: int = 0
    is_dead: bool = False

    @property
    def available(self) -> bool:
        if self.is_dead:
            return False
        return time.time() >= self.cooldown_until

    def record_success(self):
        self.calls += 1
        self.last_used = time.time()
        self.consecutive_fails = 0

    def record_failure(self, cooldown_secs: int = 10):
        self.failures += 1
        self.consecutive_fails += 1
        # Adaptive: longer cooldown on repeated failures
        actual_cooldown = min(cooldown_secs * self.consecutive_fails, 120)
        self.cooldown_until = time.time() + actual_cooldown


class APIKeyPool:
    def __init__(self, keys: list[str], base_url: str = "https://openrouter.ai/api/v1"):
        if not keys:
            raise ValueError("At least one API key required")
        self._keys = [KeyState(key=k.strip()) for k in keys if k.strip()]
        self._base_url = base_url
        self._index = 0
        logger.info(f"API Pool: {len(self._keys)} keys")

    @property
    def size(self) -> int:
        return len(self._keys)

    def _next_key(self) -> Optional[KeyState]:
        n = len(self._keys)
        # Try round-robin for available keys
        for _ in range(n):
            ks = self._keys[self._index % n]
            self._index = (self._index + 1) % n
            if ks.available:
                return ks
        # All busy — pick shortest cooldown (non-dead)
        active = [k for k in self._keys if not k.is_dead]
        if not active:
            return None
        return min(active, key=lambda k: k.cooldown_until)

    async def call(self, model: str, messages: list[dict],
                   max_tokens: int = 512, temperature: float = 0.85) -> Optional[str]:
        ks = self._next_key()
        if ks is None:
            logger.error("No API keys available")
            return None

        # Wait if in cooldown
        wait = ks.cooldown_until - time.time()
        if wait > 0:
            await asyncio.sleep(min(wait, 30))

        try:
            result = await self._request(ks, model, messages, max_tokens, temperature)
            if result:
                ks.record_success()
                return result
        except httpx.HTTPStatusError as e:
            status = e.response.status_code
            if status == 429:
                retry_after = int(e.response.headers.get("retry-after", "10"))
                ks.record_failure(retry_after)
                logger.warning(f"Key ...{ks.key[-6:]}: 429 → {retry_after}s cooldown")
            elif status == 402:
                ks.record_failure(300)
                logger.warning(f"Key ...{ks.key[-6:]}: 402 no credit → 5min cooldown")
            elif status == 401:
                ks.is_dead = True
                logger.error(f"Key ...{ks.key[-6:]}: 401 INVALID → disabled")
            else:
                ks.record_failure(15)
                logger.warning(f"Key ...{ks.key[-6:]}: HTTP {status}")
        except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as e:
            ks.record_failure(5)
            logger.warning(f"Key ...{ks.key[-6:]}: network error ({type(e).__name__})")
        except Exception as e:
            ks.record_failure(10)
            logger.warning(f"Key ...{ks.key[-6:]}: {type(e).__name__}: {e}")
        return None

    async def call_with_fallback(self, models: list[str], messages: list[dict],
                                  max_tokens: int = 512, temperature: float = 0.85) -> Optional[str]:
        for model in models:
            result = await self.call(model, messages, max_tokens, temperature)
            if result:
                return result
        logger.error(f"All {len(models)} models failed")
        return None

    async def _request(self, ks: KeyState, model: str, messages: list[dict],
                       max_tokens: int, temperature: float) -> Optional[str]:
        headers = {
            "Authorization": f"Bearer {ks.key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://t.me/MeTi_bot",
            "X-Title": "MeTi",
        }
        payload = {
            "model": model, "messages": messages,
            "temperature": temperature, "max_tokens": max_tokens, "top_p": 0.9,
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(f"{self._base_url}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if "error" in data:
                logger.warning(f"API error ({model}): {data['error']}")
                return None
            if "choices" in data and data["choices"]:
                content = data["choices"][0].get("message", {}).get("content", "")
                if content:
                    return content
        return None

    def get_stats(self) -> list[dict]:
        return [{
            "key": f"...{ks.key[-6:]}", "calls": ks.calls,
            "failures": ks.failures, "available": ks.available,
            "dead": ks.is_dead, "consecutive_fails": ks.consecutive_fails,
        } for ks in self._keys]
