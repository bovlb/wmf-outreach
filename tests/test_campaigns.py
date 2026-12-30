"""Public campaign lookup and caching."""
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from app.api.campaigns import cache, refresh_manager
from app.main import app
from app.services.outreach import outreach_client

PATH = "/api/campaigns/Almer%C3%ADa/courses"
PROGRAMS = f"{outreach_client.base_url}/campaigns/Almer%C3%ADa/programs"


@pytest.mark.asyncio
async def test_campaign_programs(httpx_mock, memory_cache):
    httpx_mock.add_response(url=PROGRAMS, text="""
      <title>Almería Programs — Programs &amp; Events Dashboard</title>
      <table id="courses_table">
        <tr data-link="/courses/Museos/Editat%C3%B3n_(2024)">
          <td><a class="course-link"><span class="title"> Cine &amp; arte </span></a></td>
        </tr>
        <tr data-link="/courses/Museos/Editat%C3%B3n_(2024)"></tr>
        <tr data-link="/courses/Other/Event"><td><span class="title">Cine &amp; arte</span></td></tr>
      </table>""")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        for _ in range(2):
            response = await client.get(PATH)
            assert response.status_code == 200
            assert response.json() == {
                "slug": "Almería", "title": "Almería", "courses": [
                    {"slug": "Museos/Editat%C3%B3n_(2024)", "title": "Cine & arte"},
                    {"slug": "Other/Event", "title": "Cine & arte"},
                ],
            }
    assert len(httpx_mock.get_requests()) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("status, expected", [(404, 404), (500, 502), (200, 502)])
async def test_campaign_failure_is_not_cached(httpx_mock, memory_cache, status, expected):
    httpx_mock.add_response(url=PROGRAMS, status_code=status, text="<html>Error</html>")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get(PATH)).status_code == expected
    assert not memory_cache


@pytest.mark.asyncio
async def test_stale_campaign_schedules_refresh(monkeypatch):
    data = {"slug": "Almería", "title": "Almería", "courses": []}
    monkeypatch.setattr(cache, "get", AsyncMock(return_value=(data, True)))
    refresh = Mock()
    monkeypatch.setattr(refresh_manager, "schedule_refresh", refresh)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get(PATH)).json() == data
    refresh.assert_called_once()
