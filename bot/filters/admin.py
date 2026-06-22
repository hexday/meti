"""
Admin filter – checks if user is an admin.
"""

from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from typing import Union

from config import settings


class AdminFilter(BaseFilter):
    """Filter that passes only for admin users."""

    async def __call__(self, event: Union[Message, CallbackQuery]) -> bool:
        user = event.from_user
        if user is None:
            return False
        return user.id in settings.ADMIN_IDS
