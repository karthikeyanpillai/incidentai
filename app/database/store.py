"""Versioned records provide atomic job claims and audit updates."""

from typing import ClassVar

from sqlalchemy import JSON, Float, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, mapped_column, sessionmaker

from app.config import cfg


class Base(DeclarativeBase):
    pass


class Incident(Base):
    __tablename__ = "incidents"
    id = mapped_column(String(32), primary_key=True)
    fingerprint = mapped_column(String(64), unique=True)
    created = mapped_column(Float)
    state = mapped_column(String(48))
    job = mapped_column(String(16))
    lease = mapped_column(Float, default=0.0)
    data = mapped_column(JSON)
    timeline = mapped_column(JSON)
    version = mapped_column(Integer, nullable=False)
    __mapper_args__: ClassVar[dict] = {"version_id_col": version}


class Receipt(Base):
    __tablename__ = "receipts"
    key = mapped_column(String(64), primary_key=True)
    incident = mapped_column(String(32))


engine = create_engine(cfg.database_url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)
