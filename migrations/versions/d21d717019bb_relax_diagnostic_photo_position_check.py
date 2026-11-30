"""relax diagnostic photo position check

Revision ID: d21d717019bb
Revises: 6e7d800f463d
Create Date: 2026-11-30 21:23:22.960796

"""

from __future__ import annotations

from alembic import op

revision = "d21d717019bb"
down_revision = "6e7d800f463d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("diagnostic_photo") as batch_op:
        batch_op.drop_constraint("ck_diagnostic_photo_position", type_="check")
        batch_op.create_check_constraint("ck_diagnostic_photo_position", "position >= 1")


def downgrade() -> None:
    with op.batch_alter_table("diagnostic_photo") as batch_op:
        batch_op.drop_constraint("ck_diagnostic_photo_position", type_="check")
        batch_op.create_check_constraint(
            "ck_diagnostic_photo_position", "position >= 1 AND position <= 20"
        )
