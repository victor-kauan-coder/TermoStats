from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Previsao(Base):
    """Uma previsão guardada, para comparar depois com a leitura real (CT-43)."""

    __tablename__ = "previsoes"
    __table_args__ = (
        # A mesma leitura não gera duas previsões do mesmo modelo e horizonte, nem
        # com dois processos da API rodando a tarefa ao mesmo tempo.
        UniqueConstraint("sensor_id", "base_data_hora", "modelo", "horizonte_s"),
        Index("ix_previsoes_sensor_id_alvo_data_hora", "sensor_id", "alvo_data_hora"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sensor_id: Mapped[int] = mapped_column(
        ForeignKey("sensores.id", ondelete="RESTRICT")
    )
    # A sala do momento da previsão, como nas leituras.
    sala_id: Mapped[int] = mapped_column(ForeignKey("salas.id", ondelete="RESTRICT"))
    modelo: Mapped[str] = mapped_column(String(40))
    horizonte_s: Mapped[int] = mapped_column(Integer)
    # Passo da grade usado (inferido das leituras ou configurado), em segundos.
    passo_s: Mapped[float] = mapped_column(Float)
    # data_hora da última leitura usada: o "agora" da previsão.
    base_data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Instante previsto: base_data_hora + passos × passo_s.
    alvo_data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    temperatura_atual: Mapped[float] = mapped_column(Float)
    temperatura_p10: Mapped[float] = mapped_column(Float)
    temperatura_p50: Mapped[float] = mapped_column(Float)
    temperatura_p90: Mapped[float] = mapped_column(Float)
    # Pontos da grade com leitura e total de pontos da grade.
    pontos_com_leitura: Mapped[int] = mapped_column(Integer)
    pontos: Mapped[int] = mapped_column(Integer)
    # Tempo só da chamada ao modelo, em milissegundos (CT-32).
    duracao_ms: Mapped[float] = mapped_column(Float)
    gerada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
