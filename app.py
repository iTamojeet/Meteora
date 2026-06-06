import math
import os
from pathlib import Path

RUNTIME_CACHE = Path(__file__).parent / ".runtime-cache"
RUNTIME_CACHE.mkdir(exist_ok=True)

os.environ.setdefault(
    "MPLCONFIGDIR",
    str(RUNTIME_CACHE / "matplotlib"),
)
os.environ.setdefault("XDG_CACHE_HOME", str(RUNTIME_CACHE))
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from gemini_helper import generate_report
from weather import get_aqi_label
from weather import get_forecast
from weather import get_weather

st.set_page_config(
    page_title="AI Weather Assistant",
    page_icon="🌦",
    layout="wide",
)

CHART_BG = "#0b1118"
PANEL_BG = "#111827"
TEXT = "#e5e7eb"
MUTED = "#9ca3af"
CYAN = "#38bdf8"
TEAL = "#2dd4bf"
AMBER = "#f59e0b"
ROSE = "#fb7185"
VIOLET = "#a78bfa"


def inject_styles():
    st.markdown(
        """
        <style>
        .main .block-container {
            max-width: 1180px;
            padding-top: 2.25rem;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.8rem;
        }
        .signal {
            border-left: 4px solid #38bdf8;
            padding: 0.85rem 1rem;
            background: rgba(56, 189, 248, 0.08);
            border-radius: 6px;
        }
        .small-muted {
            color: #9ca3af;
            font-size: 0.92rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_axis(ax, title, ylabel=None):
    ax.set_title(title, color=TEXT, fontsize=13, fontweight="bold", pad=12)
    ax.set_facecolor(PANEL_BG)
    ax.figure.patch.set_facecolor(CHART_BG)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(True, color="#263244", linewidth=0.8, alpha=0.75)

    for spine in ax.spines.values():
        spine.set_color("#334155")

    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED)


def render_pyplot(fig):
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)


def rain_color(value):
    if value >= 70:
        return ROSE
    if value >= 35:
        return AMBER
    return CYAN


def dew_point_celsius(temperature, humidity):
    a = 17.27
    b = 237.7
    alpha = ((a * temperature) / (b + temperature)) + math.log(humidity / 100)
    return (b * alpha) / (a - alpha)


def comfort_score(weather):
    temp = weather["temperature"]
    humidity = weather["humidity"]
    wind = weather["wind_speed"]
    aqi = weather["aqi"] or 3

    temp_penalty = min(abs(temp - 22) * 3.2, 35)
    humidity_penalty = min(abs(humidity - 50) * 0.45, 22)
    wind_bonus = min(wind * 1.8, 10)
    aqi_penalty = (aqi - 1) * 8

    score = 100 - temp_penalty - humidity_penalty - aqi_penalty + wind_bonus
    return max(0, min(100, round(score)))


def engineering_signal(score):
    if score >= 80:
        return "Excellent outdoor lab day"
    if score >= 60:
        return "Comfortable with minor constraints"
    if score >= 40:
        return "Usable, but design around comfort"
    return "Challenging conditions"


def format_visibility(meters):
    if meters is None:
        return "Unknown"
    return f"{meters / 1000:.1f} km"


def weather_icon_url(icon):
    return f"https://openweathermap.org/img/wn/{icon}@4x.png"


def summarize_forecast(forecast):
    if not forecast:
        return {}

    temps = [item["temperature"] for item in forecast]
    rain = [item["rain_probability"] for item in forecast]
    wind = [item["wind_speed"] for item in forecast]

    return {
        "max_temp": max(temps),
        "min_temp": min(temps),
        "rain_peak": max(rain),
        "wind_peak": max(wind),
    }


def forecast_frame(forecast):
    frame = pd.DataFrame(forecast)
    frame["time"] = pd.to_datetime(frame["time"])
    return frame


def plot_temperature_forecast(frame):
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.plot(
        frame["time"],
        frame["temperature"],
        color=CYAN,
        linewidth=2.6,
        marker="o",
        markersize=4,
        label="Temperature",
    )
    ax.plot(
        frame["time"],
        frame["feels_like"],
        color=VIOLET,
        linewidth=2,
        linestyle="--",
        label="Feels like",
    )
    ax.fill_between(
        frame["time"],
        frame["temperature"],
        frame["feels_like"],
        color=CYAN,
        alpha=0.14,
    )
    style_axis(ax, "Temperature Forecast", "°C")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H:%M"))
    ax.legend(facecolor=PANEL_BG, edgecolor="#334155", labelcolor=TEXT)
    fig.tight_layout()
    return fig


def plot_rain_and_wind(frame):
    fig, (rain_ax, wind_ax) = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    colors = [rain_color(value) for value in frame["rain_probability"]]

    rain_ax.bar(
        frame["time"],
        frame["rain_probability"],
        color=colors,
        width=0.08,
        alpha=0.88,
    )
    rain_ax.set_ylim(0, 100)
    style_axis(rain_ax, "Rain Probability", "%")

    wind_ax.plot(
        frame["time"],
        frame["wind_speed"],
        color=TEAL,
        linewidth=2.4,
        marker="s",
        markersize=4,
    )
    wind_ax.fill_between(
        frame["time"],
        frame["wind_speed"],
        color=TEAL,
        alpha=0.12,
    )
    style_axis(wind_ax, "Wind Speed", "m/s")
    wind_ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H:%M"))

    fig.tight_layout()
    return fig


def plot_aqi_components(component_frame):
    sorted_frame = component_frame.sort_values("value", ascending=True)
    colors = [CYAN, TEAL, VIOLET, AMBER, ROSE, "#f97316", "#22c55e", "#60a5fa"]

    fig, ax = plt.subplots(figsize=(10, 4.4))
    ax.barh(
        sorted_frame["pollutant"],
        sorted_frame["value"],
        color=colors[: len(sorted_frame)],
        alpha=0.9,
    )

    for index, value in enumerate(sorted_frame["value"]):
        ax.text(
            value,
            index,
            f" {value:.2f}",
            color=TEXT,
            va="center",
            fontsize=9,
        )

    style_axis(ax, "AQI Pollutant Components", "µg/m³")
    fig.tight_layout()
    return fig


def plot_comfort_comparison(compare_frame):
    sorted_frame = compare_frame.sort_values("comfort_score", ascending=True)

    fig, ax = plt.subplots(figsize=(10, 4.2))
    bars = ax.barh(
        sorted_frame["city"],
        sorted_frame["comfort_score"],
        color=[CYAN if value >= 70 else AMBER if value >= 45 else ROSE for value in sorted_frame["comfort_score"]],
        alpha=0.92,
    )
    ax.set_xlim(0, 100)

    for bar in bars:
        width = bar.get_width()
        ax.text(
            width + 1,
            bar.get_y() + bar.get_height() / 2,
            f"{width:.0f}",
            color=TEXT,
            va="center",
            fontsize=10,
        )

    style_axis(ax, "Comfort Score Comparison", "Score")
    fig.tight_layout()
    return fig


def fetch_city(city):
    weather, weather_error = get_weather(city)
    if weather_error:
        return None, [], weather_error

    forecast, forecast_error = get_forecast(city)
    return weather, forecast, forecast_error


def render_sidebar():
    st.sidebar.title("Demo Controls")
    st.session_state.show_debug = st.sidebar.toggle(
        "Show engineering debug data",
        value=st.session_state.get("show_debug", False),
    )
    st.session_state.use_ai = st.sidebar.toggle(
        "Generate Gemini insight",
        value=st.session_state.get("use_ai", True),
    )


def render_header():
    title_col, control_col = st.columns([1.4, 1])

    with title_col:
        st.title("🌦 AI Weather Engineering Lab")
        st.caption(
            "A weather assistant that turns live APIs into forecasts, comfort models, AQI signals, and AI recommendations."
        )

    with control_col:
        with st.form("city-form"):
            city = st.text_input(
                "City",
                key="city_input",
                placeholder="Try London, Kolkata, Tokyo, Berlin...",
            )
            submitted = st.form_submit_button("Analyze Weather")

        if submitted:
            st.session_state.run_search = True

    return st.session_state.get("city_input", "").strip()


def render_overview(weather, forecast):
    score = comfort_score(weather)
    dew_point = dew_point_celsius(weather["temperature"], weather["humidity"])
    forecast_summary = summarize_forecast(forecast)

    top_left, top_right = st.columns([1, 1.2])

    with top_left:
        city_label = f"{weather['city']}, {weather['country']}".strip(", ")
        st.subheader(city_label)
        icon_col, detail_col = st.columns([0.35, 0.65])
        with icon_col:
            st.image(weather_icon_url(weather["icon"]), width=132)
        with detail_col:
            st.metric("Temperature", f"{weather['temperature']:.1f} °C")
            st.write(f"Feels like {weather['feels_like']:.1f} °C")
            st.write(weather["description"].title())

    with top_right:
        st.markdown(
            f"""
            <div class="signal">
                <strong>{engineering_signal(score)}</strong><br>
                Comfort score: {score}/100. Dew point is {dew_point:.1f} °C, useful for humidity-aware design.
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")
        metric_cols = st.columns(4)
        metric_cols[0].metric("Humidity", f"{weather['humidity']} %")
        metric_cols[1].metric("Wind", f"{weather['wind_speed']:.1f} m/s")
        metric_cols[2].metric("AQI", get_aqi_label(weather["aqi"]))
        metric_cols[3].metric("Pressure", f"{weather['pressure']} hPa")

    if forecast_summary:
        st.write("")
        forecast_cols = st.columns(4)
        forecast_cols[0].metric("5-day high", f"{forecast_summary['max_temp']:.1f} °C")
        forecast_cols[1].metric("5-day low", f"{forecast_summary['min_temp']:.1f} °C")
        forecast_cols[2].metric("Peak rain chance", f"{forecast_summary['rain_peak']} %")
        forecast_cols[3].metric("Peak wind", f"{forecast_summary['wind_peak']:.1f} m/s")


def render_forecast_tab(forecast):
    if not forecast:
        st.info("Forecast data was not available for this city.")
        return

    frame = forecast_frame(forecast)

    st.subheader("Forecast Explorer")
    render_pyplot(plot_temperature_forecast(frame))

    col1, col2 = st.columns(2)
    with col1:
        st.metric(
            "Average humidity",
            f"{frame['humidity'].mean():.0f} %",
        )
    with col2:
        st.metric(
            "Average pressure",
            f"{frame['pressure'].mean():.0f} hPa",
        )

    render_pyplot(plot_rain_and_wind(frame))

    st.dataframe(
        frame[
            [
                "time",
                "temperature",
                "feels_like",
                "humidity",
                "wind_speed",
                "rain_probability",
                "description",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )


def render_air_tab(weather):
    st.subheader("Air Quality and Environment")

    components = weather.get("aqi_components") or {}
    col1, col2, col3 = st.columns(3)
    col1.metric("AQI label", get_aqi_label(weather["aqi"]))
    col2.metric("Cloud cover", f"{weather['clouds']} %")
    col3.metric("Visibility", format_visibility(weather["visibility"]))

    if components:
        component_frame = pd.DataFrame(
            [{"pollutant": key.upper(), "value": value} for key, value in components.items()]
        )
        render_pyplot(plot_aqi_components(component_frame))
        st.dataframe(component_frame, use_container_width=True, hide_index=True)
    else:
        st.info("AQI component data was not available.")


def render_ai_tab(weather):
    st.subheader("Gemini Recommendations")

    if not st.session_state.use_ai:
        st.info("Gemini insight is turned off in the sidebar.")
        return

    with st.spinner("Generating engineering-aware recommendations..."):
        try:
            report = generate_report(weather)
            st.write(report)
        except Exception as error:
            st.error(f"Gemini could not generate a report: {error}")


def render_compare_tab(current_weather):
    st.subheader("Compare Cities")
    default_cities = f"{current_weather['city']}, Kolkata, Tokyo"
    compare_input = st.text_input(
        "Cities to compare",
        value=default_cities,
        help="Separate cities with commas.",
    )

    if st.button("Run Comparison"):
        cities = [city.strip() for city in compare_input.split(",") if city.strip()]
        rows = []

        for city in cities[:5]:
            weather, error = get_weather(city)
            if weather:
                rows.append(
                    {
                        "city": weather["city"],
                        "temperature": weather["temperature"],
                        "humidity": weather["humidity"],
                        "wind_speed": weather["wind_speed"],
                        "aqi": get_aqi_label(weather["aqi"]),
                        "comfort_score": comfort_score(weather),
                    }
                )
            elif error:
                st.warning(f"{city}: {error}")

        if rows:
            compare_frame = pd.DataFrame(rows)
            st.dataframe(compare_frame, use_container_width=True, hide_index=True)
            render_pyplot(plot_comfort_comparison(compare_frame))


def render_lab_tab(weather):
    st.subheader("Engineering Lab")
    score = comfort_score(weather)
    dew_point = dew_point_celsius(weather["temperature"], weather["humidity"])

    st.write("Derived calculations")
    calc_cols = st.columns(4)
    calc_cols[0].metric("Comfort score", f"{score}/100")
    calc_cols[1].metric("Dew point", f"{dew_point:.1f} °C")
    calc_cols[2].metric("Sunrise", weather["sunrise"])
    calc_cols[3].metric("Sunset", weather["sunset"])

    st.write("Build ideas for students")
    st.markdown(
        """
        - Add an IoT station and compare sensor readings with OpenWeather data.
        - Train a small model to predict comfort score from weather features.
        - Build alerts for rain, heat, poor AQI, or high wind.
        - Deploy this as a campus weather dashboard.
        """
    )

    if st.session_state.show_debug:
        st.write("Raw OpenWeather payload")
        st.json(weather["raw"])


def main():
    inject_styles()

    if "city_input" not in st.session_state:
        st.session_state.city_input = "London"
    if "run_search" not in st.session_state:
        st.session_state.run_search = False

    render_sidebar()
    city = render_header()

    if st.session_state.run_search:
        with st.spinner("Calling OpenWeather APIs..."):
            weather, forecast, error = fetch_city(city)

        if error and not weather:
            st.error(error)
            st.session_state.run_search = False
            return

        st.session_state.weather = weather
        st.session_state.forecast = forecast
        st.session_state.run_search = False

        if error:
            st.warning(error)

    weather = st.session_state.get("weather")
    forecast = st.session_state.get("forecast", [])

    if not weather:
        st.info("Enter a city and click Analyze Weather to start.")
        return

    render_overview(weather, forecast)

    tab_forecast, tab_air, tab_ai, tab_compare, tab_lab = st.tabs(
        ["Forecast", "Air Quality", "AI Insight", "Compare", "Build Lab"]
    )

    with tab_forecast:
        render_forecast_tab(forecast)
    with tab_air:
        render_air_tab(weather)
    with tab_ai:
        render_ai_tab(weather)
    with tab_compare:
        render_compare_tab(weather)
    with tab_lab:
        render_lab_tab(weather)


if __name__ == "__main__":
    main()
