"""Rebuild the trend window from the Home Assistant recorder.

The detector keeps its last 48 hours of readings in memory, so a restart or a
settings change would otherwise leave the forecast without last night's low and
the night sky without the afternoon it is based on.
"""

from bisect import bisect_left, bisect_right
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers.sun import get_astral_location
from homeassistant.util import dt as dt_util

from .const import (
    KEY_DEWPOINT,
    KEY_HUMIDITY,
    KEY_OUTDOOR_TEMP,
    KEY_PRESSURE,
    KEY_RAIN_RATE,
    KEY_RAIN_STATE,
    KEY_SOLAR_LUX_INTERNAL,
    KEY_SOLAR_RADIATION,
    KEY_SUN,
    KEY_UV_INDEX,
    KEY_WIND_DIRECTION,
    KEY_WIND_GUST,
    KEY_WIND_SPEED,
)
from .weather_detector import WeatherDetector

_LOGGER = logging.getLogger(__name__)

RESTORED_KEYS = (
    KEY_OUTDOOR_TEMP,
    KEY_HUMIDITY,
    KEY_DEWPOINT,
    KEY_PRESSURE,
    KEY_WIND_SPEED,
    KEY_WIND_DIRECTION,
    KEY_WIND_GUST,
    KEY_RAIN_RATE,
    KEY_RAIN_STATE,
    KEY_SOLAR_RADIATION,
    KEY_SOLAR_LUX_INTERNAL,
    KEY_UV_INDEX,
)


async def async_restore_history(
    hass: HomeAssistant, detector: WeatherDetector, update_interval: int
) -> None:
    """Fill a new detector with the readings the recorder has kept.

    Nothing is restored without a recorder, or for sensors excluded from it.
    A failure is logged and never blocks the integration.

    Args:
        hass: Home Assistant instance
        detector: Newly created detector with empty history
        update_interval: Minutes between two readings
    """
    if "recorder" not in hass.config.components:
        return

    # Imported here because the recorder is optional
    from homeassistant.components.recorder import get_instance  # type: ignore

    try:
        await get_instance(hass).async_add_executor_job(
            _restore_history, hass, detector, update_interval
        )
    except Exception:
        _LOGGER.warning(
            "Could not restore past readings, starting without them", exc_info=True
        )


def _restore_history(
    hass: HomeAssistant, detector: WeatherDetector, update_interval: int
) -> None:
    """Read past states and replay them at the update interval."""
    from homeassistant.components.recorder.history import get_significant_states

    entities = {
        key: entity_id
        for key in RESTORED_KEYS
        if (entity_id := detector.sensors.get(key))
    }
    if not entities:
        return

    # The analyzers work with naive system time, so keep both clocks in step
    now_utc = dt_util.utcnow()
    now_local = datetime.now()
    window = timedelta(hours=detector.HISTORY_RETENTION_HOURS)
    states = get_significant_states(
        hass,
        now_utc - window,
        now_utc,
        list(set(entities.values())),
        significant_changes_only=False,
    )
    timelines = {
        key: _timeline(key, states.get(entity_id, []))
        for key, entity_id in entities.items()
    }

    offline = _offline_periods(hass, timelines)

    location, elevation = get_astral_location(hass)
    step = timedelta(minutes=update_interval)
    for steps_ago in range(window // step, 0, -1):
        age = steps_ago * step
        moment = now_utc - age
        if any(start < moment.timestamp() < end for start, end in offline):
            continue
        reading = _reading_at(timelines, moment.timestamp())
        if not reading:
            continue
        # sun.sun's elevation is never recorded, so it is calculated
        if detector.sensors.get(KEY_SUN):
            reading["solar_elevation"] = location.solar_elevation(moment, elevation)
        detector.restore_reading(reading, now_local - age)


def _offline_periods(
    hass: HomeAssistant,
    timelines: dict[str, tuple[list[float], list[dict[str, Any] | None]]],
) -> list[tuple[float, float]]:
    """Return when Home Assistant was not running, as timestamps.

    The last value before a shutdown says nothing about the hours after it.
    """
    from homeassistant.components.recorder.db_schema import RecorderRuns
    from homeassistant.components.recorder.models import process_timestamp
    from homeassistant.helpers.recorder import session_scope

    with session_scope(hass=hass, read_only=True) as session:
        runs = [
            (
                process_timestamp(run.start).timestamp(),
                process_timestamp(run.end).timestamp() if run.end else None,
                run.closed_incorrect,
            )
            for run in session.query(RecorderRuns).order_by(RecorderRuns.start)
        ]

    recorded = sorted(moment for times, _ in timelines.values() for moment in times)
    periods = []
    for (_, end, crashed), (next_start, _, _) in zip(runs, runs[1:]):
        if crashed or end is None:
            # The end was not saved, so take the last value before the next start
            index = bisect_left(recorded, next_start) - 1
            end = recorded[index] if index >= 0 else next_start
        periods.append((end, next_start))
    return periods


def _timeline(
    key: str, states: list[Any]
) -> tuple[list[float], list[dict[str, Any] | None]]:
    """Return the times and parsed readings of one sensor, oldest first."""
    return (
        [state.last_updated.timestamp() for state in states],
        [_parse_state(key, state) for state in states],
    )


def _parse_state(key: str, state: State) -> dict[str, Any] | None:
    """Convert a recorded state to detector input, or None if unusable."""
    if key == KEY_RAIN_STATE:
        return {key: state.state.lower()}
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return {
        key: value,
        f"{key}_unit": state.attributes.get(ATTR_UNIT_OF_MEASUREMENT),
    }


def _reading_at(
    timelines: dict[str, tuple[list[float], list[dict[str, Any] | None]]],
    timestamp: float,
) -> dict[str, Any]:
    """Return what every sensor was showing at a moment.

    A value holds until the next one, because steady sensors are recorded only
    when they change. Times when Home Assistant was off are left out before.
    """
    reading: dict[str, Any] = {}
    for times, values in timelines.values():
        index = bisect_right(times, timestamp) - 1
        if index >= 0 and (value := values[index]) is not None:
            reading.update(value)
    return reading
