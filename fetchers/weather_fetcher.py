import time
import requests
from datetime import datetime
import pytz

# Budapest coordinates
BUDAPEST_LAT = 47.4979
BUDAPEST_LON = 19.0402

# WMO Weather interpretation codes → human-readable
WMO_CODES = {
    0:  "Clear sky",
    1:  "Mainly clear",
    2:  "Partly cloudy",
    3:  "Overcast",
    45: "Foggy",
    48: "Icy fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with heavy hail",
}

def _to_f(c):
    return round(c * 9/5 + 32, 1) if c is not None else None


def _build_weather(condition, temp_max, temp_min, precip, wind, current_c=None, source=""):
    return {
        "condition":  condition,
        "temp_max_c": temp_max,
        "temp_min_c": temp_min,
        "temp_max_f": _to_f(temp_max),
        "temp_min_f": _to_f(temp_min),
        "current_c":  current_c,
        "current_f":  _to_f(current_c),
        "precip_mm":  precip,
        "wind_kmh":   wind,
        "source":     source,
        "summary": (
            f"{condition}. High {temp_max}°C ({_to_f(temp_max)}°F), "
            f"Low {temp_min}°C ({_to_f(temp_min)}°F). "
            f"Wind up to {wind} km/h. "
            f"Precipitation: {precip} mm."
        ),
    }


def _fetch_open_meteo():
    """Source A: Open-Meteo (primary)."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={BUDAPEST_LAT}&longitude={BUDAPEST_LON}"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,"
        "weathercode,windspeed_10m_max"
        "&current_weather=true"
        "&timezone=Europe%2FBudapest"
    )
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    daily = data.get("daily", {})
    current = data.get("current_weather", {})
    wmo_code = int(daily.get("weathercode", [0])[0] or 0)
    return _build_weather(
        WMO_CODES.get(wmo_code, "Variable conditions"),
        daily.get("temperature_2m_max", [None])[0],
        daily.get("temperature_2m_min", [None])[0],
        daily.get("precipitation_sum", [None])[0],
        daily.get("windspeed_10m_max", [None])[0],
        current.get("temperature"),
        source="Open-Meteo",
    )


def _fetch_wttr():
    """Source B: wttr.in (free fallback, no API key)."""
    resp = requests.get(
        "https://wttr.in/Budapest?format=j1",
        timeout=20,
        headers={"User-Agent": "curl/8.0"},
    )
    resp.raise_for_status()
    data = resp.json()
    today = data["weather"][0]
    hourly = today.get("hourly", [])
    precip = round(sum(float(h.get("precipMM", 0)) for h in hourly), 1)
    wind = max((float(h.get("windspeedKmph", 0)) for h in hourly), default=None)
    # Use the midday description (index 4 = 12:00) as representative condition
    mid = hourly[4] if len(hourly) > 4 else (hourly[0] if hourly else {})
    condition = mid.get("weatherDesc", [{}])[0].get("value", "Variable conditions").strip()
    current_c = float(data["current_condition"][0]["temp_C"])
    return _build_weather(
        condition,
        float(today["maxtempC"]),
        float(today["mintempC"]),
        precip,
        wind,
        current_c,
        source="wttr.in",
    )


def get_budapest_weather():
    """
    Fetch today's Budapest weather.
    Open-Meteo (3 attempts) → wttr.in (2 attempts) → unavailable.
    """
    sources = [("Open-Meteo", _fetch_open_meteo, 3), ("wttr.in", _fetch_wttr, 2)]

    for name, fetcher, attempts in sources:
        for attempt in range(1, attempts + 1):
            try:
                print(f"🌤️  Fetching Budapest weather from {name} (attempt {attempt}/{attempts})...")
                weather_info = fetcher()
                print(f"  ✔️ Weather ({name}): {weather_info['summary']}")
                return weather_info
            except Exception as e:
                print(f"  ⚠️ {name} failed: {e}")
                if attempt < attempts:
                    time.sleep(5 * attempt)

    print("  ❌ All weather sources failed.")
    return {
        "condition":   "Data unavailable",
        "temp_max_c":  None,
        "temp_min_c":  None,
        "temp_max_f":  None,
        "temp_min_f":  None,
        "current_c":   None,
        "current_f":   None,
        "precip_mm":   None,
        "wind_kmh":    None,
        "source":      None,
        "summary":     "WEATHER_UNAVAILABLE",
    }


if __name__ == "__main__":
    w = get_budapest_weather()
    for k, v in w.items():
        print(f"  {k}: {v}")
