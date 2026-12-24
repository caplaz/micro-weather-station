"""Optional forecast from another weather entity.

One station cannot see weather that has not arrived yet, so the user can pick
any other ``weather.*`` entity to supply the coming hours and days. This module
reads it through ``weather.get_forecasts`` and turns it into forecast rows in
this integration's native units (°C, hPa, km/h, mm).

Whenever the entity cannot supply a usable forecast the functions return an
empty list, and the caller uses the local forecast.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
import math
from typing import Any, cast

from homeassistant.components.weather import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_HAIL,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    Forecast,
)
from homeassistant.components.weather.const import WeatherEntityFeature
from homeassistant.const import (
    ATTR_SUPPORTED_FEATURES,
    STATE_UNAVAILABLE,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import (
    DistanceConverter,
    PressureConverter,
    SpeedConverter,
    TemperatureConverter,
)

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

FETCH_TIMEOUT = 10  # seconds, for all forecast types together
# How long the last good answer is used while the entity fails to give a new one
MAX_HOLD = timedelta(hours=2)

DAILY = "daily"
HOURLY = "hourly"
TWICE_DAILY = "twice_daily"

WET_CONDITIONS = frozenset(
    {
        ATTR_CONDITION_HAIL,
        ATTR_CONDITION_LIGHTNING_RAINY,
        ATTR_CONDITION_POURING,
        ATTR_CONDITION_RAINY,
        ATTR_CONDITION_SNOWY,
        ATTR_CONDITION_SNOWY_RAINY,
    }
)

# A day built from hourly rows is wet when at least this much of it is
WET_DAY_MINUTES = 180
# Hours that decide the condition of a day built from hourly rows
DAY_START_HOUR = 6
DAY_END_HOUR = 21

Row = dict[str, Any]


@dataclass(frozen=True)
class ExternalForecast:
    """Forecast rows of the external entity, in native units."""

    entity_id: str
    daily: list[Row] = field(default_factory=list)
    twice_daily: list[Row] = field(default_factory=list)
    hourly: list[Row] = field(default_factory=list)
    # When every type was last read successfully
    read_at: dict[str, datetime] = field(default_factory=dict)


def own_weather_entities(hass: HomeAssistant) -> list[str]:
    """Return the weather entities created by this integration."""
    return [
        entry.entity_id
        for entry in er.async_get(hass).entities.values()
        if entry.platform == DOMAIN and entry.domain == "weather"
    ]


def is_available(state: State | None) -> bool:
    """Return whether the entity can be asked for a forecast.

    An ``unknown`` state only means that the current condition is missing.
    """
    return state is not None and state.state != STATE_UNAVAILABLE


# --- Fetching ---------------------------------------------------------------


async def async_fetch(
    hass: HomeAssistant, entity_id: str, previous: ExternalForecast | None = None
) -> ExternalForecast | None:
    """Read the forecasts of the external entity.

    Never raises: None means that the local forecast has to be used. While the
    entity is available, a type that fails keeps its previous rows for a while,
    so that one bad answer does not make the forecast jump.
    """
    state = hass.states.get(entity_id)
    if state is None or not is_available(state):
        return None

    supported = int(state.attributes.get(ATTR_SUPPORTED_FEATURES) or 0)
    rows: dict[str, list[Row]] = {}

    async def read(forecast_type: str, feature: WeatherEntityFeature) -> None:
        if supported & feature:
            rows[forecast_type] = await _async_fetch_type(hass, state, forecast_type)

    async def read_days() -> None:
        await read(DAILY, WeatherEntityFeature.FORECAST_DAILY)
        if not rows.get(DAILY):
            await read(TWICE_DAILY, WeatherEntityFeature.FORECAST_TWICE_DAILY)

    try:
        async with asyncio.timeout(FETCH_TIMEOUT):
            # Side by side, so that a slow type does not cost the other one
            await asyncio.gather(
                read(HOURLY, WeatherEntityFeature.FORECAST_HOURLY), read_days()
            )
    except TimeoutError:
        # Keep what did arrive
        _LOGGER.debug("%s did not answer in time", entity_id)

    return _hold_failed(
        ExternalForecast(
            entity_id,
            daily=rows.get(DAILY, []),
            twice_daily=rows.get(TWICE_DAILY, []),
            hourly=rows.get(HOURLY, []),
        ),
        previous,
    )


def _hold_failed(
    current: ExternalForecast, previous: ExternalForecast | None
) -> ExternalForecast | None:
    """Keep the recent rows of the types that gave nothing this time."""
    now = dt_util.utcnow()
    rows: dict[str, list[Row]] = {}
    read_at: dict[str, datetime] = {}
    for kind in (DAILY, TWICE_DAILY, HOURLY):
        if found := getattr(current, kind):
            rows[kind], read_at[kind] = found, now
        elif previous and kind in previous.read_at:
            if now - previous.read_at[kind] < MAX_HOLD:
                rows[kind] = getattr(previous, kind)
                read_at[kind] = previous.read_at[kind]
    if not rows:
        return None
    return ExternalForecast(
        current.entity_id,
        daily=rows.get(DAILY, []),
        twice_daily=rows.get(TWICE_DAILY, []),
        hourly=rows.get(HOURLY, []),
        read_at=read_at,
    )


async def _async_fetch_type(
    hass: HomeAssistant, state: State, forecast_type: str
) -> list[Row]:
    """Read one forecast type, or return an empty list."""
    try:
        response = await hass.services.async_call(
            "weather",
            "get_forecasts",
            {"entity_id": state.entity_id, "type": forecast_type},
            blocking=True,
            return_response=True,
        )
        forecast = cast(Any, response)[state.entity_id]["forecast"]
        return [_to_native(hass, state, row) for row in forecast or []]
    except Exception as err:  # Another integration's code can raise anything
        _LOGGER.debug("No %s forecast from %s: %r", forecast_type, state.entity_id, err)
        return []


def _number(value: Any) -> float | None:
    """Return a finite number, or None."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _to_native(hass: HomeAssistant, state: State, row: Row) -> Row:
    """Convert a row from the entity's display units to native units.

    ``weather.get_forecasts`` answers in the units shown in the attributes of
    the entity, which the user can change per entity.
    """
    units = hass.config.units
    attributes = state.attributes

    def converter(
        convert: Callable[[float, str | None, str | None], float],
        attribute: str,
        default: str,
        native: str,
    ) -> Callable[[str], float | None]:
        unit = attributes.get(attribute) or default

        def apply(key: str) -> float | None:
            value = _number(row.get(key))
            return None if value is None else round(convert(value, unit, native), 2)

        return apply

    temperature = converter(
        TemperatureConverter.convert,
        "temperature_unit",
        units.temperature_unit,
        UnitOfTemperature.CELSIUS,
    )
    speed = converter(
        SpeedConverter.convert,
        "wind_speed_unit",
        units.wind_speed_unit,
        UnitOfSpeed.KILOMETERS_PER_HOUR,
    )
    pressure = converter(
        PressureConverter.convert,
        "pressure_unit",
        units.pressure_unit,
        UnitOfPressure.HPA,
    )
    depth = converter(
        DistanceConverter.convert,
        "precipitation_unit",
        units.accumulated_precipitation_unit,
        UnitOfPrecipitationDepth.MILLIMETERS,
    )
    return {
        "datetime": row.get("datetime"),
        "condition": row.get("condition"),
        "is_daytime": row.get("is_daytime"),
        "native_temperature": temperature("temperature"),
        "native_templow": temperature("templow"),
        "native_apparent_temperature": temperature("apparent_temperature"),
        "native_dew_point": temperature("dew_point"),
        "native_pressure": pressure("pressure"),
        "native_wind_speed": speed("wind_speed"),
        "native_wind_gust_speed": speed("wind_gust_speed"),
        "wind_bearing": row.get("wind_bearing"),
        "native_precipitation": depth("precipitation"),
        "precipitation_probability": _number(row.get("precipitation_probability")),
        "humidity": _number(row.get("humidity")),
        "cloud_coverage": _number(row.get("cloud_coverage")),
        "uv_index": _number(row.get("uv_index")),
    }


# --- Time -------------------------------------------------------------------


def _parse_time(value: Any) -> datetime | None:
    """Parse a forecast time; without a timezone it is local time."""
    if not isinstance(value, str):
        return None
    if len(value) <= 10:
        day = dt_util.parse_date(value)
        return dt_util.start_of_local_day(day) if day else None
    moment = dt_util.parse_datetime(value)
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt_util.get_default_time_zone())
    return moment


def day_of(value: Any) -> date | None:
    """Return the calendar day that a daily row stands for.

    Some services stamp a day with midnight UTC. In the Americas that is still
    the evening before, so the written date is used.
    """
    moment = _parse_time(value)
    if moment is None:
        return None
    if moment.utcoffset() == timedelta(0) and (moment.hour, moment.minute) == (0, 0):
        return moment.date()
    return dt_util.as_local(moment).date()


def _with_periods(rows: Iterable[Row]) -> list[tuple[datetime, datetime, Row]]:
    """Return (start, end, row) in time order, for rows with a temperature.

    A period lasts until the next one starts, so "hourly" may be 3-hourly.
    """
    timed = sorted(
        (
            (moment, row)
            for row in rows
            if row["native_temperature"] is not None
            and (moment := _parse_time(row["datetime"])) is not None
        ),
        key=lambda item: item[0],
    )
    result = []
    step = timedelta(hours=1)
    for index, (start, row) in enumerate(timed):
        if index + 1 < len(timed):
            step = timed[index + 1][0] - start
        result.append((start, start + step, row))
    return result


# --- Building the forecast --------------------------------------------------


def build_hourly(
    external: ExternalForecast, now: datetime, rain_now: tuple[str, float] | None
) -> list[Forecast]:
    """Return the external hourly forecast from the current period onward.

    Args:
        external: Forecast of the external entity
        now: Current time
        rain_now: Measured condition and rate (mm/h) while it rains or snows
    """
    result = []
    for start, end, row in _with_periods(external.hourly):
        if end <= now:
            continue
        # Lows and day/night flags belong to the other forecast types
        entry = {
            key: value
            for key, value in row.items()
            if key not in ("native_templow", "is_daytime")
        }
        if rain_now is not None and start <= now:
            condition, rate = rain_now
            entry["condition"] = condition
            if rate > 0:
                entry["native_precipitation"] = max(
                    rate, entry["native_precipitation"] or 0.0
                )
            entry["precipitation_probability"] = 100
        result.append(cast(Forecast, entry))
    return result


def build_daily(
    external: ExternalForecast,
    now: datetime,
    measured_today: tuple[float, float] | None,
) -> list[Row]:
    """Return one row per day from today onward, without filling gaps.

    Args:
        external: Forecast of the external entity
        now: Current time
        measured_today: Lowest and highest temperature (°C) since midnight
    """
    today = dt_util.as_local(now).date()
    days = _days_from_daily(external.daily)
    if not _usable(days, today):
        days = _days_from_twice_daily(external.twice_daily, today, measured_today)
    if not _usable(days, today):
        days = _days_from_hourly(external.hourly, now, measured_today)
    return _usable(days, today)


def _usable(days: dict[date, Row], today: date) -> list[Row]:
    """Return the days from today onward that have a temperature."""
    return [
        {
            **row,
            # Local midnight, so every dashboard shows the right weekday
            "datetime": dt_util.start_of_local_day(day).isoformat(),
        }
        for day, row in sorted(days.items())
        if day >= today
        and (row["native_temperature"] is not None or row["native_templow"] is not None)
    ]


def _day_condition(condition: str | None) -> str | None:
    """A daily row never shows a night condition."""
    if condition == ATTR_CONDITION_CLEAR_NIGHT:
        return ATTR_CONDITION_SUNNY
    return condition


def _days_from_daily(rows: list[Row]) -> dict[date, Row]:
    """Index the daily rows by calendar day."""
    days: dict[date, Row] = {}
    for row in rows:
        if (day := day_of(row["datetime"])) is not None and day not in days:
            days[day] = {
                key: value for key, value in row.items() if key != "is_daytime"
            }
            days[day]["condition"] = _day_condition(row["condition"])
    return days


def _days_from_twice_daily(
    rows: list[Row], today: date, measured_today: tuple[float, float] | None
) -> dict[date, Row]:
    """Pair every day half with the night that follows it."""
    halves: dict[date, dict[bool, Row]] = {}
    for row in rows:
        if (moment := _parse_time(row["datetime"])) is None:
            continue
        local = dt_util.as_local(moment)
        is_day = row["is_daytime"]
        if is_day is None:
            is_day = DAY_START_HOUR <= local.hour < 18
        # A night that starts after midnight still belongs to the day before
        early = not is_day and local.hour < 12
        day = local.date() - timedelta(days=1) if early else local.date()
        halves.setdefault(day, {}).setdefault(bool(is_day), row)

    days: dict[date, Row] = {}
    for day, parts in halves.items():
        daytime, night = parts.get(True), parts.get(False)
        row = _combine([part for part in (daytime, night) if part])
        row["native_temperature"] = daytime["native_temperature"] if daytime else None
        row["native_templow"] = _night_low(daytime, night)
        row["condition"] = _day_condition(
            (daytime or {}).get("condition") or (night or {}).get("condition")
        )
        if day == today and daytime is None and measured_today:
            # The day half is over, so its high has been measured
            row["native_temperature"] = measured_today[1]
        days[day] = row
    return days


def _night_low(daytime: Row | None, night: Row | None) -> float | None:
    """Return the low of the night, or the one given with the day half."""
    if night:
        if night["native_templow"] is not None:
            return cast(float, night["native_templow"])
        if night["native_temperature"] is not None:
            return cast(float, night["native_temperature"])
    return daytime["native_templow"] if daytime else None


def _days_from_hourly(
    rows: list[Row], now: datetime, measured_today: tuple[float, float] | None
) -> dict[date, Row]:
    """Group the hourly rows by local day."""
    groups: dict[date, list[tuple[datetime, datetime, Row]]] = {}
    for start, end, row in _with_periods(rows):
        if end > now:
            groups.setdefault(dt_util.as_local(start).date(), []).append(
                (start, end, row)
            )

    today = dt_util.as_local(now).date()
    days: dict[date, Row] = {}
    for day, periods in groups.items():
        midnight = dt_util.start_of_local_day(day + timedelta(days=1))
        if day != today and periods[-1][1] < midnight:
            continue  # The forecast ends during this day
        temperatures = [row["native_temperature"] for _, _, row in periods]
        if day == today and measured_today:
            # Only the remaining hours are forecast, the rest was measured
            temperatures.extend(measured_today)
        result = _combine([row for _, _, row in periods])
        result["native_temperature"] = max(temperatures)
        result["native_templow"] = min(temperatures)
        result["condition"] = _condition_of_day(periods)
        days[day] = result
    return days


def _condition_of_day(periods: list[tuple[datetime, datetime, Row]]) -> str | None:
    """Return the condition that describes a day of hourly rows."""
    daytime = [
        period
        for period in periods
        if DAY_START_HOUR <= dt_util.as_local(period[0]).hour < DAY_END_HOUR
    ]
    # Counted in minutes, because a period may be shorter or longer than an hour
    wet: Counter[str] = Counter()
    dry: Counter[str] = Counter()
    for start, end, row in daytime or periods:
        if condition := _day_condition(row["condition"]):
            minutes = int((end - start).total_seconds() // 60)
            (wet if condition in WET_CONDITIONS else dry)[condition] += minutes
    if wet and (not dry or sum(wet.values()) >= WET_DAY_MINUTES):
        return wet.most_common(1)[0][0]
    return dry.most_common(1)[0][0] if dry else None


def _combine(rows: list[Row]) -> Row:
    """Merge the values of several periods, except temperature and condition."""

    def values(key: str) -> list[float]:
        return [row[key] for row in rows if row[key] is not None]

    def merged(key: str, merge: Callable[[list[float]], float]) -> float | None:
        found = values(key)
        return round(merge(found), 2) if found else None

    def mean(found: list[float]) -> float:
        return round(sum(found) / len(found))

    windiest = max(rows, key=lambda row: row["native_wind_speed"] or 0.0)
    return {
        "native_precipitation": merged("native_precipitation", sum),
        "precipitation_probability": merged("precipitation_probability", max),
        "native_wind_speed": merged("native_wind_speed", max),
        "native_wind_gust_speed": merged("native_wind_gust_speed", max),
        "wind_bearing": windiest["wind_bearing"],
        "humidity": merged("humidity", mean),
        "cloud_coverage": merged("cloud_coverage", mean),
        "uv_index": merged("uv_index", max),
    }


def fill_daily(
    days: list[Row], local_rows: list[Forecast] | None, today: date
) -> list[Forecast]:
    """Fill gaps in the external days from the station's own forecast.

    The rain amount stays empty when it is missing: the local amount belongs to
    the local condition and could contradict the external one.
    """
    local = {day_of(row["datetime"]): row for row in local_rows or []}
    result = [
        cast(Forecast, _fill_day(row, local.get(day_of(row["datetime"]))))
        for row in days
    ]
    # In the evening some services already start with tomorrow
    first = day_of(days[0]["datetime"]) if days else None
    if first == today + timedelta(days=1) and today in local:
        result.insert(0, local[today])
    return result


def _fill_day(row: Row, local: Forecast | None) -> Row:
    """Fill one day; days beyond the local forecast stay as they are."""
    if local is None:
        return row
    filled = dict(row)
    for key in ("condition", "humidity", "native_wind_speed"):
        if filled.get(key) is None:
            filled[key] = local.get(key)

    local_high, local_low = local.get("native_temperature"), local.get("native_templow")
    if local_high is not None and local_low is not None:
        # Use the local day/night difference, not the local value: ahead of a
        # cold front the local low can be warmer than the external high
        spread = max(0.0, local_high - local_low)
        if filled["native_templow"] is None:
            filled["native_templow"] = round(filled["native_temperature"] - spread, 1)
        elif filled["native_temperature"] is None:
            filled["native_temperature"] = round(filled["native_templow"] + spread, 1)
    return filled
