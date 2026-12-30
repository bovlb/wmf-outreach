"""Public Dashboard campaign membership."""
import httpx
from fastapi import APIRouter, HTTPException

from app.cache.redis import cache, make_key
from app.config import settings
from app.models.schemas import CampaignCourses
from app.services.outreach import outreach_client
from app.services.refresh import refresh_manager

router = APIRouter()


@router.get("/campaigns/{slug}/courses", response_model=CampaignCourses)
async def get_campaign_courses(slug: str):
    """List the campaign's public programs, including completed courses."""
    if not slug.strip() or slug in {".", ".."} or "\\" in slug:
        raise HTTPException(status_code=400, detail="Invalid campaign slug")
    key = make_key("campaign_courses", slug)
    ttl = settings.event_catalog_cache_ttl
    data, stale = await cache.get(key, ttl)
    if data is not None:
        if stale:
            refresh_manager.schedule_refresh(key, lambda: outreach_client.get_campaign_courses(slug), ttl)
        return data

    try:
        data = await outreach_client.get_campaign_courses(slug)
    except (httpx.HTTPError, ValueError) as exc:
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Campaign not found") from exc
        raise HTTPException(status_code=502, detail="Could not load campaign programs") from exc
    await cache.set(key, data, ttl)
    return data
