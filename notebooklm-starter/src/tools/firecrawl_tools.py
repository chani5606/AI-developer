import os
from typing import List, Dict, Any
from firecrawl import FirecrawlApp
from langchain_core.tools import tool

# אתחול הלקוח של Firecrawl
def get_firecrawl_app() -> FirecrawlApp:
    api_key = os.getenv("FIRECRAWL_API_KEY")
    if not api_key:
        raise ValueError("FIRECRAWL_API_KEY is not set in environment variables.")
    return FirecrawlApp(api_key=api_key)


@tool
def firecrawl_search(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    מבצע חיפוש באינטרנט באמצעות Firecrawl ומחזיר רשימה של תוצאות כולל כותרת, קישור ותקציר התוכן.
    """
    app = get_firecrawl_app()
    search_result = app.search(query, params={"limit": limit})
    return search_result.get("data", [])


@tool
def firecrawl_scrape(url: str) -> Dict[str, Any]:
    """
    מחלץ תוכן מלא של דף אינטרנט בודד בפורמט Markdown.
    """
    app = get_firecrawl_app()
    scrape_result = app.scrape_url(url, params={"formats": ["markdown"]})
    return scrape_result


@tool
def firecrawl_crawl(url: str, limit: int = 10) -> Dict[str, Any]:
    """
    סורק אתר אינטרנט החל מכתובת מסוימת ומחלץ תוכן ממספר דפים פנימיים.
    """
    app = get_firecrawl_app()
    crawl_result = app.crawl_url(
        url, 
        params={
            "limit": limit,
            "scrapeOptions": {"formats": ["markdown"]}
        }
    )
    return crawl_result