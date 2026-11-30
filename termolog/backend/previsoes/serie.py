"""Montagem da série de entrada do modelo: grade regular, lacuna como None.

A grade é ancorada na última leitura e anda para trás de `passo_s` em `passo_s`.
Cada leitura vai para o ponto da grade mais próximo da hora dela. Ponto sem leitura
fica None, e o modelo o recebe como lacuna (NaN): nada é interpolado.
"""

import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from statistics import median

# Diferença máxima aceita entre o horizonte efetivo (passos × passo) e o pedido, como
# fração do pedido. Proposta: 25 % (30 min aceita de 22,5 a 37,5 min).
TOLERANCIA_HORIZONTE = 0.25


def inferir_passo(instantes: Sequence[datetime]) -> float | None:
    """Passo da série em segundos: a mediana dos intervalos entre leituras seguidas.

    O `intervalo_leitura_s` da sala ainda não é preenchido (US03), e a taxa muda
    entre produção (600 s) e modo de teste (20 s ou 60 s). A mediana não se deixa
    levar pelas lacunas, que só aumentam alguns intervalos. Devolve None se não há
    dois instantes distintos.
    """
    ordenados = sorted(instantes)
    intervalos = [
        (b - a).total_seconds() for a, b in itertools.pairwise(ordenados) if b > a
    ]
    if not intervalos:
        return None
    return float(median(intervalos))


def montar_grade(
    leituras: Sequence[tuple[datetime, float]], passo_s: float, pontos: int
) -> list[float | None]:
    """Últimos `pontos` valores da série numa grade de `passo_s`, do mais antigo ao
    mais novo. O último ponto é sempre a leitura mais recente.

    Se duas leituras caem no mesmo ponto, fica a mais próxima da hora do ponto (na
    dúvida, a mais recente). Leitura mais antiga que a grade é ignorada.
    """
    if passo_s <= 0:
        raise ValueError("passo_s precisa ser positivo")
    if pontos < 1:
        raise ValueError("pontos precisa ser pelo menos 1")
    if not leituras:
        return [None] * pontos

    fim = max(instante for instante, _ in leituras)
    grade: list[float | None] = [None] * pontos
    # Por ponto: (distância até a hora do ponto, -segundos antes do fim). A menor
    # tupla ganha: a mais próxima e, no empate, a mais recente, em qualquer ordem
    # de entrada.
    melhor: list[tuple[float, float] | None] = [None] * pontos
    for instante, valor in leituras:
        atras_s = (fim - instante).total_seconds()
        k = round(atras_s / passo_s)
        if k >= pontos:
            continue
        i = pontos - 1 - k
        chave = (abs(atras_s - k * passo_s), atras_s)
        if melhor[i] is None or chave <= melhor[i]:
            grade[i] = valor
            melhor[i] = chave
    return grade


def completude(grade: Sequence[float | None]) -> float:
    """Fração dos pontos da grade que têm leitura (0 a 1)."""
    if not grade:
        return 0.0
    return sum(v is not None for v in grade) / len(grade)


@dataclass(frozen=True)
class Entrada:
    """A entrada de uma previsão, montada igual no servidor e no avaliar.py."""

    passo_s: float
    pontos: int
    passos: int
    grade: list[float | None]
    com_leitura: int
    horizonte_s: float

    @property
    def horizonte_efetivo_s(self) -> float:
        """O horizonte que a grade permite: passos × passo (pode diferir do pedido)."""
        return self.passos * self.passo_s

    def suficiente(
        self,
        minimo_de_leituras: int,
        completude_min: float,
        tolerancia_horizonte: float = TOLERANCIA_HORIZONTE,
    ) -> bool:
        """Leituras e completude bastam, e o horizonte efetivo fica a no máximo
        `tolerancia_horizonte` (fração) do pedido. Ex.: passo de 1200 s (metade dos
        intervalos são lacunas) e h = 30 min dariam 40 min: fora."""
        erro_horizonte = abs(self.horizonte_efetivo_s - self.horizonte_s)
        return (
            self.com_leitura >= minimo_de_leituras
            and self.com_leitura / self.pontos >= completude_min
            and erro_horizonte <= tolerancia_horizonte * self.horizonte_s
        )


def preparar_entrada(
    leituras: Sequence[tuple[datetime, float]],
    contexto_s: float,
    horizonte_s: float,
    passo_s: float | None = None,
    maximo_pontos: int | None = None,
) -> Entrada | None:
    """Monta a entrada de uma previsão a partir das leituras até o "agora".

    O agora é a leitura mais recente da lista; só contam as dos `contexto_s`
    segundos anteriores a ela. Sem `passo_s`, o passo é a mediana dos intervalos
    dessas leituras (ver inferir_passo). `pontos` é o contexto em passos, limitado a
    `maximo_pontos`; `passos` é o horizonte em passos (pelo menos 1). Devolve None
    quando não dá para saber o passo (menos de dois instantes distintos).
    """
    if not leituras:
        return None
    agora = max(instante for instante, _ in leituras)
    janela = [
        (instante, valor)
        for instante, valor in leituras
        if (agora - instante).total_seconds() <= contexto_s
    ]
    passo = passo_s or inferir_passo([instante for instante, _ in janela])
    if passo is None:
        return None
    pontos = int(contexto_s // passo) + 1
    if maximo_pontos is not None:
        pontos = min(pontos, maximo_pontos)
    grade = montar_grade(janela, passo, pontos)
    return Entrada(
        passo_s=passo,
        pontos=pontos,
        passos=max(1, round(horizonte_s / passo)),
        grade=grade,
        com_leitura=sum(v is not None for v in grade),
        horizonte_s=horizonte_s,
    )
