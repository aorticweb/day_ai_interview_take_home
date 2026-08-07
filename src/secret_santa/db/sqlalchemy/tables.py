"""SQLAlchemy ORM table models.

These classes are persistence details: they must only ever be imported by the
``db`` package and the Alembic migration environment — never by ``domain`` or
``services``, which work with the plain dataclasses in ``domain.models``.

Conventions for every table:
- Primary keys are UUIDs, generated application-side (``uuid4``) and stored
  through SQLAlchemy's ``Uuid`` type (CHAR(32) on SQLite).
- ``created_at``/``updated_at`` are database-maintained bookkeeping columns:
  both default to the DB clock on insert, and ``updated_at`` is bumped to
  NOW() by an AFTER UPDATE trigger (see ``updated_at_trigger_ddl``), so it
  stays correct even for updates issued outside the ORM. Domain models never
  expose these columns.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, MetaData, UniqueConstraint, func, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Deterministic constraint/index names: required for SQLite batch migrations
# (unnamed constraints cannot be dropped/altered) and for readable error output.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base; ``Base.metadata`` is the schema source of truth that
    Alembic autogenerate diffs against."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class TimestampMixin:
    """DB-maintained row timestamps, inherited by every table."""

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


def updated_at_trigger_ddl(table_name: str) -> str:
    """DDL for the SQLite trigger that auto-bumps ``updated_at`` on UPDATE.

    SQLite has no ``ON UPDATE`` column clause, so a trigger is the mechanism
    that keeps ``updated_at`` database-enforced. Migrations call this right
    after creating each table.
    """
    return f"""
    CREATE TRIGGER {table_name}_updated_at
    AFTER UPDATE ON {table_name}
    FOR EACH ROW
    BEGIN
        UPDATE {table_name} SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
    END
    """


class SantaGroupRow(TimestampMixin, Base):
    __tablename__ = "santa_groups"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str]

    members: Mapped[list["PersonRow"]] = relationship(back_populates="group")


class PersonRow(TimestampMixin, Base):
    __tablename__ = "persons"
    # Names are unique per group so "add member by name" can find and
    # reactivate a previously removed person.
    __table_args__ = (UniqueConstraint("group_id", "name"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(ForeignKey("santa_groups.id"), index=True)
    name: Mapped[str]
    # Soft-delete flag: removed members stay on record (assignment history
    # references them) but are excluded from new draws.
    active: Mapped[bool] = mapped_column(default=True, server_default=true())

    group: Mapped[SantaGroupRow] = relationship(back_populates="members")


class ExclusionGroupRow(TimestampMixin, Base):
    __tablename__ = "exclusion_groups"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(ForeignKey("santa_groups.id"), index=True)
    name: Mapped[str]

    members: Mapped[list["ExclusionMemberRow"]] = relationship(back_populates="exclusion_group")


class ExclusionMemberRow(TimestampMixin, Base):
    __tablename__ = "exclusion_members"
    # A person appears at most once per exclusion group.
    __table_args__ = (UniqueConstraint("exclusion_group_id", "person_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    exclusion_group_id: Mapped[UUID] = mapped_column(ForeignKey("exclusion_groups.id"), index=True)
    person_id: Mapped[UUID] = mapped_column(ForeignKey("persons.id"))

    exclusion_group: Mapped[ExclusionGroupRow] = relationship(back_populates="members")


class AssignmentRow(TimestampMixin, Base):
    __tablename__ = "assignments"
    # A giver draws exactly one name per group per year; this constraint is
    # the database-level backstop for the replace-on-redraw logic.
    __table_args__ = (UniqueConstraint("group_id", "year", "giver_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(ForeignKey("santa_groups.id"), index=True)
    year: Mapped[int]
    giver_id: Mapped[UUID] = mapped_column(ForeignKey("persons.id"))
    receiver_id: Mapped[UUID] = mapped_column(ForeignKey("persons.id"))
