"""indeks parsial hasil deteksi berlabel ANOMALI

Hitungan anomali di ringkasan dashboard sebelumnya memindai semua hasil deteksi pengiriman aktif
(0,8 detik pada 483 ribu baris). Anomali jarang, jadi indeks parsial membuat hitungan sebanding
dengan jumlah anomali, bukan jumlah pengukuran.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    op.create_index('ix_detection_results_anomali', 'detection_results', ['measurement_id'],
                    unique=False, postgresql_where=sa.text("label = 'ANOMALI'"))


def downgrade():
    op.drop_index('ix_detection_results_anomali', table_name='detection_results',
                  postgresql_where=sa.text("label = 'ANOMALI'"))
