"""Neo4j driver: dropped idle connections are checked and replaced."""
import asyncio

from app.config import get_settings
from app.graph import driver


def test_driver_checks_idle_connections_and_replaces_old_ones(monkeypatch):
    seen = {}

    class FakeDriver:
        async def verify_connectivity(self):
            pass

    def fake_driver(uri, **kwargs):
        seen.update(kwargs)
        return FakeDriver()

    monkeypatch.setattr(driver.AsyncGraphDatabase, "driver", fake_driver)
    asyncio.run(driver.Neo4jDriver().connect(get_settings()))
    assert seen["liveness_check_timeout"] == 30
    assert seen["max_connection_lifetime"] == 300
