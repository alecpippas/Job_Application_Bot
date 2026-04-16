"""M5: domain_pacing_state for per-host rate limiting.

Revision ID: 20260416_m5_pacing
Revises: 20260409_m3_sub_art_fk
Create Date: 2026-04-16

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260416_m5_pacing"
down_revision: Union[str, None] = "20260409_m3_sub_art_fk"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "domain_pacing_state",
        sa.Column("domain", sa.String(length=512), nullable=False),
        sa.Column("last_request_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("domain"),
    )


def downgrade() -> None:
    op.drop_table("domain_pacing_state")
