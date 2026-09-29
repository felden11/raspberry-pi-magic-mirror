from garminconnect import Garmin
from datetime import date
import os


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

TOKEN_DIRECTORY = os.path.expanduser("~/.garminconnect")


# --------------------------------------------------
# CONNECT TO GARMIN
# --------------------------------------------------

try:

    garmin = Garmin()

    garmin.login(TOKEN_DIRECTORY)

    print("Garmin token login successful!")
    print()


    # --------------------------------------------------
    # TODAY'S DATE
    # --------------------------------------------------

    today = date.today().isoformat()

    print("Getting recovery data for:", today)
    print()


    # --------------------------------------------------
    # RESTING HEART RATE
    # --------------------------------------------------

    heart_rate_data = garmin.get_heart_rates(today)

    resting_hr = heart_rate_data.get(
        "restingHeartRate",
        "No data"
    )


    # --------------------------------------------------
    # SLEEP
    # --------------------------------------------------

    sleep_data = garmin.get_sleep_data(today)

    daily_sleep = sleep_data.get(
        "dailySleepDTO",
        {}
    )

    sleep_seconds = daily_sleep.get(
        "sleepTimeSeconds",
        0
    )

    sleep_hours = sleep_seconds // 3600

    sleep_minutes = (
        sleep_seconds % 3600
    ) // 60


    sleep_score = daily_sleep.get(
        "sleepScores",
        {}
    ).get(
        "overall",
        {}
    ).get(
        "value",
        "No data"
    )


    # --------------------------------------------------
    # HRV
    # --------------------------------------------------

    hrv_data = garmin.get_hrv_data(today)

    hrv = "No data"

    if hrv_data:

        hrv_summary = hrv_data.get(
            "hrvSummary",
            {}
        )

        hrv = hrv_summary.get(
            "lastNightAvg",
            "No data"
        )


    # --------------------------------------------------
    # STRESS
    # --------------------------------------------------

    stress_data = garmin.get_stress_data(today)

    average_stress = stress_data.get(
        "avgStressLevel",
        "No data"
    )


    # --------------------------------------------------
    # BODY BATTERY
    # --------------------------------------------------

    body_battery_data = garmin.get_body_battery(
        today,
        today
    )

    body_battery = "No data"

    if body_battery_data:

        latest_day = body_battery_data[-1]

        body_battery = latest_day.get(
            "bodyBatteryMostRecentValue",
            latest_day.get(
                "charged",
                "No data"
            )
        )


    # --------------------------------------------------
    # DISPLAY EVERYTHING
    # --------------------------------------------------

    print("RECOVERY")
    print("-------------------------")

    print(
        "Sleep:",
        f"{sleep_hours}h {sleep_minutes}m"
    )

    print(
        "Sleep Score:",
        sleep_score
    )

    print(
        "Body Battery:",
        body_battery
    )

    print(
        "Resting HR:",
        resting_hr,
        "bpm"
    )

    print(
        "Average Stress:",
        average_stress
    )

    print(
        "HRV:",
        hrv,
        "ms"
    )


except Exception as error:

    print()
    print("Something went wrong:")
    print(error)
