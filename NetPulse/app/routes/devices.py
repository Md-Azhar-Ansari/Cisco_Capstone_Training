from typing import Annotated

import structlog
from fastapi import APIRouter, Depends

from app.db.dependencies import get_device_service
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceSummary, StatusUpdate
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter()
logger = structlog.get_logger("netpulse.routes")


Service = Annotated[DeviceService, Depends(get_device_service)]


@router.post("/devices", response_model=DeviceResponse, status_code=201,
             responses={409: {"description": "Device already exists"}})
def register_device(device: DeviceCreate, service: Service) -> DeviceResponse:
    logger.info("device_registration_requested", device_id=device.device_id)
    return service.register_device(device)


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(service: Service) -> list[DeviceResponse]:
    return service.list_devices()


@router.get("/devices/summary", response_model=DeviceSummary)
def device_summary(service: Service) -> DeviceSummary:
    return service.get_device_summary()


@router.get("/devices/{device_id}", response_model=DeviceResponse,
            responses={404: {"description": "Device not found"}})
def get_device(device_id: str, service: Service) -> DeviceResponse:
    return service.get_device(device_id)


@router.patch("/devices/{device_id}/status", response_model=DeviceResponse,
              responses={404: {"description": "Device not found"}})
def update_status(device_id: str, update: StatusUpdate, service: Service) -> DeviceResponse:
    return service.update_status(device_id, update.status)


def get_probe_device(device_id: str, service: Service) -> DeviceResponse:
    return service.get_device(device_id)


@router.get("/devices/{device_id}/probe", responses={404: {"description": "Device not found"}})
async def probe_device(device: Annotated[DeviceResponse, Depends(get_probe_device)]) -> dict[str, str | bool]:
    return await simulate_device_probe(device.device_id)


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: Service) -> list[AlertResponse]:
    return service.repository.list_alerts()