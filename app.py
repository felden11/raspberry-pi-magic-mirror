from flask import Flask, jsonify, render_template
from datetime import datetime, timedelta
from dotenv import load_dotenv
from garminconnect import Garmin

import psutil
import subprocess
import socket
import time
import requests
import os
import json
import math


# --------------------------------------------------
# SETUP
# --------------------------------------------------

load_dotenv()

app = Flask(__name__)


# --------------------------------------------------
# STRAVA SETTINGS
# --------------------------------------------------

STRAVA_CLIENT_ID = os.getenv("STRAVA_CLIENT_ID")
STRAVA_CLIENT_SECRET = os.getenv("STRAVA_CLIENT_SECRET")
STRAVA_REFRESH_TOKEN = os.getenv("STRAVA_REFRESH_TOKEN")

TOKEN_FILE = "strava_tokens.json"

STRAVA_UPDATE_INTERVAL = 900

strava_cache = None
strava_last_update = 0


# --------------------------------------------------
# GARMIN SETTINGS
# --------------------------------------------------

GARMIN_TOKEN_DIRECTORY = os.path.expanduser(
    "~/.garminconnect"
)

GARMIN_UPDATE_INTERVAL = 900

garmin_cache = None
garmin_last_update = 0


# --------------------------------------------------
# WEATHER SETTINGS
# --------------------------------------------------

LATITUDE = 44.8755
LONGITUDE = -91.9193

WEATHER_UPDATE_INTERVAL = 600

weather_cache = None
weather_last_update = 0


# --------------------------------------------------
# NETWORK SETTINGS
# --------------------------------------------------

last_network_check = time.time()
last_network_data = psutil.net_io_counters()


# --------------------------------------------------
# MAIN PAGE
# --------------------------------------------------

@app.route("/v2")
def command_center_v2():
    return render_template("command_center_v2.html")


@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def format_duration(seconds):

    if not seconds:
        return "--"

    seconds = int(seconds)

    hours = seconds // 3600

    minutes = (
        seconds % 3600
    ) // 60

    remaining_seconds = (
        seconds % 60
    )

    if hours > 0:

        return (
            f"{hours}:"
            f"{minutes:02}:"
            f"{remaining_seconds:02}"
        )

    return (
        f"{minutes}:"
        f"{remaining_seconds:02}"
    )


def calculate_pace(
    moving_time,
    distance_meters
):

    if (
        not moving_time
        or not distance_meters
        or distance_meters <= 0
    ):

        return "--"

    miles = (
        distance_meters
        / 1609.344
    )

    pace_seconds = (
        moving_time
        / miles
    )

    minutes = int(
        pace_seconds // 60
    )

    seconds = int(
        round(
            pace_seconds % 60
        )
    )

    if seconds == 60:

        minutes += 1
        seconds = 0

    return (
        f"{minutes}:"
        f"{seconds:02}/mi"
    )


# --------------------------------------------------
# MOON PHASE
# --------------------------------------------------

def get_moon_phase():

    """
    Calculates an approximate moon phase
    from the current date.

    The lunar cycle is about 29.53058867 days.
    """

    now = datetime.now()

    known_new_moon = datetime(
        2000,
        1,
        6,
        18,
        14
    )

    lunar_cycle = 29.53058867

    days_since = (
        now - known_new_moon
    ).total_seconds() / 86400

    moon_age = (
        days_since
        % lunar_cycle
    )

    phase_fraction = (
        moon_age
        / lunar_cycle
    )

    illumination = (
        1
        - math.cos(
            2
            * math.pi
            * phase_fraction
        )
    ) / 2

    illumination_percent = round(
        illumination * 100
    )


    if phase_fraction < 0.0625:

        phase_name = "New Moon"
        phase_icon = "🌑"

    elif phase_fraction < 0.1875:

        phase_name = "Waxing Crescent"
        phase_icon = "🌒"

    elif phase_fraction < 0.3125:

        phase_name = "First Quarter"
        phase_icon = "🌓"

    elif phase_fraction < 0.4375:

        phase_name = "Waxing Gibbous"
        phase_icon = "🌔"

    elif phase_fraction < 0.5625:

        phase_name = "Full Moon"
        phase_icon = "🌕"

    elif phase_fraction < 0.6875:

        phase_name = "Waning Gibbous"
        phase_icon = "🌖"

    elif phase_fraction < 0.8125:

        phase_name = "Last Quarter"
        phase_icon = "🌗"

    elif phase_fraction < 0.9375:

        phase_name = "Waning Crescent"
        phase_icon = "🌘"

    else:

        phase_name = "New Moon"
        phase_icon = "🌑"


    return {

        "phase":
            phase_name,

        "icon":
            phase_icon,

        "illumination":
            illumination_percent,

        "age":
            round(
                moon_age,
                1
            )
    }


# --------------------------------------------------
# WEATHER CODE DESCRIPTION
# --------------------------------------------------

def weather_description(code):

    descriptions = {

        0:
            "Clear",

        1:
            "Mostly Clear",

        2:
            "Partly Cloudy",

        3:
            "Cloudy",

        45:
            "Fog",

        48:
            "Freezing Fog",

        51:
            "Light Drizzle",

        53:
            "Drizzle",

        55:
            "Heavy Drizzle",

        56:
            "Freezing Drizzle",

        57:
            "Heavy Freezing Drizzle",

        61:
            "Light Rain",

        63:
            "Rain",

        65:
            "Heavy Rain",

        66:
            "Freezing Rain",

        67:
            "Heavy Freezing Rain",

        71:
            "Light Snow",

        73:
            "Snow",

        75:
            "Heavy Snow",

        77:
            "Snow Grains",

        80:
            "Light Showers",

        81:
            "Showers",

        82:
            "Heavy Showers",

        85:
            "Snow Showers",

        86:
            "Heavy Snow Showers",

        95:
            "Thunderstorms",

        96:
            "Thunderstorms with Hail",

        99:
            "Severe Thunderstorms"
    }

    return descriptions.get(
        code,
        "Unknown"
    )


# --------------------------------------------------
# WEATHER ICON
# --------------------------------------------------

def weather_icon(code):

    if code == 0:

        return "☀️"

    if code in [1, 2]:

        return "🌤️"

    if code == 3:

        return "☁️"

    if code in [45, 48]:

        return "🌫️"

    if code in [
        51, 53, 55,
        56, 57,
        61, 63, 65,
        66, 67,
        80, 81, 82
    ]:

        return "🌧️"

    if code in [
        71, 73, 75,
        77, 85, 86
    ]:

        return "🌨️"

    if code in [
        95, 96, 99
    ]:

        return "⛈️"

    return "🌡️"


# --------------------------------------------------
# WEATHER
# --------------------------------------------------

def get_weather_data():

    global weather_cache
    global weather_last_update

    current_time = time.time()


    if (
        weather_cache is not None
        and
        current_time
        - weather_last_update
        < WEATHER_UPDATE_INTERVAL
    ):

        return weather_cache


    try:

        url = (
            "https://api.open-meteo.com/"
            "v1/forecast"
        )


        params = {

            "latitude":
                LATITUDE,

            "longitude":
                LONGITUDE,

            "current":
                (
                    "temperature_2m,"
                    "apparent_temperature,"
                    "relative_humidity_2m,"
                    "weather_code,"
                    "wind_speed_10m"
                ),

            "daily":
                (
                    "weather_code,"
                    "temperature_2m_max,"
                    "temperature_2m_min,"
                    "precipitation_probability_max,"
                    "wind_speed_10m_max,"
                    "sunrise,"
                    "sunset"
                ),

            "temperature_unit":
                "fahrenheit",

            "wind_speed_unit":
                "mph",

            "precipitation_unit":
                "inch",

            "timezone":
                "auto",

            "forecast_days":
                7
        }


        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()


        current = data.get(
            "current",
            {}
        )

        daily = data.get(
            "daily",
            {}
        )


        # ------------------------------
        # TODAY
        # ------------------------------

        today_high = "--"
        today_low = "--"
        today_precipitation = "--"
        today_wind_max = "--"
        sunrise = "--"
        sunset = "--"


        if daily.get(
            "temperature_2m_max"
        ):

            today_high = round(
                daily[
                    "temperature_2m_max"
                ][0]
            )


        if daily.get(
            "temperature_2m_min"
        ):

            today_low = round(
                daily[
                    "temperature_2m_min"
                ][0]
            )


        if daily.get(
            "precipitation_probability_max"
        ):

            today_precipitation = (
                daily[
                    "precipitation_probability_max"
                ][0]
            )


        if daily.get(
            "wind_speed_10m_max"
        ):

            today_wind_max = round(
                daily[
                    "wind_speed_10m_max"
                ][0]
            )


        if daily.get("sunrise"):

            sunrise_datetime = (
                datetime.fromisoformat(
                    daily["sunrise"][0]
                )
            )

            sunrise = (
                sunrise_datetime.strftime(
                    "%I:%M %p"
                ).lstrip("0")
            )


        if daily.get("sunset"):

            sunset_datetime = (
                datetime.fromisoformat(
                    daily["sunset"][0]
                )
            )

            sunset = (
                sunset_datetime.strftime(
                    "%I:%M %p"
                ).lstrip("0")
            )


        # ------------------------------
        # 7-DAY FORECAST
        # ------------------------------

        forecast = []


        dates = daily.get(
            "time",
            []
        )

        codes = daily.get(
            "weather_code",
            []
        )

        highs = daily.get(
            "temperature_2m_max",
            []
        )

        lows = daily.get(
            "temperature_2m_min",
            []
        )

        rain_chances = daily.get(
            "precipitation_probability_max",
            []
        )

        winds = daily.get(
            "wind_speed_10m_max",
            []
        )


        for index in range(
            min(
                len(dates),
                7
            )
        ):

            date_object = (
                datetime.strptime(
                    dates[index],
                    "%Y-%m-%d"
                )
            )


            code = (
                codes[index]
                if index < len(codes)
                else 0
            )


            forecast.append({

                "day":
                    date_object.strftime(
                        "%a"
                    ),

                "date":
                    date_object.strftime(
                        "%b %d"
                    ),

                "weather_code":
                    code,

                "description":
                    weather_description(
                        code
                    ),

                "icon":
                    weather_icon(
                        code
                    ),

                "high":
                    round(
                        highs[index]
                    )
                    if index < len(highs)
                    else "--",

                "low":
                    round(
                        lows[index]
                    )
                    if index < len(lows)
                    else "--",

                "precipitation":
                    rain_chances[index]
                    if index
                    < len(
                        rain_chances
                    )
                    else "--",

                "wind":
                    round(
                        winds[index]
                    )
                    if index < len(winds)
                    else "--"
            })


        moon = get_moon_phase()


        weather_cache = {

            "temperature":
                round(
                    current.get(
                        "temperature_2m",
                        0
                    )
                ),

            "feels_like":
                round(
                    current.get(
                        "apparent_temperature",
                        0
                    )
                ),

            "humidity":
                current.get(
                    "relative_humidity_2m",
                    "--"
                ),

            "description":
                weather_description(
                    current.get(
                        "weather_code",
                        0
                    )
                ),

            "weather_icon":
                weather_icon(
                    current.get(
                        "weather_code",
                        0
                    )
                ),

            "wind":
                round(
                    current.get(
                        "wind_speed_10m",
                        0
                    )
                ),

            "today_high":
                today_high,

            "today_low":
                today_low,

            "today_precipitation":
                today_precipitation,

            "today_wind_max":
                today_wind_max,

            "sunrise":
                sunrise,

            "sunset":
                sunset,

            "moon_phase":
                moon["phase"],

            "moon_icon":
                moon["icon"],

            "moon_illumination":
                moon[
                    "illumination"
                ],

            "moon_age":
                moon["age"],

            "forecast":
                forecast
        }


        weather_last_update = (
            current_time
        )


        print(
            "Weather forecast updated."
        )


        return weather_cache


    except Exception as error:

        print(
            "Weather error:",
            error
        )


        if weather_cache:

            return weather_cache


        return {

            "temperature":
                "--",

            "feels_like":
                "--",

            "humidity":
                "--",

            "description":
                "--",

            "weather_icon":
                "🌡️",

            "wind":
                "--",

            "today_high":
                "--",

            "today_low":
                "--",

            "today_precipitation":
                "--",

            "today_wind_max":
                "--",

            "sunrise":
                "--",

            "sunset":
                "--",

            "moon_phase":
                "--",

            "moon_icon":
                "🌑",

            "moon_illumination":
                "--",

            "moon_age":
                "--",

            "forecast":
                []
        }


# --------------------------------------------------
# STRAVA TOKEN FUNCTIONS
# --------------------------------------------------

def load_refresh_token():

    if os.path.exists(
        TOKEN_FILE
    ):

        try:

            with open(
                TOKEN_FILE,
                "r"
            ) as file:

                token_data = (
                    json.load(file)
                )

                token = (
                    token_data.get(
                        "refresh_token"
                    )
                )

                if token:

                    return token

        except Exception as error:

            print(
                "Token file error:",
                error
            )


    return STRAVA_REFRESH_TOKEN


def save_strava_tokens(
    token_data
):

    try:

        saved_data = {

            "refresh_token":
                token_data.get(
                    "refresh_token"
                ),

            "access_token":
                token_data.get(
                    "access_token"
                ),

            "expires_at":
                token_data.get(
                    "expires_at"
                )
        }


        with open(
            TOKEN_FILE,
            "w"
        ) as file:

            json.dump(
                saved_data,
                file
            )


        os.chmod(
            TOKEN_FILE,
            0o600
        )


    except Exception as error:

        print(
            "Could not save "
            "Strava tokens:",
            error
        )


def get_strava_access_token():

    refresh_token = (
        load_refresh_token()
    )


    response = requests.post(

        "https://www.strava.com/"
        "oauth/token",

        data={

            "client_id":
                STRAVA_CLIENT_ID,

            "client_secret":
                STRAVA_CLIENT_SECRET,

            "grant_type":
                "refresh_token",

            "refresh_token":
                refresh_token
        },

        timeout=10
    )


    response.raise_for_status()


    token_data = (
        response.json()
    )


    save_strava_tokens(
        token_data
    )


    return token_data[
        "access_token"
    ]


# --------------------------------------------------
# STRAVA DATA
# --------------------------------------------------

def get_strava_data():

    global strava_cache
    global strava_last_update


    current_time = time.time()


    if (
        strava_cache is not None
        and
        current_time
        - strava_last_update
        < STRAVA_UPDATE_INTERVAL
    ):

        return strava_cache


    try:

        access_token = (
            get_strava_access_token()
        )


        headers = {

            "Authorization":
                f"Bearer {access_token}"
        }


        response = requests.get(

            "https://www.strava.com/"
            "api/v3/athlete/"
            "activities",

            headers=headers,

            params={

                "per_page":
                    50,

                "page":
                    1
            },

            timeout=10
        )


        response.raise_for_status()


        activities = (
            response.json()
        )


        runs = [

            activity

            for activity
            in activities

            if activity.get(
                "sport_type"
            )
            in [

                "Run",
                "TrailRun",
                "VirtualRun"
            ]
        ]


        now = datetime.now()


        # FIXED VERSION:
        # properly finds Monday even
        # near the start of a month

        start_of_week = (

            now.replace(

                hour=0,
                minute=0,
                second=0,
                microsecond=0
            )

            - timedelta(
                days=now.weekday()
            )
        )


        weekly_miles = 0


        for run in runs:

            start_date = (
                run.get(
                    "start_date_local"
                )
            )


            if not start_date:

                continue


            run_datetime = (

                datetime.fromisoformat(

                    start_date.replace(
                        "Z",
                        "+00:00"
                    )
                )

                .replace(
                    tzinfo=None
                )
            )


            if (
                run_datetime
                >= start_of_week
            ):

                weekly_miles += (

                    run.get(
                        "distance",
                        0
                    )

                    / 1609.344
                )


        recent_runs = []


        for run in runs[:3]:

            distance_miles = (

                run.get(
                    "distance",
                    0
                )

                / 1609.344
            )


            moving_time = (
                run.get(
                    "moving_time",
                    0
                )
            )


            elevation_feet = (

                run.get(
                    "total_elevation_gain",
                    0
                )

                * 3.28084
            )


            run_date = "--"


            if run.get(
                "start_date_local"
            ):

                date_object = (

                    datetime.fromisoformat(

                        run[
                            "start_date_local"
                        ].replace(
                            "Z",
                            "+00:00"
                        )
                    )
                )


                run_date = (
                    date_object.strftime(
                        "%a, %b %d"
                    )
                )


            average_hr = (
                run.get(
                    "average_heartrate",
                    "--"
                )
            )


            if (
                average_hr
                != "--"
            ):

                average_hr = round(
                    average_hr
                )


            recent_runs.append({

                "name":
                    run.get(
                        "name",
                        "Run"
                    ),

                "date":
                    run_date,

                "distance":
                    round(
                        distance_miles,
                        2
                    ),

                "time":
                    format_duration(
                        moving_time
                    ),

                "pace":
                    calculate_pace(

                        moving_time,

                        run.get(
                            "distance",
                            0
                        )
                    ),

                "average_hr":
                    average_hr,

                "elevation":
                    round(
                        elevation_feet
                    )
            })


        if runs:

            latest = runs[0]


            latest_distance = (

                latest.get(
                    "distance",
                    0
                )

                / 1609.344
            )


            latest_elevation = (

                latest.get(
                    "total_elevation_gain",
                    0
                )

                * 3.28084
            )


            latest_hr = (
                latest.get(
                    "average_heartrate",
                    "--"
                )
            )


            if latest_hr != "--":

                latest_hr = round(
                    latest_hr
                )


            latest_date = "--"


            if latest.get(
                "start_date_local"
            ):

                latest_datetime = (

                    datetime.fromisoformat(

                        latest[
                            "start_date_local"
                        ].replace(
                            "Z",
                            "+00:00"
                        )
                    )
                )


                latest_date = (

                    latest_datetime.strftime(
                        "%a, %b %d"
                    )
                )


            strava_cache = {

                "latest_run_name":
                    latest.get(
                        "name",
                        "Run"
                    ),

                "latest_run_date":
                    latest_date,

                "latest_run_distance":
                    round(
                        latest_distance,
                        2
                    ),

                "latest_run_pace":
                    calculate_pace(

                        latest.get(
                            "moving_time",
                            0
                        ),

                        latest.get(
                            "distance",
                            0
                        )
                    ),

                "latest_run_hr":
                    latest_hr,

                "latest_run_elevation":
                    round(
                        latest_elevation
                    ),

                "weekly_miles":
                    round(
                        weekly_miles,
                        2
                    ),

                "recent_runs":
                    recent_runs
            }


        else:

            strava_cache = {

                "latest_run_name":
                    "--",

                "latest_run_date":
                    "--",

                "latest_run_distance":
                    "--",

                "latest_run_pace":
                    "--",

                "latest_run_hr":
                    "--",

                "latest_run_elevation":
                    "--",

                "weekly_miles":
                    "--",

                "recent_runs":
                    []
            }


        strava_last_update = (
            current_time
        )


        print(
            "Strava data updated."
        )


        return strava_cache


    except Exception as error:

        print(
            "Strava error:",
            error
        )


        if strava_cache:

            return strava_cache


        return {

            "latest_run_name":
                "--",

            "latest_run_date":
                "--",

            "latest_run_distance":
                "--",

            "latest_run_pace":
                "--",

            "latest_run_hr":
                "--",

            "latest_run_elevation":
                "--",

            "weekly_miles":
                "--",

            "recent_runs":
                []
        }


# --------------------------------------------------
# GARMIN DATA
# --------------------------------------------------

def get_garmin_data():

    global garmin_cache
    global garmin_last_update


    current_time = time.time()


    if (
        garmin_cache is not None
        and
        current_time
        - garmin_last_update
        < GARMIN_UPDATE_INTERVAL
    ):

        return garmin_cache


    try:

        garmin = Garmin()

        garmin.login(
            GARMIN_TOKEN_DIRECTORY
        )


        today = (
            datetime.now()
            .date()
            .isoformat()
        )


        # HEART RATE

        heart_rate_data = (

            garmin.get_heart_rates(
                today
            )
        )


        resting_hr = (

            heart_rate_data.get(
                "restingHeartRate",
                "--"
            )
        )


        # SLEEP

        sleep_data = (

            garmin.get_sleep_data(
                today
            )
        )


        daily_sleep = (

            sleep_data.get(
                "dailySleepDTO",
                {}
            )
        )


        sleep_seconds = (

            daily_sleep.get(
                "sleepTimeSeconds",
                0
            )

            or 0
        )


        sleep_hours = (
            sleep_seconds // 3600
        )


        sleep_minutes = (

            sleep_seconds
            % 3600
        ) // 60


        sleep_display = (

            f"{sleep_hours}h "
            f"{sleep_minutes}m"
        )


        sleep_score = (

            daily_sleep

            .get(
                "sleepScores",
                {}
            )

            .get(
                "overall",
                {}
            )

            .get(
                "value",
                "--"
            )
        )


        # HRV

        hrv_data = (

            garmin.get_hrv_data(
                today
            )
        )


        hrv = "--"


        if hrv_data:

            hrv = (

                hrv_data

                .get(
                    "hrvSummary",
                    {}
                )

                .get(
                    "lastNightAvg",
                    "--"
                )
            )


        # STRESS

        stress_data = (

            garmin.get_stress_data(
                today
            )
        )


        average_stress = (

            stress_data.get(
                "avgStressLevel",
                "--"
            )
        )


        # BODY BATTERY

        body_battery_data = (

            garmin.get_body_battery(
                today,
                today
            )
        )


        body_battery = "--"


        if body_battery_data:

            latest_day = (
                body_battery_data[-1]
            )


            body_battery = (

                latest_day.get(

                    "bodyBatteryMostRecentValue",

                    latest_day.get(
                        "charged",
                        "--"
                    )
                )
            )


        garmin_cache = {

            "sleep":
                sleep_display,

            "sleep_score":
                sleep_score,

            "body_battery":
                body_battery,

            "resting_hr":
                resting_hr,

            "stress":
                average_stress,

            "hrv":
                hrv
        }


        garmin_last_update = (
            current_time
        )


        print(
            "Garmin recovery data updated."
        )


        return garmin_cache


    except Exception as error:

        print(
            "Garmin error:",
            error
        )


        if garmin_cache:

            return garmin_cache


        return {

            "sleep":
                "--",

            "sleep_score":
                "--",

            "body_battery":
                "--",

            "resting_hr":
                "--",

            "stress":
                "--",

            "hrv":
                "--"
        }


# --------------------------------------------------
# RASPBERRY PI TEMPERATURE
# --------------------------------------------------

def get_cpu_temperature():

    try:

        output = subprocess.check_output(

            [
                "vcgencmd",
                "measure_temp"
            ]
        ).decode()


        temperature = (

            output

            .replace(
                "temp=",
                ""
            )

            .replace(
                "'C\n",
                ""
            )
        )


        return (
            temperature
            + "°C"
        )


    except Exception:

        return "--"


# --------------------------------------------------
# LOCAL IP
# --------------------------------------------------

def get_local_ip():

    try:

        sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )


        sock.connect(
            (
                "8.8.8.8",
                80
            )
        )


        ip = sock.getsockname()[0]


        sock.close()


        return ip


    except Exception:

        return "--"


# --------------------------------------------------
# UPTIME
# --------------------------------------------------

def get_uptime():

    seconds = int(

        time.time()
        -
        psutil.boot_time()
    )


    days = (
        seconds // 86400
    )


    hours = (

        seconds
        % 86400

    ) // 3600


    minutes = (

        seconds
        % 3600

    ) // 60


    if days > 0:

        return (
            f"{days}d "
            f"{hours}h "
            f"{minutes}m"
        )


    return (
        f"{hours}h "
        f"{minutes}m"
    )


# --------------------------------------------------
# NETWORK SPEED
# --------------------------------------------------

def get_network_speed():

    global last_network_check
    global last_network_data


    current_time = time.time()

    current_data = (
        psutil.net_io_counters()
    )


    elapsed = (

        current_time
        -
        last_network_check
    )


    if elapsed <= 0:

        return 0, 0


    download = (

        current_data.bytes_recv
        -
        last_network_data.bytes_recv

    ) / elapsed / 1024


    upload = (

        current_data.bytes_sent
        -
        last_network_data.bytes_sent

    ) / elapsed / 1024


    last_network_check = (
        current_time
    )


    last_network_data = (
        current_data
    )


    return (

        round(
            download,
            1
        ),

        round(
            upload,
            1
        )
    )


# --------------------------------------------------
# API
# --------------------------------------------------

@app.route("/api/data")
def api_data():

    strava = (
        get_strava_data()
    )

    garmin = (
        get_garmin_data()
    )

    weather = (
        get_weather_data()
    )


    download, upload = (
        get_network_speed()
    )


    return jsonify({

        # CLOCK

        "time":
            datetime.now().strftime(
                "%I:%M:%S %p"
            ),

        "date":
            datetime.now().strftime(
                "%A, %B %d, %Y"
            ),


        # STRAVA

        "latest_run_name":
            strava[
                "latest_run_name"
            ],

        "latest_run_date":
            strava[
                "latest_run_date"
            ],

        "latest_run_distance":
            strava[
                "latest_run_distance"
            ],

        "latest_run_pace":
            strava[
                "latest_run_pace"
            ],

        "latest_run_hr":
            strava[
                "latest_run_hr"
            ],

        "latest_run_elevation":
            strava[
                "latest_run_elevation"
            ],

        "weekly_miles":
            strava[
                "weekly_miles"
            ],

        "recent_runs":
            strava[
                "recent_runs"
            ],


        # GARMIN

        "garmin_sleep":
            garmin["sleep"],

        "garmin_sleep_score":
            garmin["sleep_score"],

        "garmin_body_battery":
            garmin["body_battery"],

        "garmin_resting_hr":
            garmin["resting_hr"],

        "garmin_stress":
            garmin["stress"],

        "garmin_hrv":
            garmin["hrv"],


        # CURRENT WEATHER

        "weather_temperature":
            weather[
                "temperature"
            ],

        "weather_description":
            weather[
                "description"
            ],

        "weather_icon":
            weather[
                "weather_icon"
            ],

        "feels_like":
            weather[
                "feels_like"
            ],

        "humidity":
            weather[
                "humidity"
            ],

        "wind":
            weather[
                "wind"
            ],


        # TODAY'S WEATHER

        "today_high":
            weather[
                "today_high"
            ],

        "today_low":
            weather[
                "today_low"
            ],

        "today_precipitation":
            weather[
                "today_precipitation"
            ],

        "today_wind_max":
            weather[
                "today_wind_max"
            ],

        "sunrise":
            weather[
                "sunrise"
            ],

        "sunset":
            weather[
                "sunset"
            ],


        # MOON

        "moon_phase":
            weather[
                "moon_phase"
            ],

        "moon_icon":
            weather[
                "moon_icon"
            ],

        "moon_illumination":
            weather[
                "moon_illumination"
            ],

        "moon_age":
            weather[
                "moon_age"
            ],


        # FORECAST

        "forecast":
            weather[
                "forecast"
            ],


        # PI SYSTEM

        "cpu":
            psutil.cpu_percent(),

        "ram":
            psutil.virtual_memory().percent,

        "disk":
            psutil.disk_usage(
                "/"
            ).percent,

        "temperature":
            get_cpu_temperature(),

        "ip":
            get_local_ip(),

        "uptime":
            get_uptime(),

        "download":
            download,

        "upload":
            upload
    })


# --------------------------------------------------
# START FLASK
# --------------------------------------------------

if __name__ == "__main__":

    app.run(

        host="0.0.0.0",

        port=5000,

        debug=False
    )

