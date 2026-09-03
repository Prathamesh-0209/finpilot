"""Add user email verification status

Revision ID: ab14c9d26e01
Revises: 9e8e7b9d80b2
Create Date: 2026-09-03
"""
from alembic import op
import sqlalchemy as sa


revision = "ab14c9d26e01"
down_revision = "9e8e7b9d80b2"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column("users", "email_verified", server_default=None)


def downgrade():
    op.drop_column("users", "email_verified")
