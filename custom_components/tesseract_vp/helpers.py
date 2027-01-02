"""Small value conversion helpers."""
from __future__ import annotations


def api_bool(value):
    """Parse Tesseract's boolean values without treating the string '0' as true."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("1", "yes", "on", "true"):
            return True
        if normalized in ("0", "no", "off", "false"):
            return False
    return None
