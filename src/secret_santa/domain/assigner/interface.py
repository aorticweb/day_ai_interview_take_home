"""The Assigner port: computes a Secret Santa draw.

Defined as a ``typing.Protocol`` (structural typing) — implementations such as
``backtracking.BacktrackingAssigner`` or test fakes satisfy it without
importing or subclassing anything from here.
"""

import random
from collections.abc import Mapping, Sequence, Set
from typing import Protocol

from secret_santa.domain.models import PersonId


class Assigner(Protocol):
    """Pure logic: no I/O, no hidden state."""

    def assign(
        self,
        member_ids: Sequence[PersonId],
        forbidden: Mapping[PersonId, Set[PersonId]],
        rng: random.Random,
    ) -> dict[PersonId, PersonId]:
        """Return a giver -> receiver mapping covering every member exactly
        once as giver AND exactly once as receiver (a permutation), such that
        ``receiver not in forbidden[giver]`` for every pair. Self-assignment
        is never allowed, whether or not the caller listed it in
        ``forbidden``.

        The assigner does not know *why* a pair is forbidden — self-bans,
        recent history, and family exclusions are all just entries the caller
        put in ``forbidden``. Entries referring to people absent from
        ``member_ids`` are ignored (e.g. historical pairs involving a member
        who has since been removed).

        Inputs are never mutated.

        ``rng`` is the only source of randomness, so callers control
        reproducibility by seeding it.

        Raises InfeasibleAssignment if no valid draw exists;
        DuplicateMembers if ``member_ids`` contains repeats.
        """
        ...
