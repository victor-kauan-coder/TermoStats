"""Os previsores: os baselines sem treino e o Chronos-Bolt pré-treinado (DP-17).

Todos recebem a série na grade (lacuna = None, nunca interpolada) e devolvem os
quantis 0,1, 0,5 e 0,9 da temperatura `passos` pontos depois do último. Nenhum
deles é treinado com os dados da equipe.
"""

import math
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.util import find_spec
from typing import ClassVar, Protocol

QUANTIS = (0.1, 0.5, 0.9)
# Janela da tendência linear: os últimos 30 min, em tempo físico (DP-11).
JANELA_TENDENCIA_S = 1800.0
# Pesos publicados pela Amazon no Hugging Face (licença Apache-2.0).
VARIANTES_CHRONOS = {
    "chronos-bolt-tiny": "amazon/chronos-bolt-tiny",
    "chronos-bolt-mini": "amazon/chronos-bolt-mini",
    "chronos-bolt-small": "amazon/chronos-bolt-small",
    "chronos-bolt-base": "amazon/chronos-bolt-base",
}
# Contexto máximo do Chronos-Bolt: pontos mais antigos são cortados por ele.
CONTEXTO_MAXIMO_CHRONOS = 2048


@dataclass(frozen=True)
class Quantis:
    p10: float
    p50: float
    p90: float


class Previsor(Protocol):
    nome: str

    def prever(
        self, serie: Sequence[float | None], passo_s: float, passos: int
    ) -> Quantis: ...


class SerieSemLeituraAtual(ValueError):
    """O último ponto da grade não tem leitura: não há "agora" para prever."""


def _ultimo(serie: Sequence[float | None]) -> float:
    if not serie or serie[-1] is None:
        raise SerieSemLeituraAtual("o último ponto da série precisa ter leitura")
    return float(serie[-1])


class Persistencia:
    """Baseline: a temperatura daqui a h é a de agora."""

    nome = "persistencia"

    def prever(self, serie, passo_s, passos):
        atual = _ultimo(serie)
        return Quantis(atual, atual, atual)


class Tendencia:
    """Baseline: reta de mínimos quadrados nos últimos 30 min, estendida até h.

    Usa só os pontos com leitura (lacuna fica de fora, não é preenchida). Com menos
    de dois pontos na janela, vira persistência.
    """

    nome = "tendencia"

    def __init__(self, janela_s: float = JANELA_TENDENCIA_S):
        self.janela_s = janela_s

    def prever(self, serie, passo_s, passos):
        atual = _ultimo(serie)
        n = len(serie)
        # Pontos da janela: t em segundos relativos ao último ponto (t <= 0).
        pontos = [
            ((i - (n - 1)) * passo_s, v)
            for i, v in enumerate(serie)
            # Meio passo de folga: com o passo inferido em 601 s, os 30 min
            # continuam pegando 4 pontos (e não 3).
            if v is not None and (n - 1 - i) * passo_s <= self.janela_s + passo_s / 2
        ]
        if len(pontos) < 2:
            return Quantis(atual, atual, atual)
        media_t = sum(t for t, _ in pontos) / len(pontos)
        media_v = sum(v for _, v in pontos) / len(pontos)
        sxx = sum((t - media_t) ** 2 for t, _ in pontos)
        sxy = sum((t - media_t) * (v - media_v) for t, v in pontos)
        inclinacao = sxy / sxx if sxx > 0 else 0.0
        # Parte do último valor medido, e não da reta, para a previsão continuar
        # colada na leitura atual quando a tendência é nula.
        previsto = atual + inclinacao * passos * passo_s
        return Quantis(previsto, previsto, previsto)


class ChronosBolt:
    """Chronos-Bolt (Amazon), usado sem treino (zero-shot).

    Precisa de `torch` e `chronos-forecasting` (dependências opcionais, em
    `requirements-previsao.txt`). Sem elas, criar o previsor já falha, para a API
    não subir com a tarefa quebrada. O modelo é carregado uma vez por processo, no
    primeiro uso, e compartilhado entre as instâncias da mesma variante.
    """

    _pipelines: ClassVar[dict[str, object]] = {}
    _trava: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, variante: str = "chronos-bolt-tiny"):
        if variante not in VARIANTES_CHRONOS:
            raise ValueError(f"variante desconhecida: {variante}")
        faltando = [m for m in ("torch", "chronos") if find_spec(m) is None]
        if faltando:
            raise ImportError(
                f"{variante} precisa de {' e '.join(faltando)}: instale o "
                "requirements-previsao.txt (ou COM_CHRONOS=true na imagem)"
            )
        self.nome = variante

    def _pipeline(self):
        with self._trava:
            if self.nome not in self._pipelines:
                import torch
                from chronos import BaseChronosPipeline

                self._pipelines[self.nome] = BaseChronosPipeline.from_pretrained(
                    VARIANTES_CHRONOS[self.nome],
                    device_map="cpu",
                    torch_dtype=torch.float32,
                )
            return self._pipelines[self.nome]

    def prever(self, serie, passo_s, passos):
        _ultimo(serie)
        import torch

        contexto = torch.tensor(
            [math.nan if v is None else float(v) for v in serie][
                -CONTEXTO_MAXIMO_CHRONOS:
            ],
            dtype=torch.float32,
        )
        with torch.inference_mode():
            quantis, _ = self._pipeline().predict_quantiles(
                contexto, prediction_length=passos, quantile_levels=list(QUANTIS)
            )
        # A cabeça de quantis não garante a ordem: ordenar evita p10 > p50.
        p10, p50, p90 = sorted(float(v) for v in quantis[0, -1])
        return Quantis(p10, p50, p90)


def criar_previsor(nome: str) -> Previsor:
    if nome == Persistencia.nome:
        return Persistencia()
    if nome == Tendencia.nome:
        return Tendencia()
    if nome in VARIANTES_CHRONOS:
        return ChronosBolt(nome)
    raise ValueError(
        f"modelo desconhecido: {nome}. Use persistencia, tendencia ou "
        + ", ".join(VARIANTES_CHRONOS)
    )


def risco_de_sair_da_faixa(
    quantis: Quantis, minimo: float | None, maximo: float | None
) -> str:
    """Classifica a previsão contra a faixa de temperatura da sala.

    - `alto`: o intervalo p10–p90 inteiro está fora da faixa;
    - `provavel`: a mediana está fora;
    - `possivel`: só uma ponta do intervalo está fora;
    - `baixo`: o intervalo inteiro está dentro;
    - `sem_faixa`: a sala não tem limite de temperatura.

    É informativo: a notificação continua decidida pela regra de faixa (RF-13).
    """
    if minimo is None and maximo is None:
        return "sem_faixa"

    def fora(valor: float) -> bool:
        return (maximo is not None and valor > maximo) or (
            minimo is not None and valor < minimo
        )

    acima = maximo is not None and quantis.p10 > maximo
    abaixo = minimo is not None and quantis.p90 < minimo
    if acima or abaixo:
        return "alto"
    if fora(quantis.p50):
        return "provavel"
    if fora(quantis.p10) or fora(quantis.p90):
        return "possivel"
    return "baixo"
