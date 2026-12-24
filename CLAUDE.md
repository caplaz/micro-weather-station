# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Tests
python -m pytest tests/ -v                                          # full suite
python -m pytest tests/test_weather_detector.py -v                 # single file
python -m pytest tests/test_analysis_core.py::ClassName::test_name # single test

# Formatting & lint (must pass CI)
black custom_components/
isort custom_components/
flake8 custom_components/ --max-complexity=10 --max-line-length=88
mypy custom_components/ --ignore-missing-imports
bandit -r custom_components/

# CI check (non-destructive)
black --check --diff custom_components/
isort --check-only --diff custom_components/
```

Pre-commit hooks enforce black, isort, and flake8 automatically.

## Architecture

The integration lives entirely in `custom_components/micro_weather/`. It reads HA sensor entities, derives weather conditions and forecasts through a modular analyzer pipeline, and exposes one weather entity (`sensor.py` exists but its platform is not loaded).

### Data flow

```
HA sensor entities (15 configurable inputs)
    ↓
WeatherDetector.get_weather_data()          ← orchestrator in weather_detector.py
    ├─ TrendsAnalyzer                       ← stores 48h of readings (576 at 5 min; 192 minimum)
    ├─ AtmosphericAnalyzer                  ← pressure correction, fog scoring
    ├─ SolarAnalyzer                        ← cloud cover from solar radiation vs. clear-sky model
    └─ WeatherConditionAnalyzer             ← 7-priority condition determination (see below)
    ↓
MeteorologicalAnalyzer                      ← atmospheric stability, wind, moisture state
    ↓
DailyForecastGenerator + HourlyForecastGenerator
    ↓
external_forecast.py                        ← optional: rows from another weather entity
    ↓
MicroWeatherEntity (weather.py)
```

The coordinator (`__init__.py` → `MicroWeatherCoordinator`) drives periodic updates (default 5 min) and calls `WeatherDetector`.

### Weather condition priority (WeatherConditionAnalyzer)

Conditions are resolved top-down; the first match wins:

| Priority | Condition |
|----------|-----------|
| 0 | Lightning sensor active (Ecowitt WH57 or similar) |
| 1 | Precipitation (rain, snow, thunderstorm with rain) |
| 2 | Fog (score from humidity, dewpoint spread, wind, solar radiation) |
| 3 | Strong wind without precipitation (`windy`) |
| 4 | Daytime sky from cloud cover (`windy` only if sunny) |
| 5 | Twilight |
| 6 | Night sky, carried over from the late afternoon |

### Key files

| File | Role |
|------|------|
| `weather_detector.py` | Orchestrator; entry point for all analysis |
| `analysis/core.py` | `WeatherConditionAnalyzer` — priority-based condition logic |
| `analysis/atmospheric.py` | Pressure trends, altitude correction, fog scoring |
| `analysis/solar.py` | Clear-sky model, cloud cover estimation |
| `analysis/trends.py` | 48h historical data storage and pattern queries |
| `forecast/meteorological.py` | Atmospheric stability, moisture, wind state |
| `forecast/daily.py` | 5-day pressure-trend-driven forecast |
| `forecast/hourly.py` | 24h micro-evolution forecast |
| `forecast/evolution.py` | Weather system transitions + confidence dampening |
| `meteorological_constants.py` | Physics constants and thresholds (35KB — the source of truth for all tunable values) |
| `external_forecast.py` | Optional forecast from another `weather.*` entity, with the local forecast as the fallback |
| `history.py` | Reloads the last 48h of readings from the recorder at startup (an options change reloads the entry) |
| `weather_utils.py` | Unit conversions (temp, pressure, wind, altitude) |
| `config_flow.py` | HA config UI; sensor entity mapping, altitude, forecast entity |

### Algorithm documentation

Two detailed design docs exist at the repo root:
- `WEATHER_DETECTION_ALGORITHM.md` — detection logic
- `WEATHER_FORECAST_ALGORITHM.md` — forecasting principles

Read these before modifying analyzer logic or threshold values.

### Testing notes

- All tests are `async`; `asyncio_mode=auto` is set in `pyproject.toml` — no `@pytest.mark.asyncio` needed.
- CI runs everything except `test_config_flow.py` (it requires a heavier HA setup).
- `conftest.py` provides `mock_config_entry`, `mock_sensor_data` (imperial units: °F/inHg/mph), and `mock_hass` fixtures.
- Only `outdoor_temperature` sensor is required; all others are optional with graceful degradation.
