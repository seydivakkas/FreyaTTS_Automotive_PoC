# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı Araç Hafızası tablosu (kaynaklı, rızalı, unutulabilir kayıtlar).

Tablo, testlerde ve demo ortamında ``backend.servis_kabul.hafiza.tabloyu_hazirla``
ile de oluşturulabildiği için yükseltme idempotenttir.
"""

import sqlalchemy as sa
from alembic import op

revision = "025"
down_revision = "024"


def upgrade():
    bind = op.get_bind()
    if sa.inspect(bind).has_table("servis_kabul_hafiza"):
        return
    op.create_table(
        "servis_kabul_hafiza",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("plaka_anahtar", sa.String(32), nullable=False),
        sa.Column("tur", sa.String(16), nullable=False),
        sa.Column("sistem", sa.String(40), nullable=False, server_default=""),
        sa.Column("ozet", sa.String(500), nullable=False),
        sa.Column("kaynak", sa.String(24), nullable=False),
        sa.Column("km", sa.Integer(), nullable=True),
        sa.Column("olay_tarihi", sa.String(40), nullable=False),
        sa.Column("olusturma", sa.String(40), nullable=False),
        sa.Column("riza", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("idempotency_key", sa.String(80), nullable=True, unique=True),
    )
    op.create_index("ix_servis_kabul_hafiza_plaka_anahtar", "servis_kabul_hafiza", ["plaka_anahtar"])


def downgrade():
    op.drop_index("ix_servis_kabul_hafiza_plaka_anahtar", table_name="servis_kabul_hafiza")
    op.drop_table("servis_kabul_hafiza")
