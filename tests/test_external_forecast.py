"""Tests for the optional forecast from another weather entity."""

import asyncio
from datetime import datetime, timedelta

from homeassistant.components.weather import Forecast, WeatherEntity
from homeassistant.const import UnitOfPrecipitationDepth, UnitOfSpeed, UnitOfTemperature
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.micro_weather.const import DOMAIN
from custom_components.micro_weather.external_forecast import (
    FETCH_TIMEOUT,
    ExternalForecast,
    build_daily,
    build_hourly,
    day_of,
    fill_daily,
)

OWN = "weather.micro_weather_station"
PROVIDER = "weather.provider"
TEMP = "sensor.temp"
LOCAL_ONLY = {"daily_forecast_source": "local", "hourly_forecast_source": "local"}

FIELDS = (
    "condition",
    "is_daytime",
    "native_temperature",
    "native_templow",
    "native_precipitation",
    "precipitation_probability",
    "native_wind_speed",
    "native_wind_gust_speed",
    "wind_bearing",
    "humidity",
    "cloud_coverage",
    "uv_index",
)


@pytest.fixture(autouse=True)
async def noon(hass, freezer):
    """Run at noon on Tuesday 2026-06-23 in Los Angeles (UTC-7)."""
    await hass.config.async_set_time_zone("America/Los_Angeles")
    freezer.move_to("2026-06-23 19:00:00+00:00")


def local(day, hour=0, minute=0):
    """Return a local time in June 2026."""
    return datetime(2026, 6, day, hour, minute, tzinfo=dt_util.get_default_time_zone())


def row(when, high=None, **values):
    """Return a forecast row in native units with every field present."""
    return {
        **dict.fromkeys(FIELDS),
        "datetime": when if isinstance(when, str) else when.isoformat(),
        "native_temperature": high,
        **values,
    }


def hours(start, count, step=1, temperature=lambda moment: 20.0, **values):
    """Return a run of hourly rows."""
    moments = [start + timedelta(hours=step * i) for i in range(count)]
    return [row(m, temperature(dt_util.as_local(m)), **values) for m in moments]


def daily(external, now, measured=None):
    """Build the daily rows and index them by day of the month."""
    return {
        dt_util.parse_datetime(r["datetime"]).day: r
        for r in build_daily(ExternalForecast(PROVIDER, **external), now, measured)
    }


class Provider(WeatherEntity):
    """A weather service that shows °F, mph and inches."""

    _attr_native_temperature_unit = UnitOfTemperature.FAHRENHEIT
    _attr_native_wind_speed_unit = UnitOfSpeed.MILES_PER_HOUR
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.INCHES
    _attr_condition = "sunny"
    _attr_native_temperature = 70.0
    _attr_should_poll = False

    def __init__(self, daily=None, hourly=None, twice_daily=None):
        """Store the forecasts; an exception is raised, None is unsupported."""
        self.entity_id = PROVIDER
        self._attr_unique_id = "provider"
        self.forecasts = {"daily": daily, "hourly": hourly, "twice_daily": twice_daily}
        self._attr_supported_features = sum(
            feature
            for feature, kind in ((1, "daily"), (2, "hourly"), (4, "twice_daily"))
            if self.forecasts[kind] is not None
        )

    async def _get(self, kind):
        value = self.forecasts[kind]
        if isinstance(value, Exception):
            raise value
        if value == "hang":
            await asyncio.sleep(3600)
        return value

    async def async_forecast_daily(self):
        """Return the daily forecast."""
        return await self._get("daily")

    async def async_forecast_hourly(self):
        """Return the hourly forecast."""
        return await self._get("hourly")

    async def async_forecast_twice_daily(self):
        """Return the day and night forecast."""
        return await self._get("twice_daily")


def cold_front():
    """Return three days of falling temperatures without lows."""
    return [
        Forecast(
            datetime=local(day, 7).isoformat(),
            condition=condition,
            native_temperature=high,
            native_precipitation=rain,
            native_wind_speed=10.0,
        )
        for day, condition, high, rain in (
            (23, "sunny", 64.0, 0.0),
            (24, "rainy", 38.0, 1.0),
            (25, "snowy", 35.0, None),
        )
    ]


def next_hours():
    """Return twelve hours that started at 10:00, two hours ago."""
    return [
        Forecast(
            datetime=(local(23, 10) + timedelta(hours=i)).isoformat(),
            condition="cloudy",
            native_temperature=50.0 + i,
            native_precipitation=0.0,
        )
        for i in range(12)
    ]


async def add_provider(hass, provider):
    """Add the service to Home Assistant."""
    assert await async_setup_component(hass, "weather", {})
    await hass.data["entity_components"]["weather"].async_add_entities([provider])
    await hass.async_block_till_done(wait_background_tasks=True)


async def start(hass, **options):
    """Set up this integration with a temperature sensor."""
    hass.states.async_set(TEMP, "68", {"unit_of_measurement": "°F"})
    entry = MockConfigEntry(
        domain=DOMAIN, options={"outdoor_temp_sensor": TEMP, **options}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def forecast(hass, kind):
    """Read our own forecast the way dashboards do (metric units)."""
    response = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": OWN, "type": kind},
        blocking=True,
        return_response=True,
    )
    return response[OWN]["forecast"]


def sources(hass):
    """Return the attributes that tell where the forecast comes from."""
    return {
        key: value
        for key, value in hass.states.get(OWN).attributes.items()
        if key.endswith("_forecast_source")
    }


# --- Through the real service -----------------------------------------------


async def test_cold_front_arrives(hass, enable_custom_integrations):
    """The request in #66: 64 °F today, 38 °F tomorrow, no lows supplied."""
    await add_provider(hass, Provider(daily=cold_front(), hourly=next_hours()))
    await start(hass, forecast_entity=PROVIDER)

    days = await forecast(hass, "daily")
    assert [d["condition"] for d in days] == ["sunny", "rainy", "snowy"]
    highs = [d["temperature"] for d in days]
    assert highs == pytest.approx([17.8, 3.3, 1.7], abs=0.3)
    # The missing low comes from the local day/night difference
    assert all(d["templow"] < d["temperature"] for d in days)
    # 1 inch and 10 mph, and an unknown snow amount stays unknown
    assert days[1]["precipitation"] == pytest.approx(25.4)
    assert days[1]["wind_speed"] == pytest.approx(16.09, abs=0.02)
    assert days[2].get("precipitation") is None

    hourly = await forecast(hass, "hourly")
    assert dt_util.parse_datetime(hourly[0]["datetime"]) == local(23, 12)
    assert len(hourly) == 10
    assert hourly[0]["temperature"] == pytest.approx(11.1, abs=0.1)
    assert sources(hass) == {
        "daily_forecast_source": PROVIDER,
        "hourly_forecast_source": PROVIDER,
    }


async def test_measured_high_reaches_a_forecast_built_from_hours(
    hass, enable_custom_integrations, freezer
):
    """The afternoon's 95 °F is still today's high in the evening."""
    evening = [
        Forecast(
            datetime=(local(23, 20) + timedelta(hours=i)).isoformat(),
            condition="clear-night",
            native_temperature=60.0,
        )
        for i in range(30)
    ]
    hass.states.async_set("sensor.warm", "95", {"unit_of_measurement": "°F"})
    await add_provider(hass, Provider(hourly=evening))
    # get_historical_trends() compares with the system clock, frozen as well
    entry = await start(
        hass, forecast_entity=PROVIDER, outdoor_temp_sensor="sensor.warm"
    )
    freezer.move_to("2026-06-24 04:00:00+00:00")  # 21:00
    hass.states.async_set("sensor.warm", "68", {"unit_of_measurement": "°F"})
    await hass.data[DOMAIN][entry.entry_id].async_refresh()

    days = await forecast(hass, "daily")
    assert [d["temperature"] for d in days] == pytest.approx([35.0, 15.6], abs=0.1)
    assert days[0]["templow"] == pytest.approx(15.6, abs=0.1)


async def test_blank_setting_changes_nothing(hass, enable_custom_integrations):
    """Without an entity the forecast is the local one and nothing is added."""
    provider = Provider(daily=cold_front(), hourly=next_hours())
    await add_provider(hass, provider)
    await start(hass, forecast_entity=None)

    entity = hass.data["entity_components"]["weather"].get_entity(OWN)
    assert await entity.async_forecast_daily() == await entity._async_local_daily()
    assert await entity.async_forecast_hourly() == await entity._async_local_hourly()
    assert len(await forecast(hass, "daily")) == 5
    assert len(await forecast(hass, "hourly")) == 24
    assert sources(hass) == {}


async def test_provider_loads_later_and_goes_away(hass, enable_custom_integrations):
    """The forecast follows the provider without taking extra readings."""
    entry = await start(hass, forecast_entity=PROVIDER)
    assert sources(hass) == LOCAL_ONLY
    assert len(await forecast(hass, "daily")) == 5

    history = hass.data[DOMAIN][entry.entry_id].trends_analyzer._sensor_history
    readings = len(history["outdoor_temp"])
    provider = Provider(daily=cold_front())
    await add_provider(hass, provider)
    # Daily and hourly are reported separately
    assert sources(hass) == {
        "daily_forecast_source": PROVIDER,
        "hourly_forecast_source": "local",
    }
    assert len(await forecast(hass, "daily")) == 3
    assert len(await forecast(hass, "hourly")) == 24

    provider._attr_available = False
    provider.async_write_ha_state()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert sources(hass) == LOCAL_ONLY
    assert len(await forecast(hass, "daily")) == 5
    assert len(history["outdoor_temp"]) == readings


async def test_regular_update_reads_the_provider_again(
    hass, enable_custom_integrations, freezer
):
    """New forecasts and new errors arrive with the next update."""
    provider = Provider(daily=cold_front())
    await add_provider(hass, provider)
    entry = await start(hass, forecast_entity=PROVIDER)
    coordinator = hass.data[DOMAIN][entry.entry_id]

    provider.forecasts["daily"] = cold_front()[:2]
    await coordinator.async_refresh()
    assert len(await forecast(hass, "daily")) == 2

    # One bad answer does not make the forecast jump, a lasting failure does
    provider.forecasts["daily"] = RuntimeError("service down")
    freezer.tick(timedelta(minutes=119))
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert len(await forecast(hass, "daily")) == 2
    freezer.tick(timedelta(minutes=2))
    await coordinator.async_refresh()
    assert sources(hass) == LOCAL_ONLY


@pytest.mark.parametrize(
    "broken", [[], RuntimeError("down"), TimeoutError(), [{"datetime": "nonsense"}]]
)
async def test_one_broken_type_leaves_the_others(
    hass, enable_custom_integrations, broken
):
    """A failing hourly forecast does not affect the daily one."""
    await add_provider(hass, Provider(daily=cold_front(), hourly=broken))
    await start(hass, forecast_entity=PROVIDER)
    assert sources(hass)["daily_forecast_source"] == PROVIDER
    assert sources(hass)["hourly_forecast_source"] == "local"
    assert len(await forecast(hass, "hourly")) == 24


@pytest.mark.parametrize("slow", ["daily", "hourly"])
async def test_slow_forecast_does_not_cost_the_other(
    hass, enable_custom_integrations, freezer, slow
):
    """A type that never answers is local, the other one is still used."""
    forecasts = {"daily": cold_front(), "hourly": next_hours()}
    provider = Provider(**forecasts)
    await add_provider(hass, provider)
    entry = await start(hass, forecast_entity=PROVIDER)

    provider.forecasts[slow] = "hang"
    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator.external_forecast = None  # Nothing to hold on to
    update = hass.async_create_task(coordinator.async_refresh())
    for _ in range(20):
        await asyncio.sleep(0)
    assert not update.done()
    freezer.tick(FETCH_TIMEOUT + 1)  # The event loop uses the frozen clock
    await update

    other = "hourly" if slow == "daily" else "daily"
    assert coordinator.last_update_success
    assert sources(hass) == {
        f"{slow}_forecast_source": "local" if slow == "hourly" else PROVIDER,
        f"{other}_forecast_source": PROVIDER,
    }


async def test_measured_rain_leads_the_current_hour(hass, enable_custom_integrations):
    """Rain falling now replaces only the current hour of the provider."""
    hass.states.async_set("sensor.rain", "5", {"unit_of_measurement": "mm/h"})
    await add_provider(hass, Provider(daily=cold_front(), hourly=next_hours()))
    await start(hass, forecast_entity=PROVIDER, rain_rate_sensor="sensor.rain")

    hourly = await forecast(hass, "hourly")
    assert hourly[0]["condition"] in ("rainy", "pouring", "lightning-rainy")
    assert hourly[0]["precipitation"] == pytest.approx(5.0)
    assert hourly[1]["condition"] == "cloudy"
    assert hourly[1]["precipitation"] == 0


# --- Days from day and night halves -----------------------------------------


def halves(first_day, count, start_with_night=False):
    """Return NWS-like periods: day from 06:00, night from 18:00."""
    rows = []
    for day in range(first_day, first_day + count):
        rows.append(row(local(day, 6), 25.0, is_daytime=True, condition="partlycloudy"))
        rows.append(
            row(local(day, 18), 12.0, is_daytime=False, condition="clear-night")
        )
    return rows[1:] if start_with_night else rows


def test_twice_daily_pairs_day_with_following_night():
    """The low of a day is that of the night after it."""
    rows = halves(23, 3)
    rows[1]["native_precipitation"] = 2.0
    rows[0]["native_precipitation"] = 1.0
    days = daily({"twice_daily": rows}, local(23, 12))
    assert list(days) == [23, 24, 25]
    assert days[23]["native_temperature"] == 25.0
    assert days[23]["native_templow"] == 12.0
    assert days[23]["native_precipitation"] == 3.0
    assert days[23]["condition"] == "partlycloudy"


def test_twice_daily_in_the_evening():
    """With only tonight left, today's high is the measured one."""
    rows = halves(23, 3, start_with_night=True)
    days = daily({"twice_daily": rows}, local(23, 21), (14.0, 27.5))
    assert days[23]["native_temperature"] == 27.5
    assert days[23]["native_templow"] == 12.0
    assert days[23]["condition"] == "sunny"  # never clear-night


def test_twice_daily_after_midnight():
    """The rest of last night is not mistaken for the coming night."""
    overnight = row(local(23, 1), 9.0, is_daytime=False, condition="fog")
    days = daily({"twice_daily": [overnight, *halves(23, 2)]}, local(23, 1, 30))
    assert list(days) == [23, 24]
    assert days[23]["native_templow"] == 12.0
    assert days[23]["condition"] == "partlycloudy"


# --- Days from hourly rows --------------------------------------------------


def warm_day(moment):
    """Return a temperature that peaks at 15:00."""
    return 25.0 - abs(moment.hour - 15)


def test_hourly_in_the_evening_keeps_the_measured_high():
    """At 21:00 the remaining hours say nothing about today's high."""
    rows = hours(local(23, 21), 60, temperature=warm_day, condition="sunny")
    days = daily({"hourly": rows}, local(23, 21), (11.0, 26.0))
    # The 26th is cut off at 09:00 and left out
    assert list(days) == [23, 24, 25]
    assert (days[23]["native_templow"], days[23]["native_temperature"]) == (11.0, 26.0)
    assert (days[24]["native_templow"], days[24]["native_temperature"]) == (10.0, 25.0)


def test_three_hourly_rows_make_full_days():
    """Steps longer than an hour still cover the day."""
    rows = hours(local(23, 12), 12, step=3, condition="cloudy")
    assert list(daily({"hourly": rows}, local(23, 13))) == [23, 24]


@pytest.mark.parametrize(("wet_hours", "expected"), [(2, "sunny"), (4, "rainy")])
def test_condition_of_a_day_from_hourly(wet_hours, expected):
    """A short shower does not make a rainy day, and nights do not count."""
    rows = hours(local(24), 24, condition="sunny", native_precipitation=0.0)
    for entry in rows[10 : 10 + wet_hours]:
        entry.update(condition="rainy", native_precipitation=1.0)
    for entry in rows[:6]:
        entry["condition"] = "clear-night"
    day = daily({"hourly": rows}, local(23, 12))[24]
    assert day["condition"] == expected
    assert day["native_precipitation"] == wet_hours


# --- Times ------------------------------------------------------------------


@pytest.mark.parametrize(
    "when",
    [
        "2026-06-23",  # Open-Meteo
        "2026-06-23T00:00:00+00:00",  # Midnight UTC, the 22nd in Los Angeles
        "2026-06-23T00:00:00Z",
        "2026-06-23T07:00:00+00:00",  # Local midnight
        "2026-06-23T12:00:00",  # No timezone
        "2026-06-23T12:00:00+00:00",
        "2026-06-24T02:00:00+00:00",  # 19:00 local
    ],
)
def test_today_is_kept_whatever_the_timestamp(when):
    """Every way of writing today's date is today."""
    rows = [row("2026-06-22", 1.0), row(when, 20.0)]
    days = daily({"daily": rows}, local(23, 23))
    assert list(days) == [23]
    assert days[23]["native_temperature"] == 20.0
    assert dt_util.parse_datetime(days[23]["datetime"]) == local(23)


@pytest.mark.parametrize("when", [None, 5, "", "soon", "2026-13-45"])
def test_unreadable_time(when):
    """Rows without a usable time are skipped."""
    assert day_of(when) is None


def test_hourly_keeps_the_period_in_progress():
    """A 3-hourly period that started earlier is still current."""
    rows = hours(local(23, 9), 4, step=3, condition="cloudy")
    external = ExternalForecast(PROVIDER, hourly=rows)
    result = build_hourly(external, local(23, 13), ("rainy", 0.0))
    assert [dt_util.parse_datetime(r["datetime"]).hour for r in result] == [12, 15, 18]
    # The rain sensor is wet but measures no amount
    assert result[0]["condition"] == "rainy"
    assert result[0]["native_precipitation"] is None
    assert result[1]["condition"] == "cloudy"


# --- Filling gaps -----------------------------------------------------------


def local_rows(*days):
    """Return local daily rows with a day/night difference of 10 °C."""
    return [
        Forecast(
            datetime=local(day, 12).isoformat(),
            condition="cloudy",
            native_temperature=22.0,
            native_templow=12.0,
            native_precipitation=4.0,
            native_wind_speed=9.0,
            humidity=60,
        )
        for day in days
    ]


def test_gaps_are_filled_from_the_same_day():
    """Missing values come from the local forecast, except the rain amount."""
    days = list(
        daily(
            {
                "daily": [
                    row(local(23), 5.0, condition="sunny"),
                    row(local(24), None, native_templow=-3.0),
                    row(local(30), 7.0, condition="sunny"),
                ]
            },
            local(23, 12),
        ).values()
    )
    first, second, beyond = fill_daily(days, local_rows(23, 24), local(23).date())
    assert (first["native_templow"], first["humidity"]) == (-5.0, 60)
    assert first["native_wind_speed"] == 9.0
    assert first["native_precipitation"] is None
    assert (second["native_temperature"], second["condition"]) == (7.0, "cloudy")
    assert beyond["native_templow"] is None


def test_today_is_added_when_the_provider_starts_tomorrow():
    """The first row is always today, as automations expect."""
    days = list(daily({"daily": [row(local(24), 5.0)]}, local(23, 22)).values())
    result = fill_daily(days, local_rows(23, 24), local(23).date())
    assert [r["native_temperature"] for r in result] == [22.0, 5.0]
    assert len(fill_daily(days, None, local(23).date())) == 1


# --- Settings ---------------------------------------------------------------


async def configure(hass, entry, entity_id):
    """Save the forecast step of the options."""
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "forecast"}
    )
    assert flow["step_id"] == "forecast"
    data = {} if entity_id is None else {"forecast_entity": entity_id}
    result = await hass.config_entries.options.async_configure(flow["flow_id"], data)
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_options_set_and_clear(hass, enable_custom_integrations):
    """The entity can be picked, applied at once and removed again."""
    await add_provider(hass, Provider(daily=cold_front()))
    entry = await start(hass)

    assert (await configure(hass, entry, PROVIDER))["type"] == "menu"
    assert entry.options["forecast_entity"] == PROVIDER
    assert sources(hass)["daily_forecast_source"] == PROVIDER

    assert (await configure(hass, entry, None))["type"] == "menu"
    assert entry.options["forecast_entity"] is None
    assert sources(hass) == {}


async def test_own_entity_is_refused(hass, enable_custom_integrations):
    """Our own forecast cannot feed itself, from any of our entries."""
    from homeassistant.data_entry_flow import InvalidData

    from custom_components.micro_weather.config_flow import _validate_forecast_entity

    entry = await start(hass)
    assert er.async_get(hass).async_get(OWN).platform == DOMAIN
    with pytest.raises(InvalidData):  # The picker does not offer it
        await configure(hass, entry, OWN)
    assert _validate_forecast_entity(hass, OWN) == "forecast_entity_own"


async def test_adding_a_radiation_sensor_keeps_the_entity_online(
    hass, enable_custom_integrations
):
    """The zenith field is not shown on the first visit and must not be cleared."""
    hass.states.async_set("sensor.solar", "600", {"unit_of_measurement": "W/m²"})
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 50.0})
    entry = await start(hass, zenith_max_radiation=1100)

    options = hass.config_entries.options
    flow = await options.async_init(entry.entry_id)
    flow = await options.async_configure(flow["flow_id"], {"next_step_id": "solar"})
    await options.async_configure(
        flow["flow_id"],
        {"solar_radiation_sensor": "sensor.solar", "sun_sensor": "sun.sun"},
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["zenith_max_radiation"] == 1100
    assert hass.states.get(OWN).state not in ("unavailable", "unknown")

    # Earlier versions saved an empty value, and clearing the field does too
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "zenith_max_radiation": None}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(OWN).state not in ("unavailable", "unknown")


async def test_entity_without_forecast_is_refused(hass, enable_custom_integrations):
    """A weather entity that has no forecast gives a clear message."""
    await add_provider(hass, Provider())
    entry = await start(hass)
    result = await configure(hass, entry, PROVIDER)
    assert result["errors"] == {"base": "forecast_entity_unsupported"}
    assert "forecast_entity" not in entry.options


async def test_setup_form_accepts_the_entity(hass, enable_custom_integrations):
    """The entity can be chosen during the first setup too."""
    await add_provider(hass, Provider(daily=cold_front()))
    hass.states.async_set(TEMP, "68", {"unit_of_measurement": "°F"})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"outdoor_temp_sensor": TEMP, "forecast_entity": PROVIDER}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] == "create_entry"
    assert sources(hass)["daily_forecast_source"] == PROVIDER
