"""Database tables, as SQLAlchemy 2 typed models (PRD §13).

Each phase adds its own tables (D-017): `trips` and `trip_inputs` (Phase 2); `provider_usage`,
`llm_calls`, `places_cache`, `poi_enrichment`, `plans`, `generation_jobs` and
`destination_suggestions` (Phase 4b).

How to read a column line:
    name: Mapped[python_type] = mapped_column(options...)
`Mapped[...]` tells both SQLAlchemy and mypy the Python type. `X | None` means the column
is nullable; anything else is NOT NULL.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TripStatus(StrEnum):
    """Lifecycle of a trip. Assumption: the PRD doesn't list statuses; Phase 3 may refine."""

    DRAFT = "draft"  # questionnaire in progress
    GENERATING = "generating"  # a plan is being generated
    READY = "ready"  # a current plan exists
    FAILED = "failed"  # the last generation failed


# Used in the CHECK constraint below, so the database rejects any other value.
_STATUS_VALUES = ", ".join(f"'{status.value}'" for status in TripStatus)


class Trip(Base):
    # The table name in Postgres.
    __tablename__ = "trips"

    # Primary key. A UUID is random, so trip IDs in URLs can't be guessed or counted
    # (unlike 1, 2, 3...). `default=uuid.uuid4` makes Python create it on insert.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    # Anonymous-first access (D-007): the client gets a secret token once; we store only
    # its hash (like a password), so a database leak doesn't hand out write access.
    # unique=True also creates an index, so looking a trip up by token is fast.
    anon_token_hash: Mapped[str] = mapped_column(String(128), unique=True)

    # Read-only sharing token for the share link. Not secret-for-writes, so stored as is.
    share_token: Mapped[str] = mapped_column(String(64), unique=True)

    # Stored as plain text plus a CHECK constraint rather than a Postgres ENUM type:
    # adding a value later is a one-line migration instead of an ALTER TYPE dance.
    # server_default means the database fills it in if the insert doesn't.
    status: Mapped[str] = mapped_column(String(16), server_default=TripStatus.DRAFT.value)

    # timezone=True stores an absolute instant (TIMESTAMPTZ). func.now() runs in the database,
    # so every row uses the database clock, not each server's clock.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # onupdate: SQLAlchemy sets it again whenever the row is updated through the ORM.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Not a column: a Python-side link to this trip's answer versions, oldest first.
    # passive_deletes=True lets the database's ON DELETE CASCADE remove them, instead of
    # SQLAlchemy loading every child row just to delete it.
    inputs: Mapped[list["TripInput"]] = relationship(
        back_populates="trip",
        order_by="TripInput.version",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (CheckConstraint(f"status IN ({_STATUS_VALUES})", name="status_valid"),)


class TripInput(Base):
    """One version of the questionnaire answers for a trip (versioned, never edited in place)."""

    __tablename__ = "trip_inputs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    # Foreign key: must point at an existing trip. ondelete="CASCADE" tells Postgres to delete
    # these rows when their trip is deleted. No separate index needed: the unique constraint
    # on (trip_id, version) below already indexes trip_id first, which "all inputs of trip X" uses.
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))

    # 1, 2, 3... per trip. Saving changed answers adds version N+1 (PUT /trips/{id}/inputs).
    version: Mapped[int]

    # JSONB: binary JSON that Postgres can index and query. The shape is validated by
    # Pydantic models (Phase 3), not by the database.
    raw_answers: Mapped[dict[str, Any]] = mapped_column(JSONB)

    # Derived summary of the answers (PRD §5.4). Nullable: computed after the answers are saved.
    trip_brief: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    trip: Mapped[Trip] = relationship(back_populates="inputs")

    __table_args__ = (
        # A trip can't have two "version 2"s.
        UniqueConstraint("trip_id", "version"),
        CheckConstraint("version >= 1", name="version_positive"),
    )


class ProviderUsage(Base):
    """Calls made to a paid provider per day and method, so we stop before our own daily
    limit (set below Google's quota caps). One row per (day, provider, method)."""

    __tablename__ = "provider_usage"

    # A composite primary key: the three columns together identify a row. It is also the
    # conflict target of the "insert or add one" upsert in services/places/usage.py.
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), primary_key=True)  # "google_places"
    method: Mapped[str] = mapped_column(String(32), primary_key=True)  # "Autocomplete"
    count: Mapped[int] = mapped_column(Integer)

    __table_args__ = (CheckConstraint("count >= 0", name="count_not_negative"),)


class LlmCall(Base):
    """One LLM call: what it cost and how long it took (PRD §13; D-028: our only tracing).

    No prompt or output text is stored, because both can contain the traveller's answers.
    """

    __tablename__ = "llm_calls"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # SET NULL, not CASCADE: cost records outlive a deleted trip (for cost reports).
    trip_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("trips.id", ondelete="SET NULL"))
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("generation_jobs.id", ondelete="SET NULL")
    )
    step: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(96))
    prompt_version: Mapped[str] = mapped_column(String(48))
    input_tokens: Mapped[int] = mapped_column(Integer)
    cached_input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    requests: Mapped[int] = mapped_column(Integer)
    # Numeric(10, 6): exact decimal dollars to a millionth (floats would drift when summed).
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    latency_ms: Mapped[int] = mapped_column(Integer)
    success: Mapped[bool] = mapped_column(Boolean)
    error: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        # "What did trip X's generations cost?" and "what did we spend today?"
        Index("ix_llm_calls_trip_id", "trip_id"),
        Index("ix_llm_calls_created_at", "created_at"),
    )


class PlaceGeoCache(Base):
    """Coordinates of Google places, kept at most 30 days (Maps Service Terms §15.3; D-027).

    Only the place ID (which may be kept forever) and latitude/longitude are stored, never
    names, ratings or hours. Rows past `expires_at` are deleted on every write.
    """

    __tablename__ = "places_cache"

    place_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider: Mapped[str] = mapped_column(String(32))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_places_cache_expires_at", "expires_at"),)


class PoiEnrichment(Base):
    """Our own tags for places (altitude, permits, stroller-friendly…): our data, our moat.

    Written only through an approval flow (CLAUDE.md rule 12); empty in the MVP (D-028).
    """

    __tablename__ = "poi_enrichment"

    place_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tags: Mapped[dict[str, Any]] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(String(16))  # founder | tester | llm_draft
    status: Mapped[str] = mapped_column(String(16), server_default="draft")
    approved_by: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("source IN ('founder', 'tester', 'llm_draft')", name="source_valid"),
        CheckConstraint("status IN ('draft', 'approved')", name="status_valid"),
    )


class PlanStatus(StrEnum):
    PROPOSED = "proposed"  # an AI edit waiting for Accept or Discard (Phase 6)
    CURRENT = "current"  # the plan the traveller sees; exactly one per trip
    ARCHIVED = "archived"  # an older version, kept for history and revert


_PLAN_STATUSES = ", ".join(f"'{status.value}'" for status in PlanStatus)


class Plan(Base):
    """One version of a trip's plan (PRD §13). Append-only (CLAUDE.md rule 9): the plan JSON
    is never changed after insert; only `status` moves (current → archived)."""

    __tablename__ = "plans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))
    version: Mapped[int]
    parent_version: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(16))
    plan: Mapped[dict[str, Any]] = mapped_column(JSONB)  # a TripPlan (schemas/plan.py)
    created_by: Mapped[str] = mapped_column(String(8))  # ai | user
    prompt_versions: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("trip_id", "version"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint(f"status IN ({_PLAN_STATUSES})", name="status_valid"),
        CheckConstraint("created_by IN ('ai', 'user')", name="created_by_valid"),
        # A partial unique index: unique only over rows where status = 'current', so the
        # database itself guarantees at most one current plan per trip.
        Index(
            "uq_plans_one_current_per_trip",
            "trip_id",
            unique=True,
            postgresql_where=text("status = 'current'"),
        ),
    )


class JobStatus(StrEnum):
    RUNNING = "running"  # started; the pipeline is working
    SUCCEEDED = "succeeded"  # a plan version was saved
    FAILED = "failed"  # stopped with an error the traveller can read


_JOB_STATUSES = ", ".join(f"'{status.value}'" for status in JobStatus)
ACTIVE_JOB_STATUSES = (JobStatus.RUNNING,)


class GenerationJob(Base):
    """One background run of the planner (PRD §13; D-006: an asyncio task, state in Postgres).

    `steps` is the progress log the live stream replays, so a browser that reconnects (or
    opens the page later) sees every step so far.
    """

    __tablename__ = "generation_jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))  # generate (edit, suggest: later phases)
    status: Mapped[str] = mapped_column(String(16))
    input_version: Mapped[int]  # the answers version being planned
    current_step: Mapped[str | None] = mapped_column(String(32))
    pct: Mapped[int] = mapped_column(Integer, server_default="0")
    # [{"step": "strategy", "status": "started", "label": "Shaping your days"}, ...]
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    error: Mapped[str | None] = mapped_column(String(300))  # safe to show the traveller
    plan_version: Mapped[int | None]  # set when the job saved a plan
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Set when a runner claims the job, so a redelivered queue message never plans twice (D-036).
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("kind IN ('generate', 'edit', 'suggest')", name="kind_valid"),
        CheckConstraint(f"status IN ({_JOB_STATUSES})", name="status_valid"),
        CheckConstraint("pct BETWEEN 0 AND 100", name="pct_range"),
        # At most one running job per trip, guaranteed by the database (two clicks at once
        # can't both start one).
        Index(
            "uq_generation_jobs_one_active_per_trip",
            "trip_id",
            unique=True,
            postgresql_where=text("status = 'running'"),
        ),
        # "How many generations did this trip start today?" (the daily limit)
        Index("ix_generation_jobs_trip_id_created_at", "trip_id", "created_at"),
    )


class DestinationSuggestionRound(Base):
    """One round of "suggest for me" ideas for a trip (PRD §10, D-034).

    `options` holds what the traveller is shown: Google place IDs plus our own text (the
    model's name for the place, why it fits, season and budget notes) and a travel estimate.
    No Google names or coordinates (D-027).
    """

    __tablename__ = "destination_suggestions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))
    round: Mapped[int]  # 1, 2, 3, ... per trip
    input_version: Mapped[int]  # the answers version the ideas were made for
    options: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Two clicks at once can't both save round N.
    __table_args__ = (UniqueConstraint("trip_id", "round"),)
