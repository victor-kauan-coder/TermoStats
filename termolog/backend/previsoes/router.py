"""Rotas da previsão (AP3). Documentadas na página Contrato-de-API-AP3 da wiki do
TermoStats: não fazem parte do contrato do TermoLOG."""

from dataclasses import asdict
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from auth.router import sessao_autenticada
from database import ID_MAX, get_sessao
from fusos import em_utc
from previsoes.config import ConfigDaPrevisao
from previsoes.models import Previsao
from previsoes.schemas import (
    HistoricoDePrevisoes,
    Intervalo,
    ItemDoHistorico,
    PrevisaoDaSala,
    PrevisaoDoSensor,
    Resumo,
)
from previsoes.service import PrevisaoService, risco
from salas.schemas import Faixa
from salas.service import SalaNaoEncontrada
from sensores.service import SensorNaoEncontrado

router = APIRouter(tags=["previsoes"], dependencies=[Depends(sessao_autenticada)])

Sessao = Annotated[Session, Depends(get_sessao)]
# Id fora do INTEGER do PostgreSQL vira 422, e não 500.
Id = Annotated[int, Path(ge=1, le=ID_MAX)]


def _intervalo(previsao: Previsao) -> Intervalo:
    return Intervalo(p10=previsao.temperatura_p10, p90=previsao.temperatura_p90)


@router.get("/salas/{sala_id}/previsao", response_model=PrevisaoDaSala)
def previsao_da_sala(sala_id: Id, sessao: Sessao):
    config = ConfigDaPrevisao.do_ambiente()
    try:
        sala, previsoes = PrevisaoService(sessao, config).ultimas_da_sala(sala_id)
    except SalaNaoEncontrada:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "sala não encontrada")
    return PrevisaoDaSala(
        sala_id=sala.id,
        nome=sala.nome,
        faixa=Faixa.model_validate(sala),
        modelo=config.modelo,
        horizonte_min=config.horizonte_s / 60,
        previsoes=[
            PrevisaoDoSensor(
                sensor_id=p.sensor_id,
                base_data_hora=p.base_data_hora,
                alvo_data_hora=p.alvo_data_hora,
                temperatura_atual=p.temperatura_atual,
                temperatura_prevista=p.temperatura_p50,
                intervalo=_intervalo(p),
                risco=risco(p, sala),
                gerada_em=p.gerada_em,
            )
            for p in previsoes
        ],
    )


@router.get("/sensores/{sensor_id}/previsoes", response_model=HistoricoDePrevisoes)
def historico_de_previsoes(
    sensor_id: Id,
    sessao: Sessao,
    inicio: datetime | None = None,
    fim: datetime | None = None,
    modelo: str | None = None,
    limite: Annotated[int, Query(ge=1, le=5000)] = 1000,
):
    inicio, fim = em_utc(inicio), em_utc(fim)
    if inicio is not None and fim is not None and inicio > fim:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "inicio não pode ser depois de fim"
        )
    config = ConfigDaPrevisao.do_ambiente()
    modelo = modelo or config.modelo
    try:
        total, itens, resumo = PrevisaoService(sessao, config).historico(
            sensor_id, inicio, fim, modelo, limite
        )
    except SensorNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "sensor não encontrado")
    return HistoricoDePrevisoes(
        sensor_id=sensor_id,
        modelo=modelo,
        horizonte_min=config.horizonte_s / 60,
        total=total,
        resumo=Resumo(**asdict(resumo)),
        itens=[
            ItemDoHistorico(
                base_data_hora=i.previsao.base_data_hora,
                alvo_data_hora=i.previsao.alvo_data_hora,
                temperatura_atual=i.previsao.temperatura_atual,
                temperatura_prevista=i.previsao.temperatura_p50,
                intervalo=_intervalo(i.previsao),
                temperatura_real=i.real,
                erro=None if i.real is None else i.real - i.previsao.temperatura_p50,
                duracao_ms=i.previsao.duracao_ms,
            )
            for i in itens
        ],
    )
