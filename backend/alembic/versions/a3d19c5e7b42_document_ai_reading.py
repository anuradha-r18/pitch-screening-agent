"""track AI reading of picture-only document pages

Revision ID: a3d19c5e7b42
Revises: 86515ad8663d
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3d19c5e7b42'
down_revision: Union[str, Sequence[str], None] = '86515ad8663d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('uploaded_documents', sa.Column('extracted_text', sa.Text(), nullable=True))
    op.add_column('uploaded_documents', sa.Column('ocr', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('uploaded_documents', 'ocr')
    op.drop_column('uploaded_documents', 'extracted_text')
