"""Our own approved tags for places (poi_enrichment; CLAUDE.md rule 12). Drafts are ignored:
only tags a human approved reach the planner. Empty in the MVP (D-028)."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import PoiEnrichment
from app.services.planner.context import EnrichmentLookup


def db_enrichment(sessionmaker: async_sessionmaker[AsyncSession]) -> EnrichmentLookup:
    async def lookup(place_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not place_ids:
            return {}
        async with sessionmaker() as session:
            rows = await session.scalars(
                select(PoiEnrichment).where(
                    PoiEnrichment.place_id.in_(place_ids), PoiEnrichment.status == "approved"
                )
            )
            return {row.place_id: row.tags for row in rows}

    return lookup
