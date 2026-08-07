"""Domain models: plain, immutable, persistence-agnostic.

The ORM classes in ``db.tables`` map to and from these; nothing outside the
``db`` package ever sees an ORM object.
"""

from dataclasses import dataclass
from uuid import UUID

# Semantic aliases: these make interface signatures read as business language
# ("giver -> receiver") rather than ("UUID -> UUID").
type PersonId = UUID
type GroupId = UUID
type Year = int


@dataclass(frozen=True, slots=True)
class Person:
    """A member of a Secret Santa group.

    ``active`` is False for members who were removed from the group: they stay
    on record so historical assignments remain meaningful, but they take no
    part in new draws. Re-adding a removed name reactivates the same person.
    """

    id: PersonId
    name: str
    active: bool = True


@dataclass(frozen=True, slots=True)
class SantaGroup:
    """A gift-exchange group: the extended family.

    Row timestamps (created_at/updated_at) are deliberately absent: they are
    persistence bookkeeping, maintained by the database and invisible to
    business logic.
    """

    id: GroupId
    name: str
    members: tuple[Person, ...] = ()

    @property
    def active_members(self) -> tuple[Person, ...]:
        """Members eligible for a draw."""
        return tuple(person for person in self.members if person.active)


@dataclass(frozen=True, slots=True)
class ExclusionGroup:
    """People who must not draw each other (symmetric) — an immediate family.

    Members may be listed in several exclusion groups (e.g. spouse's family
    and own parents); constraints union at draw time.
    """

    id: UUID
    name: str
    member_ids: frozenset[PersonId] = frozenset()


@dataclass(frozen=True, slots=True)
class Assignment:
    """One edge of a draw: ``giver_id`` gets a gift for ``receiver_id`` in ``year``."""

    group_id: GroupId
    year: Year
    giver_id: PersonId
    receiver_id: PersonId
