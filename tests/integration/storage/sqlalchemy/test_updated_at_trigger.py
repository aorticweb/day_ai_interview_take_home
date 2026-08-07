"""Not a Storage-port operation: verifies the schema convention that
updated_at is maintained by the database itself."""

from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from secret_santa.db.sqlalchemy.database import create_db_engine, create_session_factory, upgrade_to_head
from secret_santa.db.sqlalchemy.tables import SantaGroupRow


def test_updated_at_trigger_bumps_on_update(tmp_path: Path) -> None:
    """The AFTER UPDATE trigger (created by migrations, not by create_all)
    must bump updated_at at the database level."""
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    upgrade_to_head(url)
    engine = create_db_engine(url)

    stale = datetime(2000, 1, 1)
    with create_session_factory(engine)() as db_session:
        row = SantaGroupRow(name="family", created_at=stale, updated_at=stale)
        db_session.add(row)
        db_session.commit()

        row.name = "renamed family"
        db_session.commit()

        updated_at = db_session.execute(select(SantaGroupRow.updated_at)).scalar_one()
        assert updated_at > stale  # DB trigger bumped it; we never set it
    engine.dispose()
