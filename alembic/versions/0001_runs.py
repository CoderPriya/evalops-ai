"""Initial run and durable queue schema."""
from alembic import op
import sqlalchemy as sa
revision='0001_runs'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('runs',
        sa.Column('id',sa.String(36),primary_key=True),sa.Column('tenant',sa.String(100),nullable=False),
        sa.Column('idempotency_key',sa.String(120),nullable=False),sa.Column('request_hash',sa.String(64),nullable=False),
        sa.Column('dataset_hash',sa.String(64),nullable=False),sa.Column('policy_hash',sa.String(64),nullable=False),
        sa.Column('payload',sa.JSON(),nullable=False),sa.Column('status',sa.String(20),nullable=False),
        sa.Column('attempts',sa.Integer(),nullable=False),sa.Column('available_at',sa.Float(),nullable=False),
        sa.Column('lease_until',sa.Float()),sa.Column('lease_token',sa.String(36)),sa.Column('created_at',sa.Float(),nullable=False),
        sa.Column('finished_at',sa.Float()),sa.Column('result',sa.JSON()),sa.Column('error',sa.String(120)),
        sa.UniqueConstraint('tenant','idempotency_key',name='uq_run_tenant_idempotency'))
    op.create_index('ix_runs_queue','runs',['status','available_at','lease_until'])
    op.create_index('ix_runs_tenant_created','runs',['tenant','created_at'])

def downgrade(): op.drop_table('runs')
