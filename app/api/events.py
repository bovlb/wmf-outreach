"""Discover public Dashboard events and their staff by Wikimedia project."""
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from app.cache.redis import cache, make_key
from app.config import settings
from app.models.schemas import CourseEvent, ProjectEventsResponse
from app.services.outreach import outreach_client
from app.services.refresh import refresh_manager


router = APIRouter()


@router.get("/events", response_model=ProjectEventsResponse)
async def get_project_events(
    project: Annotated[str, Query(pattern=r"^[a-z0-9-]+$", description="Project, e.g. wikidata")],
    status: Literal["active", "upcoming"] | None = None,
):
    """List public events by activity tracking dates, including role 1 facilitators."""
    catalog = await _get_catalog()
    now = datetime.now(timezone.utc)
    events_by_slug: dict[str, CourseEvent] = {}
    domain_suffix = f"{project}.org"
    subdomain_suffix = f".{domain_suffix}"
    for course in catalog:
        domains = [course["home_wiki"], *course["tracked_wikis"]]
        if not any(
            domain == domain_suffix or domain.endswith(subdomain_suffix)
            for domain in domains if domain
        ):
            continue

        end = datetime.fromisoformat(course["end"])
        if end < now:
            continue
        start = datetime.fromisoformat(course["start"])
        event_status = "active" if start <= now else "upcoming"
        if status is not None and event_status != status:
            continue

        slug = course["slug"]
        events_by_slug[slug] = CourseEvent(
            course_slug=slug,
            course_title=course["title"],
            start=start,
            end=end,
            status=event_status,
            facilitators=sorted(set(course["facilitators"])),
        )

    events = sorted(events_by_slug.values(), key=lambda event: (event.start, event.course_slug))
    return ProjectEventsResponse(
        project=project,
        events=events,
        all_facilitators=sorted({name for event in events for name in event.facilitators}),
    )


async def _get_catalog() -> list[dict]:
    key = make_key("event_catalog")
    ttl = settings.event_catalog_cache_ttl
    catalog, needs_refresh = await cache.get(key, ttl)
    if catalog is None or needs_refresh:
        refresh_manager.schedule_refresh(key, outreach_client.get_course_index, ttl)

    if catalog is None:
        raise HTTPException(
            status_code=503,
            detail="Dashboard event catalog is unavailable and a refresh has been requested",
            headers={"Retry-After": str(settings.http_timeout)},
        )
    return catalog
