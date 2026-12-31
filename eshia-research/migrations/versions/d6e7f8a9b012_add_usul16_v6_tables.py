"""add usul16 v6 registry, context assertions, lineage links, and staged chain provenance

Revision ID: d6e7f8a9b012
Revises: c3a8d9e0f215
"""

import sqlalchemy as sa
from alembic import op

revision = "d6e7f8a9b012"
down_revision = "c3a8d9e0f215"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())

    if "staged_chain_provenance" not in existing:
        op.create_table(
            "staged_chain_provenance",
            sa.Column("staged_chain_id", sa.Integer(), nullable=False),
            sa.Column("route_group_id", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("parser_version", sa.String(length=32), nullable=False, server_default="isnad_v6"),
            sa.Column("flags", sa.String(length=512), nullable=True),
            sa.Column("declared_sigla_json", sa.JSON(), nullable=True),
            sa.ForeignKeyConstraint(["staged_chain_id"], ["staged_chains.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("staged_chain_id"),
        )

    if "report_registry" not in existing:
        op.create_table(
            "report_registry",
            sa.Column("public_id", sa.String(length=128), nullable=False),
            sa.Column("store", sa.String(length=16), nullable=False),
            sa.Column("record_id", sa.Integer(), nullable=False),
            sa.Column("book_id", sa.Integer(), nullable=False),
            sa.Column("source_book_id", sa.String(length=64), nullable=False),
            sa.Column("tier", sa.String(length=16), nullable=False),
            sa.Column("layer", sa.String(length=32), nullable=False, server_default="primary_text"),
            sa.Column("compiler_death_ah", sa.Integer(), nullable=True),
            sa.Column("volume", sa.Integer(), nullable=True),
            sa.Column("page_start", sa.Integer(), nullable=False),
            sa.Column("page_end", sa.Integer(), nullable=False),
            sa.Column("printed_number", sa.String(length=128), nullable=True),
            sa.Column("is_retired", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("redirect_public_id", sa.String(length=128), nullable=True),
            sa.Column("is_primary_eligible", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("chain_disposition", sa.String(length=32), nullable=False, server_default="no_printed_chain"),
            sa.Column("declared_sigla_json", sa.JSON(), nullable=True),
            sa.ForeignKeyConstraint(["book_id"], ["books.id"]),
            sa.PrimaryKeyConstraint("public_id"),
            sa.UniqueConstraint("store", "record_id", name="uq_report_registry_store_record"),
        )
        op.create_index("ix_report_registry_book_seq", "report_registry", ["book_id", "volume", "page_start"])
        op.create_index(op.f("ix_report_registry_store"), "report_registry", ["store"])
        op.create_index(op.f("ix_report_registry_record_id"), "report_registry", ["record_id"])
        op.create_index(op.f("ix_report_registry_book_id"), "report_registry", ["book_id"])
        op.create_index(op.f("ix_report_registry_source_book_id"), "report_registry", ["source_book_id"])
        op.create_index(op.f("ix_report_registry_tier"), "report_registry", ["tier"])
        op.create_index(op.f("ix_report_registry_layer"), "report_registry", ["layer"])
        op.create_index(op.f("ix_report_registry_compiler_death_ah"), "report_registry", ["compiler_death_ah"])
        op.create_index(op.f("ix_report_registry_is_retired"), "report_registry", ["is_retired"])
        op.create_index(op.f("ix_report_registry_is_primary_eligible"), "report_registry", ["is_primary_eligible"])
        op.create_index(op.f("ix_report_registry_chain_disposition"), "report_registry", ["chain_disposition"])

    if "report_context_assertions" not in existing:
        op.create_table(
            "report_context_assertions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("report_uid", sa.String(length=128), nullable=False),
            sa.Column("chain_number", sa.Integer(), nullable=True),
            sa.Column("node_position", sa.Integer(), nullable=True),
            sa.Column("route_origin", sa.String(length=64), nullable=True),
            sa.Column("assertion_kind", sa.String(length=32), nullable=False),
            sa.Column("evidence_field", sa.String(length=32), nullable=False),
            sa.Column("span_start", sa.Integer(), nullable=True),
            sa.Column("span_end", sa.Integer(), nullable=True),
            sa.Column("evidence_raw", sa.Text(), nullable=True),
            sa.Column("antecedent_uid", sa.String(length=128), nullable=True),
            sa.Column("antecedent_chain_number", sa.Integer(), nullable=True),
            sa.Column("person_id", sa.Integer(), nullable=True),
            sa.Column("candidate_ids_json", sa.JSON(), nullable=True),
            sa.Column("inherited_person_ids_json", sa.JSON(), nullable=True),
            sa.Column("resolved_source_book_ids_json", sa.JSON(), nullable=True),
            sa.Column("rule_id", sa.String(length=64), nullable=False),
            sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="resolved"),
            sa.Column("parser_version", sa.String(length=32), nullable=False, server_default="context_v6"),
            sa.ForeignKeyConstraint(["person_id"], ["persons.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_context_assertions_uid_chain", "report_context_assertions", ["report_uid", "chain_number"])
        op.create_index(op.f("ix_report_context_assertions_report_uid"), "report_context_assertions", ["report_uid"])
        op.create_index(op.f("ix_report_context_assertions_assertion_kind"), "report_context_assertions", ["assertion_kind"])
        op.create_index(op.f("ix_report_context_assertions_antecedent_uid"), "report_context_assertions", ["antecedent_uid"])
        op.create_index(op.f("ix_report_context_assertions_person_id"), "report_context_assertions", ["person_id"])
        op.create_index(op.f("ix_report_context_assertions_status"), "report_context_assertions", ["status"])

    if "report_lineage_links" not in existing:
        op.create_table(
            "report_lineage_links",
            sa.Column("src_uid", sa.String(length=128), nullable=False),
            sa.Column("dst_uid", sa.String(length=128), nullable=False),
            sa.Column("kind", sa.String(length=32), nullable=False),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("containment", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("match_method", sa.String(length=64), nullable=False),
            sa.Column("src_book_id", sa.Integer(), nullable=False),
            sa.Column("dst_book_id", sa.Integer(), nullable=False),
            sa.Column("evidence_json", sa.JSON(), nullable=True),
            sa.Column("build_id", sa.Integer(), nullable=False, server_default="1"),
            sa.PrimaryKeyConstraint("src_uid", "dst_uid", "kind"),
        )
        op.create_index("ix_lineage_out", "report_lineage_links", ["src_uid", "kind", "score"])
        op.create_index("ix_lineage_in", "report_lineage_links", ["dst_uid", "kind", "score"])
        op.create_index("ix_lineage_book_out", "report_lineage_links", ["src_book_id", "kind", "dst_book_id"])
        op.create_index("ix_lineage_book_in", "report_lineage_links", ["dst_book_id", "kind", "src_book_id"])
        op.create_index(op.f("ix_report_lineage_links_score"), "report_lineage_links", ["score"])
        op.create_index(op.f("ix_report_lineage_links_src_book_id"), "report_lineage_links", ["src_book_id"])
        op.create_index(op.f("ix_report_lineage_links_dst_book_id"), "report_lineage_links", ["dst_book_id"])


def downgrade() -> None:
    op.drop_table("report_lineage_links")
    op.drop_table("report_context_assertions")
    op.drop_table("report_registry")
    op.drop_table("staged_chain_provenance")
