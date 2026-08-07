"""Part 3 schema: exclusion_groups + exclusion_members (immediate families).

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-07

Same conventions as 0001: UUID primary keys, DB-maintained created_at /
updated_at (server default + AFTER UPDATE trigger).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from secret_santa.db.sqlalchemy.tables import updated_at_trigger_ddl

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("exclusion_groups", "exclusion_members")


def _timestamp_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "exclusion_groups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exclusion_groups")),
        sa.ForeignKeyConstraint(
            ["group_id"], ["santa_groups.id"], name=op.f("fk_exclusion_groups_group_id_santa_groups")
        ),
    )
    op.create_index(op.f("ix_exclusion_groups_group_id"), "exclusion_groups", ["group_id"])
    op.create_table(
        "exclusion_members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("exclusion_group_id", sa.Uuid(), nullable=False),
        sa.Column("person_id", sa.Uuid(), nullable=False),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exclusion_members")),
        sa.ForeignKeyConstraint(
            ["exclusion_group_id"],
            ["exclusion_groups.id"],
            name=op.f("fk_exclusion_members_exclusion_group_id_exclusion_groups"),
        ),
        sa.ForeignKeyConstraint(["person_id"], ["persons.id"], name=op.f("fk_exclusion_members_person_id_persons")),
        # A person appears at most once per exclusion group.
        sa.UniqueConstraint(
            "exclusion_group_id", "person_id", name=op.f("uq_exclusion_members_exclusion_group_id_person_id")
        ),
    )
    op.create_index(op.f("ix_exclusion_members_exclusion_group_id"), "exclusion_members", ["exclusion_group_id"])

    for table in TABLES:
        op.execute(updated_at_trigger_ddl(table))


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS {table}_updated_at")
    op.drop_index(op.f("ix_exclusion_members_exclusion_group_id"), table_name="exclusion_members")
    op.drop_table("exclusion_members")
    op.drop_index(op.f("ix_exclusion_groups_group_id"), table_name="exclusion_groups")
    op.drop_table("exclusion_groups")
