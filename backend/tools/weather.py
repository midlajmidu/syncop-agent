import re

import requests

from config import settings

FORECAST_QUERY_RE = re.compile(
    r"\b(tomorrow|forecast|will it rain|going to rain|next week|later today)\b",
    re.I,
)


def extract_location(question: str) -> str | None:
    """Extract a city/location from a weather-related question."""
    if not question:
        return None

    patterns = [
        r"\b(?:in|for|at)\s+([A-Za-z][A-Za-z\s.-]{1,40})",
        r"\bweather(?:\s+in)?\s+([A-Za-z][A-Za-z\s.-]{1,40})",
        r"\b(?:rain|forecast|temperature|climate)\s+(?:in|for|at)\s+([A-Za-z][A-Za-z\s.-]{1,40})",
    ]

    stop_words = {
        "today", "tomorrow", "now", "currently", "please", "the", "this",
        "week", "forecast", "weather", "rain", "like", "going", "to",
    }

    for pattern in patterns:
        match = re.search(pattern, question, re.I)
        if not match:
            continue

        location = match.group(1).strip(" .,!?:;")
        location = re.sub(
            r"\b(today|tomorrow|now|currently|please|forecast|weather|rain)\b",
            "",
            location,
            flags=re.I,
        ).strip(" ,.")

        if not location:
            continue

        words = [word for word in location.split() if word.lower() not in stop_words]
        if words:
            return " ".join(words)

    return None


def resolve_weather_location(question: str) -> str:
    """Return extracted city or configured default."""
    return extract_location(question) or settings.WEATHER_DEFAULT_CITY


def get_weather(city: str) -> dict:
    try:
        api_key = settings.WEATHER_API_KEY
        weather_url = "https://api.weatherapi.com/v1/current.json"

        weather_response = requests.get(
            weather_url,
            params={
                "key": api_key,
                "q": city,
                "aqi": "no",
            },
            timeout=10,
        )

        weather_data = weather_response.json()

        if "error" in weather_data:
            return {"error": weather_data["error"]["message"]}

        current = weather_data["current"]
        return {
            "type": "current",
            "city": weather_data["location"]["name"],
            "temperature": current["temp_c"],
            "condition": current["condition"]["text"],
            "humidity": current["humidity"],
            "wind_speed": current["wind_kph"],
            "precipitation_mm": current.get("precip_mm", 0),
        }

    except Exception as e:
        print("WEATHER ERROR:", e)
        return {"error": "Unable to fetch weather"}


def get_weather_forecast(city: str, days: int = 3) -> dict:
    try:
        api_key = settings.WEATHER_API_KEY
        forecast_url = "https://api.weatherapi.com/v1/forecast.json"

        forecast_response = requests.get(
            forecast_url,
            params={
                "key": api_key,
                "q": city,
                "days": days,
                "aqi": "no",
                "alerts": "no",
            },
            timeout=10,
        )

        forecast_data = forecast_response.json()

        if "error" in forecast_data:
            return {"error": forecast_data["error"]["message"]}

        location_name = forecast_data["location"]["name"]
        current = forecast_data["current"]
        forecast_days = []

        for day in forecast_data["forecast"]["forecastday"]:
            day_info = day["day"]
            forecast_days.append(
                {
                    "date": day["date"],
                    "max_temp_c": day_info["maxtemp_c"],
                    "min_temp_c": day_info["mintemp_c"],
                    "condition": day_info["condition"]["text"],
                    "chance_of_rain": day_info.get("daily_chance_of_rain", 0),
                    "total_precip_mm": day_info.get("totalprecip_mm", 0),
                }
            )

        return {
            "type": "forecast",
            "city": location_name,
            "current_temperature": current["temp_c"],
            "current_condition": current["condition"]["text"],
            "forecast": forecast_days,
        }

    except Exception as e:
        print("WEATHER FORECAST ERROR:", e)
        return {"error": "Unable to fetch weather forecast"}


def get_weather_for_question(question: str) -> dict:
    """Fetch current weather or forecast based on the question."""
    city = resolve_weather_location(question)
    if FORECAST_QUERY_RE.search(question):
        return get_weather_forecast(city)
    return get_weather(city)
