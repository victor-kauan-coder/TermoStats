#!/usr/bin/env python3
"""Traz da API do TermoLOG as leituras (e, se pedido, os comandos do ar-condicionado)
para o formato do gravador, para o pipeline (limpar.py em diante) rodar sem mudança.

É o caminho inverso do ponte_api.py. Com o firmware do produto (nó de borda -> LoRa ->
nó central -> API), as leituras da campanha 2 vão para o banco e não passam pelo broker.

Saída: PASTA/mensagens_api.csv, com as colunas do gravador
(t_chegada, chegada, topico, retido, payload). O limpar.py lê todos os mensagens*.csv.

- Telemetria: topico "termolog/s<sensor>/telemetria",
  payload {"id","seq","ts","temp_c","umid_pct","origem":"api"}.
  * ts = data_hora da API = hora em que o nó central RECEBEU a leitura (NTP do nó central),
    não a hora da medição. A diferença é o tempo de rádio e de reenvio (segundos).
  * seq é SINTÉTICO (1, 2, 3... por sensor, em ordem de ts): a API não guarda a seq do LoRa.
    Não serve para contar perdas; as lacunas saem do sincronizar.py pela grade de tempo.
  * t_chegada = ts (a API não expõe a hora de chegada de cada leitura).
- Eventos (--sala): comandos de climatização ENTREGUES viram eventos
  (desligar -> ac_desligado, ligar -> ac_ligado, ajustar -> ac_ajustado) no tópico
  "termolog/s<sensor>/eventos". O ts é o criado_em do comando (o clique no painel); o nó de
  borda só emite no próximo contato, então erro_s = --janela + --ciclo (o limite superior do
  atraso). Para o erro cair a segundos, use a hora de emissão do log serial do nó de borda.

Só usa a biblioteca padrão. Exemplo:
  python3 integracao/importar_api.py --api http://localhost:8000 --email eu@exemplo.com \\
      --sensor 1 --inicio "2026-11-26 14:00:00" --fim "2026-11-26 18:00:00" \\
      --sala 1 --janela 15 --ciclo 30 dados/campanha2_26-11-26
  (a senha vem de TERMOLOG_SENHA ou é pedida no terminal)
"""

import argparse
import csv
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime

CABECALHO = ["t_chegada", "chegada", "topico", "retido", "payload"]
EVENTO_DA_ACAO = {"desligar": "ac_desligado", "ligar": "ac_ligado", "ajustar": "ac_ajustado"}
TAMANHO_PAGINA = 1000  # o máximo que GET /sensores/{id}/leituras aceita


# ----------------------------------------------------------------- conversão (sem rede)
def epoch(data_hora):
    """ISO 8601 da API ('...Z' ou com fuso) -> segundos desde 1970."""
    texto = data_hora.replace("Z", "+00:00")
    d = datetime.fromisoformat(texto)
    if d.tzinfo is None:
        raise ValueError(f"data sem fuso: {data_hora}")
    return d.timestamp()


def instante_local(texto):
    """'AAAA-MM-DD HH:MM:SS' na hora local do computador -> ISO 8601 com fuso, para a API."""
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").astimezone().isoformat()


def hora_local(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")


def linhas_de_telemetria(sensor_id, itens):
    """Itens da API (temperatura, umidade, data_hora) -> linhas do CSV do gravador."""
    linhas = []
    ordenados = sorted(itens, key=lambda i: epoch(i["data_hora"]))
    for seq, item in enumerate(ordenados, start=1):
        ts = epoch(item["data_hora"])
        payload = {"id": f"s{sensor_id}", "seq": seq, "ts": round(ts, 3),
                   "temp_c": item["temperatura"], "umid_pct": item["umidade"], "origem": "api"}
        linhas.append([f"{ts:.3f}", hora_local(ts), f"termolog/s{sensor_id}/telemetria", 0,
                       json.dumps(payload, separators=(",", ":"))])
    return linhas


def linhas_de_eventos(comandos, erro_s, inicio=None, fim=None):
    """Comandos de climatização entregues -> linhas de evento. inicio/fim em epoch."""
    linhas = []
    for c in sorted(comandos, key=lambda c: epoch(c["criado_em"])):
        if c.get("situacao") != "entregue" or c.get("acao") not in EVENTO_DA_ACAO:
            continue
        ts = epoch(c["criado_em"])
        if (inicio is not None and ts < inicio) or (fim is not None and ts > fim):
            continue
        obs = f"comando {c['id']} pelo painel; ts = criado_em, emissao ate {erro_s:g} s depois"
        if c["acao"] == "ajustar":
            obs += f"; ajuste para {c.get('temperatura_c')} C"
        payload = {"evento": EVENTO_DA_ACAO[c["acao"]], "ts": round(ts, 3), "erro_s": erro_s,
                   "obs": obs}
        linhas.append([f"{ts:.3f}", hora_local(ts), f"termolog/s{c['sensor_id']}/eventos", 0,
                       json.dumps(payload, separators=(",", ":"), ensure_ascii=False)])
    return linhas


def gravar(caminho, linhas):
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CABECALHO)
        w.writerows(sorted(linhas, key=lambda l: float(l[0])))


# ----------------------------------------------------------------- API
def pedir(url, token=None, corpo=None):
    dados = None if corpo is None else json.dumps(corpo).encode()
    req = urllib.request.Request(url, data=dados, method="POST" if dados else "GET")
    req.add_header("Accept", "application/json")
    if dados:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"ERRO: {req.method} {url} -> HTTP {e.code}: {e.read().decode()[:200]}")
    except urllib.error.URLError as e:
        raise SystemExit(f"ERRO: sem resposta de {url}: {e.reason}")


def entrar(api, email, senha):
    return pedir(f"{api}/auth/login", corpo={"email": email, "senha": senha})["token"]


def leituras_do_sensor(api, token, sensor_id, inicio, fim):
    itens, pagina = [], 1
    while True:
        q = {"pagina": pagina, "tamanho": TAMANHO_PAGINA}
        if inicio:
            q["inicio"] = inicio
        if fim:
            q["fim"] = fim
        r = pedir(f"{api}/sensores/{sensor_id}/leituras?{urllib.parse.urlencode(q)}", token)
        itens += r["itens"]
        if not r["itens"] or len(itens) >= r["total"]:
            return itens
        pagina += 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("pasta", help="pasta da campanha (grava PASTA/mensagens_api.csv)")
    p.add_argument("--api", required=True, help="URL base da API, sem barra no fim")
    p.add_argument("--email", required=True, help="usuário do painel")
    p.add_argument("--sensor", type=int, action="append", required=True,
                   help="ID do sensor no backend (repita para vários)")
    p.add_argument("--inicio", help="AAAA-MM-DD HH:MM:SS, hora local")
    p.add_argument("--fim", help="AAAA-MM-DD HH:MM:SS, hora local")
    p.add_argument("--sala", type=int, help="também exporta os comandos de climatização da sala")
    p.add_argument("--janela", type=float, default=60, help="JANELA_ENVIO_S do nó de borda (s)")
    p.add_argument("--ciclo", type=float, default=30, help="CICLO_ENVIO_S do nó central (s)")
    a = p.parse_args(argv)

    api = a.api.rstrip("/")
    senha = os.environ.get("TERMOLOG_SENHA") or getpass.getpass(f"senha de {a.email}: ")
    token = entrar(api, a.email, senha)
    inicio = instante_local(a.inicio) if a.inicio else None
    fim = instante_local(a.fim) if a.fim else None

    linhas = []
    for sensor in a.sensor:
        itens = leituras_do_sensor(api, token, sensor, inicio, fim)
        print(f"sensor {sensor}: {len(itens)} leituras")
        linhas += linhas_de_telemetria(sensor, itens)
    if a.sala is not None:
        comandos = pedir(f"{api}/salas/{a.sala}/climatizacao", token)
        ev = linhas_de_eventos(comandos, a.janela + a.ciclo,
                               epoch(inicio) if inicio else None, epoch(fim) if fim else None)
        print(f"sala {a.sala}: {len(ev)} eventos (comandos entregues), erro_s = {a.janela + a.ciclo:g}")
        linhas += ev

    os.makedirs(a.pasta, exist_ok=True)
    destino = os.path.join(a.pasta, "mensagens_api.csv")
    gravar(destino, linhas)
    print(f"gravado: {destino} ({len(linhas)} linhas)")


if __name__ == "__main__":
    sys.exit(main())
