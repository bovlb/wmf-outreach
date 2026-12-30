"""Extract the public program list, including past events, from the Dashboard."""
from html.parser import HTMLParser
from urllib.parse import unquote


class _CampaignPrograms(HTMLParser):
    """Read one event per Dashboard table row, ignoring repeated cell links."""

    def __init__(self):
        super().__init__()
        self.events: dict[str, str] = {}
        self.found_table = self.in_table = self.in_title = self.in_course_title = False
        self.title = ""
        self.slug = ""

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "table" and attributes.get("id") == "courses_table":
            self.found_table = self.in_table = True
        elif self.in_table and tag == "tr":
            link = attributes.get("data-link") or ""
            if link.startswith("/courses/"):
                self.slug = link.removeprefix("/courses/")
                self.events.setdefault(self.slug, "")
        elif self.slug and tag == "span" and "title" in (attributes.get("class") or "").split():
            self.in_course_title = True
            self.events[self.slug] = ""

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif self.in_course_title:
            self.events[self.slug] += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "span":
            self.in_course_title = False
        elif tag == "tr":
            self.slug = ""
            self.in_course_title = False
        elif tag == "table":
            self.in_table = False


def parse_campaign(html: str, slug: str) -> dict:
    page = _CampaignPrograms()
    page.feed(html)
    page.close()
    if not page.found_table:
        raise ValueError("Missing Dashboard programs table")
    return {
        "slug": slug,
        "title": page.title.partition(" — ")[0].strip().removesuffix(" Programs") or slug,
        "courses": [
            {"slug": path, "title": title.strip() or unquote(path).replace("_", " ")}
            for path, title in page.events.items()
        ],
    }
