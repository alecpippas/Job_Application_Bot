"""M3: FK from application_runs.submission_artifact_id to artifacts.id.

Revision ID: 20260409_m3_sub_art_fk
Revises: 20260408_m21
Create Date: 2026-04-09

Note: revision id must fit PostgreSQL alembic_version.version_num (varchar(32)).
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "20260409_m3_sub_art_fk"
down_revision: Union[str, None] = "20260408_m21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_foreign_key(
        "fk_application_runs_submission_artifact_id_artifacts",
        "application_runs",
        "artifacts",
        ["submission_artifact_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_application_runs_submission_artifact_id_artifacts",
        "application_runs",
        type_="foreignkey",
    )
