"""Alerta de mudança brusca de temperatura (AP3). A ingestão precisa de um PostgreSQL."""

import smtplib
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from alertas.models import Alerta
from alertas.mudanca import ConfigDaMudanca, inclinacao_theil_sen
from main import app
from notificacoes.models import CanalDoUsuario, EnvioDeNotificacao
from salas.models import Sala
from sensores.service import SensorService

INICIO = datetime(2026, 10, 16, 14, 0, tzinfo=timezone(timedelta(hours=-3)))


# ------------------------------------------------------------------ cálculo


def test_theil_sen_de_uma_reta_e_a_inclinacao_dela():
    pontos = [(t, 20 + 0.004 * t) for t in range(0, 900, 60)]
    assert inclinacao_theil_sen(pontos) == pytest.approx(0.004)


def test_theil_sen_ignora_um_ponto_fora_da_reta():
    pontos = [(t, 20.0) for t in range(0, 900, 60)]
    pontos[7] = (420, 35.0)  # um pico isolado não muda a mediana
    assert inclinacao_theil_sen(pontos) == pytest.approx(0.0)


def test_theil_sen_sem_par_de_pontos_e_none():
    assert inclinacao_theil_sen([(0, 20.0)]) is None
    assert inclinacao_theil_sen([]) is None


def test_config_padrao_e_a_da_analise_da_ap3(monkeypatch):
    for nome in ("MUDANCA_LIGADA", "MUDANCA_LIMIAR_C_MIN", "MUDANCA_JANELA_MIN"):
        monkeypatch.delenv(nome, raising=False)
    config = ConfigDaMudanca.do_ambiente()
    assert config.ligada
    assert config.limiar_c_por_min == 0.17
    assert config.janela_s == 15 * 60


def test_config_vem_do_ambiente(monkeypatch):
    monkeypatch.setenv("MUDANCA_LIGADA", "false")
    monkeypatch.setenv("MUDANCA_LIMIAR_C_MIN", "0.15")
    monkeypatch.setenv("MUDANCA_JANELA_MIN", "20")
    config = ConfigDaMudanca.do_ambiente()
    assert not config.ligada
    assert config.limiar_c_por_min == 0.15
    assert config.janela_s == 20 * 60


def test_config_recusa_limiar_que_nao_e_numero(monkeypatch):
    monkeypatch.setenv("MUDANCA_LIMIAR_C_MIN", "rapido")
    with pytest.raises(ValueError, match="MUDANCA_LIMIAR_C_MIN"):
        ConfigDaMudanca.do_ambiente()


# ------------------------------------------------------------------ ingestão


@pytest.fixture(autouse=True)
def config_padrao(monkeypatch):
    for nome in (
        "MUDANCA_LIGADA",
        "MUDANCA_LIMIAR_C_MIN",
        "MUDANCA_JANELA_MIN",
        "MUDANCA_MINIMO_LEITURAS",
    ):
        monkeypatch.delenv(nome, raising=False)


@pytest.fixture
def sala(sessao):
    # Faixa larga: nenhum destes testes abre alerta de saída de faixa.
    sala = Sala(nome="Sala de testes", temperatura_min=0, temperatura_max=50)
    sessao.add(sala)
    sessao.flush()
    return sala


@pytest.fixture
def gateway(client):
    return client.post("/gateways", json={"nome": "Gateway da bancada"}).json()


@pytest.fixture
def sensor(sessao, sala, gateway):
    return SensorService(sessao).cadastrar(sala.id, gateway["id"])


@pytest.fixture
def enviar(cliente_anonimo, gateway, sensor):
    """Envia (minuto, temperatura) como um lote; cada chamada é um lote novo."""
    cliente = TestClient(
        app, headers={"Authorization": f"Bearer {gateway['chave_api']}"}
    )

    def _enviar(serie):
        leituras = [
            {
                "sensor_id": sensor.id,
                "temperatura": round(temperatura, 1),
                "umidade": 50.0,
                "data_hora": (INICIO + timedelta(minutes=minuto)).isoformat(),
            }
            for minuto, temperatura in serie
        ]
        resposta = cliente.post(
            f"/gateways/{gateway['id']}/leituras",
            json={
                "lote_id": str(uuid.uuid4()),
                "versao_config": 0,
                "comandos_concluidos": [],
                "leituras": leituras,
            },
        )
        assert resposta.status_code == 201, resposta.text
        return resposta

    return _enviar


def alertas(sessao):
    sessao.expire_all()
    return list(sessao.scalars(select(Alerta).order_by(Alerta.id)))


def estavel(de, ate, temperatura=22.0):
    return [(m, temperatura) for m in range(de, ate)]


def rampa(de, ate, inicio, por_minuto):
    return [(m, inicio + por_minuto * (m - de)) for m in range(de, ate)]


def test_subida_rapida_abre_um_alerta_de_temperatura_subindo(enviar, sessao, sensor):
    # 15 min estável e depois +0,3 °C/min por 20 min (como o ar desligado).
    enviar(estavel(0, 15) + rampa(15, 35, 22.0, 0.3))

    (alerta,) = alertas(sessao)
    assert alerta.tipo == "temperatura_subindo"
    assert alerta.situacao == "pendente"
    assert alerta.sensor_id == sensor.id
    # A taxa da janela de 15 min passa de 0,17 °C/min alguns minutos depois do início.
    medida = alerta.leitura.data_hora
    assert INICIO + timedelta(minutes=17) <= medida <= INICIO + timedelta(minutes=28)


def test_queda_rapida_abre_um_alerta_de_temperatura_caindo(enviar, sessao):
    enviar(estavel(0, 15, 28.0) + rampa(15, 35, 28.0, -0.3))

    assert [a.tipo for a in alertas(sessao)] == ["temperatura_caindo"]


def test_subida_lenta_nao_abre_alerta(enviar, sessao):
    # 0,1 °C/min (6 °C/h) fica abaixo do limiar de 0,17.
    enviar(estavel(0, 15) + rampa(15, 60, 22.0, 0.1))

    assert alertas(sessao) == []


def test_oscilacao_do_compressor_nao_abre_alerta(enviar, sessao):
    # Ciclo de 10 min: cai 1,4 °C em 3 min e volta em 7 min, por 80 min.
    def ciclo(m):
        f = m % 10
        return 22.7 - 1.4 * f / 3 if f < 3 else 21.3 + 1.4 * (f - 3) / 7

    enviar([(m, ciclo(m)) for m in range(80)])

    assert alertas(sessao) == []


def test_um_alerta_por_episodio_mesmo_em_varios_lotes(enviar, sessao):
    serie = estavel(0, 15) + rampa(15, 75, 22.0, 0.3)  # 1 h subindo
    for inicio in range(0, len(serie), 20):
        enviar(serie[inicio : inicio + 20])

    assert [a.tipo for a in alertas(sessao)] == ["temperatura_subindo"]


def test_episodio_novo_depois_de_reconhecido_abre_outro_alerta(enviar, sessao, client):
    enviar(estavel(0, 15) + rampa(15, 35, 22.0, 0.3))
    (primeiro,) = alertas(sessao)
    client.post(f"/alertas/{primeiro.id}/reconhecer")

    # A temperatura para, e depois volta a subir rápido: outro episódio.
    enviar(estavel(35, 65, 28.0) + rampa(65, 85, 28.0, 0.3))

    assert [a.tipo for a in alertas(sessao)] == ["temperatura_subindo"] * 2


def test_subida_e_depois_queda_abrem_os_dois_tipos(enviar, sessao):
    enviar(estavel(0, 15) + rampa(15, 35, 22.0, 0.3) + rampa(35, 60, 28.0, -0.3))

    assert [a.tipo for a in alertas(sessao)] == [
        "temperatura_subindo",
        "temperatura_caindo",
    ]


def test_com_poucas_leituras_na_janela_nao_calcula(enviar, sessao):
    # Uma leitura a cada 3 min: no máximo 6 na janela de 15 min, menos que 8.
    enviar([(m, 22.0 + 0.3 * m) for m in range(0, 60, 3)])

    assert alertas(sessao) == []


def test_desligado_pelo_ambiente_nao_abre_alerta(enviar, sessao, monkeypatch):
    monkeypatch.setenv("MUDANCA_LIGADA", "false")
    enviar(estavel(0, 15) + rampa(15, 35, 22.0, 0.3))

    assert alertas(sessao) == []


def test_limiar_vem_do_ambiente(enviar, sessao, monkeypatch):
    monkeypatch.setenv("MUDANCA_LIMIAR_C_MIN", "0.05")
    enviar(estavel(0, 15) + rampa(15, 60, 22.0, 0.1))

    assert [a.tipo for a in alertas(sessao)] == ["temperatura_subindo"]


def test_mudanca_brusca_nao_e_notificada(enviar, sessao, usuario, monkeypatch):
    sessao.add(
        CanalDoUsuario(usuario_id=usuario.id, tipo="email", destino="ana@exemplo.com")
    )
    sessao.commit()
    enviados = []

    class SMTPFalso:
        def __init__(self, host, porta, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *erro):
            return False

        def send_message(self, mensagem):
            enviados.append(mensagem["Subject"])

    monkeypatch.setattr(smtplib, "SMTP", SMTPFalso)
    monkeypatch.setenv("SMTP_HOST", "mailpit")
    monkeypatch.setenv("SMTP_STARTTLS", "false")

    enviar(estavel(0, 15) + rampa(15, 35, 22.0, 0.3))

    assert [a.tipo for a in alertas(sessao)] == ["temperatura_subindo"]
    assert enviados == []
    assert sessao.scalars(select(EnvioDeNotificacao)).all() == []


def test_aparece_em_get_alertas_com_o_tipo(enviar, sessao, client):
    enviar(estavel(0, 15) + rampa(15, 35, 22.0, 0.3))

    (alerta,) = client.get("/alertas").json()
    assert alerta["tipo"] == "temperatura_subindo"
    assert alerta["situacao"] == "pendente"
