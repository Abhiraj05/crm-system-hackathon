"""Create initial CRM schema."""

from alembic import op

from app.database.session import Base
from app import models

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """Create the initial CRM tables from the SQLAlchemy metadata."""
    Base.metadata.create_all(
        bind=op.get_bind(),
        tables=[
            models.User.__table__,
            models.Customer.__table__,
            models.Order.__table__,
            models.EmailTemplate.__table__,
            models.Communication.__table__,
        ],
    )


def downgrade():
    """Remove the CRM tables created by this initial revision."""
    Base.metadata.drop_all(bind=op.get_bind())

