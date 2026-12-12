"""create invoice tables

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-12 12:00:00.000000

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "b2c3d4e5f6a7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invoice",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("number", sa.String(length=20), nullable=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("client.id"), nullable=False),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicle.id"), nullable=False),
        sa.Column("quote_id", sa.Integer(), sa.ForeignKey("quote.id"), nullable=True),
        sa.Column("issue_date", sa.Date(), nullable=True),
        sa.Column("with_vat", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("vat_rate", sa.Integer(), nullable=False, server_default="21"),
        sa.Column("vat_exempt_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("subtotal_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vat_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("pdf_path", sa.String(length=500), nullable=True),
        sa.Column("rectifies_invoice_id", sa.Integer(), sa.ForeignKey("invoice.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_invoice_number", "invoice", ["number"], unique=True)
    op.create_index("ix_invoice_client_id", "invoice", ["client_id"])
    op.create_index("ix_invoice_vehicle_id", "invoice", ["vehicle_id"])

    op.create_table(
        "invoice_line",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoice.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("concept", sa.String(length=300), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("unit_price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("line_total_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("catalog_id", sa.Integer(), sa.ForeignKey("service_catalog.id"), nullable=True),
    )
    op.create_index("ix_invoice_line_invoice_id", "invoice_line", ["invoice_id"])

    op.execute(
        """
        CREATE TRIGGER invoice_no_update_issued
        BEFORE UPDATE ON invoice
        WHEN OLD.status = 'issued'
        BEGIN
            SELECT RAISE(ABORT, 'Issued invoices cannot be modified');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER invoice_no_delete_issued
        BEFORE DELETE ON invoice
        WHEN OLD.status = 'issued'
        BEGIN
            SELECT RAISE(ABORT, 'Issued invoices cannot be deleted');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER invoice_line_no_update_issued
        BEFORE UPDATE ON invoice_line
        WHEN (SELECT status FROM invoice WHERE id = OLD.invoice_id) = 'issued'
        BEGIN
            SELECT RAISE(ABORT, 'Issued invoice lines cannot be modified');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER invoice_line_no_delete_issued
        BEFORE DELETE ON invoice_line
        WHEN (SELECT status FROM invoice WHERE id = OLD.invoice_id) = 'issued'
        BEGIN
            SELECT RAISE(ABORT, 'Issued invoice lines cannot be deleted');
        END;
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS invoice_line_no_delete_issued")
    op.execute("DROP TRIGGER IF EXISTS invoice_line_no_update_issued")
    op.execute("DROP TRIGGER IF EXISTS invoice_no_delete_issued")
    op.execute("DROP TRIGGER IF EXISTS invoice_no_update_issued")
    op.drop_index("ix_invoice_line_invoice_id", table_name="invoice_line")
    op.drop_table("invoice_line")
    op.drop_index("ix_invoice_vehicle_id", table_name="invoice")
    op.drop_index("ix_invoice_client_id", table_name="invoice")
    op.drop_index("ix_invoice_number", table_name="invoice")
    op.drop_table("invoice")
