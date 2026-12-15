import os
import secrets

os.environ.update(
    APP_API_KEY=secrets.token_hex(24),
    DATABASE_URL="sqlite://",
    DRY_RUN="true",
    GITHUB_REPO="example/safe",
    AI_PROVIDER="mock",
)
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.database.store import Base, Session


@pytest.fixture(autouse=True)
def database():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Session.configure(bind=engine)
    Base.metadata.create_all(engine)
    yield
    engine.dispose()
