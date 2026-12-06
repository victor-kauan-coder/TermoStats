# -*- coding: utf-8 -*-
"""
evento.py - anota um evento do experimento no instante em que ele acontece (AP3)

Publica em ufpi-iot26/<equipe>/<no>/eventos um JSON {"ts", "evento", "sessao", "obs"}.
O gravador.py assina esse topico e grava a mensagem no mesmo mensagens.csv das leituras,
entao evento e leitura ficam no mesmo arquivo e o rotulo da janela sai desse registro
(erro de segundos), nao de uma anotacao em minutos.

    python evento.py ac_desligado --host ENDERECO --usuario eq01 --no no02 --sessao S2
    python evento.py ac_ligado    --host broker.hivemq.com --equipe eq01 --no no02
    python evento.py ac_desligado --atraso 20 --obs "anotei 20 s depois"   (o evento foi ha 20 s)
    python evento.py ac_desligado --local          (sem rede: grava em dados/eventos_manual.csv)
    python evento.py ac_desligado --simular        (mostra o JSON e nao envia nada)
    python evento.py janela aberta --pasta ..\\dados\\coleta_ap3   (texto livre, sem rede, direto
                                                   no eventos_manual.csv da campanha)

Eventos de ESTADO (mudam o rotulo): ac_ligado, ac_desligado.
Eventos de CONTEXTO (so ficam anotados): porta_aberta, porta_fechada, outro (use --obs) ou
qualquer texto livre (as palavras viram um nome so, sem aspas: "janela aberta").

RELOGIO: o instante e o do computador que roda este script. Deixe-o sincronizado
(timedatectl / "sincronizar agora" no Windows), o mesmo do computador do gravador.
"""
import argparse, csv, getpass, json, os, ssl, time
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
EVENTOS = ["ac_ligado", "ac_desligado", "porta_aberta", "porta_fechada", "outro"]

p = argparse.ArgumentParser()
p.add_argument("evento", nargs="+", help=f"um de {', '.join(EVENTOS)} ou texto livre")
p.add_argument("--host", help="endereco do broker, sem https://")
p.add_argument("--usuario", help="usuario da equipe (sem ele, conecta sem login)")
p.add_argument("--equipe", help="padrao: o usuario")
p.add_argument("--no", default="no02", help="no que esta sendo observado (padrao no02)")
p.add_argument("--sessao", default="", help="rotulo da sessao, ex.: S2")
p.add_argument("--obs", default="", help="observacao livre (obrigatoria em 'outro')")
p.add_argument("--atraso", type=float, default=0, help="o evento foi ha N s (anotado depois)")
p.add_argument("--observador", default="", help="quem anotou (so no modo --local)")
p.add_argument("--local", action="store_true", help="nao usa a rede: grava dados/eventos_manual.csv")
p.add_argument("--pasta", help="com --local (implicito): grava PASTA/eventos_manual.csv, a pasta da campanha")
p.add_argument("--simular", action="store_true", help="mostra o que enviaria e sai")
a = p.parse_args()
a.evento = " ".join(a.evento).strip()
if not a.evento:
    p.error("evento vazio")
if a.pasta:
    a.local = True

if a.evento == "outro" and not a.obs:
    p.error("'outro' exige --obs")
ts = int(time.time() - a.atraso)
msg = {"ts": ts, "evento": a.evento, "sessao": a.sessao, "obs": a.obs}
if a.atraso:
    msg["erro_s"] = int(a.atraso)             # o atraso vira incerteza do rotulo
equipe = a.equipe or a.usuario
topico = f"ufpi-iot26/{equipe}/{a.no}/eventos"

if a.simular:
    print(f"{topico}\n{json.dumps(msg, ensure_ascii=False)}")
    raise SystemExit(0)

if a.local:                                    # sem rede: o pipeline junta este arquivo com o do broker
    pasta = a.pasta or os.path.join(AQUI, "dados")
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, "eventos_manual.csv")
    novo = not os.path.exists(caminho)
    with open(caminho, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["instante", "evento", "erro_s", "observador", "obs"])
        w.writerow([datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S"), a.evento,
                    msg.get("erro_s", 0), a.observador, a.obs])
    print(f"anotado em {caminho}: {a.evento} {datetime.fromtimestamp(ts):%H:%M:%S}")
    raise SystemExit(0)

if not a.host or not equipe:
    p.error("sem --local, informe --host e --usuario (ou --equipe)")
import paho.mqtt.client as mqtt                # so aqui: --simular e --local nao precisam do paho

senha = None
if a.usuario:
    senha = os.environ.get("MQTT_SENHA") or getpass.getpass(f"senha de {a.usuario}: ")
cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"ufpi-iot26-{equipe}-evento-{ts}")
ca = None
if a.usuario:
    cliente.username_pw_set(a.usuario, senha)
    if os.path.exists(os.path.join(AQUI, "ca_raiz.pem")):
        ca = os.path.join(AQUI, "ca_raiz.pem")
cliente.tls_set(ca_certs=ca, cert_reqs=ssl.CERT_REQUIRED)
cliente.connect(a.host, 8883, keepalive=30)
cliente.loop_start()
info = cliente.publish(topico, json.dumps(msg, ensure_ascii=False), qos=1, retain=False)  # nunca retido
info.wait_for_publish(timeout=10)
cliente.loop_stop()
cliente.disconnect()
if info.is_published():
    print(f"publicado em {topico}: {a.evento} as {datetime.fromtimestamp(ts):%H:%M:%S}")
else:
    raise SystemExit("nao confirmou a publicacao: anote com --local e avise a equipe")
