"""Série de entrada e previsores sem treino (AP3). Não precisa de banco nem de torch."""

from datetime import UTC, datetime, timedelta

import pytest

from previsoes import previsor
from previsoes.config import ConfigDaPrevisao
from previsoes.previsor import (
    ChronosBolt,
    Persistencia,
    Quantis,
    SerieSemLeituraAtual,
    Tendencia,
    criar_previsor,
    risco_de_sair_da_faixa,
)
from previsoes.serie import (
    completude,
    inferir_passo,
    montar_grade,
    preparar_entrada,
)

BASE = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def em(segundos):
    return BASE + timedelta(seconds=segundos)


def test_passo_e_a_mediana_dos_intervalos_e_ignora_lacunas():
    # 600 s com jitter, uma lacuna de 1800 s e uma leitura repetida no mesmo instante.
    instantes = [em(s) for s in (0, 598, 1201, 1801, 3600, 3600, 4203)]
    # Intervalos 598, 603, 600, 1799 e 603: a mediana é 603, e a lacuna não pesa.
    assert inferir_passo(instantes) == pytest.approx(603)


def test_passo_sem_dois_instantes_distintos_e_none():
    assert inferir_passo([]) is None
    assert inferir_passo([em(0), em(0)]) is None


def test_grade_ancorada_na_ultima_leitura_com_lacuna_como_none():
    leituras = [(em(0), 25.0), (em(605), 25.2), (em(1800), 25.6), (em(2395), 25.8)]

    grade = montar_grade(leituras, 600, 5)

    # Pontos em 2395 - 2400, -1800, -1200, -600, 0 em relação à última: o de
    # 1195 s não tem leitura e fica None (nada é interpolado).
    assert grade == [25.0, 25.2, None, 25.6, 25.8]
    assert completude(grade) == pytest.approx(0.8)


def test_grade_corta_o_que_e_mais_antigo_que_ela():
    leituras = [(em(s), float(s)) for s in (0, 600, 1200, 1800)]
    assert montar_grade(leituras, 600, 2) == [1200.0, 1800.0]


def test_grade_fica_com_a_leitura_mais_proxima_do_ponto():
    leituras = [(em(0), 1.0), (em(320), 2.0), (em(590), 3.0), (em(1200), 4.0)]
    # 590 está a 10 s do ponto de 600; 320 está a 280 s dele.
    assert montar_grade(leituras, 600, 3) == [1.0, 3.0, 4.0]


def test_grade_sem_leituras_e_so_lacuna():
    assert montar_grade([], 600, 3) == [None, None, None]


@pytest.mark.parametrize("passo, pontos", [(0, 3), (600, 0)])
def test_grade_recusa_parametros_invalidos(passo, pontos):
    with pytest.raises(ValueError):
        montar_grade([(em(0), 1.0)], passo, pontos)


def test_persistencia_repete_a_leitura_atual():
    assert Persistencia().prever([24.0, None, 25.0], 600, 3) == Quantis(25, 25, 25)


def test_previsores_exigem_leitura_no_ultimo_ponto():
    with pytest.raises(SerieSemLeituraAtual):
        Persistencia().prever([24.0, None], 600, 3)
    with pytest.raises(SerieSemLeituraAtual):
        Tendencia().prever([], 600, 3)


def test_tendencia_estende_a_reta_dos_ultimos_30_min():
    # +0,1 °C a cada 600 s; o ponto de 40 min atrás fica fora da janela.
    serie = [99.0, 25.0, 25.1, 25.2, 25.3]
    previsto = Tendencia().prever(serie, 600, 3)
    assert previsto.p50 == pytest.approx(25.6)
    assert previsto.p10 == previsto.p90 == previsto.p50


def test_tendencia_ignora_lacunas_sem_preencher():
    previsto = Tendencia().prever([25.0, None, 25.2, 25.3], 600, 1)
    assert previsto.p50 == pytest.approx(25.3 + 0.1, abs=1e-9)


def test_tendencia_com_um_ponto_so_vira_persistencia():
    assert Tendencia().prever([None, None, 25.0], 600, 3) == Quantis(25, 25, 25)


def test_criar_previsor_conhece_baselines_e_chronos_sem_carregar_o_modelo(
    monkeypatch,
):
    assert isinstance(criar_previsor("persistencia"), Persistencia)
    assert isinstance(criar_previsor("tendencia"), Tendencia)
    # Finge que torch e chronos estão instalados: o modelo só carrega no 1º prever.
    monkeypatch.setattr(previsor, "find_spec", lambda nome: object())
    chronos = criar_previsor("chronos-bolt-tiny")
    assert isinstance(chronos, ChronosBolt)
    assert chronos.nome == "chronos-bolt-tiny"
    with pytest.raises(ValueError):
        criar_previsor("lstm")


@pytest.mark.parametrize(
    "quantis, minimo, maximo, esperado",
    [
        (Quantis(9.0, 9.5, 10.0), None, 8.0, "alto"),
        (Quantis(7.0, 8.5, 9.0), None, 8.0, "provavel"),
        (Quantis(7.0, 7.5, 8.5), None, 8.0, "possivel"),
        (Quantis(5.0, 6.0, 7.0), 2.0, 8.0, "baixo"),
        (Quantis(0.0, 1.0, 1.5), 2.0, 8.0, "alto"),
        (Quantis(1.0, 2.5, 3.0), 2.0, 8.0, "possivel"),
        (Quantis(5.0, 6.0, 7.0), None, None, "sem_faixa"),
    ],
)
def test_risco_de_sair_da_faixa(quantis, minimo, maximo, esperado):
    assert risco_de_sair_da_faixa(quantis, minimo, maximo) == esperado


def test_config_padrao_e_do_ambiente(monkeypatch):
    for nome in (
        "PREVISAO_MODELO",
        "PREVISAO_HORIZONTE_MIN",
        "PREVISAO_CONTEXTO_H",
        "PREVISAO_PASSO_S",
    ):
        monkeypatch.delenv(nome, raising=False)
    padrao = ConfigDaPrevisao.do_ambiente()
    assert (padrao.modelo, padrao.horizonte_s, padrao.contexto_s, padrao.passo_s) == (
        "persistencia",
        1800,
        86400,
        None,
    )

    monkeypatch.setenv("PREVISAO_MODELO", "chronos-bolt-tiny")
    monkeypatch.setenv("PREVISAO_HORIZONTE_MIN", "10")
    monkeypatch.setenv("PREVISAO_PASSO_S", "20")
    config = ConfigDaPrevisao.do_ambiente()
    assert (config.modelo, config.horizonte_s, config.passo_s) == (
        "chronos-bolt-tiny",
        600,
        20.0,
    )

    monkeypatch.setenv("PREVISAO_HORIZONTE_MIN", "meia hora")
    with pytest.raises(ValueError):
        ConfigDaPrevisao.do_ambiente()


def test_preparar_entrada_usa_so_o_contexto_e_o_passo_dele():
    # 600 s até 3 h atrás e depois 60 s: com contexto de 1 h, o passo é 60 s.
    lentas = [(em(s), 20.0) for s in range(0, 7200, 600)]
    rapidas = [(em(7200 + 60 * k), 21.0) for k in range(61)]

    entrada = preparar_entrada(lentas + rapidas, 3600, 1800)

    assert entrada.passo_s == 60
    assert entrada.pontos == 61
    assert entrada.passos == 30
    assert entrada.com_leitura == 61
    assert entrada.grade[-1] == 21.0


def test_preparar_entrada_limita_os_pontos_e_garante_um_passo():
    leituras = [(em(20 * k), 20.0) for k in range(10)]
    entrada = preparar_entrada(leituras, 86400, 5, maximo_pontos=2048)
    assert entrada.pontos == 2048
    assert entrada.passos == 1


def test_preparar_entrada_sem_passo_conhecido_e_none():
    assert preparar_entrada([], 3600, 1800) is None
    assert preparar_entrada([(em(0), 20.0)], 3600, 1800) is None
    # Com o passo configurado, uma leitura basta para montar a grade.
    assert preparar_entrada([(em(0), 20.0)], 3600, 1800, passo_s=600).grade[-1] == 20.0


def test_entrada_suficiente_por_leituras_e_completude():
    leituras = [(em(s), 20.0) for s in (0, 600, 1800)]
    entrada = preparar_entrada(leituras, 1800, 1800, passo_s=600)
    assert (entrada.com_leitura, entrada.pontos) == (3, 4)
    assert entrada.suficiente(3, 0.75)
    assert not entrada.suficiente(4, 0.0)
    assert not entrada.suficiente(1, 0.8)


def test_chronos_sem_dependencias_falha_ao_criar(monkeypatch):
    monkeypatch.setattr(previsor, "find_spec", lambda nome: None)
    with pytest.raises(ImportError, match="requirements-previsao"):
        criar_previsor("chronos-bolt-tiny")


def test_tendencia_pega_30_min_com_passo_inferido_quebrado():
    # Passo de 600,5 s (mediana real com o jitter do nó): ainda são 4 pontos.
    serie = [24.0, 25.0, 25.0, 25.0]
    com_600 = Tendencia().prever(serie, 600, 3).p50
    assert Tendencia().prever(serie, 600.5, 3).p50 == pytest.approx(com_600, abs=0.01)
    assert com_600 == pytest.approx(25.9)


def test_grade_desempata_pela_mais_recente_em_qualquer_ordem():
    # -870 s e -330 s estão os dois a 270 s do ponto de -600 s.
    leituras = [(em(0), 1.0), (em(540), 2.0), (em(870), 9.0)]
    assert montar_grade(leituras, 600, 3) == [None, 2.0, 9.0]
    assert montar_grade(leituras[::-1], 600, 3) == [None, 2.0, 9.0]


def test_horizonte_efetivo_longe_do_pedido_nao_e_suficiente():
    # Passo de 1200 s (lacunas) com h = 30 min: 2 passos = 40 min, fora dos 25 %.
    leituras = [(em(1200 * k), 20.0) for k in range(10)]
    entrada = preparar_entrada(leituras, 86400, 1800)
    assert entrada.horizonte_efetivo_s == 2400
    assert not entrada.suficiente(1, 0.0)
    # A 600 s, 3 passos = 30 min exatos.
    leituras = [(em(600 * k), 20.0) for k in range(10)]
    assert preparar_entrada(leituras, 86400, 1800).suficiente(1, 0.0)
