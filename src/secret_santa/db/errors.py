"""Storage errors — part of the Storage port contract in ``db.interfaces``.

Every Storage implementation (real or fake) raises exactly these; driver-level
exceptions never escape an implementation. They subclass ``SecretSantaError``
so callers can still catch the whole application family at once, and the API
layer translates them into HTTP status codes in one place.
"""

from secret_santa.domain.errors import SecretSantaError


class GroupNotFound(SecretSantaError):
    """No Secret Santa group exists with the given id."""


class PersonNotFound(SecretSantaError):
    """The person does not exist in the given group."""


class MemberAlreadyActive(SecretSantaError):
    """Attempted to add a member whose name is already active in the group."""


class DuplicateMemberName(SecretSantaError):
    """A list of member names contains the same name more than once."""


class AssignmentsNotFound(SecretSantaError):
    """No assignments exist for the given group and year."""


class GroupSizeLimitExceeded(SecretSantaError):
    """The operation would push the group past the maximum member count."""


class InvalidAssignments(SecretSantaError):
    """An assignment set is structurally invalid: someone is their own Secret
    Santa, or a receiver is drawn by more than one giver."""
