"""Storage layer.

- ``interfaces.py`` — the Storage port (Protocol) the services depend on.
- ``models.py`` — the frozen request dataclasses the port's methods take.
- ``sqlalchemy/`` — the SQLAlchemy/SQLite implementation of the port
  (engine setup, ORM tables, SqlAlchemyStorage).

Only the composition root (``main.py``) imports from ``sqlalchemy/``;
everything else sees just the interface and its request models.
"""
