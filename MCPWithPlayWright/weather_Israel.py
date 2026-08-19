import asyncio
import re
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from playwright.async_api import async_playwright, Browser, Page

mcp = FastMCP("weather-Israel")

FORECAST_URL = "https://www.weather2day.co.il/forecast"

browser_instance: Browser = None
page_instance: Page = None
playwright_instance = None


async def get_page() -> Page:
    global browser_instance, page_instance, playwright_instance
    if playwright_instance is None:
        playwright_instance = await async_playwright().start()
        browser_instance = await playwright_instance.chromium.launch(headless=False)
        page_instance = await browser_instance.new_page()
    return page_instance


async def get_search_input(page: Page):
    # סגירת באנר עוגיות אם מופיע כדי למנוע חסימת פוקוס/קליקים
    cookie_accept = page.get_by_role("button", name="מקובל")
    if await cookie_accept.count() > 0:
        try:
            await cookie_accept.first.click(timeout=1000)
        except Exception:
            pass

    # ניסיון לחשוף אזור חיפוש אפשרי אם קיימת עטיפה שמנהלת תצוגה/פוקוס
    search_wrapper_candidates = [
        "#search_box",
        "#search",
        ".search",
    ]
    for selector in search_wrapper_candidates:
        wrapper = page.locator(selector).first
        if await wrapper.count() > 0:
            try:
                await wrapper.click(force=True, timeout=1000)
            except Exception:
                pass
            break

    # בחירת שדה חיפוש נראה לעין לפני fallback לאלמנט מחובר
    visible_input_candidates = [
        "#city_search_forecast:visible",
        "#city_search:visible",
        "input[placeholder*='מזג האוויר']:visible",
        "input[type='search']:visible",
    ]
    for selector in visible_input_candidates:
        candidate = page.locator(selector).first
        if await candidate.count() > 0:
            return candidate

    attached_input_candidates = [
        "#city_search_forecast",
        "#city_search",
        "input[placeholder*='מזג האוויר']",
        "input[type='search']",
    ]
    for selector in attached_input_candidates:
        candidate = page.locator(selector).first
        if await candidate.count() > 0:
            await candidate.wait_for(state="attached", timeout=10000)
            return candidate

    return None


@mcp.tool()
async def open_weather_forecast_israel() -> str:
    """
    Step 1: Opens the Israeli weather forecast website.
    """
    try:
        page = await get_page()
        await page.goto(FORECAST_URL, wait_until="domcontentloaded")
        return "Website opened successfully. Proceed to call enter_weather_forecast_city_israel."
    except Exception as e:
        return f"Error opening website: {str(e)}"


@mcp.tool()
async def enter_weather_forecast_city_israel(
    city_name: str = Field(
        description="City name must be provided in Hebrew only (for example: 'ירושלים', 'תל אביב'). If the user gives English input, translate it to Hebrew before calling this tool (example: 'Jerusalem' -> 'ירושלים')."
    )
) -> str:
    """
    Step 2: Opens the search field, focuses it, clears previous content, and types the city name.
    """
    try:
        page = await get_page()

        search_input = await get_search_input(page)

        if search_input is None:
            return "Error entering city: Search input not found on page."

        await search_input.focus()

        # ניקוי מלא של תוכן קיים
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")

        # הקלדה הדרגתית שמפעילה אירועי מקלדת/Autocomplete
        await page.keyboard.type(city_name, delay=120)

        await asyncio.sleep(1)
        return f"Typed '{city_name}' into search input. Proceed to call select_weather_forecast_city_israel."
    except Exception as e:
        return f"Error entering city: {str(e)}"


@mcp.tool()
async def select_weather_forecast_city_israel() -> str:
    """
    Step 3: Selects the first city suggestion, or falls back to Enter.
    """
    try:
        page = await get_page()

        search_input = await get_search_input(page)
        input_id = None
        if search_input is not None:
            input_id = await search_input.get_attribute("id")

        suggestion_locators = []

        if input_id:
            suggestion_locators.append(page.locator(f"#{input_id}autocomplete-list > div:visible"))

        suggestion_locators.extend(
            [
                page.locator(".autocomplete-items > div:visible"),
                page.locator(".autocomplete-suggestion:visible"),
                page.locator("[role='option']:visible"),
            ]
        )

        clicked = False
        for suggestions in suggestion_locators:
            if await suggestions.count() == 0:
                continue

            try:
                await suggestions.first.wait_for(state="visible", timeout=2000)
                await suggestions.first.click(force=True)
                clicked = True
                break
            except Exception:
                # ננסה לוקייטור הבא לפני fallback ל-Enter
                continue

        if not clicked:
            await page.keyboard.press("Enter")

        await asyncio.sleep(3)
        return "City selected successfully. Forecast page should now be displayed in the browser."
    except Exception as e:
        return f"Error selecting city: {str(e)}"


def clean_page_text(text: str) -> str:
    """Normalize page text so the host can pass a compact, readable context to the LLM."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]

    cleaned_lines: list[str] = []
    previous_line = None
    for line in lines:
        if line != previous_line:
            cleaned_lines.append(line)
        previous_line = line

    return "\n".join(cleaned_lines)


@mcp.tool()
async def extract_weather_forecast_page_content_israel() -> str:
    """
    Step 4: Extracts the visible forecast page content and returns cleaned text for the LLM.
    """
    try:
        page = await get_page()
        await page.wait_for_load_state("networkidle")

        content_locators = [
            page.locator("main"),
            page.locator("[role='main']"),
            page.locator("body"),
        ]

        raw_text = ""
        for locator in content_locators:
            if await locator.count() == 0:
                continue

            try:
                raw_text = await locator.first.inner_text(timeout=5000)
                if raw_text.strip():
                    break
            except Exception:
                continue

        if not raw_text.strip():
            return "Error extracting page content: No readable content found on the forecast page."

        cleaned_text = clean_page_text(raw_text)

        if not cleaned_text:
            return "Error extracting page content: Page content was empty after cleaning."

        return cleaned_text
    except Exception as e:
        return f"Error extracting page content: {str(e)}"


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()