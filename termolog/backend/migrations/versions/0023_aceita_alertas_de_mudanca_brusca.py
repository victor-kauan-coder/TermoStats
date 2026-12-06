"""aceita os alertas de mudança brusca de temperatura (AP3)

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-06 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# AP3: a taxa de variação da temperatura passou do limiar (alertas/mudanca.py).
# São alertas como os de saída de faixa, só que não são notificados.
TIPOS_ANTIGOS = (
    "'temperatura_abaixo', 'temperatura_acima', 'umidade_abaixo', 'umidade_acima'"
)
TIPOS_NOVOS = f"{TIPOS_ANTIGOS}, 'temperatura_subindo', 'temperatura_caindo'"


def upgrade() -> None:
    op.drop_constraint(op.f("ck_alertas_tipo"), "alertas", type_="check")
    op.create_check_constraint(
        op.f("ck_alertas_tipo"), "alertas", f"tipo IN ({TIPOS_NOVOS})"
    )


def downgrade() -> None:
    # Os alertas não podem ser apagados (trigger da 0009): com algum alerta de mudança
    # brusca no banco, a restrição antiga não volta, e a migration para aqui.
    existentes = op.get_bind().scalar(
        sa.text(
            "SELECT count(*) FROM alertas WHERE tipo NOT IN (" + TIPOS_ANTIGOS + ")"
        )
    )
    if existentes:
        raise RuntimeError(
            f"há {existentes} alerta(s) de mudança brusca, que não podem ser apagados: "
            "a 0023 não pode ser desfeita neste banco"
        )
    op.drop_constraint(op.f("ck_alertas_tipo"), "alertas", type_="check")
    op.create_check_constraint(
        op.f("ck_alertas_tipo"), "alertas", f"tipo IN ({TIPOS_ANTIGOS})"
    )
