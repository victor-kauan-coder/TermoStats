"""Tarefa de fundo: prevê a temperatura a partir da última leitura de cada sensor.

Roda numa thread, como o bot do Telegram. A cada `PREVISAO_INTERVALO_S` segundos,
um só processo da API (advisory lock do PostgreSQL) procura os sensores ativos cuja
última leitura ainda não tem previsão e grava uma previsão para cada um. Só a última
leitura de cada sensor ganha previsão: com leituras mais rápidas que a rodada (modo de
teste a 20 s) ou depois de a fila do gateway descarregar, as intermediárias ficam sem.
"""

import logging
import threading

from sqlalchemy.orm import Session

from database import engine
from previsoes.config import ConfigDaPrevisao, tarefa_ligada
from previsoes.previsor import Previsor, criar_previsor
from previsoes.service import PrevisaoService

log = logging.getLogger(__name__)


def rodada(sessao: Session, config: ConfigDaPrevisao, previsor: Previsor) -> int:
    """Uma rodada: devolve quantas previsões gravou. O commit é desta função."""
    servico = PrevisaoService(sessao, config)
    if not servico.pegar_a_trava():
        sessao.rollback()
        return 0
    gravadas = 0
    for sensor_id in servico.sensores_pendentes():
        try:
            # Savepoint por sensor: um erro do banco num sensor desfaz só o dele, e
            # a transação continua válida para os outros e para o commit.
            with sessao.begin_nested():
                if servico.prever_sensor(sensor_id, previsor) is not None:
                    gravadas += 1
        except Exception:
            log.exception("previsão do sensor %s falhou", sensor_id)
    sessao.commit()
    return gravadas


def rodar(parar: threading.Event) -> None:
    config = ConfigDaPrevisao.do_ambiente()
    previsor = criar_previsor(config.modelo)
    log.info(
        "previsão ligada: modelo=%s horizonte_s=%s contexto_s=%s",
        config.modelo,
        config.horizonte_s,
        config.contexto_s,
    )
    while not parar.is_set():
        try:
            with Session(engine()) as sessao:
                rodada(sessao, config, previsor)
        except Exception:
            log.exception("rodada de previsões falhou")
        parar.wait(config.intervalo_s)


def iniciar(parar: threading.Event) -> threading.Thread | None:
    """Sobe a thread da previsão, se estiver ligada. A thread é daemon."""
    if not tarefa_ligada():
        return None
    # Falha cedo, na subida da API, se PREVISAO_MODELO ou outra variável estiver
    # errada, em vez de só registrar o erro na thread.
    criar_previsor(ConfigDaPrevisao.do_ambiente().modelo)
    thread = threading.Thread(target=rodar, args=(parar,), name="previsao", daemon=True)
    thread.start()
    return thread
