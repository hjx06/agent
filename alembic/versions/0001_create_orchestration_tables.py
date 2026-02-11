"""create orchestration tables

Revision ID: 0001_create_orchestration_tables
Revises: 
Create Date: 2026-02-04 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '0001_create_orchestration_tables'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'orchestrations',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
        sa.Column('created_by', sa.Integer, nullable=True),
        sa.Column('updated_by', sa.Integer, nullable=True),
        sa.Column('name', sa.String(150), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('mode', sa.String(50), nullable=False),
        sa.Column('definition', sa.JSON, nullable=False),
        sa.Column('config', sa.JSON, nullable=True),
        sa.Column('status', sa.Enum('DRAFT','ACTIVE','ARCHIVED', name='orchestrationstatus'), nullable=False),
        sa.Column('owner_id', sa.Integer, sa.ForeignKey('users.id'), nullable=False),
    )

    op.create_table(
        'orchestration_executions',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
        sa.Column('created_by', sa.Integer, nullable=True),
        sa.Column('updated_by', sa.Integer, nullable=True),
        sa.Column('orchestration_id', sa.Integer, sa.ForeignKey('orchestrations.id'), nullable=False),
        sa.Column('execution_id', sa.String(100), nullable=False),
        sa.Column('input_data', sa.JSON, nullable=True),
        sa.Column('output_data', sa.JSON, nullable=True),
        sa.Column('status', sa.Enum('PENDING','RUNNING','COMPLETED','FAILED','CANCELLED', name='executionstatus'), nullable=False),
        sa.Column('started_at', sa.String(50), nullable=True),
        sa.Column('finished_at', sa.String(50), nullable=True),
        sa.Column('error_message', sa.Text, nullable=True),
    )


def downgrade():
    op.drop_table('orchestration_executions')
    op.drop_table('orchestrations')
    # drop enums
    sa.Enum(name='orchestrationstatus').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='executionstatus').drop(op.get_bind(), checkfirst=True)
