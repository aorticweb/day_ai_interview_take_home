"""Assigner errors — part of the Assigner port contract in ``interface.py``.

They subclass ``SecretSantaError`` so callers can catch the whole application
family at once.
"""

from secret_santa.domain.errors import SecretSantaError


class InfeasibleAssignment(SecretSantaError):
    """No assignment satisfies all constraints together.

    Raised with a human-readable message explaining the blocking constraint
    (e.g. too few members, or a giver whose every candidate is excluded).
    """


class DuplicateMembers(SecretSantaError):
    """The list of members to assign contains the same person twice —
    a caller bug, not a solvable draw."""
