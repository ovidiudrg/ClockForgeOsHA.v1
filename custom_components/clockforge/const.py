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
SERVICE_PLAY_SHOW = "play_show"
SERVICE_SET_ALARM = "set_alarm"
ATTR_SHOW = "show"
ATTR_EFFECT = "effect"
ATTR_START_IN = "start_in"
ATTR_START_AT = "start_at"
# Enough for the command to reach every clock through the relay before the start.
DEFAULT_SHOW_START_IN = 3
ATTR_TEXT = "text"
ATTR_SECONDS = "seconds"
ATTR_COLOR = "color"
ATTR_PULSES = "pulses"
ATTR_TUBES = "tubes"
ATTR_BEEPS = "beeps"

PLATFORMS = ["binary_sensor", "button", "light", "number", "select", "sensor", "switch", "time", "update"]
