"""create budget tables

Revision ID: a1b2c3d4e5f6
Revises: d21d717019bb
Create Date: 2026-12-01 12:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "d21d717019bb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "service_catalog",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("default_price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "quote",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("number", sa.String(length=20), nullable=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("client.id"), nullable=False),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicle.id"), nullable=False),
        sa.Column("appointment_id", sa.Integer(), sa.ForeignKey("appointment.id"), nullable=True),
        sa.Column(
            "diagnostic_report_id",
            sa.Integer(),
            sa.ForeignKey("diagnostic_report.id"),
            nullable=True,
        ),
        sa.Column("issue_date", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("with_vat", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("vat_rate", sa.Integer(), nullable=False, server_default="21"),
        sa.Column("subtotal_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vat_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("pdf_path", sa.String(length=500), nullable=True),
        sa.Column("invoice_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quote_number", "quote", ["number"], unique=True)
    op.create_index("ix_quote_client_id", "quote", ["client_id"])
    op.create_index("ix_quote_vehicle_id", "quote", ["vehicle_id"])

    op.create_table(
        "quote_line",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("quote_id", sa.Integer(), sa.ForeignKey("quote.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("concept", sa.String(length=300), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("unit_price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("line_total_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("catalog_id", sa.Integer(), sa.ForeignKey("service_catalog.id"), nullable=True),
    )
    op.create_index("ix_quote_line_quote_id", "quote_line", ["quote_id"])


def downgrade() -> None:
    op.drop_index("ix_quote_line_quote_id", table_name="quote_line")
    op.drop_table("quote_line")
    op.drop_index("ix_quote_vehicle_id", table_name="quote")
    op.drop_index("ix_quote_client_id", table_name="quote")
    op.drop_index("ix_quote_number", table_name="quote")
    op.drop_table("quote")
    op.drop_table("service_catalog")
