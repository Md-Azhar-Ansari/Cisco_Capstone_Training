import structlog

from app.events import create_offline_alert
from app.models import DeviceCreate, DeviceResponse, DeviceStatus, DeviceSummary
from app.repositories.contracts import DeviceRepository


logger = structlog.get_logger("netpulse.service")


class DeviceError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device '{device_id}' {self.description}")


class DeviceAlreadyExistsError(DeviceError):
    description = "already exists"


class DeviceNotFoundError(DeviceError):
    description = "not found"


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository

    def register_device(self, device: DeviceCreate) -> DeviceResponse:
        if self.repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        result = self.repository.add_device(DeviceResponse(**device.model_dump()))
        logger.info("device_registered", device_id=device.device_id)
        return result

    def list_devices(self) -> list[DeviceResponse]:
        return self.repository.list_devices()

    def get_device(self, device_id: str) -> DeviceResponse:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        previous = self.get_device(device_id)
        updated = self.repository.update_status(device_id, status)
        if previous.status != status:
            logger.info("device_status_changed", device_id=device_id)
        if previous.status == "online" and status == "offline":
            create_offline_alert(self.repository, device_id)
            logger.info("offline_alert_created", device_id=device_id)
        return updated

    def get_device_summary(self) -> DeviceSummary:
        devices = self.repository.list_devices()
        return DeviceSummary(
            total_devices=len(devices),
            online_count=sum(device.status == "online" for device in devices),
            offline_count=sum(device.status == "offline" for device in devices),
            device_types=sorted({device.device_type for device in devices}),
        )