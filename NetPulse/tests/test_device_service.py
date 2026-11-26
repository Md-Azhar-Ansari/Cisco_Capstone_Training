import asyncio

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService
from app.services.probe import simulate_device_probe


@pytest.fixture
def service():
    return DeviceService(InMemoryDeviceRepository())


def device(device_id="RTR-101", device_type="router", status="online"):
    return DeviceCreate(device_id=device_id, name="Device", device_type=device_type,
                        ip_address="192.168.10.1", status=status)


def test_registration_and_domain_errors(service):
    assert service.register_device(device()).device_id == "RTR-101"
    assert service.get_device("RTR-101").status == "online"
    with pytest.raises(DeviceAlreadyExistsError):
        service.register_device(device())
    with pytest.raises(DeviceNotFoundError):
        service.get_device("missing")


def test_summary_and_alert_rule(service):
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0, "online_count": 0, "offline_count": 0, "device_types": []}
    service.register_device(device("SW-1", "switch"))
    service.register_device(device("RTR-1", "router"))
    service.register_device(device("RTR-2", "router", "offline"))
    assert service.repository.list_alerts() == []
    service.update_status("SW-1", "offline")
    service.update_status("SW-1", "offline")
    assert len(service.repository.list_alerts()) == 1
    assert service.get_device_summary().model_dump() == {
        "total_devices": 3, "online_count": 1, "offline_count": 2,
        "device_types": ["router", "switch"]}


def test_probe():
    assert asyncio.run(simulate_device_probe("RTR-1")) == {
        "device_id": "RTR-1", "reachable": True, "simulated": True}