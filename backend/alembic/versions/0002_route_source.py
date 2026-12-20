"""route source and external ids (IMPLEMENTATION_PLAN T1.1; ROUTERS_DELTA round 1, Q1)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20

Additive: routes made in routers stay `local`; routes fetched from order-checker later are `oc`.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "routes",
        sa.Column("source", sa.String(length=10), server_default="local", nullable=False),
    )
    op.add_column("routes", sa.Column("external_id", sa.String(length=100), nullable=True))
    op.add_column("route_stops", sa.Column("external_id", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("route_stops", "external_id")
    op.drop_column("routes", "external_id")
    op.drop_column("routes", "source")
