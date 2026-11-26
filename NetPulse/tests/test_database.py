import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.db.database import Base
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService


@pytest.fixture
def sessions(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(database, "SessionLocal", factory)
    yield factory
    engine.dispose()


def test_persistence_and_alerts(sessions):
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register_device(DeviceCreate(device_id="RTR-1", name="Router", device_type="router",
                                             ip_address="192.168.10.1"))
        with pytest.raises(DeviceAlreadyExistsError):
            service.register_device(DeviceCreate(device_id="RTR-1", name="Router", device_type="router",
                                                 ip_address="192.168.10.1"))
        with pytest.raises(DeviceNotFoundError):
            service.get_device("missing")
        service.update_status("RTR-1", "offline")
        service.update_status("RTR-1", "offline")
    with sessions() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device("RTR-1").status == "offline"
        assert len(service.repository.list_alerts()) == 1
        assert service.get_device_summary().offline_count == 1


def test_dependency_rolls_back_status_and_alert(sessions):
    with sessions.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register_device(
            DeviceCreate(device_id="RTR-1", name="Router", device_type="router", ip_address="192.168.10.1"))
    dependency = database.get_session()
    session = next(dependency)
    DeviceService(SQLAlchemyDeviceRepository(session)).update_status("RTR-1", "offline")
    session.flush()
    with pytest.raises(RuntimeError):
        dependency.throw(RuntimeError("simulated failure"))
    with sessions() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device("RTR-1").status == "online"
        assert service.repository.list_alerts() == []