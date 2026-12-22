"""WeatherAPI.com client for fetching live current conditions and 3-day forecasts."""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

WEATHER_API_URL = "https://api.weatherapi.com/v1/forecast.json"

_LOCATION_PATTERNS = [
    re.compile(
        r"\b(?:weather|forecast|temperature|temp|rain|humidity|wind|climate)\s+(?:in|for|at|of)\s+([A-Za-z0-9\s,.-]{2,50})",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*([A-Za-z][A-Za-z\s,.-]{1,40})\s+(?:weather|forecast)\s*[?.!]*\s*$",
        re.IGNORECASE,
    ),
]


def extract_weather_location(user_text: str, is_weather_mode: bool = False) -> str | None:
    """Extract a city/location name from a user weather query."""
    cleaned = user_text.strip()
    for pattern in _LOCATION_PATTERNS:
        match = pattern.search(cleaned)
        if match:
            return match.group(1).strip(" ?.,!")

    if is_weather_mode and len(cleaned) <= 45 and re.fullmatch(r"[A-Za-z][A-Za-z\s,.-]+", cleaned):
        return cleaned.strip(" ?.,!")
    return None


def fetch_weather_summary(location: str, api_key: str) -> str | None:
    """Fetch live weather and 3-day forecast from WeatherAPI.com as formatted text."""
    if not location or not api_key:
        return None

    query = urllib.parse.urlencode(
        {"key": api_key, "q": location, "days": 3, "aqi": "no", "alerts": "no"}
    )
    req = urllib.request.Request(
        f"{WEATHER_API_URL}?{query}",
        headers={"User-Agent": "sparkai-weather/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError, TimeoutError):
        return None

    loc = data.get("location", {})
    cur = data.get("current", {})
    days = data.get("forecast", {}).get("forecastday", [])

    lines = [
        f"Location: {loc.get('name', location)}, {loc.get('region', '')}, {loc.get('country', '')}".strip(", "),
        f"Local Time: {loc.get('localtime', 'N/A')}",
        (
            f"Current: {cur.get('condition', {}).get('text', 'N/A')}, "
            f"{cur.get('temp_c', 'N/A')}°C ({cur.get('temp_f', 'N/A')}°F), "
            f"Feels like {cur.get('feelslike_c', 'N/A')}°C, "
            f"Humidity {cur.get('humidity', 'N/A')}%, "
            f"Wind {cur.get('wind_kph', 'N/A')} kph {cur.get('wind_dir', '')}"
        ).strip(),
    ]

    for day in days:
        d = day.get("day", {})
        lines.append(
            f"Forecast {day.get('date', '')}: {d.get('condition', {}).get('text', 'N/A')}, "
            f"Min {d.get('mintemp_c', 'N/A')}°C / Max {d.get('maxtemp_c', 'N/A')}°C, "
            f"Rain chance {d.get('daily_chance_of_rain', 'N/A')}%"
        )

    return "\n".join(lines)
