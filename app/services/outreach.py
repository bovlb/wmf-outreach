"""HTTP client for Outreach Dashboard API."""
from datetime import datetime, timezone
import httpx
from typing import Optional, Dict, Any
from urllib.parse import quote
from app.config import settings
from app.services.campaigns import parse_campaign


class OutreachDashboardClient:
    """Client for Outreach Dashboard API."""
    
    def __init__(self):
        """Initialize HTTP client."""
        self.base_url = settings.outreach_base_url
        self.timeout = httpx.Timeout(settings.http_timeout)

    async def get_campaign_courses(self, slug: str) -> dict:
        url = f"{self.base_url}/campaigns/{quote(slug, safe='')}/programs"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url)
            response.raise_for_status()
        return parse_campaign(response.text, slug)

    async def get_course_index(self) -> Optional[list[dict]]:
        """Fetch the public bulk catalog, retaining fields needed for event discovery."""
        url = f"{self.base_url}/all_courses.json"
        fields = ("slug", "title", "start", "end", "home_wiki", "tracked_wikis", "facilitators")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(url)
                response.raise_for_status()
                courses = response.json()["all_courses"]
                if not isinstance(courses, list):
                    return None
                now = datetime.now(timezone.utc)
                return [
                    {field: row[field] for field in fields}
                    for row in courses
                    if datetime.fromisoformat(row["end"]) >= now
                ]
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                print(f"Error fetching course index: {e}")
                return None
        
    async def get_user_stats(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Fetch user stats from Outreach Dashboard.
        
        Args:
            username: Dashboard username
            
        Returns:
            User stats JSON or None on error
        """
        # User stats moved from a query parameter to a username path segment.
        # Encode reserved characters so usernames cannot alter the request URL.
        url = f"{self.base_url}/users/{quote(username, safe='')}/stats.json"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as e:
                print(f"Error fetching user stats for {username}: {e}")
                return None
                
    async def get_course_users(self, school: str, title_slug: str) -> Optional[Dict[str, Any]]:
        """
        Fetch course users/roster from Outreach Dashboard.
        
        Args:
            school: Course school slug
            title_slug: Course title slug
            
        Returns:
            Course users JSON or None on error
        """
        url = f"{self.base_url}/courses/{school}/{title_slug}/users.json"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as e:
                print(f"Error fetching course users for {school}/{title_slug}: {e}")
                return None
                
    async def get_course_details(self, school: str, title_slug: str) -> Optional[Dict[str, Any]]:
        """
        Fetch course details from Outreach Dashboard.
        
        Args:
            school: Course school slug
            title_slug: Course title slug
            
        Returns:
            Course details JSON or None on error
        """
        url = f"{self.base_url}/courses/{school}/{title_slug}/course.json"
        print(url)
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as e:
                print(f"Error fetching course details for {school}/{title_slug}: {e}")
                return None


# Global client instance
outreach_client = OutreachDashboardClient()
