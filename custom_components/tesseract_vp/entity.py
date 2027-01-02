"""Common entity helpers."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TesseractVPCoordinator


class TesseractVPEntity(CoordinatorEntity[TesseractVPCoordinator]):
    """Base class for Tesseract VP entities."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TesseractVPCoordinator, entry_id: str, name: str
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_{name}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=coordinator.device_name,
            manufacturer="Tesseract VP",
            model="Fire TV Cube video processor",
            configuration_url=coordinator.api.base_url,
        )

    # Subclasses declare only the API snapshots their state depends on.
    _availability_endpoints: tuple[str, ...] = ()

    @property
    def available(self) -> bool:
        """Keep entities available only while their own data source is healthy."""
        if not super().available:
            return False
        return all(
            self.coordinator.is_endpoint_available(endpoint)
            for endpoint in self._availability_endpoints
        )
