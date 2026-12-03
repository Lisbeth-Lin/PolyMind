"""Initial candidate tables; freeze migration before production use."""
from alembic import op
from packages.polymind_core.store import M
revision='r1_0001'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():M.create_all(op.get_bind())
def downgrade():M.drop_all(op.get_bind())
