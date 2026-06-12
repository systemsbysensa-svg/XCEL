# Garmin Health Sync

Daily job that pulls sleep score, resting heart rate, HRV, and VO2 max from
Garmin Connect and pushes them to your Supabase `health-webhook` edge function.

## Setup

1. **Create a new GitHub repo** (can be private) and push these files to it.

2. **Add repo secrets** (Settings -> Secrets and variables -> Actions -> New repository secret):
   - `GARMIN_EMAIL` - your Garmin Connect login email
   - `GARMIN_PASSWORD` - your Garmin Connect password
   - `HEALTH_WEBHOOK_URL` - the URL of your Supabase edge function:
     `https://cetfdckrszczbcdorsdd.supabase.co/functions/v1/health-webhook`
   - `HEALTH_WEBHOOK_SECRET` - the shared secret your edge function checks for
     (same value you set as the `HEALTH_WEBHOOK_SECRET` Supabase secret):
     `c8b6eff1a38eaae2d7f169ff9c0ce98f460429555d5f6167e18106ab49d6a8d0`

3. **Test it manually** before waiting for the schedule:
   - Go to the "Actions" tab in your repo
   - Select "Garmin Health Sync"
   - Click "Run workflow"
   - Check the logs for the payload and the response from your edge function

4. The workflow runs automatically every day at 07:00 UTC (adjust the cron
   schedule in `.github/workflows/garmin-sync.yml` if you want a different time).

## Notes

- The script pulls data for **yesterday**, since Garmin finalizes sleep/HRV
  stats for the previous night after you wake up.
- If a metric is missing for a given day (e.g. VO2 max didn't update), that
  field will be `null` in the payload - the edge function should handle nulls
  gracefully (upsert with COALESCE or just allow nulls).
- `garminconnect` is an unofficial library that authenticates with your normal
  Garmin login. If Garmin changes their auth flow, this may break and need a
  library update (`pip install -U garminconnect`).
