"""
Garmin Connect -> Supabase health_metrics sync.

Pulls today's (or a given date's) sleep, resting heart rate, HRV, and VO2 max
from Garmin Connect and posts it to the Supabase edge function 'health-webhook'.

Required environment variables (set as GitHub Actions secrets):
  GARMIN_EMAIL
  GARMIN_PASSWORD
  HEALTH_WEBHOOK_URL      e.g. https://<project>.supabase.co/functions/v1/health-webhook
  HEALTH_WEBHOOK_SECRET   shared secret expected by the edge function
"""

import os
import sys
import json
from datetime import date, timedelta

import requests
from garminconnect import Garmin


def get_env(name: str) -> str:
    val = os.environ.get(name)
    if not val:
        print(f"Missing required environment variable: {name}", file=sys.stderr)
        sys.exit(1)
    return val


def main():
    email = get_env("GARMIN_EMAIL")
    password = get_env("GARMIN_PASSWORD")
    webhook_url = get_env("HEALTH_WEBHOOK_URL")
    webhook_secret = get_env("HEALTH_WEBHOOK_SECRET")

    # Sync yesterday's data — Garmin typically finalizes sleep/HRV stats
    # for the previous night by the time this runs in the morning.
    target_date = date.today() - timedelta(days=1)
    date_str = target_date.isoformat()

    print(f"Logging into Garmin Connect for {email}...")
    client = Garmin(email, password)
    client.login()

    print(f"Fetching health data for {date_str}...")

    payload = {
        "date": date_str,
        "source": "garmin_connect",
    }

    # --- Sleep ---
    try:
        sleep_data = client.get_sleep_data(date_str)
        daily_sleep = sleep_data.get("dailySleepDTO", {}) if sleep_data else {}
        sleep_score = (
            daily_sleep.get("sleepScores", {})
            .get("overall", {})
            .get("value")
        )
        sleep_seconds = daily_sleep.get("sleepTimeSeconds")
        payload["sleep_score"] = sleep_score
        payload["sleep_duration_minutes"] = (
            round(sleep_seconds / 60) if sleep_seconds else None
        )
    except Exception as e:
        print(f"Warning: could not fetch sleep data: {e}")

    # --- Resting Heart Rate ---
    try:
        rhr_data = client.get_rhr_day(date_str)
        rhr_value = None
        if rhr_data:
            metrics = rhr_data.get("allMetrics", {}).get("metricsMap", {})
            rhr_list = metrics.get("WELLNESS_RESTING_HEART_RATE", [])
            if rhr_list:
                rhr_value = rhr_list[0].get("value")
        payload["resting_heart_rate"] = rhr_value
    except Exception as e:
        print(f"Warning: could not fetch RHR data: {e}")

    # --- HRV ---
    try:
        hrv_data = client.get_hrv_data(date_str)
        hrv_value = None
        if hrv_data:
            summary = hrv_data.get("hrvSummary", {})
            hrv_value = summary.get("lastNightAvg") or summary.get("weeklyAvg")
        payload["hrv"] = hrv_value
    except Exception as e:
        print(f"Warning: could not fetch HRV data: {e}")

    # --- VO2 Max ---
    try:
        vo2_data = client.get_max_metrics(date_str)
        vo2_value = None
        if vo2_data and isinstance(vo2_data, list) and len(vo2_data) > 0:
            generic = vo2_data[0].get("generic", {})
            vo2_value = generic.get("vo2MaxPreciseValue") or generic.get("vo2MaxValue")
        payload["vo2_max"] = vo2_value
    except Exception as e:
        print(f"Warning: could not fetch VO2 max data: {e}")

    # --- Stress (average) ---
    try:
        stress_data = client.get_stress_data(date_str)
        stress_avg = None
        if stress_data:
            stress_avg = stress_data.get("avgStressLevel")
            if stress_avg is not None and stress_avg < 0:
                # Garmin returns -1/-2 for "not enough data" - treat as null
                stress_avg = None
        payload["stress_avg"] = stress_avg
    except Exception as e:
        print(f"Warning: could not fetch stress data: {e}")

    # --- Steps ---
    try:
        steps_data = client.get_steps_data(date_str)
        steps_total = None
        if steps_data and isinstance(steps_data, list):
            steps_total = sum(
                entry.get("steps", 0) for entry in steps_data if entry.get("steps")
            )
        payload["steps"] = steps_total
    except Exception as e:
        print(f"Warning: could not fetch steps data: {e}")

    # Keep the full raw response for debugging / future fields
    payload["raw_data"] = {
        "note": "partial raw data only - extend as needed",
    }

    print("Payload to send:")
    print(json.dumps(payload, indent=2))

    print(f"Posting to {webhook_url}...")
    response = requests.post(
        webhook_url,
        json=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {webhook_secret}",
        },
        timeout=30,
    )

    print(f"Response status: {response.status_code}")
    print(f"Response body: {response.text}")

    if response.status_code >= 400:
        sys.exit(1)


if __name__ == "__main__":
    main()
