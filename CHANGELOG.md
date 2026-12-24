# Changelog

## 4.8.0 (2026-12-24)

### External forecast (optional)

- **Pick any weather entity to supply the forecast** (#66): one station cannot
  see tomorrow's cold front, a weather service can. Your sensors still decide
  the current conditions and the rain falling now. Set it under **Configure →
  Configure External Forecast**, or during setup. It is off by default, and the
  forecast is then the same as before.
- **Works with daily, day/night and hourly forecasts**: days are built from
  what the entity offers. Missing lows, humidity and wind come from the
  station's own forecast. A missing rain amount stays empty.
- **Falls back to the local forecast** when the entity is unavailable or has no
  forecast. A single failed read keeps the last good forecast for up to 2 hours.
  The new attributes `daily_forecast_source` and `hourly_forecast_source` show
  which one is in use.
- The external values are shown as they are, not yet corrected for your
  location.

### Fixes

- **Adding a solar radiation sensor no longer takes the weather entity
  offline**: Configure saved an empty Zenith Max Radiation, and every daytime
  update then failed. Stations already in this state recover with this update.
- **Lightning times with a timezone are read correctly**: Home Assistant reports
  UTC, but it was compared with local time. West of UTC a strike kept showing for
  hours, east of UTC new strikes were ignored.
- **A lightning sensor that has seen no strike yet stops the guessing too**: it
  reports no distance, so thunderstorms were still guessed from wind and
  pressure.
- **A drying rain sensor no longer shows rain in sunshine** on stations that
  measure light only in lux.
- **Dew no longer shows as rain without a humidity sensor**, if your rain rate
  sensor measures nothing. Without a rate sensor, a wet sensor still counts as
  rain.
- **No made-up history while Home Assistant was off**: the last value before the
  shutdown was repeated until the next start.

## 4.7.0 (2026-12-24)

### Forecast accuracy

Checked against a year of observations (2025) at four US airports.

- **Daily lows use the low your station measured**: the low was the forecast
  high minus a fixed range for the condition, which came out about 5°C too warm.
  It is now based on the last 24 hours' minimum. The average error for
  tomorrow's low drops from 5.8°C to 2.3°C.
- **No more invented ups and downs**: every 5-day forecast had the same
  built-in warm/cool pattern added to its highs. It is gone, so steady weather
  now gives similar highs from day to day.
- **Daily highs no longer spike after a restart or late in the afternoon**,
  contributed by @Intecpsp (#65).
- **Rain, snow, fog, lightning and wind no longer fill the whole week**: with
  steady pressure, whatever was happening now was repeated for five days. It is
  now held for about three hours, and rain or snow still counts for today.
- **Hourly rain fades out**: the current rain rate was spread over all 24 hours,
  including hours shown as sunny. It now fades over a few hours, and dry hours
  show no rain.
- **Dashboards update by themselves**: open weather cards now receive new
  forecasts after every update instead of keeping the one they loaded with.

### Current conditions

- **Clear nights are reported again**: `clear-night` was impossible at normal
  pressure (about 1009-1029 hPa). Nights now carry over the late-afternoon sky
  when you have solar and sun sensors, and use humidity and pressure otherwise.
  This matched the observed sky about 58% of the time, up from about 20%. Clouds
  that arrive after dark still cannot be seen.

- **Clear-sky radiation is right at low sun**: the model was less than half the
  real value with the sun 10° up, which hid real cloud in the morning, evening
  and winter, and logged "Consider increasing zenith_max_radiation" on perfectly
  clear days. It now follows the Haurwitz clear-sky model, and the hint is only
  given with the sun at least 30° up.
  **If you raised Zenith Max Radiation because of that message, set it back to
  about 1000**, otherwise clear skies will read as partly cloudy.
- **A wet rain-state sensor counts as rain**, even when the rain rate is 0, so
  light drizzle is no longer missed. Dew (calm and humid) and a sensor drying in
  the sun are still ignored.
- **Fewer false thunderstorms**: low pressure alone no longer turns rain into a
  thunderstorm, and strong gusts without rain are `windy`, not `lightning`. With
  a lightning sensor configured, nothing is guessed at all.

### Restarts and settings

- **Past readings survive a restart or a settings change**: they were kept only
  in memory, so daily lows needed about 18 hours to recover, and nights had no
  afternoon sky to go by. The last 48 hours are now read back from the Home
  Assistant recorder. Sensors excluded from the recorder still start empty.
- **The update interval setting works**: the value from the settings form was
  rejected, so updates always ran every 5 minutes. **The interval you saved
  earlier now takes effect**, so check that it is the one you want. 5 minutes is
  recommended.
- **Changed settings reach the hourly forecast**: it kept using the old settings
  and stopped receiving new readings until the next restart.

### Rain amounts

- **Forecast rain is no longer up to 25 times too high on US units**: amounts are
  calculated in millimetres but could be labelled as inches. This affected the
  hourly forecast with an `in/h` rain sensor, and both forecasts without a rain
  sensor. They are now always passed to Home Assistant in millimetres, which
  converts them to your unit.

### CI / maintenance

- **CI runs the forecast and analysis tests**: only two test files ran before.
  Everything except the config flow tests now runs on each supported version.
- **The Home Assistant 2026.10.4 test job works again**: `habluetooth` 10 broke
  the test harness, so every test failed during setup. The version is now capped
  below 10 for tests; the integration itself is not affected.

### Documentation

- **The guides match the integration again**: they described separate sensor
  entities, modules and forecast methods that do not exist. The two algorithm
  documents are rewritten from the code and state the measured accuracy, and
  the README now explains Station Altitude and Zenith Max Radiation.
- **The setup screens explain the current rules**, in all six languages.

### Translations

- **Russian**: new `ru` locale, contributed by @AndreiCh74 (#63).
- **Lightning sensor fields are now translated**: the three lightning sensor
  fields added in 4.3.0 (strike count, distance, timestamp) had labels and help
  text only in `strings.json`, so the setup and options screens showed raw
  field keys for them in every language, English included. All six locales
  now include them.
- **`strings.json` matches `translations/en.json` again**: the sun-sensor help
  text (which entities it accepts) and the two sun-sensor error messages added
  in 4.6.0 were only in the translation files. `strings.json` now has them too.

## 4.6.1 (2026-12-01)

### Maintenance

- **Config-flow schemas type-check on Home Assistant 2026.10**: Home Assistant
  2026.10 moved data entry flow schemas from `voluptuous` to `probatio`. The
  alias kept the flows working at runtime, but the types differ, and `mypy`
  rejected every `vol.Schema` passed to `async_show_form` and
  `add_suggested_values_to_schema` (10 errors) once it ran against 2026.10.
  The config flow now imports its schema helpers through a small `schema.py`
  that prefers `probatio` and falls back to `voluptuous`, so the integration
  type-checks against 2025.1 through 2026.10.
- **The lint job runs on the newest supported Home Assistant**: the code
  quality job ran on Python 3.13, where only Home Assistant 2026.2.3 installs,
  so the 2026.10 typing drift above was invisible to CI. It now runs on
  Python 3.14 and type-checks against Home Assistant 2026.10.4, the newest
  release the test harness supports.

## 4.6.0 (2026-12-01)

### Requirements

- **Minimum Home Assistant version is now 2025.1.4**: `hacs.json` declared
  2023.1.0, but that version is not tested. The declared minimum now matches the
  oldest Home Assistant release the test matrix actually runs (2025.1.4), and
  the README, installation guide and development requirements say the same.

### CI / maintenance

- **Test against the latest Home Assistant** (issue #56): the dependency
  workflow asked for compatibility with Home Assistant 2026.10.4. That release
  requires Python >= 3.14.2 (Home Assistant 2026.3.0 and later do), and
  `pytest-homeassistant-custom-component` follows the same schedule, so the
  Python 3.13 matrix could never install it. The test matrix now pins the
  Home Assistant / pytest-homeassistant-custom-component pair per leg and adds
  a Python 3.14 leg for Home Assistant 2026.10.4, so "tested in CI" means what
  it says.
- **Dependency issue reports the Python floor**: the weekly dependency workflow
  now also reports the Python version the latest Home Assistant release
  requires and the Python versions the matrix tests on, so a future issue says
  whether a new Python leg is needed.

### Bug Fixes — sun/elevation sensor (issue #6)

- **The sun sensor field rejected numeric elevation sensors**: the config flow
  only offered `sun.*` entities, so a template or weather-station entity such
  as `sensor.sun_solar_elevation` was refused with
  `Entity sensor.sun_solar_elevation belongs to domain sensor, expected
  ['sun']`. The field now accepts `sun.*` and `sensor.*` entities, and a
  selected `sensor.*` entity is checked at configuration time to report the
  elevation in degrees.
- **A `sensor.*` elevation entity was read as 0°**: the detector only looked at
  the `elevation` attribute, which a plain sensor does not have, so the angle
  silently became 0°. It now reads the numeric state of a `sensor.*` entity
  and keeps reading the `elevation` attribute of a `sun.*` entity.
- **A missing sun sensor could abort the weather update**: an unavailable or
  non-numeric entity now logs a warning and falls back to the estimated solar
  elevation instead of propagating `None` into the analysis.

### Documentation

- **Historical data, documented accurately** (issue #54): the integration does
  **not** download historical weather data on setup — it has no archive to fetch
  from and reads only the Home Assistant entities you mapped. The README now
  states this explicitly, explains that forecasting uses a rolling 48-hour
  in-memory trend window (rebuilt from live readings after each restart), and
  points at the Home Assistant recorder for long-term history. The installation
  guide repeats the "no download on setup" point. The wording used on the
  portfolio website ("downloads two years of monthly data, 90 days of daily
  data, and 30 days of hourly readings") describes functionality that does not
  exist in this repository.
- The README notes which entities the sun sensor field accepts.

## 4.5.1 (2026-07-20)

### Bug Fixes — forecasting

- **Runaway daily forecast high** (issue #51 follow-up): the daily forecast high was computed by linearly extrapolating the 24-hour temperature regression slope across the whole day (`current_temp + trend × h` for `h` up to 23), and across days (`trend × (day+1) × 24h`). That slope is dominated by the diurnal cycle — during the morning warming ramp it can be ~1.5 °F/h, but temperature peaks mid-afternoon and then falls, so projecting it forward a full day is physically meaningless. A real report showed a 39.7 °C (103.5 °F) forecast high from a 20.5 °C (68.9 °F) reading, with every subsequent day ramping toward a warm clamp.

  Fix: the daily high now anchors on the **diurnal peak** — the greater of the recent observed 24 h maximum and a *bounded* projection of the current warming slope toward the mid-afternoon peak (capped at both a 6-hour horizon and the observed diurnal amplitude). For the reported case the day-0 high drops from 39.7 °C to ~25.5 °C and the 5-day highs settle into a realistic 24–28 °C band instead of ramping into the 30s. The #35 behavior (the day-0 high must not collapse to a cool morning reading) is preserved via the observed-peak anchor.

### Testing

- Regression tests reproducing the reported runaway (a steep morning slope must not produce an absurd high) and confirming the multi-day highs stay bounded.
- Froze a wall-clock-dependent hourly temperature test that could fail depending on the time of day it ran (a consequence of the 4.5.0 relative-diurnal-offset change).

## 4.5.0 (2026-07-17)

### Bug Fixes — condition detection (issue #51)

- **Condition hysteresis ratchet**: rejected condition changes stored the old condition with the new cloud cover, advancing the comparison baseline every cycle — a gradual cloud build-up (or clearing) slower than ~12%/update could never flip the condition (verified: cover climbing 20%→88% stayed "sunny"). The change is now measured against the cloud cover recorded when the current condition was established, and a proposal that persists for 3 consecutive readings is accepted outright. This path was inert before the 4.4.1 persistent-detector change and is a primary suspect for #51.
- **Forecast rendering polluted shared cloud-cover state**: every hourly forecast render called `analyze_state()` with no solar readings on the shared solar analyzer, computing ~100% cloud and appending it to the shared history — corrupting the `cloud_coverage` attribute and dragging the rate limiter toward phantom overcast. Forecast paths now pass `update_history=False`, and with no solar signal they reuse the detection path's last known cloud cover instead of inventing one.
- **Missing lux sensor read as full overcast**: the cloud-cover blend always included the lux term at 0.15 weight; with no lux sensor, `solar_lux=0` mapped to 100% cloud — a permanent +15% cloud floor even on perfectly clear days. The blend is now normalized over sensors that actually report data.
- **Pressure-trend cloud adjustment signs inverted**: falling pressure (approaching system) *reduced* the cloud estimate and rising pressure (clearing) *increased* it. Signs corrected; the duplicate (and opposite-sign) second adjustment in `MeteorologicalAnalyzer._analyze_cloud_cover_comprehensive` is removed — the trend is applied exactly once, inside `analyze_cloud_cover()`.
- **Clear-sky model double-counted atmospheric extinction**: `zenith_max_radiation` is calibrated as what the sensor reads at zenith (through one air mass), but the model applied `exp(k·AM)` on top, predicting ~467 W/m² at 45° elevation where real clear-sky GHI is ~650. Clear days read as "sensor exceeds model", spamming miscalibration warnings that told users to recalibrate upward (buying a permanent cloudy bias). Extinction is now normalized to AM=1: `exp(k·(AM−1))`.
- **Altitude sea-level correction went the wrong direction**: the barometric factor was multiplied instead of divided, *lowering* mountain-station readings; simultaneously the pressure thresholds were altitude-lowered, double-counting altitude (the two errors roughly cancelled below ~500 m but skewed high stations ~20 hPa toward "high pressure"). The reading is now correctly raised to sea level and compared against sea-level thresholds.
- **Wind direction stability used linear stdev on circular data**: a steady northerly oscillating across 0°/360° read as fully unstable. Replaced with the circular mean resultant length.
- **Fog suppressed on radiation-fog mornings**: the "day was clear → skip fog" gate applied all night; clear day + clear night + radiative cooling is the classic radiation-fog setup and pre-dawn is when it peaks. The gate now applies only in the early evening (18:00–24:00).

### Bug Fixes — forecasting

- **Pressure-trend unit incoherence** (follow-up to #46): `current_trend` has been produced in hPa/3h since 4.4.0, but the lifecycle engine's thresholds (`PressureTrendConstants`, labeled inHg/3h) and inline literals in evolution/daily/hourly were never converted — `STABLE_THRESHOLD=0.2` treated a barely-detectable 0.2 hPa/3h drift as an active system, fabricating frontal passages (and their rain) from noise. All thresholds are retuned to hPa/3h per WMO practice (stable < 1.0 hPa/3h; front 2–4+), and `compute_pressure_acceleration()` now returns hPa/h to share the unit regime.
- **Startup noise fabricated storms**: a regression slope fit to minutes of data extrapolated sensor noise into storm-grade 3h/24h pressure changes right after a restart/reconfigure. Trends now require a ≥30-minute observation span, extrapolated changes are clamped to plausible synoptic rates (±15 hPa/3h, ±40 hPa/24h), and storm probability is scaled down until ~6h of history exists.
- **Storm override painted all 5 days**: a storm probability measured *now* forced lightning-rainy/pouring onto every forecast day; it now decays with forecast distance.
- **Daily forecast dead-ended on empty data** (follow-up to #49): the weather entity returned a detector-side empty forecast list verbatim, so its own local fallback generator was unreachable — the daily card spun forever. Empty or missing detector forecasts now fall through to local generation, which supplies defaults for absent optional sensors.
- **Hourly forecast unit mixing**: the entity-side forecast paths fed metric coordinator data (°C/hPa/km-h) into the imperial analysis pipeline, converting only temperature — hourly wind was treated as mph and converted to km/h again (~1.6× too high). Pressure and wind are now converted too.
- **Dead pattern keys**: `analyze_historical_patterns()` never emitted the `humidity`/`wind` keys the daily generator reads, so their trend influence silently defaulted to zero (same defect class as #35/#46). The keys are now produced.
- **Unreachable pressure-volatility thresholds**: `TrendConstants.VOLATILITY_ACTIVE/MODERATE` were hPa-scale values compared against an inHg stdev — `cycle_type` was permanently "stable". Retuned to inHg.
- A dewpoint reading of exactly 0° is no longer treated as missing; forecast-generation failures now log the full traceback (`_LOGGER.exception` — a bare message cost days of diagnosis in #49); removed the dead severe-turbulence clause in `_check_severe_weather` (dry "lightning" requires extreme gusts outright, matching the `test_detect_gusty_wind_no_lightning` false-positive guard).

- **Hourly diurnal cycle fixes**: diurnal offsets are offsets from the daily mean but were applied to the *current* temperature without subtracting the current hour's own offset, shifting the whole 24h curve by however far from the mean "now" happens to be; the offset is now applied relative to the current hour. The amplitude constants were labeled °C but applied in the °F pipeline (halving the swing) — rescaled to °F. Wind/humidity used a forecast slot one hour offset from temperature's — unified.
- **Daily rows are noon-representative**: the day/night conversion was evaluated at the generation wall-clock time, so daily cards generated at night could show "clear-night"; daily rows now always use daytime semantics (only clear-night → sunny applies).
- **Forecast cloud analysis without a sun sensor** now estimates solar elevation from radiation intensity (same heuristic as the detection path) instead of assuming a fixed 45°.

### Testing

- 20+ new regression tests covering the hysteresis ratchet (both directions), shared-history pollution, missing-sensor weighting, adjustment signs, clear-sky calibration, hPa unit coherence, minimum-span/storm dampening, altitude direction, north-crossing wind stability, and the patterns-key contract.
- New `tests/test_end_to_end_simulation.py`: drives the real (unmocked) `WeatherDetector` through a synthetic clear day and an approaching front with frozen time — a structural guard against the producer/consumer dict mismatches behind #35/#46/#49/#51. Asserts: clear midday reads sunny with <30% cloud, stable pressure yields zero storm probability, forecast renders don't corrupt shared state, and a genuine 3 hPa/3h fall still produces a storm signal and a wet forecast.

## 4.4.2 (2026-07-16)

### Bug Fixes

- **Daily forecast missing / stuck loading** (closes #49): Forecast generation failed on every update cycle with `type object 'TrendConstants' has no attribute 'SEASONAL_FACTORS'`, leaving the daily forecast empty (the hourly forecast was unaffected).

  Root cause: `TrendConstants` is a frozen dataclass, and `SEASONAL_FACTORS` was declared with `field(default_factory=...)`. Dataclass fields with a `default_factory` only exist on instances — the attribute is removed from the class itself — but `TrendsAnalyzer.calculate_seasonal_factor()` reads it at class level, raising `AttributeError`. The bug was latent for a long time: the seasonal-factor path only runs once temperature trend history holds 2+ samples, and prior to 4.4.1 the detector (and its history) was recreated empty on every update cycle, so the path never executed. The 4.4.1 persistent-detector fix let history accumulate and exposed it — which is also why re-submitting the integration settings appeared to fix the issue for a few minutes (rebuilding the detector reset the history) before it broke again.

  Fix: `SEASONAL_FACTORS` is now declared as a `ClassVar` dict, keeping it accessible as a class attribute like every other constant in `meteorological_constants.py`.

### Testing

- Added regression tests `test_calculate_seasonal_factor_returns_month_value` and `test_analyze_historical_patterns_with_accumulated_history` in `tests/test_analysis_trends.py`, exercising the pattern-analysis path with accumulated history (2+ samples) that production reaches after two update cycles.

## 4.4.1 (2026-06-25)

### Bug Fixes

- **Forecast still static after 4.4.0** (follow-up to #46): The fix in 4.4.0 corrected `analyze_pressure_trends()` to emit the classification keys the forecast engine needs, but pressure history never accumulated because `MicroWeatherCoordinator._async_update_data()` was creating a fresh `WeatherDetector` on every update cycle — resetting all `TrendsAnalyzer` deques to empty on each call.

  Fix: The coordinator now caches the detector instance and reuses it across cycles, only rebuilding it when `entry.options` changes (e.g. the user reconfigures sensors). The history deque size is also derived from the configured update interval so 48 hours of readings are retained regardless of polling frequency (2880 slots at 1-minute, 576 at 5-minute — previously hardcoded to 192 regardless of interval).

- **Coordinator ignoring configured update interval**: The polling interval was hardcoded to 5 minutes regardless of the user-configured value. The coordinator now reads `CONF_UPDATE_INTERVAL` from entry options/data at startup.

## 4.4.0 (2026-06-23)

### Bug Fixes

- **Static / Frozen Forecast** (closes #46): All forecast slots were repeating the current weather condition instead of evolving over time.

  Root cause: `TrendsAnalyzer.analyze_pressure_trends()` was returning only the raw statistical output of `get_historical_trends()` and never emitted the four keys the forecast engine depends on (`current_trend`, `long_term_trend`, `pressure_system`, `storm_probability`). Because those keys were absent, `MeteorologicalAnalyzer` silently defaulted the trend to `0`, `EvolutionModeler.compute_lifecycle()` produced a single 120-hour "stable" phase, and every day/hour slot looked up the same condition.

  Fix: `analyze_pressure_trends()` now computes the 3-hour and 24-hour pressure changes (converting stored inHg slope → hPa), classifies the pressure system by absolute hPa value, and derives storm probability from falling-pressure heuristics. The raw statistical fields are preserved via `{**long_trend, ...}` for backward compatibility.

- **Day-0 Maximum Temperature Stuck at Current Temperature** (closes #35 CASE 1): The daily forecast always showed the current temperature as the day's high regardless of the diurnal cycle.

  Root cause: `DailyForecastGenerator.forecast_temperature()` read the per-hour temperature trend from `historical_patterns["temperature"]["trend"]`, but `analyze_historical_patterns()` never emits that inner key — it only produces `volatility`, `trend_strength`, and `seasonal_factor`. The missing key silently defaulted to `0`, collapsing the hourly-max projection to the current temperature.

  Fix: when the per-hour pattern trend is absent, the code falls back to the real 24-hour slope from `meteorological_state["temp_trends"]["trend"]`. Additionally, the day-0 high is now floored at the observed diurnal peak (`temp_trends["max"]`), so an early-morning current reading no longer suppresses the forecast high for the full day.

### Testing

- Added regression test `test_analyze_pressure_trends_emits_classification_keys` and `test_analyze_pressure_trends_stable_is_near_zero` in `tests/test_analysis_trends.py`.
- Added regression test `test_day0_max_reflects_diurnal_peak_with_production_patterns` in `tests/test_forecast_daily.py` using the real production data shape (no synthetic `"trend"` key) that previously masked the bug.

## 4.3.0 (2026-04-22)

### New Features

- **Trend-Based Lifecycle Forecast Engine**: A major overhaul of the forecasting pipeline using a new lifecycle-based evolution model.
  - Replaced trajectory-based scoring with a robust `EvolutionModeler` for more realistic weather transitions.
  - Implemented `LifecyclePhase` detection for precise hourly and daily forecast condition lookups.
  - Added confidence clamping and improved atmospheric stability analysis for long-range predictions.
  - Integrated pressure acceleration (`compute_pressure_acceleration`) into the trend analysis for better detection of rapid weather changes.
- **Lightning Sensor Support**: Added native support for lightning detector sensors (e.g., Ecowitt WH57).
  - Exposes lightning strike count and distance via specialized sensor entities.
  - Integrates lightning detection into the core weather condition logic for improved storm alerts.

### Improvements

- **Documentation Overhaul**:
  - Added `CLAUDE.md` to provide comprehensive project architecture, development commands, and testing guidance.
  - Updated `WEATHER_FORECAST_ALGORITHM.md` with detailed specifications for the new lifecycle phase engine.
  - Added design specs and implementation plans for the lifecycle forecast system.
- **Enhanced Test Coverage**: Added end-to-end lifecycle arc tests to `test_weather_detector.py` ensuring high reliability of the new forecast engine.

### Bug Fixes

- **Forecast Anomalies**: Fixed GitHub Issue #35 regarding forecast anomalies such as incorrect maximum temperatures and nighttime condition mismatches.
- **Code Quality**: Fixed type parameter list annotations in `compute_pressure_acceleration()` for better static analysis.
- **Documentation Formatting**: Corrected automation examples and README formatting for better readability.

### Acknowledgments

- Special thanks to [@jacroe](https://github.com/jacroe) (Jacob Roeland), Mia, and [@mtheli](https://github.com/mtheli) for their valuable contributions to this release!

## 4.2.0 (2026-04-07)

### Improvements

- **Enhanced Fog Detection**: Major update to fog detection logic to reduce false positives.
  - Increased high humidity threshold to 90% for more reliable fog identification.
  - Improved synchronization between fog analysis and humidity constants across the codebase.
  - Added specific test cases to ensure stability after constant tuning.
- **Improved Solar Fallback**: Better weather condition estimation when solar sensors are unavailable.
  - Now uses solar elevation as a daytime fallback to distinguish between sunny and clear-night conditions.
- **Precipitation Analysis Accuracy**: Fixed rain rate unit mismatch in precipitation analysis to ensure consistent behavior across different sensor units.
- **Forecast Reliability**:
  - Improved day-0 daily maximum temperature projection using short-term hourly trends.
  - Adjusted night cloud thresholds to prefer "clear-night" when cloud cover is low.
- **Home Assistant Integration Stability**:
  - Improved coordinator setup by treating refresh failures as `ConfigEntryNotReady`, allowing for proper retries.
  - Enhanced config flow safety by guarding `config_entry.options` access to prevent recursion and runtime errors.
  - Fixed issues where `config_entry` was accessed during initialization before it was fully ready.

### Bug Fixes

- **Config Flow Recursion**: Fixed a critical issue where accessing options during setup could trigger infinite recursion.
- **Unit Conversion**: Resolved rain rate unit conversion inconsistencies in certain edge cases.
- **CI/CD**: Harmonized code style using `black` across all components and fixed linting issues (bare excepts).

## 4.1.2 (2026-01-30)

### Bug Fixes

- **False Positive Thunderstorm Alerts**: Fixed issue where pressure sensors reporting in PSI triggered "Extremely Low Pressure" alerts
  - Added native support for PSI unit conversion (psi, lbs/sq in, lbs/in2) to hPa/inHg
  - Correctly interprets ~15 PSI as high pressure (~30.54 inHg) instead of vacuum-level low pressure (~15 inHg)
  - Prevents false "Thunderstorm" conditions caused by unit mismatch

- **Excessive Daily Precipitation Forecasts**: Fixed issue where daily precipitation forecasts showed unrealistically high values (up to 10x actual amounts)
  - Reduced base precipitation values for severe weather conditions (LIGHTNING_RAINY: 15→7mm, POURING: 20→10mm)
  - Lowered multiplier caps to prevent runaway accumulation (humidity: 25%→20%, storm probability: 1.3→1.2)
  - Implemented tighter safety caps (3x→2x base value maximum)
  - Added comprehensive test coverage for precipitation forecasting logic
  - Prevents gross overestimation while maintaining forecast utility for severe weather

## 4.1.1 (2026-01-12)

### New Features

- **Apparent Temperature Support**: Added support for "Feels Like" temperature (Heat Index & Wind Chill)
  - Exposes apparent temperature via `native_apparent_temperature` attribute in weather entity
  - Calculates Heat Index for hot conditions and Wind Chill for cold conditions
  - Automatically switches between heat index and wind chill based on temperature thresholds
  - Includes comprehensive unit conversion and validation

- **Enhanced Weather Properties**: Exposed additional native weather properties for better integration
  - Added `native_dew_point` attribute for dew point temperature
  - Added `native_visibility` attribute for visibility distance
  - Added `native_uv_index` attribute for UV index
  - Improved sensor coverage and data availability for weather forecasting

- **Native Weather Sensors**: Added native weather sensor entities for individual weather metrics
  - Created separate sensor entities for temperature, humidity, pressure, wind speed, etc.
  - Provides granular control and monitoring of individual weather parameters
  - Enhanced test coverage for all new sensor implementations

### Acknowledgments

- Special thanks to [@Intecpsp](https://github.com/Intecpsp) for their continued valuable contributions to this release!

## 4.1.0 (2026-01-12)

### New Features

- **Wind Gust Support**: Added support for wind gust data in the weather entity
  - Exposes wind gust speed via `native_wind_gust_speed` attribute
  - Updates weather detector to process wind gust data from configured sensors
  - Includes unit conversion support consistent with wind speed handling

### Acknowledgments

- Special thanks to [@Intecpsp](https://github.com/Intecpsp) for their valuable contribution to this release!

### Bug Fixes

- **False Positive Lightning Reports**: Fixed issue where "Lightning" was reported in windy conditions without precipitation
  - Increased wind gust threshold for dry lightning detection from 20 mph to 40 mph
  - Prevents false alerts when high turbulence (gust factor > 3.0) occurs with moderate wind gusts
  - Ensures lightning alerts are reserved for truly severe weather events or when precipitation is present
- **Fix Solar Radiation Validation Warning**: Relaxed validation thresholds to prevent false positive warnings in logs (#20)
  - Increased warning threshold from 5% to 10% above theoretical clear-sky maximum
  - Added absolute difference threshold (20 W/m²) to prevent warnings at low radiation levels
  - Resolves log spam when measured radiation slightly exceeds calculated theoretical maximum
- **Code Quality Improvements**: Proactive refactoring of weather detection components
  - Centralized unit conversion logic in `weather_utils.py` for better maintainability and consistency
  - Replaced hardcoded math in `weather_detector.py` with standardized utility functions
  - Standardized sensor key usage with constants from `const.py` to prevent typos
  - Added strict unit tests for all new conversion functions
  - Cleaned up duplicate constants and improved code organization

## 4.0.1 (2025-12-02)

### Forecast Logic Improvements

- **Historical Volatility-Based Temperature Variation**: Replaced hardcoded day-to-day temperature patterns with calculations based on observed sensor volatility
  - Temperature forecasts now show realistic variation scaled to historical temperature swings
  - Natural day-to-day temperature changes based on actual weather patterns rather than static values
  - Added seasonal temperature adjustments for more accurate forecasts
  - Enhanced test coverage for volatility-scaled temperature variation

### Weather Detection Improvements

- **Improved Fog Detection at Sunrise**: Enhanced fog detection logic to prevent false positives at low solar elevations
  - Added clear-sky radiation model for sun angles below 15° to determine expected solar radiation
  - At sunrise/sunset, compares actual solar radiation to expected clear-sky values
  - Prevents false fog detection when low solar radiation is normal for the sun angle
  - Maintains fog detection when solar radiation is abnormally low for the elevation
  - Added comprehensive tests for sunrise fog scenarios

### Bug Fixes

- Placeholder for additional bug fixes in v4.0.1

## 4.1.0 (2025-12-04)

### New Features

- **Native Weather Properties**: Expose key weather metrics as native properties for better integration
  - Added `uv_index` native property
  - Added `cloud_coverage` native property
  - Improves compatibility with Home Assistant's weather card and other integrations

### Breaking Changes

- **Dewpoint Attribute Removed**: The `dewpoint` attribute has been removed from `extra_state_attributes` and promoted to the standard `native_dew_point` property.
  - Templates using `state_attr('weather.micro_weather_station', 'dewpoint')` must be updated to use the native property or state attribute if accessed differently.
  - This standardized approach ensures better integration with Home Assistant dashboards.

### Bug Fixes

- **Atmospheric Analyzer Initialization**: Fixed missing dependency in fallback initialization logic
- **Configuration Flow**: Fixed `getattr` access on dictionary object for altitude retrieval

## 4.0.0 (2025-11-30)

### Bug Fixes

- **Dewpoint Unit Conversion**: Fixed incorrect dewpoint display when using external dewpoint sensors (#18)
  - Dewpoint sensor values are now properly converted using the sensor's native unit
  - Previously, all dewpoint values were assumed to be Fahrenheit, causing Celsius values to be incorrectly converted
  - Example: Ecowitt sensor reporting 1.8°C was displayed as -16.7°C due to double conversion
  - Calculated dewpoints (from temp/humidity) still correctly use Fahrenheit internally

### Forecast Logic Overhaul

- **Trajectory-Based Condition Evolution**: Replaced static condition mapping with dynamic trajectory scoring
  - Conditions now evolve based on pressure trend direction and magnitude
  - Trajectory score (-100 to +100) determines condition ladder progression
  - Falling pressure moves conditions toward deterioration, rising toward improvement
  - Humidity trends influence precipitation/clearing transitions

- **Trend-Integrated Temperature Forecasting**: Temperature forecasts now properly use trend data
  - Temperature projected forward using trend \* hours (not arbitrary multipliers)
  - Pressure gradient effects applied to daily temperature swings
  - Distance dampening reduces confidence for distant forecasts

- **Deterministic Precipitation Forecasting**: Removed all random.uniform() calls
  - Precipitation now based on condition, humidity trends, and storm probability
  - Condensation potential only affects current day (not distant forecasts)
  - Rising humidity increases precipitation by up to 50%
  - Falling pressure amplifies precipitation amounts

- **Improved Humidity Convergence**: Faster, more realistic humidity evolution
  - Humidity now converges 30% per hour toward target (was 10%)
  - Target humidity based on forecasted condition
  - Eliminated arbitrary hour-based modulation

- **Evolution Model Improvements**: Weather system evolution based on actual trends
  - Evolution paths dynamically generated from pressure trend magnitude
  - Confidence degrades based on trend volatility (disagreement between short/long term)
  - Hourly change rate determined by trend magnitude (rapid/moderate/gradual)

- **Code Cleanup**: Removed unused imports, dead code, and obsolete tests
  - Removed `_apply_moisture_precipitation_logic` (logic integrated into `_forecast_precipitation`)
  - Cleaned up unused imports in daily.py, evolution.py
  - Updated tests to reflect new forecast logic

### Weather Detection Improvements

- **Improved Cloud Cover Thresholds**: Adjusted thresholds to be more conservative and accurate
  - Sunny threshold increased from 20% to 30% to avoid false sunny reports
  - Partly cloudy threshold increased from 50% to 60% for better gradation
  - Cloudy threshold increased from 75% to 85% for more accurate overcast detection
  - Improved documentation of cloud cover to condition mapping logic

- **Enhanced Dew/Condensation Detection**: Added intelligent dew detection to prevent false rain alerts
  - System now uses consistent threshold matching `PrecipitationThresholds.SIGNIFICANT` (0.01 in/h)
  - Prevents false "rainy" conditions on humid mornings when dew triggers rain sensors
  - Clearer logic separation between dew/condensation and actual precipitation

- **More Conservative Fog Detection**: Improved fog detection to reduce false positives
  - Added pre-validation requiring minimum 88% humidity before fog analysis
  - Added solar radiation check during daytime (fog should suppress radiation below expected minimum)
  - Added stricter dewpoint spread requirement (≤2.0°F) for moderate fog scores (55-70 range)
  - Added temperature trend consideration (cooling trend favorable for fog formation)
  - Better prevents false fog detection on humid but clear mornings

- **Improved Condition Hysteresis**: Enhanced stability to prevent rapid oscillation between conditions
  - Adjacent condition transitions (sunny↔partlycloudy, partlycloudy↔cloudy) require 15% change
  - Non-adjacent transitions (sunny↔cloudy) require 25% change to prevent unrealistic jumps
  - Added trend-based threshold reduction for consistent patterns

- **Solar Elevation Estimation**: Better cloud cover calculation when sun sensor is not configured
  - Estimates solar elevation based on radiation intensity (800+ W/m² → 60°, 500+ → 45°, 200+ → 25°, else → 15°)
  - Provides more accurate cloud cover percentages without explicit sun sensor data

- **Storm Probability Threshold Consistency**: Fixed inconsistent threshold comparisons
  - Unified storm threshold comparisons to use `>=` for `STORM_THRESHOLD_SEVERE` (70%)
  - Ensures conditions exactly at thresholds are handled correctly

- **Precipitation Threshold Documentation**: Clarified units in meteorological constants
  - Added clear documentation that `PrecipitationThresholds` are in inches per hour (in/h)
  - Added conversion reference table for mm/h equivalents

### Architecture Improvements

- **Modular Architecture**: Reorganized codebase into specialized modules for improved maintainability and extensibility
  - **Analysis Modules**: Split weather analysis into dedicated modules
    - `analysis/core.py`: Priority-based weather condition determination
    - `analysis/atmospheric.py`: Pressure systems, fog detection, and storm probability
    - `analysis/solar.py`: Cloud cover analysis using solar radiation
    - `analysis/trends.py`: Historical data analysis and pattern recognition

  - **Forecast Modules**: Organized forecasting into specialized components
    - `forecast/meteorological.py`: Meteorological state analysis and atmospheric stability
    - `forecast/patterns.py`: Historical pattern recognition and seasonal factors
    - `forecast/evolution.py`: Weather system transition prediction
    - `forecast/astronomical.py`: Solar position and diurnal cycle calculations
    - `forecast/daily.py`: 5-day forecast generation
    - `forecast/hourly.py`: 24-hour detailed predictions

- **Facade Pattern**: Implemented clean coordination layers
  - `weather_analysis.py`: Coordinates analysis modules
  - `weather_forecast.py`: Orchestrates forecast generators
  - Maintains 100% backward compatibility with existing code

- **Documentation Updates**: Comprehensive documentation describing the modular architecture
  - Updated `DEVELOPMENT.md` with detailed module descriptions
  - Enhanced `WEATHER_DETECTION_ALGORITHM.md` with module responsibilities
  - Improved `WEATHER_FORECAST_ALGORITHM.md` with architectural overview
  - Updated `README.md` with modular system description

### Benefits

- **Maintainability**: Each module has a single, well-defined responsibility
- **Testability**: Individual modules can be tested in isolation
- **Extensibility**: New features can be added to specific modules without affecting others
- **Code Quality**: Improved organization and separation of concerns
- **Developer Experience**: Easier to find and modify specific functionality

### Testing

- All 307 functional tests pass
- Zero breaking changes for end users
- Full backward compatibility maintained

## 3.0.2 (2025-10-26)

### Bug Fixes

- **Daily Forecast Temperature Units**: Fixed issue where daily forecast temperatures displayed in Fahrenheit instead of Celsius (#17)
  - Added temperature conversion in weather_detector.py for external forecast data before storage
  - Improved external forecast handling in weather.py with proper unit conversion
  - Added convert_to_fahrenheit utility function for forecast generation
  - Added comprehensive test coverage with 19 new test methods covering temperature unit conversion, external vs comprehensive forecasts, condition progression, and error handling

### Changes

- Enhanced forecast accuracy with proper temperature unit handling
- Improved test coverage for forecast functionality (78 total tests)
- Better reliability for both external and comprehensive forecast data

## 3.0.1 (2025-10-24)

### Bug Fixes

- **Temperature Conversion Bug**: Fixed double temperature conversion in weather forecasts causing incorrect temperature display
  - Removed unnecessary `convert_to_celsius()` calls in `generate_comprehensive_forecast` method
  - Fixed issue where Fahrenheit temperatures were being converted twice, resulting in wrong forecast temperatures
  - Removed unused import to maintain code quality standards

- **Forecast Timing Issues**: Fixed forecast timing bugs where forecasts started from wrong time periods
  - Daily forecast now correctly starts with the current day instead of tomorrow
  - Hourly forecast now shows hourly intervals starting from the current hour instead of the next hour
  - Fixed timing calculations in both comprehensive and fallback forecast methods
  - Updated test assertions to reflect correct forecast timing behavior

### Changes

- Improved forecast temperature accuracy by eliminating double conversion errors
- Enhanced forecast timing precision for better user experience
- Enhanced code quality with proper import management

## 3.0.0 (2025-10-22)

### Major Features

- **Enhanced Cloud Cover Analysis**: Major improvements to cloud cover calculation accuracy and responsiveness
  - Added hysteresis with 30% maximum change limit to prevent extreme condition jumps
  - Expanded solar radiation bounds to 2000 W/m² for better overcast detection
  - Implemented sensor miscalibration warnings for zenith max radiation outside 800-2000 W/m² range
  - Enhanced astronomical calculations with improved edge case handling

- **Advanced Weather Forecasting Engine**: Comprehensive overhaul of forecasting with pressure-aware evolution
  - Implemented pressure-aware forecast evolution with dynamic timing based on meteorological conditions
  - Added comprehensive diurnal condition variations for realistic 24-hour weather patterns
  - Enhanced storm probability integration with pressure-driven condition overrides
  - Improved micro-evolution modeling with intelligent frequency adjustments
  - Added safety checks and type validation throughout the forecasting pipeline

### Technical Improvements

- **Enhanced Hysteresis System**: Upgraded condition stability with time-based history (1-hour window) and extreme jump prevention
- **Robust Error Handling**: Added comprehensive type validation and error recovery throughout weather analysis
- **Algorithm Safety**: Implemented sensor validation and fallback mechanisms for reliable operation
- **Code Quality**: Maintained all pre-commit hooks (black, isort, flake8) with comprehensive test coverage

### Bug Fixes

- **Cloud Cover Responsiveness**: Fixed issues where 59.9%/56.8% cloud cover showed "cloudy" instead of "partly cloudy"
- **Condition Stability**: Resolved rapid oscillation between weather conditions due to sensor noise
- **Forecast Accuracy**: Improved forecast reliability with pressure-aware evolution timing

### Changes

- Significant improvements to weather detection accuracy and forecast reliability
- Enhanced user experience with more stable and responsive weather condition updates
- Better meteorological modeling with comprehensive safety checks and validation
- Improved code maintainability with enhanced error handling and type safety

## 2.3.1 (2025-10-13)

### Major Features

- **Pressure Trend Integration**: Enhanced cloud detection with pressure trends for more accurate weather forecasting
  - Integrate pressure trends into cloud detection algorithms (falling pressure = more clouds)
  - Add pressure-based cloud cover adjustments for meteorological accuracy
  - Enhance forecast system to use cloud cover analysis for near-term predictions (days 0-1)
  - Add comprehensive sensor unavailability testing (None values, missing keys, complete failure)
  - Improve error handling for missing solar, wind, and historical data
  - Add graceful fallbacks to pressure-based estimation when sensors unavailable

- **Dynamic Sunrise/Sunset Detection**: Replace hardcoded sunrise/sunset times with dynamic data from sun.sun entity
  - Add dynamic sunrise/sunset detection using Home Assistant's sun.sun entity
  - Implement fallback to hardcoded 6 AM/6 PM when sun.sun entity unavailable
  - Add condition conversion for nighttime hours (sunny→clear_night, partlycloudy→cloudy)
  - Ensure timezone-aware datetime handling for accurate comparisons

### Technical Improvements

- **Enhanced Error Handling**: Narrow exception handling from generic Exception to specific types (KeyError, ValueError, TypeError)
- **Test Infrastructure**: Fix datetime mocking in tests by patching module-specific datetime
- **Code Quality**: Add bandit-report.json to .gitignore for security scanning
- **Test Coverage**: Achieve 96% test coverage for forecast module with 30 comprehensive tests

### Bug Fixes

- **Datetime Mocking**: Fixed datetime mocking issues in test suite for proper timezone handling
- **Coordinator Data Validation**: Add coordinator data check in async_forecast_hourly method

### Changes

- More accurate weather forecasting through pressure trend integration
- Dynamic astronomical timing using Home Assistant's sun entity
- Improved robustness with comprehensive sensor failure handling
- Enhanced test coverage and error handling throughout the codebase

## 2.3.0 (2025-10-12)

### Major Features

- **Configurable Zenith Maximum Radiation**: Added user-configurable `zenith_max_radiation` setting for precise solar calibration
  - Allows fine-tuning of solar radiation calculations for your specific sensor and location
  - Improves cloud cover detection accuracy by accounting for local atmospheric conditions
  - Available in the integration's configuration flow for easy adjustment

- **Enhanced Wind Detection**: Improved wind condition analysis and classification
  - Better detection of gusts, turbulence, and severe wind events
  - More accurate wind-based weather condition determination
  - Enhanced handling of wind patterns for improved storm detection

- **Gueymard 2003 Air Mass Formula**: Upgraded solar radiation calculations with scientifically accurate air mass formula
  - Replaced previous formula with the industry-standard Gueymard 2003 air mass calculation
  - Provides superior accuracy for solar radiation analysis at all solar elevations
  - Improves cloud cover estimation, especially at low sun angles

### Technical Improvements

- **Solar Analysis Precision**: Enhanced astronomical calculations for better weather detection accuracy
- **Wind Algorithm Refinement**: Updated wind detection logic for more reliable severe weather identification
- **Configuration Flexibility**: Added new calibration options for advanced users

### Changes

- More accurate weather condition detection through improved solar and wind analysis
- Enhanced user calibration options for location-specific optimization
- Scientific accuracy improvements in meteorological calculations

## 2.2.1 (2025-10-10)

### Improvements

- **Weather Entity Initialization**: Restored async_added_to_hass method for proper Home Assistant lifecycle
  - Ensures coordinator data refresh when entity is added to Home Assistant
  - Prevents entity from showing as unavailable on first load

- **Enhanced Cloud Cover Analysis**: Improved astronomical calculations with better edge case handling
  - Complete overcast (100%) detection when no solar input detected
  - More accurate heavy overcast detection using astronomical principles
  - Better measurement weighting: solar radiation > lux > UV index

- **Hysteresis Improvements**: Enhanced condition stability with time-based history management
  - Changed condition history from count-based (max 10) to time-based (1 hour window)
  - Hysteresis now compares against recent conditions within last hour instead of fixed count
  - Prevents issues with infrequent updates comparing against very old conditions
  - Maintains 24-hour cleanup to prevent unbounded memory growth

- **Weather Condition Mapping**: Updated to use standard meteorological ranges
  - Sunny: ≤25% cloud cover (was ≤40%)
  - Partly cloudy: 25-50% cloud cover (was 40-60%)
  - Cloudy: 50-75% cloud cover (was 60-85%)
  - Reduced hysteresis threshold for sunny↔partlycloudy transitions from 15% to 10%

### Bug Fixes

- **Severe Weather Detection**: Made severe weather detection more conservative
  - Require pressure < 29.50 inHg AND wind_speed ≥19mph AND gusty conditions for severe weather
  - Add separate condition for severe turbulence (gust_factor >3.0 with gusts >20mph OR gust >40mph)
  - Prevent false 'lightning' alerts for low pressure systems with moderate gusty winds
  - Improve accuracy for weather conditions like approaching low pressure systems with wind gusts

### Technical Improvements

- **Updated Test Suite**: Modified tests to reflect new atmospheric extinction model, condition thresholds, and hysteresis behavior
- **Algorithm Refinement**: More accurate cloud cover analysis for early morning and late afternoon conditions
- **Enhanced Test Coverage**: Updated tests for improved weather entity initialization and astronomical calculations

### Changes

- Better weather entity reliability and initialization
- More responsive weather condition updates with refined hysteresis thresholds
- More conservative severe weather detection to reduce false alerts

## 2.2.0 (2025-10-07)

### Major Features

- **Astronomical Cloud Cover Analysis**: Complete overhaul of cloud cover calculation algorithm using astronomical principles
  - Replaced fixed thresholds with relative percentages of theoretical clear-sky radiation
  - Implemented solar elevation-based calculations for maximum expected solar radiation
  - Added intelligent fallback logic that only applies when astronomical calculations are unreliable (<15° solar elevation)
  - Improved measurement weighting: solar radiation (primary) > lux > UV index
  - Enhanced edge case handling with complete overcast detection (100%) when no solar input

### Technical Improvements

- **Enhanced Test Coverage**: Updated test suite to validate astronomical calculation accuracy
- **Code Quality**: All pre-commit hooks pass with black formatting and comprehensive linting
- **Algorithm Accuracy**: More precise weather condition detection across all solar elevation angles

### Changes

- Significant improvement in cloud cover detection accuracy using scientific astronomical calculations
- Better reliability for weather entity initialization and data availability
- Enhanced meteorological precision for both clear sky and cloudy conditions

## 2.1.1 (2025-10-06)

### Bug Fixes

- **Cloud Cover Calculation Improvements**: Enhanced accuracy for clear sky detection
  - Increased sunny threshold from 35% to 40% cloud cover
  - Balances meteorological accuracy with low sun angle conditions
  - Accommodates early morning/late afternoon when sun elevation is low

- **UV Sensor Fault Handling**: Added intelligent detection and handling of faulty UV sensors
  - Detects when UV sensor is faulty/unavailable (uv_index = 0)
  - Redistributes weights: solar radiation 85%, lux 15% (instead of including UV)
  - Prevents false high cloud cover readings from broken UV sensors

### Technical Improvements

- **Documentation Fixes**: Corrected malformed markdown code blocks in algorithm documentation
- **Improved Weighting Logic**: Enhanced explanation with clearer fallback logic for sensor combinations

### Changes

- Better accuracy for clear sky conditions, especially at low sun angles
- More robust handling of sensor faults and missing data
- Improved documentation quality and clarity

## 2.1.0 (2025-10-04)

### Bug Fixes

- **Precipitation Unit Compatibility**: Fixed "mm/h is not a recognized distance unit" error that prevented forecast display when rain rate sensors were configured
  - Map rain rate units (mm/h, in/h) to distance units (mm, in) for Home Assistant weather entity compatibility
  - Maintains accurate precipitation values while using HA-compatible unit labels
  - Added exception handling for forecast generation to prevent crashes from invalid data

### User Experience Improvements

- **Enhanced Sensor Selection**: Added device class filtering in configuration flow for better sensor discovery
  - Rain rate sensors now filter to `precipitation_intensity` device class only
  - Wind gust sensors now filter to `wind_speed` device class only
  - Prevents users from accidentally selecting inappropriate sensors (e.g., pressure sensors for rain rate)
  - Cleaner sensor dropdowns with relevant options only

- **Debug Logging Configuration**: Added debug logging option to sensor configuration table
  - Users can now enable detailed logging for troubleshooting and development
  - Debug logging helps diagnose weather detection and sensor issues
  - Documented in README configuration section for easy reference

### Technical Improvements

- **Robust Error Handling**: Added comprehensive exception handling for forecast generation
- **Updated Test Suite**: Modified tests to reflect new precipitation unit mapping behavior
- **Code Quality**: Applied black formatting and maintained all linting standards

### Changes

- Improved reliability when rain rate sensors are configured
- Better user experience during sensor configuration
- Enhanced error resilience for forecast calculations

## 2.0.3 (2025-10-03)

### Bug Fixes

- **Forecast Precipitation Unit Conversion**: Fixed precipitation unit mismatch in forecast generation when rain sensors are configured
  - Forecast precipitation values now properly convert to match weather entity's native units (mm vs inches)
  - Fixed issue where forecast would not display when rain rate sensor was configured
  - Added isinstance check to prevent errors with Mock objects during testing
  - Ensures consistent precipitation units between current conditions and forecast data

### Technical Improvements

- **Comprehensive Weather Entity Test Coverage**: Added extensive test suite for weather entity functionality
  - Created `test_weather.py` with 32 comprehensive tests covering all weather entity methods
  - Improved test coverage from 76% to 86% overall, weather.py from 0% to 94%
  - Added tests for entity initialization, properties, availability, daily/hourly forecasts, and unit handling
  - Enhanced regression detection to prevent forecast display issues
  - Applied code formatting with black and isort for consistent style

### Changes

- Enhanced test infrastructure to catch forecast and precipitation unit regressions
- Improved code quality with comprehensive linting and formatting
- Better reliability for forecast display with rain sensor configurations

## 2.0.2 (2025-10-03)

### Bug Fixes

- **Cloud Cover Calculation Accuracy**: Fixed inaccurate cloud cover estimates causing "cloudy" weather conditions despite clear skies
  - Cloud cover analysis now uses actual solar elevation from sun.sun sensor instead of defaulting to 45°
  - More accurate weather condition detection based on real solar position
  - Fixes false "cloudy" reports when solar radiation readings are actually good for clear conditions
  - Improved meteorological accuracy for daytime weather detection

## 2.0.1 (2025-10-02)

### Bug Fixes

- **Altitude Field Configuration**: Fixed options flow not remembering altitude value of 0
  - Altitude field now properly saves and restores 0 values (sea level)
  - Fixed falsy value handling in configuration saving logic
  - Added special handling for numeric fields that can legitimately be 0

- **Documentation Fixes**: Corrected various documentation issues
  - Fixed unicode character encoding issues in README.md
  - Corrected malformed code blocks in README Step 5 and automation examples
  - Updated directory structure documentation to reflect current modular architecture
  - Fixed PR reference number for altitude support feature

### New Features

- **Current Precipitation Support**: Weather entity now displays actual precipitation rate from rain_rate sensor
  - Added native_precipitation property to weather entity
  - Smart unit conversion between in/h and mm/h based on sensor units
  - Precipitation rate displayed in weather card reflects your actual local measurements

- **Enhanced Forecast Precipitation**: Replaced hardcoded forecast values with dynamic calculations
  - Hourly forecasts now use actual rain_rate sensor data instead of fixed 2.0 mm
  - Realistic precipitation variations (±20%) based on forecast conditions
  - Better estimates for different weather conditions (light drizzle to heavy storms)

### Technical Improvements

- **Configuration Flow Enhancements**: Improved handling of numeric configuration values
  - Better validation and saving of numeric fields in options flow
  - Enhanced schema building for optional configuration fields
  - Added comprehensive test coverage for edge cases

## 2.0.0 (2025-10-01)

### Major Features

- **New Config Flow with Single Panels**: Complete redesign of the configuration interface
  - Streamlined single-panel configuration flow for easier setup
  - Improved user experience with cleaner, more intuitive interface
  - Better sensor management and validation
  - Enhanced error handling and user feedback

- **Altitude Support**: Added comprehensive altitude and elevation support (#8)
  - Dynamic altitude units support (meters/feet based on HA system settings)
  - Automatic pressure correction for elevation differences
  - Improved weather detection accuracy at various altitudes
  - Enhanced documentation for elevation data usage

- **Enhanced Weather Detection Algorithms**: Major improvements to meteorological algorithms
  - Improved cloud cover thresholds for better sunny/partly cloudy detection
  - Enhanced wind turbulence analysis for severe weather detection
  - Low solar radiation fallback logic for cloudy conditions
  - Better storm classification with gust factor analysis (>3.0 indicates thunderstorms)
  - More accurate weather condition detection across all scenarios

### Technical Improvements

- **Comprehensive Forecast Documentation**: Added detailed `WEATHER_FORECAST_ALGORITHM.md`
  - Complete coverage of 5-day daily and 24-hour hourly forecasting algorithms
  - Meteorological principles and pressure-based prediction methods
  - Technical implementation details and validation methods

- **Enhanced Test Coverage**: Improved test suite with 136 total tests
  - Updated tests for enhanced storm classification accuracy
  - Better coverage of edge cases and weather detection scenarios
  - Comprehensive validation of all algorithm improvements

### Documentation

- **Algorithm Documentation**: Created comprehensive documentation for both weather detection and forecasting
- **README Updates**: Streamlined forecast section with links to detailed documentation
- **Enhanced Code Comments**: Improved inline documentation throughout the codebase

### Changes

- Significant improvements to weather detection accuracy and reliability
- Better user experience with streamlined configuration interface
- Enhanced altitude support for improved meteorological calculations
- Comprehensive documentation for all algorithms and features

## 1.4.3 (2025-09-25)

### Bug Fixes

- **Options Flow Sensor Management**: Major improvements to sensor configuration handling
  - Fixed ability to remove sensors by clearing fields in options flow
  - Removed problematic defaults from optional sensor fields to enable proper clearing
  - Convert empty strings to None when processing user input for better data integrity
  - Form now pre-populates with current configuration values automatically

### Technical Improvements

- **Enhanced Options Flow Architecture**: Complete refactor of options flow logic
  - Improved schema handling with proper separation between required and optional fields
  - More robust user input processing and validation
  - Better sensor field management with automatic None handling for missing fields
  - Enhanced type safety with corrected OptionsFlowHandler instantiation
  - Added comprehensive test coverage for all options flow scenarios
  - Fixed mypy type checking errors for better code quality

### Changes

- Improved user experience when configuring and reconfiguring sensors
- Better error handling and validation in configuration flows
- Enhanced code maintainability and type safety

## 1.4.2 (2025-09-25)

### Bug Fixes

- **Sensor Removal in Options Flow**: Fixed inability to remove sensors when editing configuration
  - Users can now clear sensor fields to remove them from the configuration
  - Removed defaults from optional sensor fields to allow proper clearing
  - Convert empty strings to None when processing user input
  - Form is pre-populated with current values automatically

### Technical Improvements

- **Enhanced Options Flow**: Improved schema handling for optional sensor fields
  - Better separation between required and optional field handling
  - More robust user input processing for configuration changes
  - Added comprehensive test for sensor removal functionality

## 1.4.1 (2025-09-25)

### Bug Fixes

- **Sun Sensor State Conversion**: Fixed ValueError when using sun.sun sensor with string states like "above_horizon"
  - Skip sun sensor in main sensor processing loop since it only provides elevation data from attributes
  - Sun sensor elevation is still properly retrieved for cloud cover calculations
  - Prevents runtime errors when sun sensor is configured
- **Options Flow Configuration Editing**: Fixed "Entity None is neither a valid entity ID nor a valid UUID" error when editing configuration
  - Only set defaults for optional EntitySelector fields when they have actual values (not None)
  - Allow users to add sensors like Sun Sensor after initial configuration setup
  - Empty optional fields now display correctly in the options form without validation errors

### Technical Improvements

- **Enhanced Test Coverage**: Added comprehensive tests for options flow with None values
  - Tests for configuration editing scenarios with unconfigured sensors
  - Validation of proper handling of optional sensor fields
  - Improved test reliability with proper mocking of ConfigEntry objects

### Changes

- Improved configuration flexibility for post-setup sensor additions
- Better error handling for optional sensor configurations
- Enhanced user experience when modifying integration settings
- **Atmospheric Pressure Support**: Added support for both `pressure` and `atmospheric_pressure` device classes for pressure sensors

## 1.4.0 (2025-09-24)

### Features

- **Complete Unit Conversion Support**: Full support for both metric and imperial sensor units
  - Automatic detection and conversion of temperature (°C/°F), pressure (hPa/inHg), and wind speed (km/h/mph/m/s)
  - Smart unit-aware conversion methods that preserve accuracy across different sensor types
  - Backward compatibility with existing imperial sensor setups

### Technical Improvements

- **Enhanced Analysis Methods**: All meteorological analysis functions now receive consistent imperial units
  - Added `_prepare_analysis_sensor_data()` method for converting metric sensor data to imperial units
  - Updated historical data storage to use imperial units for consistent trend analysis
  - Improved accuracy of weather condition detection with mixed sensor units
- **Intelligent Forecast Wind Calculation**: Fixed forecast wind speeds to use actual sensor readings
  - Replaced condition-based fixed wind values with current wind speed as base
  - Applied realistic condition-based adjustments as multipliers (not absolute values)
  - Provides accurate forecast wind speeds that reflect real sensor data
- **Comprehensive Test Coverage**: Added extensive unit conversion tests (40+ new tests)
  - Tests for all unit conversion scenarios (metric, imperial, mixed)
  - Forecast preparation and analysis preparation validation
  - Integration tests ensuring end-to-end functionality with different sensor units

### Bug Fixes

- **Forecast Wind Speed Accuracy**: Fixed unrealistic forecast wind speeds that didn't reflect actual sensor readings
- **Unit Conversion Consistency**: Ensured all analysis methods receive correct imperial units regardless of sensor input units
- **Historical Data Accuracy**: Fixed trend analysis to use consistent units for accurate meteorological predictions

### Changes

- Enhanced meteorological algorithms to work seamlessly with both metric and imperial sensor data
- Improved forecast accuracy by using real wind speed data instead of condition-based estimates
- Better handling of mixed sensor environments

## 1.3.3 (2025-09-23)

### Bug Fixes

- **Nighttime Weather Detection**: Fixed false cloudy detection on clear nights with low pressure
  - Improved nighttime condition logic to consider humidity levels alongside pressure
  - Low pressure (< 29.80 inHg) no longer automatically triggers cloudy conditions
  - Added nuanced conditions: clear-night for low pressure + low humidity (< 65%), cloudy for high humidity (> 85%)
  - Fixes issue where clear nights were incorrectly reported as cloudy due to atmospheric pressure alone
  - Applied consistent logic to both weather_detector.py and weather_analysis.py

### Changes

- Enhanced meteorological accuracy for nighttime weather conditions
- Better handling of low-pressure systems with clear skies

## 1.3.2 (2025-09-22)

### Bug Fixes

- **Sensor Value Conversion**: Fixed logging syntax for sensor conversion errors to properly display entity IDs and values
- **Improved Error Handling**: Added validation for None/empty sensor states before conversion attempts
- **Better Logging**: Enhanced error messages for sun sensor elevation data processing

### Changes

- Improved sensor state validation to reduce spurious warning messages
- Enhanced error handling for invalid sensor data

## 1.3.1 (2025-09-22)

### Features

- **Solar Radiation Averaging**: Implemented 15-minute moving average for solar radiation readings to prevent rapid weather condition changes
  - Reduces false weather transitions caused by temporary cloud shadows or sensor noise
  - Provides more stable and reliable cloud cover detection
  - Improves overall weather condition accuracy and user experience
  - Configurable averaging window for optimal performance

### Changes

- Enhanced HACS validation workflow with scheduled runs and manual dispatch
- Added hassfest integration validation for improved Home Assistant compatibility
- Updated CI/CD pipeline for better automated testing and validation

## 1.3.0 (2025-09-22)

### Features

- **Solar Elevation Integration**: Added sun sensor support for precise cloud cover calculations based on solar position
  - New optional sun sensor configuration field for solar elevation data
  - Enhanced cloud cover analysis using solar elevation angle for more accurate daytime weather detection
  - Improved weather condition accuracy throughout the day by accounting for sun position
  - Fallback to 45° elevation when sun sensor not configured
  - Added comprehensive translations for sun sensor in all supported languages (English, German, Spanish, French, Italian)

## 1.2.0 (2025-09-22)

### Bug Fixes

- **Fixed Rain State Logic**: Corrected rain_state sensor handling to only recognize valid moisture sensor values ("wet" or "dry")
  - Removed invalid rain_state values: "rain", "drizzle", "precipitation" which are not supported by binary moisture sensors
  - Updated both weather_analysis.py and weather_detector.py to use proper boolean moisture sensor logic
  - Fixed test cases to use correct "Wet" state instead of invalid "Rain" state
- **Enhanced Fog Detection**: Significantly improved fog vs precipitation detection when moisture sensor shows "wet"
  - Added intelligent two-stage detection: checks for fog conditions first when rain_state="wet" but rain_rate is low
  - Prevents false precipitation alerts when fog causes moisture sensor to read "wet"
  - Maintains accurate precipitation detection while enabling proper fog identification
  - Addresses real-world scenario where fog moisture triggers wet sensor but shouldn't be classified as rain

### Technical Improvements

- **Smart Moisture Analysis**: Implemented sophisticated logic to distinguish between precipitation moisture and fog moisture
- **Priority-Based Detection**: Enhanced the weather detection algorithm priority system to handle ambiguous wet sensor readings
- **Test Coverage**: Updated test suite to validate fog vs precipitation scenarios with comprehensive edge case testing
- **Code Quality**: Improved comments and documentation for moisture sensor handling logic

### Breaking Changes

- None - all changes are backward compatible and improve accuracy of existing functionality

## 1.1.0 (2025-09-21)

### Features

- **Major Code Refactoring**: Split monolithic weather_detector.py (~1300 lines) into focused, maintainable modules
- **Modular Architecture**: Improved code organization with separate concerns:
  - `weather_utils.py`: Unit conversion functions (Celsius, hPa, km/h)
  - `weather_analysis.py`: Meteorological algorithms and trend analysis
  - `weather_forecast.py`: Advanced forecasting with historical patterns
  - `weather_detector.py`: Core integration and orchestration (refactored)
- **Enhanced Test Coverage**: Comprehensive test suites for each module (64 total tests)
- **Improved Maintainability**: Better separation of concerns and code reusability
- **Future-Ready Architecture**: Easier to extend with new features and algorithms

### Technical Improvements

- **Code Quality**: All pre-commit hooks pass (black, isort, flake8)
- **Test Organization**: Split monolithic test file into focused test modules matching the new architecture
- **Performance**: Maintained all original functionality while improving code structure
- **Documentation**: Updated code documentation and module organization
- **Backward Compatibility**: All existing functionality preserved

### Bug Fixes

- Fixed test entity ID mappings to match configuration options
- Corrected forecast temperature bounds and expectations
- Resolved precipitation test logic and seasonal adjustment types
- Fixed unit conversion precision expectations in tests

## 1.0.0 (2025-09-19)

### Features

- Initial release of Micro Weather Station integration
- Weather entity with intelligent condition detection based on real sensor data
- Individual sensor entities that relay data from your configured weather sensors
- Priority-based weather detection algorithm using precipitation, wind, solar radiation, and environmental data
- Support for multiple weather conditions (sunny, cloudy, partly cloudy, rainy, snowy, stormy, foggy)
- Intelligent weather condition detection using your existing sensor infrastructure
- HACS compatibility with proper manifest and structure
- Configuration flow for sensor entity selection through Home Assistant UI
- Options flow for modifying sensor mappings after setup
- Comprehensive documentation and automation examples
- MIT license for open source distribution

### Technical Details

- Built following Home Assistant integration best practices
- Uses DataUpdateCoordinator for efficient sensor data management
- Implements proper async/await patterns for sensor state reading
- Includes comprehensive logging for debugging
- Supports both weather entity and individual sensor entities
- Weather conditions update based on real-time sensor data analysis
- Data updates every 30 seconds by default (configurable)
- Includes proper device information for device registry
- Supports translations and internationalization
- Compatible with Home Assistant 2023.1+
- Handles unit conversions and data validation for sensor inputs
