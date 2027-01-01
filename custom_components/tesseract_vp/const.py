"""Constants for the Tesseract VP integration."""
from datetime import timedelta

DOMAIN = "tesseract_vp"
DEFAULT_PORT = 8090
EVENT_POLL_INTERVAL = timedelta(seconds=2)
INFO_REFRESH_INTERVAL = timedelta(seconds=30)
HDMI_REFRESH_INTERVAL = timedelta(seconds=15)
HEALTH_REFRESH_INTERVAL = timedelta(seconds=60)

PLATFORMS = ["sensor", "binary_sensor", "switch"]

EVENT_STATE_KEYS = {
    "source": "source",
    "playing": "playing",
    "hdr": "hdr",
    "output": "output",
    "aspect": "aspect",
    "dtm": "dtm",
    "res": "resolution",
    "fps": "frame_rate",
    "allm": "allm",
    "paused": "paused",
    "watching": "watching",
}
