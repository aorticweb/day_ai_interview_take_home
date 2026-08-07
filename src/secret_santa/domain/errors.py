"""The application error base.

Concrete errors live with the contracts they belong to — ``db.errors`` for the
Storage port, ``domain.assigner.errors`` for the Assigner port. All of them
subclass ``SecretSantaError`` so callers can catch the whole application
family at once.
"""


class SecretSantaError(Exception):
    """Base class for all application errors."""
