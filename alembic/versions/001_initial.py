"""Initial database creation and seeding

Revision ID: 001_initial
Revises: None
Create Date: 2026-05-28 20:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == 'sqlite'

    schema = None if is_sqlite else 'grants_svc'
    doc_fk = 'documents.id' if is_sqlite else 'grants_svc.documents.id'
    user_fk = 'users.id' if is_sqlite else 'grants_svc.users.id'
    now_func = sa.text('CURRENT_TIMESTAMP') if is_sqlite else sa.text('now()')

    # 1. Create the schema
    if not is_sqlite:
        op.execute("CREATE SCHEMA IF NOT EXISTS grants_svc")

    # 2. Create users table
    op.create_table(
        'users',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('username', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=now_func, nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
        schema=schema
    )

    # 3. Create documents table
    op.create_table(
        'documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=now_func, nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema=schema
    )

    # 4. Create grants table
    op.create_table(
        'grants',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('document_id', sa.UUID(), nullable=False),
        sa.Column('creator_id', sa.UUID(), nullable=False),
        sa.Column('grantee_id', sa.UUID(), nullable=False),
        sa.Column('permission', sa.String(length=50), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=now_func, nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['document_id'], [doc_fk], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['creator_id'], [user_fk], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['grantee_id'], [user_fk], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        schema=schema
    )

    # 5. Insert seed data
    users_table = "users" if is_sqlite else "grants_svc.users"
    docs_table = "documents" if is_sqlite else "grants_svc.documents"
    val_now = "CURRENT_TIMESTAMP" if is_sqlite else "now()"

    val_alice = 'a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1' if is_sqlite else 'a1a1a1a1-a1a1-a1a1-a1a1-a1a1a1a1a1a1'
    val_bob = 'b2b2b2b2b2b2b2b2b2b2b2b2b2b2b2b2' if is_sqlite else 'b2b2b2b2-b2b2-b2b2-b2b2-b2b2b2b2b2b2'
    val_carol = 'c3c3c3c3c3c3c3c3c3c3c3c3c3c3c3c3' if is_sqlite else 'c3c3c3c3-c3c3-c3c3-c3c3-c3c3c3c3c3c3'

    val_doc1 = 'd1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1' if is_sqlite else 'd1d1d1d1-d1d1-d1d1-d1d1-d1d1d1d1d1d1'
    val_doc2 = 'd2d2d2d2d2d2d2d2d2d2d2d2d2d2d2d2' if is_sqlite else 'd2d2d2d2-d2d2-d2d2-d2d2-d2d2d2d2d2d2'
    val_doc3 = 'd3d3d3d3d3d3d3d3d3d3d3d3d3d3d3d3' if is_sqlite else 'd3d3d3d3-d3d3-d3d3-d3d3-d3d3-d3d3-d3d3d3d3d3d3'

    op.execute(
        f"INSERT INTO {users_table} (id, username, created_at) VALUES "
        f"('{val_alice}', 'Alice', {val_now}),"
        f"('{val_bob}', 'Bob', {val_now}),"
        f"('{val_carol}', 'Carol', {val_now})"
    )
    op.execute(
        f"INSERT INTO {docs_table} (id, title, created_at) VALUES "
        f"('{val_doc1}', 'Q1 Report', {val_now}),"
        f"('{val_doc2}', 'Product Roadmap', {val_now}),"
        f"('{val_doc3}', 'Budget 2026', {val_now})"
    )


def downgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == 'sqlite'

    schema = None if is_sqlite else 'grants_svc'
    op.drop_table('grants', schema=schema)
    op.drop_table('documents', schema=schema)
    op.drop_table('users', schema=schema)
    if not is_sqlite:
        op.execute("DROP SCHEMA IF EXISTS grants_svc CASCADE")
