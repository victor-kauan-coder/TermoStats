from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from salas.schemas import Faixa

Risco = Literal["baixo", "possivel", "provavel", "alto", "sem_faixa"]


class Intervalo(BaseModel):
    p10: float
    p90: float


class PrevisaoDoSensor(BaseModel):
    sensor_id: int
    base_data_hora: datetime
    alvo_data_hora: datetime
    temperatura_atual: float
    temperatura_prevista: float
    intervalo: Intervalo
    risco: Risco
    gerada_em: datetime


class PrevisaoDaSala(BaseModel):
    sala_id: int
    nome: str
    faixa: Faixa
    modelo: str
    horizonte_min: float
    previsoes: list[PrevisaoDoSensor]


class ItemDoHistorico(BaseModel):
    base_data_hora: datetime
    alvo_data_hora: datetime
    temperatura_atual: float
    temperatura_prevista: float
    intervalo: Intervalo
    temperatura_real: float | None
    erro: float | None
    duracao_ms: float


class Resumo(BaseModel):
    quantidade: int
    com_real: int
    mae: float | None
    rmse: float | None
    erro_max: float | None
    mae_persistencia: float | None


class HistoricoDePrevisoes(BaseModel):
    sensor_id: int
    modelo: str
    horizonte_min: float
    # Previsões do filtro; os itens são as `limite` mais recentes delas.
    total: int
    resumo: Resumo
    itens: list[ItemDoHistorico]
