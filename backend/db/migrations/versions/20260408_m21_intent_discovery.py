"""M2.1 intent-driven discovery: discovery_runs extensions, discovery_targets, resolved_boards.

Revision ID: 20260408_m21
Revises: 20260407_0001
Create Date: 2026-04-08

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260408_m21"
down_revision: Union[str, None] = "20260407_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("discovery_runs", sa.Column("sub_phase", sa.String(length=64), nullable=True))
    op.add_column("discovery_runs", sa.Column("resolution_strategy", sa.String(length=32), nullable=True))
    op.add_column("discovery_runs", sa.Column("intent_snapshot_json", sa.JSON(), nullable=True))
    op.add_column(
        "discovery_runs",
        sa.Column("companies_targeted", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "discovery_runs",
        sa.Column("companies_resolved", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "discovery_runs",
        sa.Column("boards_resolved", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "discovery_runs",
        sa.Column("companies_failed", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "discovery_runs",
        sa.Column("robots_denied_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.alter_column("discovery_runs", "companies_targeted", server_default=None)
    op.alter_column("discovery_runs", "companies_resolved", server_default=None)
    op.alter_column("discovery_runs", "boards_resolved", server_default=None)
    op.alter_column("discovery_runs", "companies_failed", server_default=None)
    op.alter_column("discovery_runs", "robots_denied_count", server_default=None)

    op.create_table(
        "discovery_targets",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("discovery_run_id", sa.String(length=64), nullable=False),
        sa.Column("company_name", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("domain_guess", sa.String(length=256), nullable=True),
        sa.Column("careers_url_resolved", sa.String(length=4096), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["discovery_run_id"], ["discovery_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "resolved_boards",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("discovery_run_id", sa.String(length=64), nullable=False),
        sa.Column("discovery_target_id", sa.String(length=64), nullable=True),
        sa.Column("vendor", sa.String(length=64), nullable=False),
        sa.Column("connector_params_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("careers_url", sa.String(length=4096), nullable=True),
        sa.Column("source_url", sa.String(length=4096), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("error_code", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["discovery_run_id"], ["discovery_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["discovery_target_id"], ["discovery_targets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("resolved_boards")
    op.drop_table("discovery_targets")
    op.drop_column("discovery_runs", "robots_denied_count")
    op.drop_column("discovery_runs", "companies_failed")
    op.drop_column("discovery_runs", "boards_resolved")
    op.drop_column("discovery_runs", "companies_resolved")
    op.drop_column("discovery_runs", "companies_targeted")
    op.drop_column("discovery_runs", "intent_snapshot_json")
    op.drop_column("discovery_runs", "resolution_strategy")
    op.drop_column("discovery_runs", "sub_phase")
