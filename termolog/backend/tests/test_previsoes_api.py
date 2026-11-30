"""Previsão gravada a cada leitura nova e rotas da previsão (AP3).

Precisa de um PostgreSQL (DATABASE_URL). Usa a persistência e a tendência, que não
precisam de torch: o Chronos-Bolt tem o mesmo contrato (previsor.py).
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from leituras.models import Leitura
from previsoes.config import ConfigDaPrevisao
from previsoes.models import Previsao
from previsoes.previsor import Persistencia, Quantis, Tendencia
from previsoes.service import PrevisaoService
from previsoes.tarefa import rodada
from salas.models import Sala
from sensores.service import SensorService

BASE = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
CONFIG = ConfigDaPrevisao(modelo="persistencia", horizonte_s=1800)


@pytest.fixture(autouse=True)
def ambiente_padrao(monkeypatch):
    for nome in ("PREVISAO_MODELO", "PREVISAO_HORIZONTE_MIN", "PREVISAO_PASSO_S"):
        monkeypatch.delenv(nome, raising=False)


@pytest.fixture
def sala(sessao):
    sala = Sala(nome="Laboratório", temperatura_min=18.0, temperatura_max=26.0)
    sessao.add(sala)
    sessao.flush()
    return sala


@pytest.fixture
def sensor(sessao, sala, gateway):
    return SensorService(sessao).cadastrar(sala.id, gateway.id)


@pytest.fixture
def gravar(sessao, sala):
    def _gravar(sensor, segundos, temperatura):
        sessao.add(
            Leitura(
                sensor_id=sensor.id,
                sala_id=sala.id,
                temperatura=temperatura,
                umidade=50.0,
                data_hora=BASE + timedelta(seconds=segundos),
            )
        )
        sessao.flush()

    return _gravar


def quantas_previsoes(sessao):
    return sessao.scalar(select(func.count()).select_from(Previsao))


def test_preve_a_partir_da_ultima_leitura_com_passo_inferido(sessao, sensor, gravar):
    for i, t in enumerate([24.0, 24.2, 24.4, 24.6]):
        gravar(sensor, i * 600, t)

    previsao = PrevisaoService(sessao, CONFIG).prever_sensor(sensor.id, Tendencia())

    assert previsao.modelo == "tendencia"
    assert previsao.passo_s == 600
    assert previsao.base_data_hora == BASE + timedelta(seconds=1800)
    assert previsao.alvo_data_hora == BASE + timedelta(seconds=3600)
    assert previsao.temperatura_atual == 24.6
    assert previsao.temperatura_p50 == pytest.approx(25.2)
    assert previsao.pontos_com_leitura == 4
    assert previsao.sala_id == sensor.sala_id


def test_sem_leituras_suficientes_nao_preve(sessao, sensor, gravar):
    gravar(sensor, 0, 24.0)
    gravar(sensor, 600, 24.1)

    assert (
        PrevisaoService(sessao, CONFIG).prever_sensor(sensor.id, Persistencia()) is None
    )
    assert quantas_previsoes(sessao) == 0


def test_rodada_preve_so_sensores_com_leitura_nova(sessao, sensor, gravar):
    for i in range(3):
        gravar(sensor, i * 600, 24.0)

    assert rodada(sessao, CONFIG, Persistencia()) == 1
    # Sem leitura nova, a rodada seguinte não grava nada.
    assert rodada(sessao, CONFIG, Persistencia()) == 0

    gravar(sensor, 1800, 24.5)
    sessao.commit()
    assert rodada(sessao, CONFIG, Persistencia()) == 1
    assert quantas_previsoes(sessao) == 2


def test_rodada_ignora_sensor_desativado(sessao, sensor, gravar):
    for i in range(3):
        gravar(sensor, i * 600, 24.0)
    SensorService(sessao).desativar(sensor.id)
    sessao.commit()

    assert rodada(sessao, CONFIG, Persistencia()) == 0


def test_mesma_leitura_nao_gera_previsao_repetida(sessao, sensor, gravar):
    for i in range(3):
        gravar(sensor, i * 600, 24.0)
    servico = PrevisaoService(sessao, CONFIG)

    assert servico.prever_sensor(sensor.id, Persistencia()) is not None
    assert servico.prever_sensor(sensor.id, Persistencia()) is None
    assert quantas_previsoes(sessao) == 1


def test_previsao_da_sala_traz_a_ultima_por_sensor_com_risco(
    client, sessao, sensor, gravar
):
    for i, t in enumerate([25.0, 25.5, 26.5]):
        gravar(sensor, i * 600, t)
    PrevisaoService(sessao, CONFIG).prever_sensor(sensor.id, Persistencia())
    sessao.commit()

    resposta = client.get(f"/salas/{sensor.sala_id}/previsao")

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["modelo"] == "persistencia"
    assert corpo["horizonte_min"] == 30
    assert corpo["faixa"]["temperatura_max"] == 26.0
    (item,) = corpo["previsoes"]
    assert item["sensor_id"] == sensor.id
    assert item["temperatura_prevista"] == 26.5
    assert item["intervalo"] == {"p10": 26.5, "p90": 26.5}
    # Persistência: o intervalo é um ponto só, acima do máximo.
    assert item["risco"] == "alto"


def test_previsao_da_sala_sem_previsao_vem_vazia(client, sala):
    resposta = client.get(f"/salas/{sala.id}/previsao")
    assert resposta.status_code == 200
    assert resposta.json()["previsoes"] == []


def test_previsao_de_sala_inexistente_e_404(client):
    resposta = client.get("/salas/999999/previsao")
    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "sala não encontrada"}


def test_rotas_de_previsao_exigem_login(cliente_anonimo, sala, sensor):
    assert cliente_anonimo.get(f"/salas/{sala.id}/previsao").status_code == 401
    assert cliente_anonimo.get(f"/sensores/{sensor.id}/previsoes").status_code == 401


def test_historico_compara_previsto_com_real_e_com_persistencia(
    client, sessao, sensor, gravar
):
    for i, t in enumerate([24.0, 24.2, 24.4, 24.6, 24.8, 25.0, 25.2]):
        gravar(sensor, i * 600, t)
    # Previsões de tendência guardadas a mão: na base de 1200 s e 1800 s.
    for base, p50 in ((1200, 25.0), (1800, 25.4)):
        sessao.add(
            Previsao(
                sensor_id=sensor.id,
                sala_id=sensor.sala_id,
                modelo="tendencia",
                horizonte_s=1800,
                passo_s=600,
                base_data_hora=BASE + timedelta(seconds=base),
                alvo_data_hora=BASE + timedelta(seconds=base + 1800),
                temperatura_atual=24.4 if base == 1200 else 24.6,
                temperatura_p10=p50,
                temperatura_p50=p50,
                temperatura_p90=p50,
                pontos_com_leitura=3,
                pontos=145,
                duracao_ms=0.1,
            )
        )
    sessao.commit()

    resposta = client.get(
        f"/sensores/{sensor.id}/previsoes", params={"modelo": "tendencia"}
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    reais = [i["temperatura_real"] for i in corpo["itens"]]
    assert reais == [25.0, 25.2]
    assert [i["erro"] for i in corpo["itens"]] == pytest.approx([0.0, -0.2])
    resumo = corpo["resumo"]
    assert resumo["com_real"] == 2
    assert resumo["mae"] == pytest.approx(0.1)
    assert resumo["erro_max"] == pytest.approx(0.2)
    # Persistência: |25,0 - 24,4| e |25,2 - 24,6|.
    assert resumo["mae_persistencia"] == pytest.approx(0.6)


def test_historico_sem_leitura_no_alvo_fica_sem_real(client, sessao, sensor, gravar):
    for i in range(3):
        gravar(sensor, i * 600, 24.0)
    PrevisaoService(sessao, CONFIG).prever_sensor(sensor.id, Persistencia())
    sessao.commit()

    corpo = client.get(f"/sensores/{sensor.id}/previsoes").json()

    (item,) = corpo["itens"]
    assert item["temperatura_real"] is None
    assert item["erro"] is None
    assert corpo["resumo"]["com_real"] == 0
    assert corpo["resumo"]["mae"] is None


def test_historico_de_sensor_inexistente_e_404(client):
    assert client.get("/sensores/999999/previsoes").status_code == 404


def test_historico_recusa_inicio_depois_do_fim(client, sensor):
    resposta = client.get(
        f"/sensores/{sensor.id}/previsoes",
        params={"inicio": "2026-12-02T00:00:00Z", "fim": "2026-12-01T00:00:00Z"},
    )
    assert resposta.status_code == 422


def test_quantis_do_previsor_vao_para_o_banco(sessao, sensor, gravar):
    class Fixo:
        nome = "fixo"

        def prever(self, serie, passo_s, passos):
            return Quantis(23.0, 24.0, 25.0)

    for i in range(3):
        gravar(sensor, i * 600, 24.0)

    previsao = PrevisaoService(sessao, CONFIG).prever_sensor(sensor.id, Fixo())

    assert (
        previsao.temperatura_p10,
        previsao.temperatura_p50,
        previsao.temperatura_p90,
    ) == (23.0, 24.0, 25.0)


def nova_previsao(sensor, base_s, p50=24.0, modelo="persistencia", sala_id=None):
    return Previsao(
        sensor_id=sensor.id,
        sala_id=sala_id or sensor.sala_id,
        modelo=modelo,
        horizonte_s=1800,
        passo_s=600,
        base_data_hora=BASE + timedelta(seconds=base_s),
        alvo_data_hora=BASE + timedelta(seconds=base_s + 1800),
        temperatura_atual=p50,
        temperatura_p10=p50,
        temperatura_p50=p50,
        temperatura_p90=p50,
        pontos_com_leitura=3,
        pontos=145,
        duracao_ms=0.1,
    )


def test_erro_de_banco_num_sensor_nao_perde_os_outros(sessao, sala, gateway, gravar):
    sensores = [SensorService(sessao).cadastrar(sala.id, gateway.id) for _ in range(3)]
    for sensor in sensores:
        for i in range(3):
            gravar(sensor, i * 600, 24.0)
    sessao.commit()

    class FalhaNoSegundo:
        nome = "persistencia"
        chamadas = 0

        def prever(self, serie, passo_s, passos):
            self.chamadas += 1
            if self.chamadas == 2:
                sessao.execute(text("select 1/0"))
            return Quantis(24.0, 24.0, 24.0)

    assert rodada(sessao, CONFIG, FalhaNoSegundo()) == 2
    assert quantas_previsoes(sessao) == 2


def test_historico_traz_as_mais_recentes_com_o_total(client, sessao, sensor):
    for k in range(6):
        sessao.add(nova_previsao(sensor, k * 600, p50=20.0 + k))
    sessao.commit()

    corpo = client.get(f"/sensores/{sensor.id}/previsoes", params={"limite": 2}).json()

    assert corpo["total"] == 6
    bases = [datetime.fromisoformat(i["base_data_hora"]) for i in corpo["itens"]]
    assert bases == [BASE + timedelta(seconds=s) for s in (2400, 3000)]


def test_previsao_da_sala_e_a_mais_recente_e_da_sala_atual(
    client, sessao, sala, sensor
):
    outra = Sala(nome="Depósito")
    sessao.add(outra)
    sessao.flush()
    sessao.add(nova_previsao(sensor, 0, p50=21.0))
    sessao.add(nova_previsao(sensor, 600, p50=22.0))
    # Previsão de quando o sensor estava na outra sala: não aparece nesta.
    sessao.add(nova_previsao(sensor, 1200, p50=30.0, sala_id=outra.id))
    sessao.commit()

    (item,) = client.get(f"/salas/{sala.id}/previsao").json()["previsoes"]

    assert item["temperatura_prevista"] == 22.0


def test_ids_fora_do_integer_sao_422(client):
    assert client.get("/salas/99999999999/previsao").status_code == 422
    assert client.get("/sensores/99999999999/previsoes").status_code == 422


def test_sem_previsao_quando_lacunas_estragam_o_horizonte(sessao, sensor, gravar):
    # Leituras a cada 1200 s: 30 min viram 2 passos = 40 min, fora da tolerância.
    for i in range(5):
        gravar(sensor, i * 1200, 24.0)
    assert (
        PrevisaoService(sessao, CONFIG).prever_sensor(sensor.id, Persistencia()) is None
    )
