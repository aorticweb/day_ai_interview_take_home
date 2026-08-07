"""Shared fixtures for the SqlAlchemyStorage contract tests.

Tests run on a fast in-memory SQLite database created from the ORM metadata;
only the updated_at-trigger test (test_updated_at_trigger.py) builds its own
database through the real Alembic migrations, because ``create_all`` does not
create triggers.
"""

from typing import Iterator

import pytest
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from secret_santa.db.models import CreateGroupRequest
from secret_santa.db.sqlalchemy.database import create_db_engine, create_session_factory
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.db.sqlalchemy.tables import Base
from secret_santa.domain.models import PersonId, SantaGroup


@pytest.fixture
def session() -> Iterator[Session]:
    """A session on a fresh in-memory SQLite database.

    StaticPool pins all connections to the single shared in-memory DB.
    """
    engine = create_db_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with create_session_factory(engine)() as db_session:
        yield db_session
    engine.dispose()


@pytest.fixture
def storage(session: Session) -> SqlAlchemyStorage:
    return SqlAlchemyStorage(session)


@pytest.fixture
def group(storage: SqlAlchemyStorage) -> SantaGroup:
    """A three-member group: Alice, Bob, Carol."""
    return storage.create_group(CreateGroupRequest(name="family", member_names=("Alice", "Bob", "Carol")))


@pytest.fixture
def pairs(group: SantaGroup) -> dict[PersonId, PersonId]:
    """A fixed valid rotation among the group's members: A->B->C->A."""
    ids = [m.id for m in group.members]
    return {giver: ids[(i + 1) % len(ids)] for i, giver in enumerate(ids)}
