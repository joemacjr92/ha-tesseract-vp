"""Shared fixtures and import configuration for integration tests."""
from __future__ import annotations

import sys
from pathlib import Path

pytest_plugins = "pytest_homeassistant_custom_component"

# The Home Assistant test plugin configures custom integrations, but this
# repository is not installed as a Python package. Add its root for imports.
REPOSITORY_ROOT = str(Path(__file__).resolve().parents[1])
if REPOSITORY_ROOT not in sys.path:
    sys.path.insert(0, REPOSITORY_ROOT)
