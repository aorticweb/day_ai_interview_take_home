"""Part 1 schema: santa_groups, persons, assignments.

Revision ID: 0001
Revises:
Create Date: 2026-08-07

Every table follows the project conventions: UUID primary keys, plus
created_at/updated_at maintained by the database (server default on insert,
AFTER UPDATE trigger keeping updated_at current — SQLite has no ON UPDATE
column clause).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from secret_santa.db.sqlalchemy.tables import updated_at_trigger_ddl

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("santa_groups", "persons", "assignments")


def _timestamp_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "santa_groups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_santa_groups")),
    )
    op.create_table(
        "persons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_persons")),
        sa.ForeignKeyConstraint(["group_id"], ["santa_groups.id"], name=op.f("fk_persons_group_id_santa_groups")),
        # Unique names per group: lets "add member by name" reactivate a
        # previously removed person instead of creating a duplicate.
        sa.UniqueConstraint("group_id", "name", name=op.f("uq_persons_group_id_name")),
    )
    op.create_index(op.f("ix_persons_group_id"), "persons", ["group_id"])
    op.create_table(
        "assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("giver_id", sa.Uuid(), nullable=False),
        sa.Column("receiver_id", sa.Uuid(), nullable=False),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assignments")),
        sa.ForeignKeyConstraint(["group_id"], ["santa_groups.id"], name=op.f("fk_assignments_group_id_santa_groups")),
        sa.ForeignKeyConstraint(["giver_id"], ["persons.id"], name=op.f("fk_assignments_giver_id_persons")),
        sa.ForeignKeyConstraint(["receiver_id"], ["persons.id"], name=op.f("fk_assignments_receiver_id_persons")),
        # One drawn name per giver per year — the DB backstop behind
        # replace-on-redraw.
        sa.UniqueConstraint("group_id", "year", "giver_id", name=op.f("uq_assignments_group_id_year_giver_id")),
    )
    op.create_index(op.f("ix_assignments_group_id"), "assignments", ["group_id"])

    for table in TABLES:
        op.execute(updated_at_trigger_ddl(table))


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS {table}_updated_at")
    op.drop_index(op.f("ix_assignments_group_id"), table_name="assignments")
    op.drop_table("assignments")
    op.drop_index(op.f("ix_persons_group_id"), table_name="persons")
    op.drop_table("persons")
    op.drop_table("santa_groups")
