"""Regression coverage for project event discovery from the bulk Dashboard export."""
import asyncio

import httpx
import pytest

from app.cache.redis import make_key
from app.main import app
from app.services.outreach import outreach_client
from app.services.refresh import refresh_manager


@pytest.fixture
def refresh_finished(monkeypatch):
    finished = asyncio.Event()
    original_refresh = refresh_manager._do_refresh

    async def refresh(*args):
        try:
            await original_refresh(*args)
        finally:
            finished.set()

    monkeypatch.setattr(refresh_manager, "_do_refresh", refresh)
    return finished


@pytest.mark.asyncio
async def test_project_events_from_one_cached_catalog(httpx_mock, memory_cache, refresh_finished):
    active = {
        "slug": "School/Active",
        "title": "Active event",
        "start": "2000-01-01T00:00:00Z",
        "end": "2099-01-01T00:00:00Z",
        "home_wiki": "www.wikidata.org",
        "tracked_wikis": [],
        "facilitators": ["Zoe", "Ada", "Ada"],
        "editors": ["Participant"],
    }
    upcoming = {
        **active,
        "slug": "School/Upcoming",
        "title": "Upcoming event",
        "start": "2099-01-01T00:00:00Z",
        "end": "2100-01-01T00:00:00Z",
        "home_wiki": "en.wikipedia.org",
        "tracked_wikis": ["www.wikidata.org"],
        "facilitators": ["Ada", "Bea"],
    }
    ended = {**active, "slug": "School/Ended", "end": "2001-01-01T00:00:00Z"}
    unrelated = {**active, "slug": "School/Other", "home_wiki": "notwikidata.org"}
    no_facilitators = {**upcoming, "slug": "School/Vacant", "facilitators": []}
    httpx_mock.add_response(
        url=f"{outreach_client.base_url}/all_courses.json",
        json={"all_courses": [upcoming, ended, unrelated, active, active, no_facilitators]},
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/events?project=wikidata")
        assert response.status_code == 503
        assert int(response.headers["Retry-After"]) > 0
        await asyncio.wait_for(refresh_finished.wait(), timeout=1)

        response = await client.get("/api/events?project=wikidata")
        assert response.status_code == 200
        assert response.json() == {
            "project": "wikidata",
            "events": [
                {
                    "course_slug": row["slug"], "course_title": row["title"],
                    "start": row["start"], "end": row["end"], "status": status,
                    "facilitators": facilitators,
                }
                for row, status, facilitators in [
                    (active, "active", ["Ada", "Zoe"]),
                    (upcoming, "upcoming", ["Ada", "Bea"]),
                    (no_facilitators, "upcoming", []),
                ]
            ],
            "all_facilitators": ["Ada", "Bea", "Zoe"],
        }

        response = await client.get("/api/events?project=wikidata&status=upcoming")
        assert [event["status"] for event in response.json()["events"]] == ["upcoming", "upcoming"]
        assert response.json()["all_facilitators"] == ["Ada", "Bea"]

        response = await client.get("/api/events?project=wikisource")
        assert response.json() == {"project": "wikisource", "events": [], "all_facilitators": []}

    assert len(httpx_mock.get_requests()) == 1
    assert all("editors" not in row for row in memory_cache[make_key("event_catalog")])


@pytest.mark.asyncio
async def test_project_events_reports_unavailable_export(httpx_mock, memory_cache, refresh_finished):
    export_requested = asyncio.Event()
    release_export = asyncio.Event()

    async def slow_export(request):
        export_requested.set()
        await release_export.wait()
        raise httpx.ReadTimeout("Dashboard timeout", request=request)

    httpx_mock.add_callback(slow_export, url=f"{outreach_client.base_url}/all_courses.json")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        try:
            response = await asyncio.wait_for(client.get("/api/events?project=wikidata"), timeout=1)
            assert response.status_code == 503
            await asyncio.wait_for(export_requested.wait(), timeout=1)
            response = await asyncio.wait_for(client.get("/api/events?project=wikipedia"), timeout=1)
            assert response.status_code == 503
        finally:
            release_export.set()
            await asyncio.wait_for(refresh_finished.wait(), timeout=1)

    assert len(httpx_mock.get_requests()) == 1
    assert memory_cache == {}
