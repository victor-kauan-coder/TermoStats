"""cria as previsões de temperatura (AP3)

Revision ID: 0022
Revises: 0021
Create Date: 2026-11-30 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# AP3 (DP-17): a previsão de cada leitura fica guardada para ser comparada com a
# leitura real depois (CT-43). Ver a página Contrato-de-API-AP3 da wiki do TermoStats.
def upgrade() -> None:
    op.create_table(
        "previsoes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sensor_id", sa.Integer(), nullable=False),
        sa.Column("sala_id", sa.Integer(), nullable=False),
        sa.Column("modelo", sa.String(length=40), nullable=False),
        sa.Column("horizonte_s", sa.Integer(), nullable=False),
        sa.Column("passo_s", sa.Float(), nullable=False),
        sa.Column("base_data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("alvo_data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperatura_atual", sa.Float(), nullable=False),
        sa.Column("temperatura_p10", sa.Float(), nullable=False),
        sa.Column("temperatura_p50", sa.Float(), nullable=False),
        sa.Column("temperatura_p90", sa.Float(), nullable=False),
        sa.Column("pontos_com_leitura", sa.Integer(), nullable=False),
        sa.Column("pontos", sa.Integer(), nullable=False),
        sa.Column("duracao_ms", sa.Float(), nullable=False),
        sa.Column(
            "gerada_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["sala_id"],
            ["salas.id"],
            name=op.f("fk_previsoes_sala_id_salas"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sensor_id"],
            ["sensores.id"],
            name=op.f("fk_previsoes_sensor_id_sensores"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_previsoes")),
        sa.UniqueConstraint(
            "sensor_id",
            "base_data_hora",
            "modelo",
            "horizonte_s",
            name=op.f("uq_previsoes_sensor_id"),
        ),
    )
    op.create_index(
        "ix_previsoes_sensor_id_alvo_data_hora",
        "previsoes",
        ["sensor_id", "alvo_data_hora"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_previsoes_sensor_id_alvo_data_hora", table_name="previsoes")
    op.drop_table("previsoes")
