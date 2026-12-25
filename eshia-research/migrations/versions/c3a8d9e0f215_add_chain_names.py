"""add chain_names: every name standing in a chain

Revision ID: c3a8d9e0f215
Revises: b2f7c8d9e104
"""

import sqlalchemy as sa
from alembic import op

revision = "c3a8d9e0f215"
down_revision = "b2f7c8d9e104"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "chain_names" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "chain_names",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name_norm", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("person_id", sa.Integer(), nullable=True),
        sa.Column("candidate_person_ids_json", sa.JSON(), nullable=True),
        sa.Column("mentions_four_books", sa.Integer(), nullable=False),
        sa.Column("mentions_bihar", sa.Integer(), nullable=False),
        sa.Column("mentions_other_books", sa.Integer(), nullable=False),
        sa.Column("profile_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["person_id"], ["persons.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name_norm"),
    )
    op.create_index(op.f("ix_chain_names_status"), "chain_names", ["status"])
    op.create_index(op.f("ix_chain_names_person_id"), "chain_names", ["person_id"])


def downgrade() -> None:
    op.drop_table("chain_names")
