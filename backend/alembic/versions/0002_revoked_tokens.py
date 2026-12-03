"""Add server-side access-token revocation."""

import sqlalchemy as sa
from alembic import op

revision = "0002_revoked_tokens"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    """Create storage for logged-out JWT identifiers."""
    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(length=36), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("jti"),
    )
    op.create_index(
        "ix_revoked_tokens_expires_at",
        "revoked_tokens",
        ["expires_at"],
    )


def downgrade():
    """Remove token revocation storage."""
    op.drop_index("ix_revoked_tokens_expires_at", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
