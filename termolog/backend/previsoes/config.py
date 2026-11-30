"""Configuração da previsão pelas variáveis de ambiente (ver o README e a wiki)."""

import os
from dataclasses import dataclass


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
class ConfigDaPrevisao:
    # persistencia, tendencia ou uma variante do Chronos-Bolt (previsor.py).
    modelo: str = "persistencia"
    horizonte_s: int = 30 * 60
    contexto_s: int = 24 * 3600
    # None: o passo é a mediana dos intervalos entre as leituras do contexto.
    passo_s: float | None = None
    # Mínimo de leituras no contexto para prever (a última sempre está lá).
    minimo_de_leituras: int = 3
    # Espera entre duas rodadas da tarefa de fundo.
    intervalo_s: float = 60.0

    @classmethod
    def do_ambiente(cls) -> "ConfigDaPrevisao":
        passo = _numero("PREVISAO_PASSO_S", 0.0, 0.0)
        return cls(
            modelo=os.getenv("PREVISAO_MODELO", "").strip() or cls.modelo,
            horizonte_s=round(_numero("PREVISAO_HORIZONTE_MIN", 30, 1) * 60),
            contexto_s=round(_numero("PREVISAO_CONTEXTO_H", 24, 0.5) * 3600),
            passo_s=passo or None,
            minimo_de_leituras=int(_numero("PREVISAO_MINIMO_LEITURAS", 3, 1)),
            intervalo_s=_numero("PREVISAO_INTERVALO_S", 60, 1),
        )


def tarefa_ligada() -> bool:
    """PREVISAO_LIGADA=false desliga a tarefa de fundo (ex.: réplica da API)."""
    return os.getenv("PREVISAO_LIGADA", "true").strip().lower() not in (
        "false",
        "0",
        "nao",
        "não",
    )
