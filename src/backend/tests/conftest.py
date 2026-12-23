"""Test setup. Run inside the API container:

    docker exec sphnix-api pytest

Tests never touch real data: models live in an in-memory SQLite database, and Redis
(device sessions, throttling) uses database 15, which is wiped around every test.
"""

import os

# Must be set before anything imports core.config / core.redis_client.
TEST_REDIS_DB = 15
os.environ["REDIS_URL"] = f"redis://redis:6379/{TEST_REDIS_DB}"
os.environ["DOCS_ENABLED"] = "1"

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from tortoise import Tortoise  # noqa: E402

from core import device_auth  # noqa: E402
from core.config import settings  # noqa: E402
from core.redis_client import redis_client  # noqa: E402
from core.security import hash_password  # noqa: E402
from main import app  # noqa: E402
from models import User  # noqa: E402
from services.user_service import profile  # noqa: E402

PASSWORD = "correct-horse-1"


def pytest_collection_modifyitems(items):
    for item in items:  # every test runs on asyncio via anyio's pytest plugin
        item.add_marker(pytest.mark.anyio)


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _wipe_test_redis() -> None:
    # Guard: never FLUSHDB anything but the test database.
    db = redis_client.connection_pool.connection_kwargs.get("db")
    assert db == TEST_REDIS_DB, f"refusing to flush Redis db {db!r}"
    await redis_client.flushdb()


@pytest.fixture(autouse=True)
async def _env():
    settings.DEV_AUTH_USER = ""  # tests opt in explicitly
    settings.DOCS_ENABLED = True
    await Tortoise.init(db_url="sqlite://:memory:", modules={"models": ["models"]})
    await Tortoise.generate_schemas()
    await _wipe_test_redis()
    yield
    await _wipe_test_redis()
    # Each test gets a new event loop; pooled connections belong to the old one.
    await redis_client.connection_pool.disconnect()
    await Tortoise.close_connections()


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def make_user(username: str) -> User:
    return await User.create(
        username=username,
        email=f"{username}@example.com",
        password_hash=hash_password(PASSWORD),
        first_name=username.title(),
    )


async def bearer(user: User) -> dict[str, str]:
    token, _ = await device_auth.start_session(profile(user), {"deviceId": f"test-{user.id}"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def alice() -> User:
    return await make_user("alice")


@pytest.fixture
async def alice_auth(alice) -> dict[str, str]:
    return await bearer(alice)
