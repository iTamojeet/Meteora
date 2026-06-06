import os
from datetime import datetime

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("WEATHER_API_KEY", "").strip()


def get_api_message(response):
    try:
        return response.json().get("message", response.text)
    except ValueError:
        return response.text


def get_aqi_label(aqi):
    labels = {
        1: "Good",
        2: "Fair",
        3: "Moderate",
        4: "Poor",
        5: "Very Poor",
    }
    return labels.get(aqi, "Unknown")


def get_aqi_components(lat, lon):
    aqi_url = "https://api.openweathermap.org/data/2.5/air_pollution"

    try:
        response = requests.get(
            aqi_url,
            params={
                "lat": lat,
                "lon": lon,
                "appid": API_KEY,
            },
            timeout=10,
        )
    except requests.RequestException:
        return None, None

    if response.status_code != 200:
        return None, None

    aqi_data = response.json()
    item = aqi_data["list"][0]
    return item["main"]["aqi"], item.get("components", {})


def get_forecast(city):
    if not city:
        return [], "Please enter a city name."

    if not API_KEY:
        return [], "WEATHER_API_KEY is missing in your .env file."

    forecast_url = "https://api.openweathermap.org/data/2.5/forecast"

    try:
        response = requests.get(
            forecast_url,
            params={
                "q": city.strip(),
                "appid": API_KEY,
                "units": "metric",
            },
            timeout=10,
        )
    except requests.RequestException as error:
        return [], f"Could not contact OpenWeather: {error}"

    if response.status_code != 200:
        message = get_api_message(response)
        return [], f"OpenWeather error {response.status_code}: {message}"

    data = response.json()
    forecast = []

    for item in data.get("list", []):
        forecast.append(
            {
                "time": item["dt_txt"],
                "temperature": item["main"]["temp"],
                "feels_like": item["main"]["feels_like"],
                "humidity": item["main"]["humidity"],
                "pressure": item["main"]["pressure"],
                "wind_speed": item["wind"]["speed"],
                "description": item["weather"][0]["description"],
                "rain_probability": round(item.get("pop", 0) * 100),
            }
        )

    return forecast, None


def format_timestamp(timestamp, timezone_offset):
    local_time = datetime.utcfromtimestamp(timestamp + timezone_offset)
    return local_time.strftime("%H:%M")


def get_weather(city):
    if not city:
        return None, "Please enter a city name."

    if not API_KEY:
        return None, "WEATHER_API_KEY is missing in your .env file."

    weather_url = "https://api.openweathermap.org/data/2.5/weather"

    try:
        response = requests.get(
            weather_url,
            params={
                "q": city.strip(),
                "appid": API_KEY,
                "units": "metric",
            },
            timeout=10,
        )
    except requests.RequestException as error:
        return None, f"Could not contact OpenWeather: {error}"

    if response.status_code != 200:
        message = get_api_message(response)
        return None, f"OpenWeather error {response.status_code}: {message}"

    weather_data = response.json()
    lat = weather_data["coord"]["lat"]
    lon = weather_data["coord"]["lon"]

    aqi, aqi_components = get_aqi_components(lat, lon)
    timezone_offset = weather_data.get("timezone", 0)

    return {
        "city": weather_data["name"],
        "country": weather_data["sys"].get("country", ""),
        "temperature": weather_data["main"]["temp"],
        "feels_like": weather_data["main"]["feels_like"],
        "temp_min": weather_data["main"]["temp_min"],
        "temp_max": weather_data["main"]["temp_max"],
        "humidity": weather_data["main"]["humidity"],
        "pressure": weather_data["main"]["pressure"],
        "description": weather_data["weather"][0]["description"],
        "icon": weather_data["weather"][0]["icon"],
        "wind_speed": weather_data["wind"].get("speed", 0),
        "wind_degree": weather_data["wind"].get("deg"),
        "clouds": weather_data["clouds"].get("all"),
        "visibility": weather_data.get("visibility"),
        "sunrise": format_timestamp(weather_data["sys"]["sunrise"], timezone_offset),
        "sunset": format_timestamp(weather_data["sys"]["sunset"], timezone_offset),
        "coordinates": {
            "lat": lat,
            "lon": lon,
        },
        "aqi": aqi,
        "aqi_components": aqi_components,
        "raw": weather_data,
    }, None
