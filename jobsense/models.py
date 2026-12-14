"""Table definitions. The migrations are the source of truth for indexes."""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, TIMESTAMP, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.schema import FetchedValue
from sqlalchemy.types import BigInteger, Text

from jobsense.config import get_settings


class Base(DeclarativeBase):
    type_annotation_map = {str: Text, datetime: TIMESTAMP(timezone=True)}


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("source", "source_id", name="uq_jobs_source_source_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source: Mapped[str]
    source_id: Mapped[str]
    # Sub-feed within a source (a Greenhouse board); "" for single-feed sources.
    scope: Mapped[str] = mapped_column(server_default="")
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    title: Mapped[str]
    description: Mapped[str]
    url: Mapped[str]
    location: Mapped[str]
    remote: Mapped[bool]
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text))
    salary: Mapped[str | None]
    posted_at: Mapped[datetime | None]
    content_hash: Mapped[str]
    is_active: Mapped[bool] = mapped_column(server_default="true")
    # NULL means "needs embedding": new rows and rows whose content changed.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(get_settings().embedding_dim))
    embedding_model: Mapped[str | None]
    search_tsv: Mapped[str] = mapped_column(TSVECTOR, server_default=FetchedValue(), deferred=True)
    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(server_default="running")
    fetched: Mapped[int] = mapped_column(server_default="0")
    inserted: Mapped[int] = mapped_column(server_default="0")
    updated: Mapped[int] = mapped_column(server_default="0")
    unchanged: Mapped[int] = mapped_column(server_default="0")
    deactivated: Mapped[int] = mapped_column(server_default="0")
    reactivated: Mapped[int] = mapped_column(server_default="0")
    embedded: Mapped[int] = mapped_column(server_default="0")
    error: Mapped[str | None]
