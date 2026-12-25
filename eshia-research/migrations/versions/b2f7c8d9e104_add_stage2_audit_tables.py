"""add isolated Stage 2 audit tables (staged_reports, staged_chains, staged_chain_nodes)

Revision ID: b2f7c8d9e104
Revises: a7c3e5b91d24
Create Date: 2026-12-24 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "b2f7c8d9e104"
down_revision: str | Sequence[str] | None = "a7c3e5b91d24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _has_table(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def upgrade() -> None:
    if not _has_table("staged_reports"):
        op.create_table(
            "staged_reports",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("source_book_id", sa.String(length=64), nullable=False),
            sa.Column("tier", sa.String(length=16), nullable=False),
            sa.Column("compiler_death_ah", sa.Integer(), nullable=True),
            sa.Column("volume", sa.Integer(), nullable=False),
            sa.Column("start_page", sa.Integer(), nullable=False),
            sa.Column("end_page", sa.Integer(), nullable=False),
            sa.Column("report_number", sa.String(length=64), nullable=True),
            sa.Column("layer", sa.String(length=32), nullable=False),
            sa.Column("isnad_raw", sa.Text(), nullable=True),
            sa.Column("matn_raw", sa.Text(), nullable=False),
            sa.Column("matn_norm", sa.Text(), nullable=False),
            sa.Column("source_url", sa.String(length=1024), nullable=False),
            sa.Column("parser_confidence", sa.Float(), nullable=False),
            sa.Column("manifest_traps_json", sa.JSON(), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_staged_reports_book_vol_page",
            "staged_reports",
            ["source_book_id", "volume", "start_page"],
        )
        op.create_index(
            op.f("ix_staged_reports_source_book_id"),
            "staged_reports",
            ["source_book_id"],
        )
        op.create_index(op.f("ix_staged_reports_tier"), "staged_reports", ["tier"])
        op.create_index(
            op.f("ix_staged_reports_compiler_death_ah"),
            "staged_reports",
            ["compiler_death_ah"],
        )
        op.create_index(op.f("ix_staged_reports_volume"), "staged_reports", ["volume"])
        op.create_index(
            op.f("ix_staged_reports_start_page"), "staged_reports", ["start_page"]
        )
        op.create_index(op.f("ix_staged_reports_layer"), "staged_reports", ["layer"])

    if not _has_table("staged_chains"):
        op.create_table(
            "staged_chains",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("staged_report_id", sa.Integer(), nullable=False),
            sa.Column("chain_index", sa.Integer(), nullable=False),
            sa.Column("isnad_raw", sa.Text(), nullable=False),
            sa.Column("has_explicit_gap", sa.Boolean(), nullable=False),
            sa.Column("gap_markers_json", sa.JSON(), nullable=True),
            sa.Column("opening_type", sa.String(length=32), nullable=False),
            sa.ForeignKeyConstraint(
                ["staged_report_id"], ["staged_reports.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            op.f("ix_staged_chains_staged_report_id"),
            "staged_chains",
            ["staged_report_id"],
        )
        op.create_index(
            op.f("ix_staged_chains_has_explicit_gap"),
            "staged_chains",
            ["has_explicit_gap"],
        )
        op.create_index(
            op.f("ix_staged_chains_opening_type"),
            "staged_chains",
            ["opening_type"],
        )

    if not _has_table("staged_chain_nodes"):
        op.create_table(
            "staged_chain_nodes",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("staged_chain_id", sa.Integer(), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.Column("surface_form", sa.String(length=512), nullable=False),
            sa.Column("surface_norm", sa.String(length=512), nullable=False),
            sa.Column("transmission_mode", sa.String(length=64), nullable=True),
            sa.Column("is_gap", sa.Boolean(), nullable=False),
            sa.Column("gap_kind", sa.String(length=32), nullable=True),
            sa.Column("resolved_person_id", sa.Integer(), nullable=True),
            sa.Column("resolution_status", sa.String(length=32), nullable=False),
            sa.Column("candidate_person_ids_json", sa.JSON(), nullable=True),
            sa.Column("resolution_rule", sa.String(length=64), nullable=True),
            sa.ForeignKeyConstraint(
                ["staged_chain_id"], ["staged_chains.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(["resolved_person_id"], ["persons.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            op.f("ix_staged_chain_nodes_staged_chain_id"),
            "staged_chain_nodes",
            ["staged_chain_id"],
        )
        op.create_index(
            op.f("ix_staged_chain_nodes_surface_norm"),
            "staged_chain_nodes",
            ["surface_norm"],
        )
        op.create_index(
            op.f("ix_staged_chain_nodes_is_gap"), "staged_chain_nodes", ["is_gap"]
        )
        op.create_index(
            op.f("ix_staged_chain_nodes_gap_kind"), "staged_chain_nodes", ["gap_kind"]
        )
        op.create_index(
            op.f("ix_staged_chain_nodes_resolved_person_id"),
            "staged_chain_nodes",
            ["resolved_person_id"],
        )
        op.create_index(
            op.f("ix_staged_chain_nodes_resolution_status"),
            "staged_chain_nodes",
            ["resolution_status"],
        )


def downgrade() -> None:
    if _has_table("staged_chain_nodes"):
        op.drop_table("staged_chain_nodes")
    if _has_table("staged_chains"):
        op.drop_table("staged_chains")
    if _has_table("staged_reports"):
        op.drop_table("staged_reports")
