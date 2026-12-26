import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Use explicit TEST_DATABASE_URL (PostgreSQL in CI/Docker), or isolated in-memory SQLite for fast local unit runs
TEST_DB_URL = os.getenv("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")

if TEST_DB_URL.startswith("postgres://"):
    TEST_DB_URL = TEST_DB_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif TEST_DB_URL.startswith("postgresql://") and "+psycopg" not in TEST_DB_URL:
    TEST_DB_URL = TEST_DB_URL.replace("postgresql://", "postgresql+psycopg://", 1)

os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["JWT_SECRET_KEY"] = "test-secret-key-at-least-32-chars-long-012345"
os.environ["DEMO_ADMIN_EMAIL"] = "admin@smartroster.app"
os.environ["DEMO_ADMIN_PASSWORD"] = "Admin@123"
os.environ["DEMO_OPS_EMAIL"] = "ops@smartroster.app"
os.environ["DEMO_OPS_PASSWORD"] = "OpsManager@123"
os.environ["DEMO_POD_LEAD_EMAIL"] = "lead.aura@smartroster.app"
os.environ["DEMO_POD_LEAD_PASSWORD"] = "PodLead@123"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_database  # noqa: E402

if TEST_DB_URL.startswith("sqlite"):
    test_engine = create_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
else:
    test_engine = create_engine(TEST_DB_URL, future=True)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def seeded_db(db_session: Session) -> Session:
    seed_database(db=db_session, generate_initial_roster=False)
    return db_session


@pytest.fixture(scope="function")
def client(seeded_db: Session) -> Generator[TestClient, None, None]:
    def override_get_db():
        try:
            yield seeded_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/auth/login",
        json={"email": "ops@smartroster.app", "password": "OpsManager@123"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
