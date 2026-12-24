# Micro Weather Station - Development Setup

This directory contains a Docker-based development environment for testing the Micro Weather Station Home Assistant integration.

## Prerequisites

- Docker and Docker Compose installed
- Git

## Quick Start

1. **Clone and setup the project:**

   ```bash
   git clone <repository-url>
   cd micro-weather-station
   ```

2. **Start the development environment:**

   ```bash
   docker-compose up -d
   ```

3. **Access Home Assistant:**

   - Open your browser to `http://localhost:8123`
   - Complete the initial setup wizard
   - Add the integration from Settings → Devices & Services

4. **Monitor logs:**
   ```bash
   docker-compose logs -f homeassistant
   ```

## Development Workflow

### Making Code Changes

1. Edit the integration code in `custom_components/micro_weather/`
2. Restart Home Assistant to reload the integration:
   ```bash
   docker-compose restart homeassistant
   ```
3. Check the logs for any errors:
   ```bash
   docker-compose logs homeassistant
   ```

### Testing the Integration

The development environment includes sample sensors that provide realistic weather data:

- **Temperature**: Varies throughout the day (simulates diurnal cycle)
- **Humidity**: Fluctuates between 40-70%
- **Pressure**: Atmospheric pressure with small variations
- **Wind**: Speed and direction that change over time
- **Rain**: Occasional rain events every 15 minutes
- **Solar**: Radiation based on time of day

### Configuration

`config/configuration.yaml` sets the Home Assistant elevation to 350 m, to test the altitude correction, and defines the sample sensors.

### Debugging

Enable debug logging by adding to `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.micro_weather: debug
```

## Available Services

### Docker Services

- **homeassistant**: Home Assistant development instance on port 8123

### Useful Commands

```bash
# Start development environment
docker-compose up -d

# Stop development environment
docker-compose down

# Restart Home Assistant
docker-compose restart homeassistant

# View logs
docker-compose logs -f homeassistant

# Execute commands in the container
docker-compose exec homeassistant bash

# Clean up (remove containers and volumes)
docker-compose down -v
```

## Integration Testing

Once Home Assistant is running:

1. Go to **Settings > Devices & Services**
2. Click "Add Integration" and choose "Micro Weather Station"
3. Map the sample sensors
4. Check the weather card on your dashboard

## Troubleshooting

### Common Issues

1. **Integration not loading**: Check that `custom_components/micro_weather/` is properly mounted
2. **Sensors not found**: Ensure the template sensors are working in Developer Tools > Template
3. **Permission errors**: Make sure Docker has access to the project directory

### Resetting the Environment

To completely reset the development environment:

```bash
docker-compose down -v
rm -rf config/.storage config/.uuid
docker-compose up -d
```

This will give you a fresh Home Assistant installation.

## Architecture

```
custom_components/micro_weather/
├── __init__.py                    # Setup and update coordinator
├── config_flow.py                 # Setup and options screens
├── const.py                       # Configuration and data keys
├── external_forecast.py           # Optional forecast from another weather entity
├── history.py                     # Reloads past readings from the recorder
├── meteorological_constants.py    # Thresholds and tunable values
├── schema.py                      # Config flow schemas
├── sensor.py                      # Sensor platform (not loaded)
├── weather.py                     # Weather entity
├── weather_detector.py            # Reads the sensors and runs the analysis
├── weather_utils.py               # Unit conversions
├── analysis/
│   ├── core.py                    # Condition by priority
│   ├── atmospheric.py             # Sea-level pressure, fog, wind direction
│   ├── solar.py                   # Clear-sky model, cloud cover
│   └── trends.py                  # 48-hour history, trends, storm probability
└── forecast/
    ├── meteorological.py          # Stability, moisture, wind, cloud
    ├── evolution.py               # Timeline of conditions
    ├── daily.py                   # 5-day forecast
    └── hourly.py                  # 24-hour forecast
```

`MicroWeatherCoordinator` calls `WeatherDetector` on every update. The detector converts the readings to °F, inHg, mph and in/h, runs the analyzers, and creates the daily forecast. `weather.py` creates the hourly forecast.

How each part works is described in [WEATHER_DETECTION_ALGORITHM](WEATHER_DETECTION_ALGORITHM.md) and [WEATHER_FORECAST_ALGORITHM](WEATHER_FORECAST_ALGORITHM.md). Read them before changing thresholds, and update them with your change.

### Testing

The integration includes comprehensive test coverage:

- **Unit tests**: Test individual analyzer and generator modules
- **Integration tests**: Test full weather detection and forecasting workflows
- **Config flow tests**: Test configuration UI and validation
- **Validation tests**: Test constants and component structure

Run tests with:

```bash
python -m pytest tests/
```

CI runs everything except `tests/test_config_flow.py` on every supported Home Assistant version.
