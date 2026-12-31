# Command Center 2.0 — staged preview

The original dashboard remains at `/`. The new template is available at `/v2` after running this version of the Flask application. It reuses the same-origin `/api/data` route; no credentials, personal event data, or new external services are included.

## Current scope

- Home: automatic weather animation, seven-day forecast, daylight-aware clear/night display, calculated lunar phase, quote, clock, monthly special-event calendar, separate recurring agenda, tasks and notes.
- Weather animation overrides are in Settings. Live current conditions are not replaced by override values. The existing API is polled once per minute; cached backend weather remains subject to the existing backend refresh interval. API connection errors show a status and preserve the last received display.
- Athlete: primary Strava/Garmin data from the existing API. The second profile does not inherit the primary user's activities. Set the existing standalone Athlete Dashboard URL locally to access its full profiles.
- Homelab: existing Pi CPU, memory, disk, temperature, network and uptime metrics.
- Planner settings are local browser state. Google Calendar, full multi-profile Athlete Dashboard aggregation, Pi-hole/Tailscale service checks and portrait-monitor tuning remain follow-up tasks.

## Safe deployment on a Pi with local changes

The public repository may be behind the live Pi. **Do not pull or overwrite the live application blindly.** First inspect the deployed directory, its Git status, current Flask routes, existing service definition and listening port. Back up the current application outside the repository, excluding secret files from Git.

Copy only `templates/command_center_v2.html` into the running project's templates directory. Add the following route to the existing deployed Flask source before its `if __name__ == "__main__":` block, unless the route already exists:

```python
@app.route("/v2")
def command_center_v2():
    return render_template("command_center_v2.html")
```

Use the deployed project's Python environment to compile the file and test the app route before restarting its existing service. Verify both the old homepage and `/api/data` work, then test /v2 from the Pi and another authorized device. Confirm the actual monitor resolution and kiosk fit. Leave the old homepage in place until the new one is explicitly accepted. If any test fails, restore the backup and restart only the existing service.

## Configure the planner

Open Settings → Local planner. Enter arrays with the following structures (examples are placeholders; no personal data is included):

```json
[{"name":"Class","time":"10:00 AM","category":"School","days":[1,3,5]}]
```

Days use 0 for Sunday through 6 for Saturday. Special dates are separate:

```json
[{"date":"2027-01-15","time":"2:00 PM","name":"Appointment","category":"personal"}]
```

Categories: school, personal, career, training. Tasks may be listed one per line. Save stores them in the local browser; do not treat local browser storage as an authenticated account or cloud sync.

## Tests

Run `node tests/test_command_center_v2.cjs` for the deterministic mocked API/interface checks and `python -m py_compile app.py` for syntax. Browser viewport checks and actual Pi deployment validation are still required.

Moon phase approximation draws a normalized Northern Hemisphere view rather than a photograph or local horizon orientation; it is calculated using approximate solar/lunar longitudes. Sources: [USNO solar coordinates](https://aa.usno.navy.mil/faq/sun_approx), [NOAA NESDIS Atlas 6, Appendix B.4](https://repository.library.noaa.gov/view/noaa/49337/noaa_49337_DS1.pdf), [NASA Moon phases](https://science.nasa.gov/moon/moon-phases/). 
