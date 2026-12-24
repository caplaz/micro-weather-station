"""Micro Weather Station integration for Home Assistant.

This integration creates a smart weather station by analyzing existing sensor data
to determine accurate weather conditions for specific locations and microclimates.

The integration provides:
- Weather entity with current conditions and intelligent forecasts
- Support for multiple sensor types (temperature, humidity, pressure, wind, etc.)
- Advanced weather detection algorithms using real sensor data
- Multi-language support

Author: caplaz
License: MIT
"""

import asyncio
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_FORECAST_ENTITY,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
)
from .external_forecast import ExternalForecast, async_fetch, is_available
from .weather_utils import normalize_update_interval

if TYPE_CHECKING:
    from .weather_detector import WeatherDetector

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.WEATHER
]  # Removed sensor platform to avoid duplication


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Micro Weather Station from a config entry.

    This function initializes the integration by:
    1. Creating a data coordinator for managing sensor updates
    2. Setting up the weather platform
    3. Registering update listeners for configuration changes

    Args:
        hass: Home Assistant instance
        entry: Configuration entry containing user settings

    Returns:
        bool: True if setup was successful, False otherwise

    Raises:
        ConfigEntryNotReady: If required sensors are not available
    """
    _LOGGER.info("Setting up Micro Weather Station integration")

    # Create coordinator for managing updates
    coordinator = MicroWeatherCoordinator(hass, entry)
    # Attempt an initial refresh; if it fails, signal ConfigEntryNotReady so HA retries
    try:
        await coordinator.async_refresh()
    except UpdateFailed as err:
        from homeassistant.exceptions import ConfigEntryNotReady

        _LOGGER.error("Initial coordinator refresh failed: %s", err)
        raise ConfigEntryNotReady from err

    # If coordinator reported an unsuccessful update (async_refresh swallowed the UpdateFailed),
    # signal that the config entry is not ready so HA retries setup later.
    from homeassistant.exceptions import ConfigEntryNotReady

    if not getattr(coordinator, "last_update_success", True):
        _LOGGER.error(
            "Initial coordinator refresh reported failure: last_update_success=False"
        )
        raise ConfigEntryNotReady

    # Store coordinator in hass data
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    coordinator.async_start_external_forecast()

    # Reload when the settings change
    entry.async_on_unload(entry.add_update_listener(async_update_options))

    return True


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the integration after its settings changed.

    The weather entity and the coordinator share the analyzers, so both are
    rebuilt together. Past readings come back from the recorder.

    Args:
        hass: Home Assistant instance
        entry: Updated configuration entry
    """
    _LOGGER.info("Micro Weather Station config updated, reloading")
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    Cleanly removes the integration by unloading all platforms and
    removing stored data from Home Assistant.

    Args:
        hass: Home Assistant instance
        entry: Configuration entry to unload

    Returns:
        bool: True if unload was successful
    """
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


class MicroWeatherCoordinator(DataUpdateCoordinator):
    """Class to manage fetching micro weather data.

    This coordinator handles periodic updates of weather data by:
    1. Reading configured sensor entities
    2. Processing sensor data through weather detection algorithms
    3. Providing consolidated weather information to the weather platform

    The coordinator respects user-configured update intervals and handles
    errors gracefully to maintain integration stability.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the weather data coordinator.

        Args:
            hass: Home Assistant instance
            entry: Configuration entry with sensor mappings and settings
        """
        self.entry = entry
        self._detector: WeatherDetector | None = None
        # None means that the local forecast is used
        self.external_forecast: ExternalForecast | None = None
        self.forecast_entity: str | None = entry.options.get(CONF_FORECAST_ENTITY)
        self._external_started = False
        self._external_lock = asyncio.Lock()
        update_interval = self._get_update_interval_minutes(entry)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=update_interval),
        )

    @staticmethod
    def _get_update_interval_minutes(entry: ConfigEntry) -> int:
        """Return the configured coordinator update interval in minutes."""
        update_interval = entry.options.get(
            CONF_UPDATE_INTERVAL,
            entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        )
        return normalize_update_interval(update_interval)

    async def _async_update_data(self) -> dict[str, Any]:
        """Update weather data from real sensors.

        Fetches current data from all configured sensors and processes it
        through the weather detection algorithms to determine current conditions.

        Returns:
            dict: Weather data including current conditions, temperature, humidity,
                  pressure, wind data, and forecast information

        Raises:
            UpdateFailed: If critical sensors are unavailable or data is invalid
        """
        from .history import async_restore_history
        from .weather_detector import WeatherDetector

        try:
            detector = self._detector
            if detector is None:
                detector = WeatherDetector(self.hass, self.entry.options)
                await async_restore_history(
                    self.hass, detector, self._get_update_interval_minutes(self.entry)
                )
                self._detector = detector

            # Store analyzers on coordinator for weather entity access
            self.atmospheric_analyzer = detector.atmospheric_analyzer
            self.solar_analyzer = detector.solar_analyzer
            self.trends_analyzer = detector.trends_analyzer
            self.core_analyzer = detector.core_analyzer
            data = detector.get_weather_data()
        except Exception as err:
            _LOGGER.error("Error updating weather data: %s", err)
            raise UpdateFailed(f"Failed to update weather data: {err}") from err

        if self._external_started:
            await self._async_update_external_forecast()
        return data

    @callback
    def async_start_external_forecast(self) -> None:
        """Start reading the external forecast, if one is configured.

        Called once the weather entity exists. The first read runs in the
        background, so a slow service cannot delay the setup.
        """
        if not self.forecast_entity:
            return
        self._external_started = True

        @callback
        def availability_changed(event: Event[EventStateChangedData]) -> None:
            """Read again when the entity appears or disappears.

            It often loads after this integration when Home Assistant starts.
            """
            if is_available(event.data["old_state"]) != is_available(
                event.data["new_state"]
            ):
                self._async_refresh_external_forecast()

        self.entry.async_on_unload(
            async_track_state_change_event(
                self.hass, self.forecast_entity, availability_changed
            )
        )
        self._async_refresh_external_forecast()

    @callback
    def _async_refresh_external_forecast(self) -> None:
        """Read only the external forecast, without taking new readings."""

        async def refresh() -> None:
            await self._async_update_external_forecast()
            self.async_update_listeners()

        self.entry.async_create_background_task(
            self.hass, refresh(), "micro_weather external forecast"
        )

    async def _async_update_external_forecast(self) -> None:
        """Store the current external forecast, or None if there is none."""
        if not self.forecast_entity:
            return
        async with self._external_lock:
            previous = self.external_forecast
            self.external_forecast = await async_fetch(
                self.hass, self.forecast_entity, previous
            )
            if previous is None and self.external_forecast is not None:
                _LOGGER.info("Using the forecast from %s", self.forecast_entity)
            elif previous is not None and self.external_forecast is None:
                _LOGGER.info(
                    "No forecast from %s, using the local forecast",
                    self.forecast_entity,
                )
