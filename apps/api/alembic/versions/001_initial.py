"""Initial schema

Revision ID: 001
Revises:
Create Date: 2026-06-02

"""
from typing import Sequence, Union

from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Tables created via SQLAlchemy metadata in app lifespan for dev.
    # Run `alembic stamp head` after first boot if using create_all.
    pass


def downgrade() -> None:
    pass
