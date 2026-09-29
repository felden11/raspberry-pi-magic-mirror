import requests

url = "https://api.open-meteo.com/v1/forecast"

params = {
    "latitude": 44.8755,
    "longitude": -91.9193,
    "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
    "temperature_unit": "fahrenheit",
    "wind_speed_unit": "mph"
}

response = requests.get(url, params=params)

print(response.json())
