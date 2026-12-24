# Micro Weather Station for Home Assistant

[![hacs][hacsbadge]][hacs]
[![GitHub Release][releases-shield]][releases]
[![CI][ci-shield]][ci]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

A Home Assistant custom integration that creates a smart weather station by analyzing your existing sensor data to determine accurate weather conditions for your specific location and microclimate. Weather station data from external services can be unreliable or not reflect your specific environment - this integration uses your actual sensor readings to provide weather conditions that truly represent what's happening at your location.

![Micro Weather Station][logo]

## Why This Integration?

Weather station data can be unreliable or not reflect your specific microclimate. Here are better ways to detect weather conditions using your actual sensor data:

- **🎯 Microclimate Accuracy**: Your backyard might be sunny while the nearest weather station reports cloudy
- **🌡️ Local Temperature**: Your sensors know the exact temperature in your garden, not 10 miles away
- **🌧️ Precipitation Detection**: Know immediately when it starts raining at your location
- **💨 Wind Conditions**: Detect actual wind conditions affected by your local terrain and structures
- **☀️ Solar Analysis**: Use your solar radiation sensors to accurately detect cloud cover
- **☀️ Astronomical Precision**: Advanced cloud cover analysis using solar elevation and clear-sky radiation calculations
- **🏠 Hyperlocal Weather**: Get weather conditions specific to your property and environment
- **🌍 Multi-Unit Support**: Works seamlessly with both metric and imperial sensor units

This integration analyzes your real sensor data to provide weather conditions that truly represent what's happening at your exact location.

## Features

- 🌡️ **Smart Weather Detection**: Analyzes real sensor data to determine weather conditions
- 🧠 **Intelligent Algorithms**: Uses solar radiation, precipitation, wind, and pressure data
- 🌦️ **Weather Entity**: One weather entity with current conditions and forecasts
- 🌡️ **"Feels Like" Temp**: Calculates Apparent Temperature (Heat Index/Wind Chill) automatically
- 📈 **Local Forecast**: 5-day daily and 24-hour hourly forecasts from your own readings, most useful for the next 6 to 24 hours
- 🛰️ **Optional External Forecast**: Pick any other weather entity to supply the coming days, with the local forecast as the fallback
- ⚙️ **Flexible Configuration**: Works with any combination of available sensors
- 🔧 **Dynamic Sensor Management**: Add or remove sensors anytime through the options flow
- 🔄 **Real-time Analysis**: Updates based on actual sensor readings
- 📱 **Easy Configuration**: Simple setup through Home Assistant UI with sensor selection
- 🌍 **Multilingual Support**: Available in English, Italian, German, Spanish, French, and Russian
- 🔄 **Multi-Unit Support**: Automatic detection and conversion between metric and imperial units

## Installation

### Method 1: HACS (Recommended)

HACS (Home Assistant Community Store) is the easiest way to install and manage custom integrations.

#### Prerequisites

- [HACS](https://hacs.xyz/) must be installed in your Home Assistant instance
- Home Assistant version 2025.1.4 or higher (CI-tested against 2025.1.4, 2026.2.3 and 2026.10.4)

#### Installation Steps

1. **Open HACS**: Go to HACS in your Home Assistant sidebar
2. **Navigate to Integrations**: Click on "Integrations"
3. **Search and Install**:
   - Search for "Micro Weather Station" in HACS
   - Click on it and select "Download"
   - Choose the latest version
4. **Restart Home Assistant**: Required for the integration to load

### Method 2: Manual Installation

For advanced users or custom setups.

#### Download Options

- **Latest Release**: Download from [GitHub Releases](https://github.com/caplaz/micro-weather-station/releases)
- **Development Version**: Clone the repository for latest features

#### Installation Steps

1. **Download Files**:

   ```bash
   # Option A: Download release
   # (replace X.Y.Z with the latest version from the releases page)
   wget https://github.com/caplaz/micro-weather-station/archive/refs/tags/vX.Y.Z.zip
   unzip vX.Y.Z.zip

   # Option B: Clone repository
   git clone https://github.com/caplaz/micro-weather-station.git
   ```

2. **Copy to Home Assistant**:

   ```bash
   # Copy the integration folder to your custom_components directory
   cp -r micro-weather-station*/custom_components/micro_weather /config/custom_components/
   ```

3. **Verify Installation**:
   Your directory structure should look like:

   ```
   /config/custom_components/micro_weather/
   ├── __init__.py
   ├── config_flow.py
   ├── const.py
   ├── external_forecast.py
   ├── history.py
   ├── manifest.json
   ├── meteorological_constants.py
   ├── schema.py
   ├── sensor.py
   ├── strings.json
   ├── version.py
   ├── weather.py
   ├── weather_detector.py
   ├── weather_utils.py
   ├── analysis/
   │   ├── core.py
   │   ├── atmospheric.py
   │   ├── solar.py
   │   └── trends.py
   ├── forecast/
   │   ├── meteorological.py
   │   ├── evolution.py
   │   ├── daily.py
   │   └── hourly.py
   └── translations/
       ├── de.json
       ├── en.json
       ├── es.json
       ├── fr.json
       ├── it.json
       └── ru.json
   ```

4. **Restart Home Assistant**: Go to Settings → System → Restart

### Method 3: Development/Testing Installation

For developers wanting to test or contribute.

#### Prerequisites

- Git installed
- Home Assistant development environment
- Python 3.13+ with virtual environment

#### Development Setup

1. **Clone Repository**:

   ```bash
   git clone https://github.com/caplaz/micro-weather-station.git
   cd micro-weather-station
   ```

2. **Create Symbolic Link** (preserves git history):

   ```bash
   # Link to your HA config directory
   ln -s $(pwd)/custom_components/micro_weather /config/custom_components/micro_weather
   ```

3. **Install Development Dependencies**:

   ```bash
   pip install -r requirements-dev.txt
   ```

4. **Run Tests**:
   ```bash
   python -m pytest tests/
   ```

#### Docker Development Environment

For quick testing and development, use the included Docker setup:

1. **Prerequisites**:

   - Docker and Docker Compose installed
   - Git (for cloning)

2. **Quick Start**:

   ```bash
   # Clone and setup
   git clone https://github.com/caplaz/micro-weather-station.git
   cd micro-weather-station

   # Start development environment
   ./dev.sh start

   # Access Home Assistant at http://localhost:8123
   ```

3. **Development Workflow**:

   ```bash
   # View logs
   ./dev.sh logs

   # Run tests
   ./dev.sh test

   # Restart environment
   ./dev.sh restart

   # Stop environment
   ./dev.sh stop

   # Clean up (removes containers and volumes)
   ./dev.sh clean
   ```

4. **Testing the Integration**:

   - The environment includes simulated weather sensors
   - Integration is pre-configured with altitude correction (350m for testing) - set to 0 for raw sensor pressure
   - Template sensors provide realistic weather data variations
   - Debug logging is enabled for troubleshooting

See [DEVELOPMENT](DEVELOPMENT.md) for detailed setup instructions and troubleshooting.

### Verification

After installation, verify the integration is loaded:

1. **Check Logs**: Go to Settings → System → Logs

   - Look for `micro_weather` entries
   - No errors should be present

2. **Integration Available**: Go to Settings → Devices & Services

   - Click "Add Integration"
   - Search for "Micro Weather Station"
   - It should appear in the list

3. **Version Check**: In Developer Tools → States, search for `weather.micro_weather_station`
   - The entity should be available after configuration

## Configuration

### Step 1: Adding the Integration

1. **Navigate to Integrations**: Go to Settings → Devices & Services
2. **Add Integration**: Click "Add Integration" button
3. **Search**: Type "Micro Weather Station" in the search box
4. **Select**: Click on "Micro Weather Station" from the results

### Step 2: Sensor Configuration

The configuration flow will guide you through selecting your sensors:

#### Required Sensors

- **Outdoor Temperature**: Select your outdoor temperature sensor entity (required)
- **Update Interval**: How often to read the sensors, 1 to 60 minutes (default and recommended: 5)

#### Station Altitude

This converts a **station (absolute)** pressure reading to sea level.

- If your pressure sensor reports **relative** or **sea-level** pressure, enter **0**. Otherwise it is corrected twice.
- The field uses feet on US customary systems and meters otherwise. **On US customary systems, check the suggested value**: it is in meters.

#### Zenith Max Radiation

Found under **Configure** after setup, once a solar radiation sensor is set. It is what your solar sensor would read under a clear sky with the sun directly overhead. **Leave it near 1000 W/m²** unless the log suggests raising it on clear days. If it is too high, clear skies read as partly cloudy.

#### Optional Sensors

Configure additional sensors for enhanced weather detection:

| Sensor Type         | Description                   | Purpose                                                |
| ------------------- | ----------------------------- | ------------------------------------------------------ |
| **Dewpoint**        | Dewpoint temperature sensor   | Direct dewpoint measurement for improved accuracy      |
| **Humidity**        | Humidity percentage sensor    | Humidity readings and fog detection                    |
| **Pressure**        | Atmospheric pressure sensor   | Storm prediction and weather forecasting               |
| **Wind Speed**      | Wind speed sensor             | Wind conditions and storm detection                    |
| **Wind Direction**  | Wind direction sensor         | Wind data and storm tracking                           |
| **Wind Gust**       | Wind gust sensor              | Severe weather and storm detection                     |
| **Rain Rate**       | Precipitation rate sensor     | Precipitation intensity measurement                    |
| **Rain State**      | Rain binary sensor (on = wet) | Light drizzle the rate sensor misses                   |
| **Solar Radiation** | Solar radiation sensor (W/m²) | Cloud cover detection and solar analysis               |
| **Solar Lux**       | Light level sensor (lx)       | Day/night and cloud detection (backup)                 |
| **UV Index**        | UV index sensor               | Clear sky detection and solar intensity                |
| **Sun Sensor**      | Solar elevation sensor        | Precise cloud cover calculations based on sun position (accepts `sun.sun` or a `sensor.*` entity reporting the elevation in degrees, e.g. `sensor.sun_solar_elevation`). **Set it to `sun.sun`**: needed for clear nights, and to tell day from night without a light sensor |
| **Lightning Strike Count, Distance, Time** | Lightning detector, e.g. Ecowitt WH57 | Real thunderstorm detection instead of a guess |
| **Forecast Entity** | Any `weather.*` entity from a weather service | Hourly and daily forecast, see [External forecast](#external-forecast-optional) |

#### Unit Conversion Support

The integration automatically detects and converts between different sensor units:

- **Temperature**: °C ↔ °F
- **Pressure**: hPa/mbar ↔ inHg ↔ psi
- **Wind Speed**: km/h, mph, m/s
- **Altitude**: m ↔ ft (automatically adapts to your Home Assistant unit system)

**Supported Configurations:**

- ✅ Metric weather stations (°C, hPa, km/h)
- ✅ Imperial weather stations (°F, inHg, mph)
- ✅ Mixed environments (any combination)
- ✅ SI units (m/s wind speed)
- ✅ Dynamic altitude units (meters/feet based on HA system settings)

#### Example Configuration

```yaml
# Example sensor mappings:
Outdoor Temperature: sensor.outdoor_temperature # Required
Station Altitude: 0 # 0 for relative (sea-level) pressure
Humidity: sensor.outdoor_humidity # Optional - fog detection
Pressure: sensor.atmospheric_pressure # Optional - storm prediction
Wind Speed: sensor.wind_speed # Optional - wind conditions
Rain State: binary_sensor.rain_detector # Optional - precipitation detection
Solar Radiation: sensor.solar_radiation # Optional - cloud cover analysis
Sun Sensor: sun.sun # Optional - cloud cover and clear nights
Forecast Entity: weather.my_weather_service # Optional - forecast for the coming days
```

**Note**: The integration focuses on outdoor environmental sensors. Indoor sensors are not used for weather condition detection.

### Step 3: Dashboard Integration

#### Add Weather Card

1. **Edit Dashboard**: Go to your dashboard and click "Edit"
2. **Add Card**: Click "Add Card" → "Weather Forecast"
3. **Configure**: Select `weather.micro_weather_station`
4. **Save**: The weather card should display your data

### Step 4: Automation Testing

Create a test automation to verify the integration works:

```yaml
# Test automation
automation:
  - alias: "Test Weather Integration"
    trigger:
      - platform: state
        entity_id: weather.micro_weather_station
    action:
      - service: notify.persistent_notification
        data:
          message: >
            Weather changed to: {{ states('weather.micro_weather_station') }}
            Temperature: {{ state_attr('weather.micro_weather_station', 'temperature') }}°C
          title: "Weather Update"
```

## Entities Created

### Weather Entity

- `weather.micro_weather_station` - Main weather entity with current conditions and forecast

This is the only entity. It does not duplicate your sensors: use your own sensor entities for single values, or the attributes of the weather entity (`temperature`, `humidity`, `pressure`, `wind_speed`, `wind_bearing`, `dew_point`, `apparent_temperature`, `cloud_coverage`, `uv_index`, `visibility`).

## Dewpoint

- **Direct Dewpoint**: If you have a dewpoint sensor, it will be used directly for maximum accuracy
- **Calculated Dewpoint**: If no dewpoint sensor is available, it will be calculated from temperature and humidity using the Magnus formula

## Weather Detection Logic

The integration uses a modular architecture with specialized analyzers to process your sensor data:

- **Core Analyzer**: Decides the condition by priority: lightning sensor, precipitation, fog, strong wind, then the sky
- **Atmospheric Analyzer**: Pressure systems, fog detection scoring (0-100 points), and storm probability
- **Solar Analyzer**: Cloud cover estimation using solar radiation and clear-sky models
- **Trends Analyzer**: 48-hour history and pressure trends

After dark no station sensor can see the sky, so the late-afternoon sky is carried into the night. For the rules and thresholds, see [WEATHER_DETECTION_ALGORITHM](WEATHER_DETECTION_ALGORITHM.md).

## Forecasting

The integration provides a 5-day daily and a 24-hour hourly forecast from your own readings.

- **Conditions** follow the pressure trend: falling, steady or rising.
- **Daily highs and lows** start from what your station measured in the last 24 hours.
- **Hourly rain** starts from the rain falling now and fades out over a few hours.

**What to expect:** one station cannot see weather that has not arrived yet. The forecast is most useful for the next 6 to 24 hours. From tomorrow onward, temperatures are about as accurate as repeating the last 24 hours, and rain is rarely caught more than a day ahead. For those days, add an external forecast.

### External Forecast (optional)

Pick any other weather entity you already have in Home Assistant, such as the National Weather Service, Pirate Weather, Open-Meteo or Met.no: **Settings → Devices & Services → Micro Weather Station → Configure → Configure External Forecast**. Leave it blank (the default) to use only your own sensors.

- **Your sensors keep the current conditions.** While it is raining at your station, the current hour shows the measured rain.
- **The entity supplies the hourly and daily forecast**, as it is, without correction for your location.
- **Daily rows** use its daily forecast. If it has none, they are built from its day/night forecast, or else from its hourly one.
- **Missing highs, lows, humidity, wind or conditions** in a daily row are filled in from the station's own forecast for the first five days. A missing rain amount stays empty.
- **If the entity is unavailable or has no forecast**, the local forecast is used. After a single failed read, the last good forecast is kept for up to 2 hours. This is decided separately for daily and hourly, so an entity without an hourly forecast still supplies the days.
- **The number of days and hours** is what the entity offers.

Two attributes of the weather entity show what is in use: `daily_forecast_source` and `hourly_forecast_source`. They contain the entity ID or `local`, and exist only when a forecast entity is set.

You cannot pick this integration's own entity. Do not pick a template or group that copies it either, because the forecast would feed itself.

For the method and the measured accuracy, see [WEATHER_FORECAST_ALGORITHM](WEATHER_FORECAST_ALGORITHM.md).

## Historical Data

**The integration never downloads historical weather data.** It has no archive or
external weather service to fetch from: it reads only the Home Assistant entities
you mapped in the configuration flow, plus their last 48 hours from your own
Home Assistant recorder when it starts. It keeps working offline. An external
forecast, if you set one, also comes from a Home Assistant entity.

Two different things are called "history" here:

| History | Source | Retention |
| ------- | ------ | --------- |
| Trend window (used for forecasting) | Readings kept in memory, reloaded from the Home Assistant recorder at startup | Rolling 48 h, at least 192 samples (576 samples at the default 5-minute update interval) |
| Long-term history (dashboards, analysis) | The Home Assistant recorder, which stores this integration's weather entity | Whatever your recorder retention is set to |

What this means in practice:

- **A restart or a settings change keeps the trend window.** The last 48 hours of
  your sensors are read back from the recorder, so last night's low and this
  afternoon's sky are still known.
- **Your sensors must be recorded for this to work.** Without the recorder, or
  for sensors excluded from it, the window starts empty and fills up with live
  readings. Daily lows then need about 18 hours to settle.
- **For anything older than 48 hours, use Home Assistant's own tools.** The
  recorder stores this integration's entities automatically when the recorder is
  enabled: the History panel, the Logbook, Developer Tools → Statistics, and the
  `home-assistant_v2.db` database all keep the long-term record.

## Automation Examples

### Weather-Based Lighting

```yaml
automation:
  - alias: "Cloudy Day Lights"
    trigger:
      - platform: state
        entity_id: weather.micro_weather_station
        to: "cloudy"
    action:
      - service: light.turn_on
        target:
          entity_id: light.living_room
        data:
          brightness: 200
```

### Storm Preparation

```yaml
automation:
  - alias: "Storm Alert"
    trigger:
      - platform: state
        entity_id: weather.micro_weather_station
        to: "lightning-rainy"
    action:
      - service: notify.mobile_app
        data:
          message: "Storm detected! Secure outdoor items."
          title: "Weather Alert"

```

### Smart Irrigation

```yaml
automation:
  - alias: "Skip Irrigation on Rain"
    trigger:
      - platform: time
        at: "06:00:00"
    condition:
      - condition: not
        conditions:
          - condition: state
            entity_id: weather.micro_weather_station
            state: "rainy"
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.garden_sprinklers
```

### Temperature Alerts

```yaml
automation:
  - alias: "High Temperature Alert"
    trigger:
      - platform: numeric_state
        entity_id: weather.micro_weather_station
        attribute: temperature
        above: 30
    action:
      - service: notify.mobile_app
        data:
          message: "Temperature is high: {{ state_attr('weather.micro_weather_station', 'temperature') }}°"
```

## Lovelace Cards

### Weather Card

```yaml
type: weather-forecast
entity: weather.micro_weather_station
```

### Hourly Forecast Card

```yaml
type: weather-forecast
entity: weather.micro_weather_station
forecast_type: hourly
```

## Development and Testing

This integration is perfect for:

- 🌡️ **Smart Weather Detection**: Use your existing sensors to get intelligent weather condition detection
- 🏠 **Enhanced Automation**: Create more accurate weather-based automation using real sensor data
- 📊 **Data Analysis**: Understand weather patterns based on your actual sensor readings
- 📈 **Accurate Forecasting**: Get weather conditions that match your local environment
- 🔧 **Sensor Integration**: Make better use of your weather station investment

## Troubleshooting

### Common Installation Issues

#### Integration Not Found

**Problem**: "Micro Weather Station" doesn't appear when adding integrations.

**Solutions**:

1. **Verify Installation**:
   ```bash
   # Check if files exist
   ls -la /config/custom_components/micro_weather/
   ```
2. **Check Logs**: Settings → System → Logs, search for `micro_weather`
3. **Restart Required**: Restart Home Assistant after installation
4. **Clear Browser Cache**: Hard refresh (Ctrl+F5) or clear cache

#### Integration Loading Errors

**Problem**: Integration loads but shows errors in logs.

**Solutions**:

1. **Check the Home Assistant Version**: Requires 2025.1.4 or higher
2. **Verify Dependencies**: All sensors should exist in HA
3. **Review Manifest**: Check `custom_components/micro_weather/manifest.json`
4. **File Permissions**: Ensure files are readable by HA user

### Configuration Issues

#### No Sensors Available

**Problem**: Dropdown menus are empty during configuration.

**Solutions**:

1. **Verify Sensor Entities**:
   - Go to Developer Tools → States
   - Search for your temperature sensors
   - Entity IDs must match exactly
2. **Check Sensor Types**:
   ```yaml
   # Valid temperature sensors should have device_class
   sensor.outdoor_temp:
     device_class: temperature
     unit_of_measurement: "°C" # or "°F"
   ```
3. **Sensor States**: Ensure sensors have valid numeric values

#### Weather Conditions Not Updating

**Problem**: Weather entity stuck on one condition.

**Diagnostic Steps**:

1. **Check Sensor Values**:

   ```bash
   # In Developer Tools → States, verify:
   sensor.outdoor_temperature: 22.5  # Valid number
   sensor.humidity: 65              # 0-100 range
   sensor.pressure: 1013.2          # Valid pressure
   ```

2. **Review Detection Logic**:

   - Rain rate above 0.01 in/h, or a wet rain sensor = Rainy
   - Very humid, calm and dim = Foggy
   - Otherwise the sky, from solar radiation compared with a clear sky
   - If clear days read as cloudy, check that a sun sensor is set and that
     Zenith Max Radiation is near 1000

3. **Check the Update Interval**: 5 minutes is recommended

#### Rain Detection Issues

**Problem**: Incorrect precipitation or fog detection.

**Common Causes & Solutions**:

1. **Rain State Values**: the sensor must be a binary sensor (`on` = wet) or report `wet` or `dry`.

2. **Rain Shown on a Dry Day**:

   - A wet rain-state sensor counts as rain even at a zero rate, so that light drizzle is not missed
   - Dew (wind below 3 mph and humidity of 85% or more) and a sensor drying in the sun are ignored
   - A sensor that dries slowly can still show rain at night or under cloud

3. **Drizzle Not Reported**: in calm, very humid air it looks the same as dew until the rain rate exceeds 0.01 in/h

### Testing and Validation

#### Manual Testing Steps

1. **Basic Functionality Test**:

   ```yaml
   # Developer Tools → Services
   service: homeassistant.update_entity
   target:
     entity_id: weather.micro_weather_station
   ```

2. **Sensor Response Test**:

   - Manually change a sensor value (if possible)
   - Wait for update interval
   - Check if weather condition changes

3. **Forecast Test**:
   ```yaml
   # Developer Tools → Actions
   action: weather.get_forecasts
   target:
     entity_id: weather.micro_weather_station
   data:
     type: daily # or hourly
   ```

#### Log Analysis

**Enable Debug Logging**:

```yaml
# configuration.yaml
logger:
  default: info
  logs:
    custom_components.micro_weather: debug
```

**Key Log Messages**:

- `Setting up Micro Weather Station integration`: the integration is loading
- `Weather update - sensor data: ..., condition: ...`: the readings and the result of each update
- `Could not restore past readings`: the recorder could not be read, so the history starts empty
- `Consider increasing zenith_max_radiation`: the solar sensor reads above a clear sky

#### Performance Monitoring

1. **Resource Usage**:

   - Monitor CPU usage during updates
   - Check memory consumption
   - Verify update frequency is appropriate

2. **Sensor Health**:
   ```yaml
   # Create automation to monitor sensor availability
   automation:
     - alias: "Weather Sensor Health Check"
       trigger:
         - platform: state
           entity_id: sensor.outdoor_temperature
           to: "unavailable"
       action:
         - service: notify.persistent_notification
           data:
             message: "Weather sensor offline: outdoor temperature"
   ```

### Advanced Debugging

#### Integration Reload

```yaml
# Developer Tools → Services
service: homeassistant.reload_config_entry
target:
  entity_id: weather.micro_weather_station
```

#### Custom Component Debugging

1. **Check Integration Registry**:

   - Settings → Devices & Services
   - Find "Micro Weather Station"
   - Click "Configure" to verify settings

2. **Entity Registry Verification**:

   - Developer Tools → States
   - `weather.micro_weather_station` should be present
   - Check its attributes

3. **Component State Machine**:
   ```yaml
   # Verify the entity in Developer Tools
   weather.micro_weather_station:
     state: "sunny"  # Valid weather condition
     attributes:
       temperature: float  # Numeric value
       humidity: float     # 0-100 range
   ```

### Getting Help

#### Information to Provide

When reporting issues, include:

1. **Home Assistant Version**: Settings → About
2. **Integration Version**: Check HACS or git tag
3. **Sensor Configuration**: List of configured sensors
4. **Error Logs**: Full error messages from logs
5. **Sensor States**: Current values of configured sensors

#### Useful Commands

```bash
# Check HA logs for errors
grep -i "micro_weather" /config/home-assistant.log

# Verify file integrity
find /config/custom_components/micro_weather -name "*.py" -exec python -m py_compile {} \;

# Check sensor availability
ha-cli state list | grep temperature
```

#### Support Channels

- 🐛 [GitHub Issues](https://github.com/caplaz/micro-weather-station/issues) - Bug reports and feature requests
- 💬 [Home Assistant Community](https://community.home-assistant.io/) - General questions and discussions
- 📚 [Documentation](https://github.com/caplaz/micro-weather-station#readme) - Complete setup guide

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

### Development Setup

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test with Home Assistant
5. Submit a pull request

## Support

- 🐛 [Report Issues](https://github.com/caplaz/micro-weather-station/issues)
- 💬 [Community Forum](https://community.home-assistant.io/)
- 📚 [Home Assistant Documentation](https://www.home-assistant.io/docs/)

## Acknowledgments

Special thanks to [@jacroe](https://github.com/jacroe) (Jacob Roeland), Mia, and [@mtheli](https://github.com/mtheli) for their valuable contributions to the v4.3.0 release!
Special thanks to [@Intecpsp](https://github.com/Intecpsp) for their valuable contributions to this project!

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Changelog

See [CHANGELOG](CHANGELOG.md) for the complete changelog.

---

**Note**: This smart weather station uses your existing sensor data to intelligently detect weather conditions. Configure your sensors during setup to get accurate weather detection based on your local environment.

[ci-shield]: https://img.shields.io/github/actions/workflow/status/caplaz/micro-weather-station/ci.yml?style=for-the-badge&label=CI
[ci]: https://github.com/caplaz/micro-weather-station/actions/workflows/ci.yml
[commits-shield]: https://img.shields.io/github/commit-activity/y/caplaz/micro-weather-station.svg?style=for-the-badge&v=4.5.1
[commits]: https://github.com/caplaz/micro-weather-station/commits/main
[hacs]: https://github.com/hacs/integration
[hacsbadge]: https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge
[license-shield]: https://img.shields.io/github/license/caplaz/micro-weather-station.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/caplaz/micro-weather-station.svg?style=for-the-badge&v=4.5.1
[releases]: https://github.com/caplaz/micro-weather-station/releases
[logo]: https://raw.githubusercontent.com/caplaz/micro-weather-station/main/images/logo.png
