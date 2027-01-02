"""Constants for the Tesseract VP integration."""
from datetime import timedelta

DOMAIN = "tesseract_vp"
DEFAULT_PORT = 8090
EVENT_POLL_INTERVAL = timedelta(seconds=2)
INFO_REFRESH_INTERVAL = timedelta(seconds=30)
HDMI_REFRESH_INTERVAL = timedelta(seconds=15)
STATUS_REFRESH_INTERVAL = timedelta(seconds=30)
MATCH_REFRESH_INTERVAL = timedelta(seconds=30)
HEALTH_REFRESH_INTERVAL = timedelta(seconds=60)
PJLINK_REFRESH_INTERVAL = timedelta(seconds=60)
EDID_REFRESH_INTERVAL = timedelta(minutes=5)
DTM_PRESETS_REFRESH_INTERVAL = timedelta(seconds=60)
PRESET_DATA_REFRESH_INTERVAL = timedelta(seconds=60)

PLATFORMS = ["sensor", "binary_sensor", "switch", "number", "button", "select"]

# These are the literal keys in the API's event state object.
EVENT_STATE_KEYS = {
    "source": "source",
    "playing": "playing",
    "hdr": "hdr",
    "output": "output",
    "aspect": "aspect",
    "dtm": "dtm",
    "res": "res",
    "fps": "fps",
    "allm": "allm",
    "paused": "paused",
    "watching": "watching",
}
