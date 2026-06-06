import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()

genai.configure(
    api_key=os.getenv("GEMINI_API_KEY")
)

model = genai.GenerativeModel(
    "gemini-2.5-flash"
)


def generate_report(data):

    prompt = f"""
    Create an energetic but practical weather report for engineering students.

    Include:
    1. Weather Summary
    2. Health and commute advice
    3. Engineering project idea using this weather data
    4. One sensor or IoT idea

    City: {data['city']}
    Temperature: {data['temperature']} °C
    Feels Like: {data['feels_like']} °C
    Humidity: {data['humidity']} %
    Wind Speed: {data['wind_speed']} m/s
    Pressure: {data['pressure']} hPa
    Weather: {data['description']}
    AQI: {data['aqi']}

    Keep response under 150 words.
    """

    response = model.generate_content(prompt)

    return response.text
