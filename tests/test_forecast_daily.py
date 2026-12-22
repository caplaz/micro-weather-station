"""Test the daily forecast generation functionality."""

from datetime import datetime
from unittest.mock import Mock, patch

from homeassistant.components.weather import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SUNNY,
)
import pytest

from custom_components.micro_weather.const import KEY_HUMIDITY, KEY_TEMPERATURE
from custom_components.micro_weather.forecast.daily import DailyForecastGenerator
from custom_components.micro_weather.weather_utils import is_forecast_hour_daytime


@pytest.fixture
def mock_analyzers():
    """Create mock analyzer instances."""
    atmospheric = Mock()
    solar = Mock()
    trends = Mock()

    # Configure atmospheric methods
    atmospheric.analyze_pressure_trends = Mock(
        return_value={
            "pressure_system": "normal",
            "storm_probability": 20.0,
            "current_trend": 0.0,
            "long_term_trend": 0.0,
        }
    )
    atmospheric.analyze_wind_direction_trends = Mock(
        return_value={
            "average_direction": 180.0,
            "direction_stability": 0.8,
            "direction_change_rate": 10.0,
            "significant_shift": False,
            "prevailing_direction": "south",
        }
    )
    atmospheric.adjust_pressure_for_altitude = Mock(return_value=29.92)
    atmospheric.calculate_circular_mean = Mock(return_value=180.0)
    atmospheric.calculate_angular_difference = Mock(return_value=90.0)
    atmospheric.analyze_fog_conditions = Mock(return_value=ATTR_CONDITION_FOG)

    # Configure trends methods
    trends.get_historical_trends = Mock(
        side_effect=lambda sensor, hours=24: {
            "current": 60.0,
            "average": 58.0,
            "trend": 0.2,
            "min": 50.0,
            "max": 70.0,
            "volatility": 5.0,
        }
    )

    # Configure solar methods
    def mock_analyze_cloud_cover(*args, **kwargs):
        # Check if pressure trends indicate storm conditions
        if len(args) > 4 and isinstance(args[4], dict):
            pressure_trends = args[4]
            storm_prob = pressure_trends.get("storm_probability", 0)
            current_trend = pressure_trends.get("current_trend", 0)
            # Falling pressure (negative trend) increases cloud cover
            if storm_prob > 60 or current_trend < -0.3:
                return 85.0  # High cloud cover for storms/falling pressure
            elif current_trend < 0:
                return 65.0  # Moderate cloud cover for falling pressure
        return 40.0  # Normal cloud cover

    solar.analyze_cloud_cover = Mock(side_effect=mock_analyze_cloud_cover)

    return {
        "atmospheric": atmospheric,
        "solar": solar,
        "trends": trends,
    }


@pytest.fixture
def daily_forecast_generator(mock_analyzers):
    """Create DailyForecastGenerator instance for testing."""
    return DailyForecastGenerator(mock_analyzers["trends"])


class TestDailyForecastGenerator:
    """Test the DailyForecastGenerator class."""

    def test_init(self, daily_forecast_generator):
        """Test DailyForecastGenerator initialization."""
        assert daily_forecast_generator is not None
        assert daily_forecast_generator.trends_analyzer is not None

    def test_generate_forecast(self, daily_forecast_generator, mock_analyzers):
        """Test daily forecast generation."""
        current_condition = ATTR_CONDITION_PARTLYCLOUDY
        sensor_data = {
            "outdoor_temp": 72.0,
            "humidity": 60.0,
            "wind_speed": 5.0,
        }
        altitude = 100.0

        # Mock meteorological state
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            "cloud_analysis": {"cloud_cover": 40.0},
            "moisture_analysis": {"condensation_potential": 0.3},
            "wind_pattern_analysis": {
                "direction_stability": 0.8,
                "gradient_wind_effect": 3.0,
            },
            "current_conditions": {
                "humidity": 60.0,
            },
        }

        historical_patterns = {
            "temperature": {"volatility": 3.0},
            "seasonal_pattern": "normal",
        }

        system_evolution = {
            "evolution_path": ["stable_high", "transitional", "stable_high"],
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator.generate_forecast(
            current_condition,
            sensor_data,
            altitude,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        assert isinstance(result, list)
        assert len(result) == 5  # Should generate 5 days of forecast

        # Check forecast structure
        forecast_item = result[0]
        assert "datetime" in forecast_item
        assert "temperature" in forecast_item
        assert "templow" in forecast_item
        assert "condition" in forecast_item
        assert "precipitation" in forecast_item
        assert "wind_speed" in forecast_item
        assert "humidity" in forecast_item

        # Check temperature is reasonable
        assert isinstance(forecast_item["temperature"], float)
        assert forecast_item["temperature"] > 0

    def test_forecast_temperature(self, daily_forecast_generator, mock_analyzers):
        """Test temperature forecasting."""
        day_idx = 0
        current_temp = 70.0
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "current_trend": 0.1,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {
            "temperature": {"volatility": 3.0},
        }
        system_evolution = {
            "evolution_path": ["stable_high", "transitional", "stable_high"],
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator.forecast_temperature(
            day_idx,
            current_temp,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        assert isinstance(result, float)
        assert 65 <= result <= 75  # Should be close to input temperature

    def test_forecast_condition(self, daily_forecast_generator, mock_analyzers):
        """Test condition forecasting."""
        day_idx = 0
        current_condition = ATTR_CONDITION_PARTLYCLOUDY
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            "cloud_analysis": {"cloud_cover": 40.0},
            "moisture_analysis": {"condensation_potential": 0.3},
        }
        historical_patterns = {}
        system_evolution = {
            "evolution_path": ["stable_high", "transitional", "stable_high"],
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator.forecast_condition(
            day_idx,
            current_condition,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        assert isinstance(result, str)
        assert result in [
            ATTR_CONDITION_SUNNY,
            ATTR_CONDITION_PARTLYCLOUDY,
            ATTR_CONDITION_CLOUDY,
            ATTR_CONDITION_RAINY,
            ATTR_CONDITION_LIGHTNING_RAINY,
            ATTR_CONDITION_FOG,
            ATTR_CONDITION_SNOWY,
        ]

    def test_forecast_precipitation(self, daily_forecast_generator, mock_analyzers):
        """Test precipitation forecasting."""
        day_idx = 0
        condition = ATTR_CONDITION_PARTLYCLOUDY
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 20.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 5.0,
                "condensation_potential": 0.3,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {}
        sensor_data = {
            "rain_rate_unit": "mm",
        }

        result = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state,
            historical_patterns,
            sensor_data,
        )

        assert isinstance(result, float)
        assert result >= 0

    def test_forecast_wind(self, daily_forecast_generator, mock_analyzers):
        """Test wind forecasting."""
        day_idx = 0
        current_wind = 5.0
        condition = ATTR_CONDITION_PARTLYCLOUDY
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
            },
            "wind_pattern_analysis": {
                "direction_stability": 0.8,
                "gradient_wind_effect": 3.0,
            },
        }
        historical_patterns = {
            "wind": {"volatility": 2.0},
        }

        result = daily_forecast_generator._forecast_wind(
            day_idx,
            current_wind,
            condition,
            meteorological_state,
            historical_patterns,
        )

        assert isinstance(result, float)
        assert result > 0

    def test_forecast_humidity(self, daily_forecast_generator, mock_analyzers):
        """Test humidity forecasting."""
        day_idx = 0
        current_humidity = 60.0
        meteorological_state = {
            "moisture_analysis": {"trend_direction": "increasing"},
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {}
        condition = ATTR_CONDITION_PARTLYCLOUDY

        result = daily_forecast_generator._forecast_humidity(
            day_idx,
            current_humidity,
            meteorological_state,
            historical_patterns,
            condition,
        )

        assert isinstance(result, int)
        assert 10 <= result <= 100

    def test_calculate_seasonal_temperature_adjustment(self, daily_forecast_generator):
        """Test seasonal temperature adjustment calculation."""
        # Test all days in the 5-day cycle
        adjustments = []
        for day in range(5):
            adjustment = (
                daily_forecast_generator._calculate_seasonal_temperature_adjustment(day)
            )
            assert isinstance(adjustment, (int, float))
            adjustments.append(adjustment)

        # Should have some variation
        assert len(set(adjustments)) > 1  # Not all the same

        # Should be reasonable adjustments (±1-2 degrees)
        for adj in adjustments:
            assert -2 <= adj <= 2

    def test_calculate_pressure_temperature_influence(self, daily_forecast_generator):
        """Test pressure temperature influence calculation."""
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "high_pressure",
                "current_trend": 0.2,
                "long_term_trend": 0.1,
            }
        }

        result = daily_forecast_generator._calculate_pressure_temperature_influence(
            meteorological_state, 0
        )

        assert isinstance(result, float)

    def test_calculate_historical_pattern_influence(self, daily_forecast_generator):
        """Test historical pattern influence calculation."""
        historical_patterns = {
            "temperature": {"volatility": 3.0},
        }

        result = daily_forecast_generator._calculate_historical_pattern_influence(
            historical_patterns, 0, "temperature"
        )

        assert isinstance(result, float)

    def test_calculate_system_evolution_influence(self, daily_forecast_generator):
        """Test system evolution influence calculation."""
        system_evolution = {
            "evolution_path": ["stable_high", "transitional", "stable_high"],
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator._calculate_system_evolution_influence(
            system_evolution, 0, "temperature"
        )

        assert isinstance(result, float)

    def test_calculate_temperature_range(self, daily_forecast_generator):
        """Test temperature range calculation."""
        meteorological_state = {
            "atmospheric_stability": 0.6,
            "current_conditions": {"humidity": 50.0},
        }

        # Test different conditions
        range_sunny = daily_forecast_generator._calculate_temperature_range(
            ATTR_CONDITION_SUNNY, meteorological_state
        )
        range_cloudy = daily_forecast_generator._calculate_temperature_range(
            ATTR_CONDITION_CLOUDY, meteorological_state
        )

        assert 2.0 <= range_sunny <= 15.0
        assert 2.0 <= range_cloudy <= 15.0

        # Sunny should have larger range than cloudy
        assert range_sunny >= range_cloudy

    def test_fog_condition_fallback_without_lifecycle(self, daily_forecast_generator):
        """Test that fog condition uses graceful fallback when no lifecycle is provided.

        With the lifecycle-based approach, evolution only happens when a lifecycle
        is present in system_evolution.  When system_evolution={} the method falls
        back to storm-probability overrides, leaving fog unchanged for low storm probs.
        The TestDailyForecastConditionLifecycle class covers lifecycle-driven evolution.
        """
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            "cloud_analysis": {"cloud_cover": 40.0},
            "moisture_analysis": {"condensation_potential": 0.3},
        }
        historical_patterns = {"humidity": {"trend": 0.0}}
        system_evolution = {}

        conditions = []
        for day_idx in range(5):
            condition = daily_forecast_generator.forecast_condition(
                day_idx,
                ATTR_CONDITION_FOG,
                meteorological_state,
                historical_patterns,
                system_evolution,
            )
            conditions.append(condition)

        # Without a lifecycle, storm overrides don't fire at storm_prob=10,
        # so the fallback returns the current condition unchanged for all days.
        assert all(
            c == ATTR_CONDITION_FOG for c in conditions
        ), f"Fallback without lifecycle should preserve fog; got {conditions}"

    def test_snowy_condition_fallback_without_lifecycle(self, daily_forecast_generator):
        """Test that snowy condition uses graceful fallback when no lifecycle is provided.

        With the lifecycle-based approach, evolution only happens when a lifecycle is
        present in system_evolution.  Without one the method falls back to storm-probability
        overrides, leaving snowy unchanged when storm probability is low.
        """
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            "cloud_analysis": {"cloud_cover": 40.0},
            "moisture_analysis": {"condensation_potential": 0.3},
        }
        historical_patterns = {"humidity": {"trend": 0.0}}
        system_evolution = {}

        conditions = []
        for day_idx in range(5):
            condition = daily_forecast_generator.forecast_condition(
                day_idx,
                ATTR_CONDITION_SNOWY,
                meteorological_state,
                historical_patterns,
                system_evolution,
            )
            conditions.append(condition)

        # Without a lifecycle, storm overrides don't fire at storm_prob=10,
        # so the fallback returns the current condition unchanged for all days.
        assert all(
            c == ATTR_CONDITION_SNOWY for c in conditions
        ), f"Fallback without lifecycle should preserve snowy; got {conditions}"

    def test_fog_clears_faster_with_improving_trajectory(
        self, daily_forecast_generator
    ):
        """Test that fog clears faster when trajectory is improving (rising pressure)."""
        # Improving conditions (rising pressure)
        improving_state = {
            "pressure_analysis": {
                "pressure_system": "high",
                "storm_probability": 5.0,
                "current_trend": 0.5,  # Rising pressure
                "long_term_trend": 0.3,
            },
            "atmospheric_stability": 0.8,
            "cloud_analysis": {"cloud_cover": 20.0},
            "moisture_analysis": {"condensation_potential": 0.2},
        }
        historical_patterns = {"humidity": {"trend": -1.0}}  # Falling humidity
        system_evolution = {}

        # With improving trajectory, fog should clear quickly
        day_0 = daily_forecast_generator.forecast_condition(
            0,
            ATTR_CONDITION_FOG,
            improving_state,
            historical_patterns,
            system_evolution,
        )
        day_2 = daily_forecast_generator.forecast_condition(
            2,
            ATTR_CONDITION_FOG,
            improving_state,
            historical_patterns,
            system_evolution,
        )

        # Day 2 should be clearer than Day 0 with improving conditions
        condition_order = [
            ATTR_CONDITION_CLOUDY,
            ATTR_CONDITION_PARTLYCLOUDY,
            ATTR_CONDITION_SUNNY,
        ]
        if day_0 in condition_order and day_2 in condition_order:
            assert condition_order.index(day_2) >= condition_order.index(day_0)

    def test_forecast_variation_with_historical_patterns(
        self, daily_forecast_generator
    ):
        """Test that forecast days vary when historical patterns are provided."""
        current_condition = ATTR_CONDITION_SUNNY
        sensor_data = {
            "outdoor_temp": 70.0,
            "humidity": 50.0,
            "wind_speed": 5.0,
        }
        altitude = 100.0

        # Mock meteorological state
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            "cloud_analysis": {"cloud_cover": 20.0},
            "moisture_analysis": {"condensation_potential": 0.3},
            "wind_pattern_analysis": {
                "direction_stability": 0.8,
                "gradient_wind_effect": 3.0,
            },
            "current_conditions": {KEY_HUMIDITY: 50.0},
        }

        # Provide historical patterns with a trend
        historical_patterns = {
            "temperature": {"trend": -0.5, "volatility": 2.0},  # Cooling trend
            "seasonal_pattern": "normal",
        }

        system_evolution = {
            "evolution_path": ["stable_high", "transitional", "stable_high"],
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator.generate_forecast(
            current_condition,
            sensor_data,
            altitude,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        # Extract temperatures
        temps = [day["temperature"] for day in result]

        # Verify temperatures are NOT all identical
        assert len(set(temps)) > 1, "Forecast temperatures should vary across days"

        # Verify cooling trend (first day vs last day)
        # Note: Day 0 is current day, Day 4 is 4 days out
        # With -0.5 trend, later days should be cooler
        assert temps[4] < temps[0], "Temperature should decrease with cooling trend"

    def test_humidity_dampening_on_temperature_range(self, daily_forecast_generator):
        """Test that high humidity reduces the diurnal temperature range."""
        condition = ATTR_CONDITION_SUNNY

        # Base state with high stability (which usually increases range)
        base_state = {"atmospheric_stability": 0.8, "current_conditions": {}}

        # Case 1: Low Humidity (30%) - Should have large range
        low_humidity_state = base_state.copy()
        low_humidity_state["current_conditions"] = {KEY_HUMIDITY: 30.0}

        range_low_humidity = daily_forecast_generator._calculate_temperature_range(
            condition, low_humidity_state
        )

        # Case 2: High Humidity (90%) - Should have reduced range
        high_humidity_state = base_state.copy()
        high_humidity_state["current_conditions"] = {KEY_HUMIDITY: 90.0}

        range_high_humidity = daily_forecast_generator._calculate_temperature_range(
            condition, high_humidity_state
        )

        # Verify high humidity results in smaller range
        assert (
            range_high_humidity < range_low_humidity
        ), f"High humidity range ({range_high_humidity}) should be smaller than low humidity range ({range_low_humidity})"

        # Verify the reduction is significant (at least 20% reduction)
        # 90% humidity -> factor 0.6 (40% reduction)
        assert range_high_humidity < range_low_humidity * 0.8

    def test_temperature_range_values_are_reasonable(self, daily_forecast_generator):
        """Test that calculated temperature ranges are within reasonable Fahrenheit bounds."""
        condition = ATTR_CONDITION_SUNNY
        meteorological_state = {
            "atmospheric_stability": 0.5,
            "current_conditions": {KEY_HUMIDITY: 50.0},
        }

        temp_range = daily_forecast_generator._calculate_temperature_range(
            condition, meteorological_state
        )

        # Should be between 3°F and 25°F
        assert (
            3.0 <= temp_range <= 25.0
        ), f"Temperature range {temp_range} is out of reasonable bounds"

    def test_forecast_min_temperature_calculation(self, daily_forecast_generator):
        """Test that min temperature is calculated correctly from max and range."""
        # Setup a specific scenario
        # Current temp 46, Sunny, High Humidity (91%)
        # This mimics the user's report

        current_temp = 46.0

        meteorological_state = {
            "atmospheric_stability": 0.8,  # High stability
            "current_conditions": {KEY_HUMIDITY: 91.0},  # High humidity
        }

        # We need to mock forecast_temperature to return 46.0
        daily_forecast_generator.forecast_temperature = Mock(return_value=current_temp)

        # Calculate range directly to verify dampening
        temp_range = daily_forecast_generator._calculate_temperature_range(
            ATTR_CONDITION_SUNNY, meteorological_state
        )

        # With 91% humidity, dampening factor is 1.0 - (21/50) = 0.58
        # Base Sunny (12.0) * Stability (1.3) = 15.6
        # 15.6 * 0.58 = ~9.05

        expected_range = 9.05
        tolerance = 1.0  # Allow some float variance

        assert (
            abs(temp_range - expected_range) < tolerance
        ), f"Calculated range {temp_range} should be close to {expected_range}"

        # Verify the resulting low would be ~37°F
        forecast_low = current_temp - temp_range
        assert (
            36.0 <= forecast_low <= 38.0
        ), f"Forecast low {forecast_low} should be around 37°F"

    def test_precipitation_reduction_and_cap(self, daily_forecast_generator):
        """Test that precipitation forecasts are reduced and capped (Fix for Issue #31)."""
        day_idx = 0
        condition = ATTR_CONDITION_RAINY  # Base 5.0 mm

        # Scenario from issue: Falling pressure, Stormy, High humidity (implied by 97%)
        # Let's create an aggressive scenario that previously caused 30mm+
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "low",
                "storm_probability": 80.0,  # High storm probability
                "current_trend": -0.6,  # Rapidly falling pressure
                "long_term_trend": -0.2,
            },
            "moisture_analysis": {
                "transport_potential": 5.0,
                "condensation_potential": 0.8,  # High condensation
            },
            "atmospheric_stability": 0.3,  # Unstable
        }

        historical_patterns = {KEY_HUMIDITY: {"trend": 2.0}}  # Rising humidity

        sensor_data = {"rain_rate_unit": "mm"}

        result = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state,
            historical_patterns,
            sensor_data,
        )

        # Base: 5.0mm
        # Previous logic multipliers:
        #   Humidity: 1.5 (max)
        #   Pressure: 1.5 (Rapid fall)
        #   Storm Probability: 1.8 (High)
        #   Condensation: 1.5 (High)
        #   Total Multiplier: 1.5 * 1.5 * 1.8 * 1.5 = ~6.075
        #   Previous Result: 5.0 * 6.075 = ~30.375 mm (Matching the issue report of ~28mm)

        # New Logic Multipliers:
        #   Humidity: 1.2 (max cap reduced to 0.2)
        #   Pressure: 1.25 (Rapid fall reduced)
        #   Storm Probability: 1.2 (High reduced)
        #   Condensation: 1.16 (1 + 0.8*0.2)
        #   Uncapped Result: 5.0 * 1.2 * 1.25 * 1.2 * 1.16 = ~10.44 mm

        # Global Cap: Base * 2.0 = 10.0 mm

        # Verify result is significantly reduced from the 28-30mm seen in the issue
        assert (
            result < 20.0
        ), f"Precipitation {result} should be much less than the reported 28-30mm"

        # Verify it respects the cap (approx 10.0)
        assert (
            result <= 10.1
        ), f"Precipitation {result} should be close to or under the cap (10.0)"

        # Verify it's still reasonable (not zero)
        assert (
            result > 5.0
        ), "Precipitation should be increased from base due to conditions"

    def test_precipitation_by_condition(self, daily_forecast_generator, mock_analyzers):
        """Test base precipitation amounts for each weather condition."""
        day_idx = 0
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 0.0,  # No storm probability to avoid overrides
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 0.0,
                "condensation_potential": 0.0,  # No condensation boost
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {}  # No trends
        sensor_data = {"rain_rate_unit": "mm"}

        # Test each condition's base precipitation
        test_cases = [
            (ATTR_CONDITION_LIGHTNING_RAINY, 7.0),
            (ATTR_CONDITION_POURING, 10.0),
            (ATTR_CONDITION_RAINY, 5.0),
            (ATTR_CONDITION_SNOWY, 3.0),
            (ATTR_CONDITION_CLOUDY, 0.5),
            (ATTR_CONDITION_FOG, 0.1),
            (ATTR_CONDITION_SUNNY, 0.0),
            (ATTR_CONDITION_PARTLYCLOUDY, 0.0),
        ]

        for condition, expected_base in test_cases:
            result = daily_forecast_generator._forecast_precipitation(
                day_idx,
                condition,
                meteorological_state,
                historical_patterns,
                sensor_data,
            )
            assert (
                abs(result - expected_base) < 0.1
            ), f"Condition {condition} should have base precipitation {expected_base}, got {result}"

    def test_precipitation_multipliers(self, daily_forecast_generator, mock_analyzers):
        """Test individual precipitation multiplier effects."""
        day_idx = 0
        condition = ATTR_CONDITION_RAINY  # Base 5.0 mm
        sensor_data = {"rain_rate_unit": "mm"}

        # Test humidity multiplier
        meteorological_state_humidity = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 0.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 0.0,
                "condensation_potential": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns_humidity = {
            KEY_HUMIDITY: {"trend": 3.0}  # High rising humidity
        }

        result_humidity = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state_humidity,
            historical_patterns_humidity,
            sensor_data,
        )
        # Should be increased from base 5.0 due to humidity
        assert (
            result_humidity > 5.0
        ), f"Humidity boost should increase precipitation from 5.0, got {result_humidity}"

        # Test pressure multiplier
        meteorological_state_pressure = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 0.0,
                "current_trend": -1.0,  # Rapidly falling pressure
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 0.0,
                "condensation_potential": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns_pressure = {}

        result_pressure = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state_pressure,
            historical_patterns_pressure,
            sensor_data,
        )
        # Should be increased from base 5.0 due to falling pressure
        assert (
            result_pressure > 5.0
        ), f"Pressure trend should increase precipitation from 5.0, got {result_pressure}"

        # Test storm probability multiplier
        meteorological_state_storm = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 80.0,  # High storm probability
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 0.0,
                "condensation_potential": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns_storm = {}

        result_storm = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state_storm,
            historical_patterns_storm,
            sensor_data,
        )
        # Should be increased from base 5.0 due to storm probability
        assert (
            result_storm > 5.0
        ), f"Storm probability should increase precipitation from 5.0, got {result_storm}"

    def test_precipitation_unit_conversion(
        self, daily_forecast_generator, mock_analyzers
    ):
        """Test precipitation unit conversion in forecasting."""
        day_idx = 0
        condition = ATTR_CONDITION_RAINY
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 0.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 0.0,
                "condensation_potential": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {}

        # Test mm units (should remain unchanged)
        sensor_data_mm = {"rain_rate_unit": "mm"}
        result_mm = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state,
            historical_patterns,
            sensor_data_mm,
        )
        assert (
            result_mm == 5.0
        ), f"MM units should give base precipitation 5.0, got {result_mm}"

        # Test inch units (should convert to inches)
        sensor_data_inches = {"rain_rate_unit": "in"}
        result_inches = daily_forecast_generator._forecast_precipitation(
            day_idx,
            condition,
            meteorological_state,
            historical_patterns,
            sensor_data_inches,
        )
        # Should be converted from mm to inches (5.0 mm / 25.4 = ~0.197 inches)
        expected_inches = 5.0 / 25.4
        assert (
            abs(result_inches - expected_inches) < 0.01
        ), f"Inch units should convert to inches: expected {expected_inches}, got {result_inches}"

    def test_precipitation_distance_dampening(
        self, daily_forecast_generator, mock_analyzers
    ):
        """Test that precipitation forecasts decrease for future days."""
        condition = ATTR_CONDITION_RAINY
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 0.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "moisture_analysis": {
                "transport_potential": 0.0,
                "condensation_potential": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {}
        sensor_data = {"rain_rate_unit": "mm"}

        # Get precipitation for each day
        results = []
        for day_idx in range(5):
            result = daily_forecast_generator._forecast_precipitation(
                day_idx,
                condition,
                meteorological_state,
                historical_patterns,
                sensor_data,
            )
            results.append(result)

        # Verify day 0 has base precipitation
        assert (
            results[0] == 5.0
        ), f"Day 0 should have base precipitation 5.0, got {results[0]}"

        # Verify subsequent days are reduced
        for i in range(1, 5):
            assert (
                results[i] < results[0]
            ), f"Day {i} precipitation {results[i]} should be less than day 0 {results[0]}"
            # Should decrease by approximately 15% per day
            expected_reduction = results[0] * max(0.3, 1.0 - (i * 0.15))
            assert (
                abs(results[i] - expected_reduction) < 0.1
            ), f"Day {i} should be dampened to ~{expected_reduction}, got {results[i]}"

    def test_temperature_forecast_has_daily_variation(self, daily_forecast_generator):
        """Test that temperature forecasts vary day-to-day based on historical volatility.

        When temperature trends are 0 and pressure is stable, forecasts should
        still show natural day-to-day variation based on observed volatility
        to avoid identical values for all 5 forecast days.
        """
        # Stable conditions with no trends but observed volatility
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.5,
            "cloud_analysis": {"cloud_cover": 50.0},
            "moisture_analysis": {"condensation_potential": 0.3},
            "current_conditions": {KEY_HUMIDITY: 60.0},
        }
        # Volatility of 5.0 means we've observed ~5°F swings in temperature
        historical_patterns = {KEY_TEMPERATURE: {"trend": 0.0, "volatility": 5.0}}
        system_evolution = {"confidence_levels": [0.9, 0.8, 0.7, 0.6, 0.5]}
        current_temp = 50.0

        # Get temperatures for all 5 days
        temps = []
        for day_idx in range(5):
            temp = daily_forecast_generator.forecast_temperature(
                day_idx,
                current_temp,
                meteorological_state,
                historical_patterns,
                system_evolution,
            )
            temps.append(temp)

        # Temperatures should NOT all be identical
        unique_temps = set(round(t, 1) for t in temps)
        assert (
            len(unique_temps) > 1
        ), f"Forecasts should vary day-to-day, but got identical values: {temps}"

        # Verify reasonable spread based on volatility
        temp_range = max(temps) - min(temps)
        assert (
            temp_range >= 2.0
        ), f"With volatility=5.0, temp range should be at least 2°F, but was {temp_range}"

    def test_temperature_variation_scales_with_volatility(
        self, daily_forecast_generator
    ):
        """Test that temperature variation scales with historical volatility.

        Higher volatility in historical data should produce larger day-to-day
        variations in the forecast. Low volatility should produce smaller swings.
        """
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.5,
            "cloud_analysis": {"cloud_cover": 50.0},
            "moisture_analysis": {"condensation_potential": 0.3},
            "current_conditions": {KEY_HUMIDITY: 60.0},
        }
        system_evolution = {"confidence_levels": [0.9, 0.8, 0.7, 0.6, 0.5]}
        current_temp = 50.0

        # Test with LOW volatility (stable weather history)
        low_volatility_patterns = {KEY_TEMPERATURE: {"trend": 0.0, "volatility": 1.0}}
        low_temps = []
        for day_idx in range(5):
            temp = daily_forecast_generator.forecast_temperature(
                day_idx,
                current_temp,
                meteorological_state,
                low_volatility_patterns,
                system_evolution,
            )
            low_temps.append(temp)
        low_range = max(low_temps) - min(low_temps)

        # Test with HIGH volatility (variable weather history)
        high_volatility_patterns = {KEY_TEMPERATURE: {"trend": 0.0, "volatility": 8.0}}
        high_temps = []
        for day_idx in range(5):
            temp = daily_forecast_generator.forecast_temperature(
                day_idx,
                current_temp,
                meteorological_state,
                high_volatility_patterns,
                system_evolution,
            )
            high_temps.append(temp)
        high_range = max(high_temps) - min(high_temps)

        # Higher volatility should produce larger variation
        assert (
            high_range > low_range
        ), f"High volatility range ({high_range}) should exceed low ({low_range})"


class TestIssue35BugFixes:
    """Test cases for GitHub Issue #35 bug fixes."""

    def test_day0_max_temp_reflects_bounded_diurnal_projection(
        self, daily_forecast_generator
    ):
        """Day-0 high reflects a warming trend but stays physically bounded.

        A positive temperature trend should lift the day-0 high above the
        current reading, but the projection is bounded to the diurnal peak
        horizon — it must NOT linearly extrapolate the sub-diurnal slope
        across the whole day (issue #51: a morning slope projected 23h gave
        a 39.7°C forecast from a 20°C reading).
        """
        current_temp = 70.0
        temp_trend_per_hour = 0.5  # Rising trend

        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {
            KEY_TEMPERATURE: {
                "trend": temp_trend_per_hour,
                "volatility": 3.0,
            },
        }
        system_evolution = {
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator.forecast_temperature(
            0,  # Day 0
            current_temp,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        # Warmer than the current reading (a real trend is reflected)...
        assert result > current_temp
        # ...but bounded — never the unbounded 23h projection (70 + 0.5*23).
        assert result <= current_temp + 10.0, (
            f"Day-0 high ({result}) should be a bounded diurnal projection, "
            f"not the runaway 23-hour extrapolation"
        )

    def test_day0_high_does_not_runaway_with_strong_morning_trend(
        self, daily_forecast_generator
    ):
        """Regression for issue #51: a strong morning warming slope must not
        produce an absurd daily high.

        Reproduces nsleigh's report: current 68.9°F (20.5°C) at midday with a
        ~1.5°F/h 24h regression slope produced a forecast high of 103.5°F
        (39.7°C). The high must instead stay near the recent diurnal peak.
        """
        current_temp = 68.9  # 20.5°C, mid-morning/noon reading
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            # 24h regression slope dominated by the morning warming ramp.
            "temp_trends": {
                "current": 68.9,
                "average": 62.0,
                "trend": 1.5,  # °F/h — steep, diurnal artifact
                "min": 55.0,
                "max": 77.0,  # real observed diurnal peak
                "volatility": 6.0,
            },
        }
        # Production pattern shape (no inner "trend").
        historical_patterns = {
            "temperature": {
                "volatility": 6.0,
                "trend_strength": 1.5,
                "seasonal_factor": 0.5,
            },
        }
        system_evolution = {"confidence_levels": [0.9, 0.7, 0.5, 0.4, 0.3]}

        highs = [
            daily_forecast_generator.forecast_temperature(
                day_idx,
                current_temp,
                meteorological_state,
                historical_patterns,
                system_evolution,
            )
            for day_idx in range(5)
        ]

        # Day-0 high tracks the observed diurnal peak (~77°F), not 103°F.
        assert highs[0] <= 85.0, f"Day-0 high ran away to {highs[0]}°F"
        assert highs[0] >= 75.0, f"Day-0 high {highs[0]}°F ignored the diurnal peak"
        # No day should ramp into the runaway warm range.
        assert all(
            h <= 90.0 for h in highs
        ), f"Multi-day highs ramped into runaway warm bias: {highs}"

    def test_day0_max_temp_with_negative_trend(self, daily_forecast_generator):
        """Test day-0 high with negative trend stays at the current temp.

        When the trend is negative and there is no observed diurnal peak to
        anchor on, the day-0 high should not project upward.
        """
        current_temp = 70.0
        temp_trend_per_hour = -0.5  # Falling trend

        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
        }
        historical_patterns = {
            KEY_TEMPERATURE: {
                "trend": temp_trend_per_hour,
                "volatility": 3.0,
            },
        }
        system_evolution = {
            "confidence_levels": [0.8, 0.6, 0.7],
        }

        result = daily_forecast_generator.forecast_temperature(
            0,  # Day 0
            current_temp,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        assert result == pytest.approx(current_temp, abs=0.01), (
            f"Day-0 high ({result}) should stay at the current temp when the "
            f"trend is negative and no diurnal peak is observed"
        )

    def test_day0_max_reflects_diurnal_peak_with_production_patterns(
        self, daily_forecast_generator
    ):
        """Regression for #35 CASE 1: the day-0 high must not collapse to the
        current temperature.

        In production, ``analyze_historical_patterns()`` emits
        ``patterns['temperature'] = {volatility, trend_strength, seasonal_factor}``
        with **no** inner ``"trend"`` key, so the old code read a default of 0
        and the day-0 high always equalled the current temperature. The day-0
        high must instead reflect the recent diurnal peak (24h observed max)
        and the real 24h trend available in ``meteorological_state``.
        """
        current_temp = 60.0  # cool morning reading
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "current_trend": 0.0,
                "long_term_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            # As produced by get_historical_trends("outdoor_temp", hours=24)
            "temp_trends": {
                "current": 60.0,
                "average": 67.0,
                "trend": 0.2,
                "min": 58.0,
                "max": 75.0,
                "volatility": 5.0,
            },
        }
        # Exactly the shape analyze_historical_patterns() emits (no "trend").
        historical_patterns = {
            "temperature": {
                "volatility": 5.0,
                "trend_strength": 0.2,
                "seasonal_factor": 0.5,
            },
            "temperature_trend": 0.2,
        }
        system_evolution = {"confidence_levels": [0.8, 0.6, 0.7]}

        result = daily_forecast_generator.forecast_temperature(
            0,
            current_temp,
            meteorological_state,
            historical_patterns,
            system_evolution,
        )

        assert result >= 74.0, (
            f"Day-0 high ({result}) should reflect the recent diurnal peak "
            f"(~75°F), not collapse to the current temperature (60°F)"
        )

    def test_daily_forecast_day_night_conversion_applied(
        self, daily_forecast_generator
    ):
        """Test that daily forecast applies day/night condition conversion (Bug Fix #2).

        The _apply_day_night_conversion method should convert sunny to clear_night
        during nighttime hours and vice versa.
        """
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
                "storm_probability": 10.0,
                "current_trend": 0.0,
            },
            "atmospheric_stability": 0.7,
            "cloud_analysis": {"cloud_cover": 30.0},
            "moisture_analysis": {"condensation_potential": 0.3},
        }

        sunrise_time = datetime(2026, 4, 9, 6, 30, 0)
        sunset_time = datetime(2026, 4, 9, 18, 45, 0)

        nighttime_date = datetime(2026, 4, 9, 22, 0, 0)
        is_night = not is_forecast_hour_daytime(
            nighttime_date, sunrise_time, sunset_time
        )
        assert is_night, "10 PM should be nighttime"

        result = daily_forecast_generator._apply_day_night_conversion(
            ATTR_CONDITION_SUNNY,
            nighttime_date,
            sunrise_time,
            sunset_time,
            meteorological_state,
        )

        assert (
            result == ATTR_CONDITION_CLEAR_NIGHT
        ), f"Nighttime sunny should become clear_night, got {result}"

    def test_daily_forecast_daytime_clear_night_becomes_sunny(
        self, daily_forecast_generator
    ):
        """Test that daytime clear_night converts to sunny."""
        meteorological_state = {
            "pressure_analysis": {
                "pressure_system": "normal",
            },
            "cloud_analysis": {"cloud_cover": 30.0},
        }

        sunrise_time = datetime(2026, 4, 9, 6, 30, 0)
        sunset_time = datetime(2026, 4, 9, 18, 45, 0)

        daytime_date = datetime(2026, 4, 9, 12, 0, 0)

        result = daily_forecast_generator._apply_day_night_conversion(
            ATTR_CONDITION_CLEAR_NIGHT,
            daytime_date,
            sunrise_time,
            sunset_time,
            meteorological_state,
        )

        assert (
            result == ATTR_CONDITION_SUNNY
        ), f"Daytime clear_night should become sunny, got {result}"


class TestDailyForecastConditionLifecycle:
    """Tests for lifecycle-based DailyForecastGenerator.forecast_condition()."""

    import pytest

    @pytest.fixture
    def generator(self):
        from custom_components.micro_weather.analysis.trends import TrendsAnalyzer
        from custom_components.micro_weather.forecast.daily import (
            DailyForecastGenerator,
        )

        return DailyForecastGenerator(TrendsAnalyzer({}))

    def _make_evolution(self, lifecycle):
        return {
            "lifecycle": lifecycle,
            "evolution_path": [],
            "confidence_levels": [],
            "transition_probabilities": {},
        }

    def _make_met_state(self, storm_prob=0, pressure_system="normal", trend=0.0):
        return {
            "pressure_analysis": {
                "storm_probability": storm_prob,
                "pressure_system": pressure_system,
                "current_trend": trend,
                "long_term_trend": trend,
            },
            "atmospheric_stability": 0.7,
        }

    def test_day0_uses_stable_phase_condition(self, generator):
        """Day 0 slot (hour 12) returns the stable phase condition."""
        from custom_components.micro_weather.forecast.evolution import LifecyclePhase

        lifecycle = [LifecyclePhase("stable", 0.0, 120.0, ATTR_CONDITION_SUNNY, 0.85)]
        result = generator.forecast_condition(
            0,
            ATTR_CONDITION_SUNNY,
            self._make_met_state(),
            {},
            self._make_evolution(lifecycle),
        )
        assert result == ATTR_CONDITION_SUNNY

    def test_deteriorating_arc_day_by_day(self, generator):
        """Falling pressure: day 0 pre-frontal cloudy, day 1 post-frontal cloudy."""
        from custom_components.micro_weather.forecast.evolution import LifecyclePhase

        # Front arrives at hour 18, peak 6h, post_frontal 24h, clearing 24h
        lifecycle = [
            LifecyclePhase("pre_frontal", 0.0, 18.0, ATTR_CONDITION_CLOUDY, 0.80),
            LifecyclePhase("frontal", 18.0, 24.0, ATTR_CONDITION_RAINY, 0.75),
            LifecyclePhase("post_frontal", 24.0, 48.0, ATTR_CONDITION_CLOUDY, 0.65),
            LifecyclePhase("clearing", 48.0, 72.0, ATTR_CONDITION_PARTLYCLOUDY, 0.55),
            LifecyclePhase("stabilizing", 72.0, 120.0, ATTR_CONDITION_SUNNY, 0.45),
        ]
        met_state = self._make_met_state(storm_prob=5)
        evolution = self._make_evolution(lifecycle)

        # Day 0 midpoint = hour 12 → pre_frontal → cloudy
        day0 = generator.forecast_condition(
            0, ATTR_CONDITION_PARTLYCLOUDY, met_state, {}, evolution
        )
        assert day0 == ATTR_CONDITION_CLOUDY

        # Day 1 midpoint = hour 36 → post_frontal → cloudy
        day1 = generator.forecast_condition(
            1, ATTR_CONDITION_PARTLYCLOUDY, met_state, {}, evolution
        )
        assert day1 == ATTR_CONDITION_CLOUDY

    def test_empty_lifecycle_falls_back_to_current_condition(self, generator):
        """Empty lifecycle returns current_condition (graceful fallback)."""
        result = generator.forecast_condition(
            0,
            ATTR_CONDITION_CLOUDY,
            self._make_met_state(),
            {},
            {
                "lifecycle": [],
                "evolution_path": [],
                "confidence_levels": [],
                "transition_probabilities": {},
            },
        )
        assert result == ATTR_CONDITION_CLOUDY

    def test_low_confidence_slots_clamped(self, generator):
        """Phase with base confidence < 0.4 clamps extreme conditions to middle ground."""
        from custom_components.micro_weather.forecast.evolution import LifecyclePhase

        lifecycle = [
            LifecyclePhase("uncertain", 0.0, 120.0, ATTR_CONDITION_SUNNY, 0.35)
        ]
        result = generator.forecast_condition(
            4,
            ATTR_CONDITION_SUNNY,
            self._make_met_state(),
            {},
            self._make_evolution(lifecycle),
        )
        # confidence = 0.35 < 0.4 → SUNNY clamped to partlycloudy
        assert result in (ATTR_CONDITION_PARTLYCLOUDY, ATTR_CONDITION_CLOUDY)


class TestDailyHighDiurnalPeakHorizon:
    """Regression tests for post-restart / late-afternoon daily high projection."""

    @staticmethod
    def _base_met_state(temp_trends):
        return {
            "pressure_analysis": {
                "pressure_system": "normal",
                "current_trend": 0.0,
                "long_term_trend": 0.0,
                "storm_probability": 0.0,
            },
            "atmospheric_stability": 0.7,
            "current_conditions": {KEY_HUMIDITY: 36.0},
            "moisture_analysis": {"trend_direction": "stable"},
            "temp_trends": temp_trends,
        }

    def test_late_afternoon_post_restart_does_not_project_warming(
        self, daily_forecast_generator
    ):
        """A steep partial-day slope at 16:39 must not project +25°F warming."""
        current_temp = 63.7
        met_state = self._base_met_state(
            {
                "current": 63.7,
                "average": 48.0,
                "trend": 4.27,
                "min": 31.3,
                "max": 63.7,
                "volatility": 10.0,
                "span_hours": 7.5,
            }
        )
        historical_patterns = {
            KEY_TEMPERATURE: {
                "volatility": 10.0,
                "trend_strength": 4.27,
                "seasonal_factor": 0.5,
            },
        }
        system_evolution = {"confidence_levels": [0.9, 0.7, 0.5, 0.4, 0.3]}

        highs = [
            daily_forecast_generator.forecast_temperature(
                day_idx,
                current_temp,
                met_state,
                historical_patterns,
                system_evolution,
                current_hour=16.65,
            )
            for day_idx in range(5)
        ]

        assert highs[0] == pytest.approx(63.7, abs=0.5)
        assert all(
            h <= 72.0 for h in highs
        ), f"Multi-day highs ramped unreasonably high: {highs}"

    def test_mid_morning_post_restart_steep_slope_is_rate_capped(
        self, daily_forecast_generator
    ):
        """A +7°F/h post-restart ramp at 11:00 is bounded by horizon and rate cap."""
        met_state = self._base_met_state(
            {
                "current": 48.0,
                "average": 39.5,
                "trend": 7.0,
                "min": 31.0,
                "max": 48.0,
                "volatility": 6.0,
                "span_hours": 2.5,
            }
        )

        # Remaining horizon = 15.0 - 11.0 = 4.0h; rate capped at 2.0°F/h -> +8.0°F.
        result = daily_forecast_generator._estimate_daily_high(
            48.0,
            7.0,
            met_state,
            current_hour=11.0,
        )
        assert result == pytest.approx(56.0, abs=0.01)

    def test_projection_horizon_decays_toward_diurnal_peak(
        self, daily_forecast_generator
    ):
        """Projected high decreases through the day and stops rising at 15:00."""
        met_state = self._base_met_state({})

        high_9am = daily_forecast_generator._estimate_daily_high(
            60.0, 1.5, met_state, current_hour=9.0
        )
        high_12pm = daily_forecast_generator._estimate_daily_high(
            60.0, 1.5, met_state, current_hour=12.0
        )
        high_2pm = daily_forecast_generator._estimate_daily_high(
            60.0, 1.5, met_state, current_hour=14.0
        )
        high_3pm = daily_forecast_generator._estimate_daily_high(
            60.0, 1.5, met_state, current_hour=15.0
        )
        high_5pm = daily_forecast_generator._estimate_daily_high(
            60.0, 1.5, met_state, current_hour=17.0
        )

        assert high_9am > high_12pm > high_2pm > high_3pm
        assert high_3pm == pytest.approx(60.0, abs=0.01)
        assert high_5pm == pytest.approx(60.0, abs=0.01)

    def test_generate_forecast_passes_current_hour(self, daily_forecast_generator):
        """End-to-end generate_forecast() caps late-afternoon highs and lows."""
        fake_now = datetime(2026, 12, 22, 16, 40, 0)
        sensor_data = {
            KEY_TEMPERATURE: 63.7,
            KEY_HUMIDITY: 36.0,
            "wind_speed": 6.1,
        }
        met_state = self._base_met_state(
            {
                "current": 63.7,
                "average": 48.0,
                "trend": 4.27,
                "min": 31.3,
                "max": 63.7,
                "volatility": 10.0,
                "span_hours": 7.5,
            }
        )
        historical_patterns = {
            KEY_TEMPERATURE: {
                "volatility": 10.0,
                "trend_strength": 4.27,
                "seasonal_factor": 0.5,
            },
        }
        system_evolution = {"confidence_levels": [0.9, 0.7, 0.5, 0.4, 0.3]}

        with patch(
            "custom_components.micro_weather.forecast.daily.dt_util.now",
            return_value=fake_now,
        ):
            forecast = daily_forecast_generator.generate_forecast(
                ATTR_CONDITION_CLOUDY,
                sensor_data,
                246.0,
                met_state,
                historical_patterns,
                system_evolution,
            )

        assert len(forecast) == 5
        assert forecast[0][KEY_TEMPERATURE] == pytest.approx(63.7, abs=0.5)
        assert forecast[0]["templow"] < forecast[0][KEY_TEMPERATURE]
        assert all(day[KEY_TEMPERATURE] <= 72.0 for day in forecast)
        assert all(day["templow"] < 70.0 for day in forecast)
