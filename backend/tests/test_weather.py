import json
import pytest
from unittest.mock import patch, MagicMock

from tools.weather import (
    extract_location,
    get_weather,
    get_weather_forecast,
    get_weather_for_question,
    resolve_weather_location,
)


class TestExtractLocation:
    def test_extracts_city_from_query(self):
        assert extract_location("What's the weather in Kochi?") == "Kochi"
        assert extract_location("Weather in Kochi") == "Kochi"

    def test_returns_none_for_no_location(self):
        assert extract_location("Current weather") is None
        assert extract_location("What's the weather today?") is None

    def test_uses_default_city_when_missing(self):
        assert resolve_weather_location("What's the weather today?") == "Kochi"


class TestGetWeather:
    @patch("tools.weather.requests.get")
    def test_successful_weather_response(self, mock_get):
        mock_get.return_value = MagicMock(
            json=lambda: {
                "location": {"name": "Kochi"},
                "current": {
                    "temp_c": 30.0,
                    "condition": {"text": "Partly cloudy"},
                    "humidity": 70,
                    "wind_kph": 12.0,
                    "precip_mm": 0.0,
                },
            }
        )

        result = get_weather("Kochi")

        assert result["city"] == "Kochi"
        assert result["temperature"] == 30.0
        assert result["condition"] == "Partly cloudy"

    @patch("tools.weather.requests.get")
    def test_api_error_response(self, mock_get):
        mock_get.return_value = MagicMock(
            json=lambda: {"error": {"message": "Invalid API key"}}
        )

        result = get_weather("Kochi")
        assert result["error"] == "Invalid API key"

    @patch("tools.weather.requests.get")
    def test_network_exception_returns_error(self, mock_get):
        mock_get.side_effect = Exception("network down")

        result = get_weather("Kochi")
        assert result["error"] == "Unable to fetch weather"


class TestWeatherForecast:
    @patch("tools.weather.requests.get")
    def test_forecast_for_tomorrow_question(self, mock_get):
        mock_get.return_value = MagicMock(
            json=lambda: {
                "location": {"name": "Kochi"},
                "current": {
                    "temp_c": 28.0,
                    "condition": {"text": "Cloudy"},
                },
                "forecast": {
                    "forecastday": [
                        {
                            "date": "2026-06-09",
                            "day": {
                                "maxtemp_c": 30.0,
                                "mintemp_c": 24.0,
                                "condition": {"text": "Light rain"},
                                "daily_chance_of_rain": 10,
                                "totalprecip_mm": 0.0,
                            },
                        },
                        {
                            "date": "2026-06-10",
                            "day": {
                                "maxtemp_c": 29.0,
                                "mintemp_c": 23.0,
                                "condition": {"text": "Moderate rain"},
                                "daily_chance_of_rain": 80,
                                "totalprecip_mm": 8.5,
                            },
                        },
                    ]
                },
            }
        )

        result = get_weather_for_question("Will it rain tomorrow in Kochi?")

        assert result["type"] == "forecast"
        assert result["city"] == "Kochi"
        assert len(result["forecast"]) == 2
        assert result["forecast"][1]["chance_of_rain"] == 80


class TestWeatherRouting:
    @patch("services.langgraph_service.generate_tool_response")
    @patch("services.langgraph_service.get_weather_for_question")
    def test_langgraph_routes_weather_intent_to_tool(self, mock_weather, mock_response):
        from services.langgraph_service import graph

        mock_weather.return_value = {
            "type": "current",
            "city": "Kochi",
            "temperature": 30.0,
            "condition": "Sunny",
            "humidity": 65,
            "wind_speed": 10.0,
            "precipitation_mm": 0.0,
        }
        mock_response.return_value = "It is 30°C and sunny in Kochi."

        result = graph.invoke(
            {
                "question": "What's the weather today?",
                "user_id": "test_user",
                "history": [],
                "route": "",
                "answer": "",
            }
        )

        assert result["route"] == "weather"
        mock_weather.assert_called_once_with("What's the weather today?")
        mock_response.assert_called_once()

    def test_weather_intent_detection(self):
        from services.intent_service import detect_intent

        assert detect_intent("What's the weather today?") == "weather"
        assert detect_intent("Weather in Kochi") == "weather"
        assert detect_intent("Will it rain tomorrow?") == "weather"
        assert detect_intent("Current weather") == "weather"
        assert detect_intent("Weather forecast") == "weather"
