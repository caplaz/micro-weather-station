"""Test that past readings survive a restart or a settings change."""

from datetime import datetime, timedelta
from unittest.mock import patch

from homeassistant.helpers.sun import get_astral_location
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.micro_weather import MicroWeatherCoordinator
from custom_components.micro_weather.analysis.solar import SolarAnalyzer
from custom_components.micro_weather.const import DOMAIN

TEMP = "sensor.temp"
SOLAR = "sensor.solar"
RAIN_STATE = "sensor.rain_state"
OPTIONS = {
    "outdoor_temp_sensor": TEMP,
    "solar_radiation_sensor": SOLAR,
    "rain_state_sensor": RAIN_STATE,
    "sun_sensor": "sun.sun",
    "update_interval": 5.0,
}


@pytest.fixture(autouse=True)
def night(freezer):
    """Run every test at 23:00 at the test location (San Diego)."""
    freezer.move_to("2026-06-21 06:00:00+00:00")


def record(hass, entity_id, value, ago, unit=None):
    """Write a state as if it had been reported in the past."""
    hass.states.async_set(
        entity_id,
        str(value),
        {"unit_of_measurement": unit} if unit else {},
        timestamp=(dt_util.utcnow() - ago).timestamp(),
    )


def record_sunny_day(hass, zenith=1000.0):
    """Record the radiation of the past day under a clear sky."""
    location, height = get_astral_location(hass)
    model = SolarAnalyzer(None, zenith)
    for minutes in range(24 * 60, 0, -10):
        ago = timedelta(minutes=minutes)
        moment = dt_util.utcnow() - ago
        sun = location.solar_elevation(moment, height)
        value = model._calculate_clear_sky_max_radiation(sun, moment) if sun > 0 else 0
        record(hass, SOLAR, round(value, 1), ago, "W/m²")
    record(hass, "sun.sun", "below_horizon", timedelta(0))
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -30.0})


async def start(hass, **options):
    """Start the integration's coordinator as after a restart."""
    entry = MockConfigEntry(domain=DOMAIN, options={**OPTIONS, **options})
    coordinator = MicroWeatherCoordinator(hass, entry)
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    return coordinator


@pytest.mark.parametrize(
    ("unit", "low", "now"), [("°F", 50.0, 70.0), ("°C", 10.0, 21.1)]
)
async def test_restart_keeps_the_measured_low(recorder_mock, hass, unit, low, now):
    """The low of last night is still known after a restart."""
    record(hass, TEMP, now, timedelta(hours=40), unit)
    record(hass, TEMP, low, timedelta(hours=17), unit)
    record(hass, TEMP, "unavailable", timedelta(hours=16), unit)
    record(hass, TEMP, now, timedelta(hours=14), unit)
    await async_wait_recording_done(hass)

    trends = (await start(hass)).trends_analyzer
    day = trends.get_historical_trends("outdoor_temp", 24)
    assert day["min"] == 50.0
    assert day["max"] == pytest.approx(70.0, abs=0.1)
    assert day["span_hours"] > 23

    history = trends._sensor_history["outdoor_temp"]
    times = [entry["timestamp"] for entry in history]
    assert times == sorted(times)
    # Nothing is made up while the sensor was unavailable
    gap = datetime.now() - timedelta(hours=15)
    assert not [t for t in times if abs(t - gap) < timedelta(minutes=50)]


async def test_restart_at_night_remembers_a_clear_afternoon(recorder_mock, hass):
    """A clear afternoon still gives a clear night after a restart.

    The humid air would read as cloudy without the afternoon's readings.
    """
    record(hass, "sensor.humidity", 95, timedelta(hours=30), "%")
    record(hass, TEMP, 70, timedelta(hours=30), "°F")
    record_sunny_day(hass)
    await async_wait_recording_done(hass)

    coordinator = await start(hass, humidity_sensor="sensor.humidity")
    assert coordinator.data["condition"] == "clear-night"


async def test_rainy_afternoon_is_a_cloudy_night(recorder_mock, hass):
    """Rain counts as overcast, whatever the radiation was."""
    record(hass, TEMP, 70, timedelta(hours=30), "°F")
    record_sunny_day(hass, zenith=300.0)
    record(hass, RAIN_STATE, "Wet", timedelta(hours=10))
    record(hass, RAIN_STATE, "Dry", timedelta(hours=2))
    await async_wait_recording_done(hass)

    coordinator = await start(hass)
    assert coordinator.core_analyzer._evening_cloud_cover() == 100.0
    assert coordinator.data["condition"] == "cloudy"


async def test_new_settings_apply_to_everything(
    recorder_mock, hass, enable_custom_integrations, caplog
):
    """Changed settings recalculate the evening sky and reach the forecast."""
    record(hass, TEMP, 70, timedelta(hours=30), "°F")
    record_sunny_day(hass)
    await async_wait_recording_done(hass)

    entry = MockConfigEntry(
        domain=DOMAIN, options={**OPTIONS, "zenith_max_radiation": 1500.0}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    old = hass.data[DOMAIN][entry.entry_id]
    assert old.data["condition"] != "clear-night"

    hass.config_entries.async_update_entry(
        entry,
        options={**OPTIONS, "zenith_max_radiation": 1000.0, "update_interval": 10.0},
    )
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert coordinator is not old
    assert coordinator.data["condition"] == "clear-night"
    assert coordinator.update_interval == timedelta(minutes=10)

    # The hourly forecast must not keep reading the replaced history
    entity = hass.data["entity_components"]["weather"].get_entity(
        "weather.micro_weather_station"
    )
    assert entity._hourly_generator.trends_analyzer is coordinator.trends_analyzer
    assert entity._meteorological_analyzer.solar_analyzer is coordinator.solar_analyzer
    assert await hass.config_entries.async_unload(entry.entry_id)

    # Too low a value must not log the calibration hint for every old reading
    await start(hass, zenith_max_radiation=500.0)
    assert "Consider increasing" not in caplog.text


async def test_fast_sensor_still_covers_two_days(recorder_mock, hass):
    """A sensor that reports often must not push out the older readings."""
    for minutes in range(48 * 60 + 5, 0, -1):
        record(hass, TEMP, 60 + minutes % 7, timedelta(minutes=minutes), "°F")
    await async_wait_recording_done(hass)

    coordinator = await start(hass)
    history = coordinator.trends_analyzer._sensor_history["outdoor_temp"]
    assert history[-1]["timestamp"] - history[0]["timestamp"] > timedelta(hours=47)


async def test_works_without_recorder(hass):
    """Without a recorder the history simply starts empty."""
    record(hass, TEMP, 70, timedelta(0), "°F")
    coordinator = await start(hass)
    assert len(coordinator.trends_analyzer._sensor_history["outdoor_temp"]) == 1


async def test_failed_query_does_not_block_setup(recorder_mock, hass, caplog):
    """A database error is logged and the integration still starts."""
    record(hass, TEMP, 70, timedelta(0), "°F")
    with patch(
        "homeassistant.components.recorder.history.get_significant_states",
        side_effect=RuntimeError("database locked"),
    ):
        coordinator = await start(hass)
    assert coordinator.data["temperature"] == pytest.approx(21.1)
    assert "Could not restore past readings" in caplog.text


@pytest.mark.parametrize(
    ("saved", "minutes"), [(15.0, 15), (1.0, 1), (30, 30), (0, 5), (90, 5), (None, 5)]
)
async def test_update_interval_setting_is_used(hass, saved, minutes):
    """The form saves floats, which must be accepted."""
    record(hass, TEMP, 70, timedelta(0), "°F")
    coordinator = await start(hass, update_interval=saved)
    assert coordinator.update_interval == timedelta(minutes=minutes)
    history = coordinator.trends_analyzer._sensor_history["outdoor_temp"]
    assert history.maxlen == max(192, 48 * 60 // minutes)
