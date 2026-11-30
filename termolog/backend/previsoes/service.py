import bisect
import math
import time
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from leituras.models import Leitura
from previsoes.config import ConfigDaPrevisao
from previsoes.models import Previsao
from previsoes.previsor import (
    CONTEXTO_MAXIMO_CHRONOS,
    Previsor,
    Quantis,
    risco_de_sair_da_faixa,
)
from previsoes.serie import preparar_entrada
from salas.models import Sala
from salas.service import SalaNaoEncontrada
from sensores.models import Sensor
from sensores.service import SensorNaoEncontrado

# Chave do advisory lock do PostgreSQL que deixa um só processo da API rodar a
# rodada de previsões por vez (o contêiner sobe dois workers).
CHAVE_DA_TRAVA = 0x7E8_0517


@dataclass
class PrevisaoComReal:
    previsao: Previsao
    # Leitura mais próxima do alvo, a no máximo meio passo dele. None: ainda não
    # chegou, ou caiu numa lacuna.
    real: float | None


@dataclass
class ResumoDoErro:
    quantidade: int
    com_real: int
    mae: float | None
    rmse: float | None
    erro_max: float | None
    # O mesmo erro para a persistência (prever a temperatura atual), nas mesmas
    # previsões: o baseline que o modelo precisa vencer (CT-25, CT-43).
    mae_persistencia: float | None


class PrevisaoService:
    def __init__(self, sessao: Session, config: ConfigDaPrevisao):
        self.sessao = sessao
        self.config = config

    # ---- tarefa de fundo -------------------------------------------------------

    def pegar_a_trava(self) -> bool:
        """Advisory lock da transação: solto no commit ou rollback."""
        return bool(
            self.sessao.scalar(select(func.pg_try_advisory_xact_lock(CHAVE_DA_TRAVA)))
        )

    def sensores_pendentes(self) -> list[int]:
        """Sensores ativos cuja última leitura ainda não tem previsão deste modelo."""
        ultima_leitura = (
            select(
                Leitura.sensor_id,
                func.max(Leitura.data_hora).label("ultima"),
            )
            .join(Sensor, Sensor.id == Leitura.sensor_id)
            .where(Sensor.ativo)
            .group_by(Leitura.sensor_id)
            .subquery()
        )
        ultima_previsao = (
            select(
                Previsao.sensor_id,
                func.max(Previsao.base_data_hora).label("base"),
            )
            .where(
                Previsao.modelo == self.config.modelo,
                Previsao.horizonte_s == self.config.horizonte_s,
            )
            .group_by(Previsao.sensor_id)
            .subquery()
        )
        consulta = (
            select(ultima_leitura.c.sensor_id)
            .outerjoin(
                ultima_previsao,
                ultima_previsao.c.sensor_id == ultima_leitura.c.sensor_id,
            )
            .where(
                or_(
                    ultima_previsao.c.base.is_(None),
                    ultima_leitura.c.ultima > ultima_previsao.c.base,
                )
            )
            .order_by(ultima_leitura.c.sensor_id)
        )
        return list(self.sessao.scalars(consulta))

    def prever_sensor(self, sensor_id: int, previsor: Previsor) -> Previsao | None:
        """Prevê a partir da última leitura do sensor e grava a previsão.

        Só usa as leituras feitas na sala atual do sensor: se ele mudou de sala, a
        série da sala antiga não entra. Devolve None quando não há leituras
        suficientes, quando o horizonte efetivo foge do pedido (lacunas demais) ou
        quando a previsão dessa leitura já existe (outro processo chegou antes).
        """
        sensor = self.sessao.get(Sensor, sensor_id)
        if sensor is None:
            raise SensorNaoEncontrado(sensor_id)
        ultima = self.sessao.scalar(
            select(func.max(Leitura.data_hora)).where(
                Leitura.sensor_id == sensor_id, Leitura.sala_id == sensor.sala_id
            )
        )
        if ultima is None:
            return None

        contexto = timedelta(seconds=self.config.contexto_s)
        leituras = list(
            self.sessao.execute(
                select(Leitura.data_hora, Leitura.temperatura)
                .where(
                    Leitura.sensor_id == sensor_id,
                    Leitura.sala_id == sensor.sala_id,
                    Leitura.data_hora >= ultima - contexto,
                    Leitura.data_hora <= ultima,
                )
                .order_by(Leitura.data_hora, Leitura.id)
            ).all()
        )
        # A mesma montagem do previsao/avaliar.py (paridade, RF-11).
        entrada = preparar_entrada(
            leituras,
            self.config.contexto_s,
            self.config.horizonte_s,
            self.config.passo_s,
            CONTEXTO_MAXIMO_CHRONOS,
        )
        if entrada is None or not entrada.suficiente(
            self.config.minimo_de_leituras, 0.0
        ):
            return None

        inicio = time.perf_counter()
        quantis = previsor.prever(entrada.grade, entrada.passo_s, entrada.passos)
        duracao_ms = (time.perf_counter() - inicio) * 1000
        passo, passos = entrada.passo_s, entrada.passos

        previsao = Previsao(
            sensor_id=sensor.id,
            sala_id=sensor.sala_id,
            modelo=previsor.nome,
            horizonte_s=self.config.horizonte_s,
            passo_s=passo,
            base_data_hora=ultima,
            alvo_data_hora=ultima + timedelta(seconds=passos * passo),
            temperatura_atual=entrada.grade[-1],
            temperatura_p10=quantis.p10,
            temperatura_p50=quantis.p50,
            temperatura_p90=quantis.p90,
            pontos_com_leitura=entrada.com_leitura,
            pontos=entrada.pontos,
            duracao_ms=duracao_ms,
        )
        try:
            with self.sessao.begin_nested():
                self.sessao.add(previsao)
        except IntegrityError:
            return None
        return previsao

    # ---- consultas da API ------------------------------------------------------

    def ultimas_da_sala(self, sala_id: int) -> tuple[Sala, list[Previsao]]:
        """A última previsão de cada sensor ativo da sala, em ordem de sensor_id."""
        sala = self.sessao.get(Sala, sala_id)
        if sala is None:
            raise SalaNaoEncontrada(sala_id)
        sensores = self.sessao.scalars(
            select(Sensor.id)
            .where(Sensor.sala_id == sala_id, Sensor.ativo)
            .order_by(Sensor.id)
        )
        previsoes = []
        for sensor_id in sensores:
            previsao = self.sessao.scalar(
                select(Previsao)
                .where(
                    Previsao.sensor_id == sensor_id,
                    # Previsão feita quando o sensor estava em outra sala não conta.
                    Previsao.sala_id == sala_id,
                    Previsao.modelo == self.config.modelo,
                    Previsao.horizonte_s == self.config.horizonte_s,
                )
                .order_by(Previsao.base_data_hora.desc())
                .limit(1)
            )
            if previsao is not None:
                previsoes.append(previsao)
        return sala, previsoes

    def historico(
        self,
        sensor_id: int,
        inicio: datetime | None,
        fim: datetime | None,
        modelo: str,
        limite: int,
    ) -> tuple[int, list[PrevisaoComReal], ResumoDoErro]:
        """As `limite` previsões MAIS RECENTES do filtro (pela base_data_hora), em
        ordem cronológica, com a leitura real do alvo. Devolve também o total do
        filtro; o resumo é só das previsões devolvidas."""
        if self.sessao.get(Sensor, sensor_id) is None:
            raise SensorNaoEncontrado(sensor_id)
        filtros = [
            Previsao.sensor_id == sensor_id,
            Previsao.modelo == modelo,
            Previsao.horizonte_s == self.config.horizonte_s,
        ]
        if inicio is not None:
            filtros.append(Previsao.base_data_hora >= inicio)
        if fim is not None:
            filtros.append(Previsao.base_data_hora <= fim)
        total = self.sessao.scalar(
            select(func.count()).select_from(Previsao).where(*filtros)
        )
        recentes = list(
            self.sessao.scalars(
                select(Previsao)
                .where(*filtros)
                .order_by(Previsao.base_data_hora.desc(), Previsao.id.desc())
                .limit(limite)
            )
        )
        itens = self._com_real(sensor_id, recentes[::-1])
        return total, itens, resumir(itens)

    def _com_real(
        self, sensor_id: int, previsoes: list[Previsao]
    ) -> list[PrevisaoComReal]:
        if not previsoes:
            return []
        folga = timedelta(seconds=max(p.passo_s for p in previsoes) / 2)
        leituras = list(
            self.sessao.execute(
                select(Leitura.data_hora, Leitura.temperatura)
                .where(
                    Leitura.sensor_id == sensor_id,
                    Leitura.data_hora
                    >= min(p.alvo_data_hora for p in previsoes) - folga,
                    Leitura.data_hora
                    <= max(p.alvo_data_hora for p in previsoes) + folga,
                )
                .order_by(Leitura.data_hora, Leitura.id)
            ).all()
        )
        instantes = [d for d, _ in leituras]
        itens = []
        for previsao in previsoes:
            itens.append(
                PrevisaoComReal(previsao, _mais_proxima(previsao, instantes, leituras))
            )
        return itens


def _mais_proxima(previsao: Previsao, instantes, leituras) -> float | None:
    alvo = previsao.alvo_data_hora
    folga = previsao.passo_s / 2
    i = bisect.bisect_left(instantes, alvo)
    melhor = None
    for j in (i - 1, i):
        if 0 <= j < len(instantes):
            distancia = abs((instantes[j] - alvo).total_seconds())
            if distancia <= folga and (melhor is None or distancia < melhor[0]):
                melhor = (distancia, leituras[j][1])
    return None if melhor is None else melhor[1]


def resumir(itens: list[PrevisaoComReal]) -> ResumoDoErro:
    erros = [i.real - i.previsao.temperatura_p50 for i in itens if i.real is not None]
    erros_persistencia = [
        i.real - i.previsao.temperatura_atual for i in itens if i.real is not None
    ]
    if not erros:
        return ResumoDoErro(len(itens), 0, None, None, None, None)
    return ResumoDoErro(
        quantidade=len(itens),
        com_real=len(erros),
        mae=sum(abs(e) for e in erros) / len(erros),
        rmse=math.sqrt(sum(e * e for e in erros) / len(erros)),
        erro_max=max(abs(e) for e in erros),
        mae_persistencia=sum(abs(e) for e in erros_persistencia)
        / len(erros_persistencia),
    )


def risco(previsao: Previsao, sala: Sala) -> str:
    return risco_de_sair_da_faixa(
        Quantis(
            previsao.temperatura_p10,
            previsao.temperatura_p50,
            previsao.temperatura_p90,
        ),
        sala.temperatura_min,
        sala.temperatura_max,
    )
