"""Mudança brusca de temperatura (AP3): taxa de variação de Theil-Sen.

A cada leitura gravada, a taxa é a inclinação de Theil-Sen (mediana das inclinações
entre pares de leituras) das leituras do mesmo sensor nos últimos ``janela_s``
segundos, em °C/min. A mediana não se deixa levar pelos degraus de 0,1 °C do DHT22.

Quando |taxa| passa do limiar, a temperatura está subindo ou caindo rápido. O alerta
sai uma vez por episódio: na leitura em que o sentido muda (normal -> subindo,
normal -> caindo, ou de um sentido direto para o outro), comparando com a taxa da
leitura anterior do sensor.

Os valores padrão (15 min, 0,17 °C/min) saíram das duas coletas da AP3 no TermoStats
(dados/coleta_ap3_2/deteccao-analise-3.md): 14 de 14 eventos de liga e desliga do
ar-condicionado detectados no sentido certo, sem alarme falso com o ciclo do
compressor, e ~9 min de atraso. É o mesmo cálculo do previsao/detectar.py de lá,
inclusive a exigência de as leituras cobrirem 80 % da janela.
"""

import os
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from alertas.models import TipoDeMudanca
from leituras.models import Leitura


def _numero(nome: str, padrao: float, minimo: float) -> float:
    texto = os.getenv(nome, "").strip()
    if not texto:
        return padrao
    try:
        valor = float(texto)
    except ValueError as erro:
        raise ValueError(f"{nome} precisa ser um número: {texto!r}") from erro
    if valor < minimo:
        raise ValueError(f"{nome} precisa ser pelo menos {minimo}: {texto!r}")
    return valor


@dataclass(frozen=True)
class ConfigDaMudanca:
    ligada: bool = True
    limiar_c_por_min: float = 0.17
    janela_s: float = 15 * 60
    # Leituras mínimas na janela para calcular a taxa (8 em 15 min a 60 s; a 600 s,
    # baixe junto com uma janela maior, ex.: MUDANCA_JANELA_MIN=60 e 4 leituras).
    minimo_de_leituras: int = 8
    # Parte da janela que as leituras precisam cobrir (da mais antiga à mais nova).
    # Logo depois de o sensor ligar, ou de uma lacuna, a janela curta pega um pedaço
    # do ciclo do compressor e a taxa sai alta sem a sala estar mudando.
    cobertura_minima: float = 0.8

    @classmethod
    def do_ambiente(cls) -> "ConfigDaMudanca":
        ligada = os.getenv("MUDANCA_LIGADA", "true").strip().lower() not in (
            "false",
            "0",
            "nao",
            "não",
        )
        return cls(
            ligada=ligada,
            limiar_c_por_min=_numero(
                "MUDANCA_LIMIAR_C_MIN", cls.limiar_c_por_min, 0.001
            ),
            janela_s=_numero("MUDANCA_JANELA_MIN", cls.janela_s / 60, 1) * 60,
            minimo_de_leituras=int(
                _numero("MUDANCA_MINIMO_LEITURAS", cls.minimo_de_leituras, 3)
            ),
        )


def inclinacao_theil_sen(pontos: list[tuple[float, float]]) -> float | None:
    """Mediana das inclinações entre pares de pontos (x em s, y em °C): °C/s.
    None se não houver nenhum par com x diferente."""
    inclinacoes = [
        (y1 - y0) / (x1 - x0)
        for i, (x0, y0) in enumerate(pontos)
        for x1, y1 in pontos[i + 1 :]
        if x1 != x0
    ]
    return statistics.median(inclinacoes) if inclinacoes else None


class DetectorDeMudanca:
    """Diz se uma leitura gravada abre um episódio de mudança brusca."""

    def __init__(self, sessao: Session, config: ConfigDaMudanca):
        self.sessao = sessao
        self.config = config

    def taxa(self, sensor_id: int, instante: datetime) -> float | None:
        """Taxa em °C/min das leituras do sensor em [instante - janela, instante].
        None com menos de ``minimo_de_leituras`` leituras na janela, ou se elas
        cobrem menos de ``cobertura_minima`` da janela."""
        leituras = self.sessao.execute(
            select(Leitura.data_hora, Leitura.temperatura)
            .where(
                Leitura.sensor_id == sensor_id,
                Leitura.data_hora >= instante - timedelta(seconds=self.config.janela_s),
                Leitura.data_hora <= instante,
            )
            .order_by(Leitura.data_hora)
        ).all()
        if len(leituras) < self.config.minimo_de_leituras:
            return None
        cobertura = (leituras[-1][0] - leituras[0][0]).total_seconds()
        if cobertura < self.config.cobertura_minima * self.config.janela_s:
            return None
        inclinacao = inclinacao_theil_sen(
            [
                (data_hora.timestamp(), temperatura)
                for data_hora, temperatura in leituras
            ]
        )
        return None if inclinacao is None else inclinacao * 60

    def _sentido(self, taxa: float | None) -> int:
        if taxa is None:
            return 0
        if taxa > self.config.limiar_c_por_min:
            return 1
        if taxa < -self.config.limiar_c_por_min:
            return -1
        return 0

    def mudancas(self, leitura: Leitura) -> list[TipoDeMudanca]:
        """O tipo de alerta que a leitura abre, se ela começa um episódio."""
        atual = self._sentido(self.taxa(leitura.sensor_id, leitura.data_hora))
        if atual == 0:
            return []
        anterior = self.sessao.scalar(
            select(func.max(Leitura.data_hora)).where(
                Leitura.sensor_id == leitura.sensor_id,
                Leitura.data_hora < leitura.data_hora,
            )
        )
        if (
            anterior is not None
            and self._sentido(self.taxa(leitura.sensor_id, anterior)) == atual
        ):
            return []  # o episódio já vinha da leitura anterior
        return ["temperatura_subindo" if atual > 0 else "temperatura_caindo"]
