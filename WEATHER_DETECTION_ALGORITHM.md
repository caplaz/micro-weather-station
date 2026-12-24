# Weather Detection Algorithm

How the integration turns your sensor readings into the current weather condition. For the forecast, see [WEATHER_FORECAST_ALGORITHM](WEATHER_FORECAST_ALGORITHM.md). For changes between versions, see the [CHANGELOG](CHANGELOG.md).

## Overview

| Module | Role |
| ------ | ---- |
| `weather_detector.py` | Reads the sensors, runs the analyzers, builds the weather data |
| `history.py` | Reloads the last 48 hours of readings from the Home Assistant recorder |
| `analysis/core.py` | Decides the condition by priority |
| `analysis/atmospheric.py` | Sea-level pressure, fog score, wind direction |
| `analysis/solar.py` | Clear-sky model, cloud cover, stability of the condition |
| `analysis/trends.py` | 48-hour history, trends, pressure system, storm probability |
| `meteorological_constants.py` | Thresholds used below |

The analysis works in °F, inHg, mph and in/h. Readings in other units are converted first.

## Order of Checks

The first match wins:

1. **Lightning sensor**: a recent strike nearby
2. **Precipitation**: rain, snow, or a thunderstorm with rain
3. **Fog**
4. **Strong wind** without precipitation
5. **Daytime sky**: sunny, partly cloudy or cloudy, or windy under a clear sky
6. **Twilight**
7. **Night sky**: clear night, partly cloudy or cloudy

### 1. Lightning Sensor

Used when a strike count and a distance sensor are both configured.

```
IF strikes ≥ 1 AND distance ≤ 25 miles AND last strike ≤ 30 minutes ago:
    → "lightning-rainy" if rain_rate > 0.01 in/h or rain_state is wet
    → "lightning" otherwise
```

The time sensor is optional, but without it an old strike keeps counting. A time with a timezone is converted, and one without counts as system time. With these sensors configured, thunderstorms are never guessed from wind and pressure.

### 2. Precipitation

```
IF rain_rate > 0.01 in/h:
    → Rain or snow
ELIF rain_state is wet AND NOT explained by something else:
    → Rain or snow (drizzle can stay below what the rate sensor measures)
```

A wet sensor without a significant rate is explained by something else when:

```
IF 0.005 ≤ rain_rate ≤ 0.01 in/h:
    dew:       wind < 2 mph AND humidity ≥ 95% AND dewpoint_spread < 2°F
ELSE (rate below 0.005 in/h):
    dew:       wind < 3 mph AND humidity ≥ 85%
    leftover:  sun ≥ 10° up AND solar radiation ≥ 60% of the clear-sky value
               (without a radiation sensor: lux ≥ 60% of clear-sky value × 120)
    unknown:   no humidity sensor, a rate sensor that measures nothing,
               wind < 3 mph AND the sun is below 10° or unknown
```

Real drizzle in calm, very humid air looks the same as dew and is not reported. Without a humidity sensor dew cannot be recognised, so on a calm night a rate sensor that measures nothing is trusted over the wet sensor. If the wet sensor is your only rain sensor, it counts as rain. Without a wind sensor the air counts as calm. A sensor that dries slowly after rain can keep showing rain at night or under cloud.

**Type:**

```
IF outdoor_temp ≤ 32°F:                → "snowy"
ELIF thunderstorm (see below):         → "lightning-rainy"
ELIF rain_rate ≥ 0.25 in/h:            → "pouring"
ELSE:                                  → "rainy"
```

**Thunderstorm guess** (only without a lightning sensor), any of:

- pressure < 29.50 inHg, wind ≥ 19 mph and rain > 0.1 in/h
- pressure < 29.50 inHg, gust factor > 2 and rain > 0.25 in/h
- rain > 0.05 in/h with gusts above 40 mph, or with a gust factor > 3 and gusts above 20 mph

The gust factor is the gust speed divided by the wind speed. Low pressure alone is not enough, because deep lows mostly bring steady rain.

### 3. Fog

Fog is scored from humidity, dewpoint spread, wind and sunlight.

| Factor | Points |
| ------ | ------ |
| Humidity | ≥98%: 40, ≥95%: 30, ≥92%: 20, ≥88%: 10 |
| Dewpoint spread | ≤0.5°F: 30, ≤1°F: 25, ≤2°F: 15, ≤3°F: 5 |
| Wind | ≤2 mph: 15, ≤5 mph: 10, ≤8 mph: 5, stronger: −10 |
| Solar radiation, day | <50 W/m²: 15, <150: 10, <300: 5, more: −15 |
| Solar radiation, night | above 50 W/m²: −15 |
| Warm and saturated, day only | above 40°F, humidity ≥95%, spread ≤2°F: 5 |
| Night | −10, because humid air is normal at night |

```
IF score ≥ 70:                                        → "fog"
ELIF score ≥ 55 AND spread ≤ 2°F:                     → "fog"
ELIF score ≥ 45 AND humidity ≥ 95% AND spread ≤ 1°F:  → "fog"
```

Fog is ruled out beforehand when it is too bright for fog, or in the early evening after a clear day.

### 4. Strong Wind

```
IF wind_speed ≥ 32 mph OR wind_gust > 40 mph:
    → "windy"
```

Wind and pressure alone never produce `lightning`.

### 5. Daytime Sky

It is daytime when solar radiation > 5 W/m², or light > 50 lx, or UV > 0.1. Without any of these readings, the sun being above the horizon is used.

```
IF cloud_cover ≤ 30%:     → "sunny"
ELIF cloud_cover ≤ 60%:   → "partlycloudy"
ELSE:                     → "cloudy"
```

**Windy** replaces `sunny` when the wind is at least 19 mph, or at least 8 mph with a gust factor > 2 and gusts above 15 mph. Under cloud the sky condition is kept.

With a sun sensor but no solar, lux or UV readings, the daytime sky is guessed from humidity, dewpoint spread and pressure.

**With neither a light sensor nor a sun sensor, day and night cannot be told apart.** The night rules below are then used all day, so noon can read `clear-night`. Set the sun sensor to `sun.sun` to avoid this.

### 6. Twilight

With a little light left (solar radiation above 1 W/m² or light above 10 lx) but below the daytime limits, the condition is normally `cloudy`.

### 7. Night Sky

```
IF daytime cloud readings exist from the last 16 hours:
    evening_cloud = mean cloud cover over the last 3 hours of usable daylight
    IF evening_cloud ≤ 12%:   → "clear-night"
    ELIF evening_cloud ≤ 25%: → "partlycloudy"
    ELSE:                     → "cloudy"
ELIF humidity > 90%:
    → "cloudy"
ELIF humidity < 75% (or < 60% when pressure < 29.80 inHg):
    → "clear-night"
ELSE:
    → "partlycloudy"
```

Station sensors cannot see the sky after dark, so the best available estimate is that the late-afternoon sky persists. Only readings with the sun at least 10° up are used, which requires a sun sensor, and rain counts as 100% cloud. The humidity and pressure rules are a rough fallback.

The limits are lower than the daytime ones because this cloud cover is really lost sunlight, which understates broken cloud: 12% lost corresponds to about half the sky covered.

**Expected accuracy:** in a 2025 backtest at four US airports this matched the observed night sky about 58% of the time, against about 20% for the previous pressure-based rules. Clouds that arrive after sunset cannot be detected.

## Cloud Cover

### Clear-Sky Radiation

Cloud cover compares the measured radiation with what a clear sky would give at the current sun height (Haurwitz, 1945):

```
clear_sky_max = zenith_max_radiation × season × sin(e) × exp(0.057 × (1 − 1 / sin(e)))
season        = 1 + 0.033 × cos(2π × (day_of_year − 4) / 365.25)
```

`e` is the solar elevation. The season term follows the distance to the sun: +3.3% in early January, −3.3% in early July.

**Zenith Max Radiation** (default 1000 W/m²) is what your sensor would read under a clear sky with the sun directly overhead. **Most sensors should stay near 1000 W/m².** Raise it only if the log suggests it on clear days. That hint is given only with the sun at least 30° up. If the value is too high, clear skies read as partly cloudy.

### Solar Elevation

The sun sensor gives the exact sun height, either from `sun.sun` or from a sensor that reports degrees. Without one, it is estimated from the radiation, which is much less accurate:

| Solar radiation | Assumed elevation |
| --------------- | ----------------- |
| > 600 W/m² | 60° |
| > 300 W/m² | 45° |
| > 100 W/m² | 25° |
| lower | 15° |

### Combining the Sensors

Each sensor gives its own estimate:

```
solar_cloud = 100 − solar_radiation / clear_sky_max × 100     (15-minute average)
lux_cloud   = 100 − solar_lux / (clear_sky_max × 120) × 100
uv_cloud    = 100 − uv_index / clear_sky_uv × 100
```

They are combined with weights 0.80 (radiation), 0.15 (lux) and 0.05 (UV). Missing sensors are left out and the weights rescaled. UV is ignored when it differs from the radiation estimate by more than 30 points. When radiation is 10 W/m² or less, lux and UV are used alone.

With the sun below 15° and very little light, fixed values of 85%, 70% or 40% are used, reduced if the last 6 hours were mostly clear.

When there is enough pressure history, a falling barometer then adds cloud and a rising one removes some (−40 to +35 points).

### Stability

- The cloud cover value moves by at most 30 points per update when the raw change is more than 40 points.
- A new condition must be backed by a real change in cloud cover since the current condition began:

| Change | Cloud cover change needed |
| ------ | ------------------------- |
| sunny → partly cloudy | 15 |
| partly cloudy → sunny | 12 |
| partly cloudy → cloudy | 15 |
| cloudy → partly cloudy | 12 |
| sunny → cloudy | 25 |
| cloudy → sunny | 20 |

A condition proposed three times in a row is always accepted. This applies only to the daytime sky: rain, fog, wind and lightning show at once.

## Pressure

Condition thresholds, at sea level:

| Level | inHg |
| ----- | ---- |
| Extremely low | < 29.20 |
| Very low (storm) | < 29.50 |
| Low | < 29.80 |
| Normal | 29.90 – 30.20 |
| High | > 30.40 |

### Altitude

The altitude setting converts **station (absolute) pressure** to sea level. The thresholds themselves are not changed.

- If your sensor reports **relative** or **sea-level** pressure, set the altitude to **0**. Otherwise it is corrected twice.
- The value uses your Home Assistant unit system: feet for US customary, meters otherwise.
- **On US customary systems, check the suggested value.** It comes from the Home Assistant elevation, which is in meters, but the field expects feet.
- Pressure trends and the high/low pressure system in the forecast use the reading as it is. With an absolute pressure sensor at altitude they lean toward low pressure.

## Rain State Sensor

The setup form offers `binary_sensor` entities. `on` means wet and `off` means dry. These states are also understood: `wet`, `raining`, `rain`, `precipitation`, `true`, `1`. Anything else counts as dry.

## Visibility

Visibility is estimated from the condition, in km:

| Condition | Visibility |
| --------- | ---------- |
| Fog | 0.2 – 2, by humidity |
| Rain | 15 × 0.7 (× 0.3 above 0.5 in/h), less with wind |
| Snow | 8 × 0.7 (× 0.3 above 0.5 in/h), less with wind |
| Thunderstorm with rain | 3 − 2 × rain_rate, at least 0.8 |
| Clear night | 15 – 25, by humidity |
| Sunny | 15 – 30, by solar radiation |
| Partly cloudy, cloudy | 12 – 25, by light or humidity |

## Dewpoint

The dewpoint sensor is used when there is one. Otherwise it is calculated with the Magnus formula:

```
γ = 17.27 × T / (237.7 + T) + ln(humidity / 100)
dewpoint = 237.7 × γ / (17.27 − γ)          (T in °C)
```

## History

The last 48 hours of temperature, humidity, pressure, wind, solar radiation and rain rate are kept in memory for trends and for the forecast.

At startup and after a settings change they are reloaded from the Home Assistant recorder, one reading per update interval, and the afternoon's cloud cover is recalculated with the current settings. Sensors excluded from the recorder start empty. Times when Home Assistant was off are left out.

## Which Sensors Matter

Only the outdoor temperature is required, but set the sun sensor to `sun.sun` as well: it is always available, and day and night cannot be told apart without it or a light sensor.

| For | Needs |
| --- | ----- |
| Daytime sky | Solar radiation (or lux) and a sun sensor |
| Night sky | The same: it carries the afternoon over |
| Rain | Rain rate, plus rain state for light drizzle |
| Fog | Humidity, and dewpoint if you have it |
| Thunderstorms | A lightning sensor. Without one they are guessed |
| Forecast | Pressure and humidity |
