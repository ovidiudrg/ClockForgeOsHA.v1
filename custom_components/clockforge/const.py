from datetime import timedelta

DOMAIN = "clockforge"
MANUFACTURER = "ClockForge"

CONF_RELAY_URL = "relay_url"
CONF_TOKEN = "token"
DEFAULT_RELAY_URL = "https://relay.clockforge.app"

# The relay holds what each clock reported last (every minute, a few seconds after a command).
SCAN_INTERVAL = timedelta(seconds=30)

SERVICE_SHOW_MESSAGE = "show_message"
SERVICE_NOTIFY = "notify"
ATTR_TEXT = "text"
ATTR_SECONDS = "seconds"
ATTR_COLOR = "color"
ATTR_PULSES = "pulses"
ATTR_TUBES = "tubes"
ATTR_BEEPS = "beeps"

PLATFORMS = ["binary_sensor", "button", "light", "number", "sensor", "switch"]
