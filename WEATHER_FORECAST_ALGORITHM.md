# Weather Forecast Algorithm

How the integration builds its 5-day daily and 24-hour hourly forecasts from your own sensors. For the current condition, see [WEATHER_DETECTION_ALGORITHM](WEATHER_DETECTION_ALGORITHM.md).

## What to Expect

Unless you set an [external forecast](#external-forecast), the forecast uses only your station: no weather model, no satellite, no other stations. One station cannot see weather that has not arrived yet, so the forecast is most useful for the next 6 to 24 hours.

In a backtest on 2025 observations from four US airports:

- Tomorrow's **low** was off by 2.3°C on average.
- Tomorrow's **high** was off by 3.6°C on average.
- From tomorrow onward, both are about as accurate as repeating the last 24 hours.
- **Rain more than a day ahead is almost never caught.** An [external forecast](#external-forecast) helps with that.

## Overview

| Module | Role |
| ------ | ---- |
| `analysis/trends.py` | Trends, pressure system and storm probability from the 48-hour history |
| `forecast/meteorological.py` | Stability, moisture, wind and cloud analysis |
| `forecast/evolution.py` | Turns the pressure trend into a timeline of conditions |
| `forecast/daily.py` | Five daily rows |
| `forecast/hourly.py` | Twenty-four hourly rows |
| `external_forecast.py` | Optional forecast from another weather entity |

`weather_detector.py` creates the daily forecast on every update. `weather.py` creates the hourly forecast when it is requested, and pushes both to open dashboards after every update. The history is reloaded from the Home Assistant recorder after a restart.

## Pressure Signals

| Signal | Meaning |
| ------ | ------- |
| `current_trend` | Pressure change in hPa per 3 hours |
| `long_term_trend` | Pressure change in hPa per 24 hours |
| `acceleration` | Slope of the second half of the pressure history minus the first half, in hPa/h |
| `pressure_system` | High above 1020 hPa, low below 1000 hPa, otherwise normal |

**Storm probability** adds up:

- 40 points when pressure falls more than 2 hPa in 3 hours
- 30 points when it falls more than 5 hPa in 24 hours
- 30 points when it is below 990 hPa

With less than 6 hours of history it is scaled down.

## Conditions

### Timeline

Each forecast follows a timeline covering the next 120 hours. Each phase has a condition and a confidence.

**Rain, snow, fog, lightning or wind right now** is held for 3 hours, then the outlook below takes over. With a steady barometer the outlook after rain or snow is `cloudy` until 24 hours, then `partlycloudy`. After fog, lightning or wind it is `partlycloudy`.

**Steady** (change below 1 hPa/3h): the current sky for the whole period.

**Falling**:

| Phase | Condition | Length |
| ----- | --------- | ------ |
| stable | partly cloudy | until 6 hours before the front |
| pre_frontal | cloudy | up to 6 hours |
| frontal | rainy, pouring or lightning-rainy, by storm probability | 6 hours if \|acceleration\| > 0.2, otherwise 12 |
| post_frontal | cloudy | 6 to 24 hours |
| clearing | partly cloudy | same as post_frontal |
| stabilizing | sunny | the rest |

```
hours_to_front = (70 − storm_probability) / (|current_trend| × 5)
```

**Rising**: cloudy for `storm_probability / (current_trend × 5)` hours, then partly cloudy for 12 to 24 hours, then sunny.

### From Timeline to Forecast

- **Daily** rows use the phase at the middle of each 24-hour period, counted from now. Rain or snow falling now stays in the first row.
- **Hourly** rows use the phase at that hour.
- Low confidence limits the condition: below 0.6 no `pouring` or `lightning-rainy`, and below 0.4 only `cloudy` or `partlycloudy`.
- **Daily only:** a storm probability of 70% or more turns the row into `lightning-rainy` or `pouring`. A moderate one during low pressure turns a dry row into `rainy`. This fades with distance, down to 40% of the current value.
- **Night:** `sunny` becomes `clear-night`. `partlycloudy` becomes `cloudy` when cloud, falling pressure or storm probability suggest it, otherwise `clear-night`.

## Daily Values

### High

```
rise = min(warming_rate, 2°F/h) × hours_until_15:00 (at most 6)
rise = min(rise, observed 24 h range, 12°F)
high = max(observed 24 h maximum, current temperature + rise)
high += pressure influence + seasonal adjustment
high = kept within 6°F × day of the starting value      (days 1 to 4)
```

### Low

```
low = min(observed 24 h minimum, current temperature)
IF history < 18 hours:                          # no full night seen yet
    low = min(low, high − typical range for the condition)
low = min(low, high − 3°F)
```

No artificial day-to-day variation is added. In steady weather the five days look alike, because a single station has no information that would tell them apart.

### Rain

Amounts are in millimeters. Home Assistant converts them to your units.

| Condition | mm per day |
| --------- | ---------- |
| pouring | 10 |
| lightning-rainy | 7 |
| rainy | 5 |
| snowy | 3 |
| cloudy | 0.5 |
| fog | 0.1 |

The amount goes up with rising humidity, falling pressure and storm probability (at most doubled), halves when pressure rises, and drops by 15% per day of distance.

These are typical amounts for the condition, not measurements of what is coming.

### Wind

Current wind plus a dampened trend, multiplied by a factor for the condition (0.7 for fog to 1.6 for thunderstorms) and for the pressure system (1.3 for low, 0.8 for high).

### Humidity

Halfway between the current trend and a pull toward the typical humidity for the condition (50% for sunny to 95% for fog), adjusted by 3 points for the moisture trend.

## Hourly Values

### Temperature

Starts from the current temperature and follows a fixed daily curve, relative to the current hour:

| Period | Hours | Offset |
| ------ | ----- | ------ |
| dawn | 5–7 | −3.6°F |
| morning | 7–12 | +1.8°F |
| noon | 12–15 | +5.4°F |
| afternoon | 15–19 | +3.6°F |
| evening | 19–22 | −1.8°F |
| night | 22–2 | −5.4°F |
| late night | 2–5 | −3.6°F |

The pressure trend and a small smooth variation are added. The curve moves in steps and does not use your station's own daily range, so the hourly peak can differ from the daily high.

### Rain

The measured rain rate fades into the typical rate for the forecast condition with a 2-hour time constant:

```
weight = exp(−hour / 2)
amount = typical + (measured − typical) × weight        # mm in that hour
```

Typical rates are 3 mm/h for pouring, 2.5 for thunderstorms, 1 for rain and 0.5 for snow. The result is adjusted for pressure trend, storm probability and distance. Hours forecast as dry show no rain.

### Wind and Humidity

Both start from the current reading and follow a daily curve. Wind is multiplied by the factor for the condition. Humidity moves 15% toward the typical value for the condition.

## External Forecast

With a forecast entity set, its forecast replaces the local daily and hourly rows. The values are not corrected for your location.

**Reading it.** After every update, `weather.get_forecasts` is called for the entity's hourly forecast and its daily one, or the day/night one if there is no daily. The answer is converted from the units the entity displays. The entity is also read when it becomes available, for example after a restart. All calls together may take 10 seconds.

**Daily rows** come from the first source that has a usable day, today or later:

1. The daily forecast.
2. The day/night forecast. Each day is paired with the night that follows it. In the evening, when only the night is left, today's high is the highest temperature measured since midnight.
3. The hourly forecast, grouped by local day. For today, the temperatures measured since midnight count toward the high and low. A last day that is cut off is left out. The condition is the most common one between 06:00 and 21:00, and a wet one wins if it covers at least 3 hours.

Every row is stamped with local midnight. A service that stamps days with midnight UTC means the written date.

**Gaps** in the first five days are filled from the local row of the same day:

- A missing low is the external high minus the local difference between high and low, and a missing high the reverse. The local low itself could be warmer than the external high ahead of a cold front.
- Missing humidity, wind and conditions are copied.
- A missing rain amount stays empty, because the local amount belongs to the local condition.
- If the forecast starts tomorrow, the local row for today is added.

**Hourly rows** start with the period in progress. If the station measures rain or snow now, that period shows the measured condition and at least the measured amount for one hour.

**Fallback.** When the entity is missing or unavailable, the local forecast is used at once. When it is available but too slow or gives nothing usable, its last good forecast is kept for up to 2 hours first. Daily and hourly are decided separately, and the attributes `daily_forecast_source` and `hourly_forecast_source` show the result.

## Missing Data

- Without pressure history the trend counts as steady, so the current sky continues.
- Missing sensors are replaced with typical values.
- If the daily forecast fails, the error is logged and the weather entity tries to build it again from the current readings.
