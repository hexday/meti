"""
Advertisement Repository – manage ads and forced channels.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Advertisement, ForcedChannel, AdType


class AdRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    # ── Advertisements ──

    async def create_ad(
        self,
        ad_type: AdType,
        content: str,
        button_text: Optional[str] = None,
        button_url: Optional[str] = None,
        media_file_id: Optional[str] = None,
        expires_at: Optional[datetime] = None,
    ) -> Advertisement:
        ad = Advertisement(
            ad_type=ad_type,
            content=content,
            button_text=button_text,
            button_url=button_url,
            media_file_id=media_file_id,
            expires_at=expires_at,
        )
        self.session.add(ad)
        await self.session.flush()
        return ad

    async def get_active_ad(self, ad_type: Optional[AdType] = None) -> Optional[Advertisement]:
        stmt = select(Advertisement).where(
            Advertisement.is_active == True,
        )
        if ad_type:
            stmt = stmt.where(Advertisement.ad_type == ad_type)

        # Not expired
        now = datetime.utcnow()
        stmt = stmt.where(
            (Advertisement.expires_at.is_(None)) | (Advertisement.expires_at > now)
        )
        stmt = stmt.order_by(Advertisement.created_at.desc()).limit(1)

        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def increment_impression(self, ad_id: int) -> None:
        stmt = (
            update(Advertisement)
            .where(Advertisement.id == ad_id)
            .values(impressions=Advertisement.impressions + 1)
        )
        await self.session.execute(stmt)

    async def increment_click(self, ad_id: int) -> None:
        stmt = (
            update(Advertisement)
            .where(Advertisement.id == ad_id)
            .values(clicks=Advertisement.clicks + 1)
        )
        await self.session.execute(stmt)

    async def deactivate_ad(self, ad_id: int) -> None:
        stmt = (
            update(Advertisement)
            .where(Advertisement.id == ad_id)
            .values(is_active=False)
        )
        await self.session.execute(stmt)

    async def get_all_ads(self) -> list[Advertisement]:
        stmt = select(Advertisement).order_by(Advertisement.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # ── Forced Channels ──

    async def add_forced_channel(
        self,
        channel_id: int,
        channel_username: str,
        channel_title: str,
    ) -> ForcedChannel:
        ch = ForcedChannel(
            channel_id=channel_id,
            channel_username=channel_username,
            channel_title=channel_title,
        )
        self.session.add(ch)
        await self.session.flush()
        return ch

    async def get_active_channels(self) -> list[ForcedChannel]:
        stmt = select(ForcedChannel).where(ForcedChannel.is_active == True)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def deactivate_channel(self, channel_id: int) -> None:
        stmt = (
            update(ForcedChannel)
            .where(ForcedChannel.channel_id == channel_id)
            .values(is_active=False)
        )
        await self.session.execute(stmt)
