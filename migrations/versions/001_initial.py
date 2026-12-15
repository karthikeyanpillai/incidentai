import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.create_table(
        "incidents",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("fingerprint", sa.String(64), unique=True),
        sa.Column("created", sa.Float),
        sa.Column("state", sa.String(48)),
        sa.Column("job", sa.String(16)),
        sa.Column("lease", sa.Float),
        sa.Column("data", sa.JSON),
        sa.Column("timeline", sa.JSON),
        sa.Column("version", sa.Integer, nullable=False),
    )
    op.create_table(
        "receipts",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("incident", sa.String(32)),
    )


def downgrade():
    op.drop_table("receipts")
    op.drop_table("incidents")
