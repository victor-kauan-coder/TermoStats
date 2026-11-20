# -*- coding: utf-8 -*-
"""
qualidade.py - as leituras chegaram todas?
Laboratorio 03 · 30/09/2026 · Topicos em Sistemas Computacionais I (IoT/AIoT) · UFPI 2026.2

Le dados/mensagens.csv (do gravador) e, para cada no, conta pelo campo seq:
quantas leituras chegaram, quantas faltam (o seq pulou), quantas vieram repetidas,
e quanto tempo levaram do sensor ao gravador (chegada - ts). Mostra tambem a
sequencia de estados (online / offline) de cada no.

AP3: uma mensagem de telemetria pode chegar SEM temperatura/umidade (o DHT22 falhou e o no
so mandou id, seq, ts e rssi_dbm). Ela prova que o no estava vivo, mas NAO e leitura util:
"completude" conta mensagens; "completude util" conta so as que tem temp_c e umid_pct.
O RSSI so existe nessas mensagens, entao a estatistica dele e de uma amostra viesada
(mostrada a parte, com o n). ts nulo aparece sempre, mesmo quando e zero. Se as mensagens
trouxerem "boot", o reinicio e detectado pela mudanca do boot, e nao pelo seq voltar a 1.

COMPLETUDE: as leituras esperadas saem de uma conta, nao do arquivo:
(fim - inicio) / periodo + 1. Com --de e --ate, a janela e a que voce deu
(o no deveria estar publicando nela inteira); sem eles, vai da primeira a
ultima leitura. O seq nao basta: se o no nao mede enquanto esta fora, o seq
nao pula, e so a conta pelo tempo mostra o buraco (as LACUNAS).

    python qualidade.py
    python qualidade.py --de 10:40 --ate 10:50
    python qualidade.py --periodo 2          (se a config mudou o periodo_s)
"""
import argparse, csv, json, os, statistics
from collections import defaultdict
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
p = argparse.ArgumentParser()
p.add_argument("csv", nargs="?", default=os.path.join(AQUI, "dados", "mensagens.csv"))
p.add_argument("--de", help="inicio da janela, HH:MM")
p.add_argument("--ate", help="fim da janela, HH:MM")
p.add_argument("--periodo", type=float, default=5, help="periodo_s do no, em s (padrao 5)")
a = p.parse_args()


def hora(t):
    return datetime.fromtimestamp(t).strftime("%H:%M:%S")


def no_dia(t, hhmm, seg):                 # "HH:MM" no dia da leitura t -> epoch
    h, m = map(int, hhmm.split(":"))
    return datetime.fromtimestamp(t).replace(hour=h, minute=m, second=seg, microsecond=0).timestamp()


def dentro(chegada):                      # compara "HH:MM:SS" com "HH:MM" como texto
    return (not a.de or chegada >= a.de) and (not a.ate or chegada[:len(a.ate)] <= a.ate)


if not os.path.exists(a.csv):
    raise SystemExit(f"Ainda nao ha dados em {a.csv}\n"
                     "Rode primeiro o gravador (ele cria esse arquivo) e espere chegar alguma mensagem:\n"
                     "  python gravador.py --host ENDERECO_DO_BROKER --usuario eqNN")

leituras = defaultdict(list)              # id -> [(seq, ts, t_chegada, util, rssi, boot)]
estados = defaultdict(list)               # no -> [(t_chegada, estado)]
with open(a.csv, newline="", encoding="utf-8") as f:
    for ln in csv.DictReader(f):
        if not dentro(ln["chegada"]):
            continue
        t, partes = float(ln["t_chegada"]), ln["topico"].split("/")
        if partes[-1] == "status":
            estados[f"{partes[1]}-{partes[2]}"].append((t, ln["payload"]))
        elif partes[-1] == "telemetria":
            try:
                d = json.loads(ln["payload"])
                util = d.get("temp_c") is not None and d.get("umid_pct") is not None
                leituras[d["id"]].append((int(d["seq"]), d.get("ts"), t, util, d.get("rssi_dbm"), d.get("boot")))
            except (ValueError, KeyError, TypeError):
                print(f"mensagem que nao segue o contrato: {ln['payload'][:60]}")

for no in sorted(set(leituras) | set(estados)):
    print(f"\n=== {no}")
    lista = leituras.get(no, [])
    if lista:
        seqs = [x[0] for x in lista]
        boots = [x[5] for x in lista]
        # reinicio: boot diferente (se o no manda boot); senao, o seq volta a 1 (ou 2)
        trechos, atual = [], [seqs[0]]
        for i in range(1, len(seqs)):
            reiniciou = (boots[i] != boots[i - 1]) if all(b is not None for b in boots) \
                else (seqs[i] < atual[-1] and seqs[i] <= 2)
            if reiniciou:
                trechos.append(atual); atual = [seqs[i]]
            else:
                atual.append(seqs[i])
        trechos.append(atual)
        faltam = sum(max(tr) - min(tr) + 1 - len(set(tr)) for tr in trechos)
        repetidas = sum(len(tr) - len(set(tr)) for tr in trechos)
        atrasos = [tc - ts for _, ts, tc, _, _, _ in lista if ts]
        sem_hora = sum(1 for x in lista if not x[1])
        com_grand = sum(1 for x in lista if x[3])
        sem_grand = len(lista) - com_grand
        print(f"  mensagens recebidas {len(lista)}   (seq {seqs[0]} a {seqs[-1]})")
        print(f"    com grandezas     {com_grand}   (temp_c e umid_pct: leitura util)")
        print(f"    sem grandezas     {sem_grand}   (o sensor falhou; so id, seq, ts, rssi_dbm)")
        print(f"  faltam (seq pulou)  {faltam}")
        print(f"  repetidas           {repetidas}")
        print(f"  sem hora (ts null)  {sem_hora}" + ("   (o relogio do no ainda nao tinha acertado)" if sem_hora else ""))
        if len(trechos) > 1:
            print(f"  reinicios do no     {len(trechos) - 1}   (" +
                  ("o boot mudou" if all(b is not None for b in boots) else "o seq voltou a 1") + ")")
            print("    mensagens por trecho  " + " | ".join(str(len(tr)) for tr in trechos) +
                  "   (um trecho de 1 a 5 no comeco costuma ser residuo de teste anterior)")
        if atrasos:
            print(f"  atraso chegada-ts   mediana {statistics.median(atrasos):.0f} s · maximo {max(atrasos):.0f} s")
        rssis = [x[4] for x in lista if x[4] is not None]
        if rssis:
            so_falha = all(not x[3] for x in lista if x[4] is not None)
            print(f"  rssi_dbm            n={len(rssis)} de {len(lista)} mensagens · min {min(rssis)} · "
                  f"mediana {statistics.median(rssis):.0f} · max {max(rssis)}"
                  + ("   AMOSTRA VIESADA: so veio nas mensagens sem grandezas" if so_falha else ""))
        else:
            print("  rssi_dbm            nenhum (o no nao publicou rssi)")

        # hora da MEDICAO (ts); sem ts, a da chegada
        medidas = sorted(x[1] or x[2] for x in lista)
        ini = no_dia(medidas[0], a.de, 0) if a.de else medidas[0]
        fim = no_dia(medidas[-1], a.ate, 59) if a.ate else medidas[-1]
        esperadas = int((fim - ini) // a.periodo) + 1
        unicas = len(lista) - repetidas
        print(f"  esperadas           {esperadas}   ({hora(ini)} a {hora(fim)}, {(fim - ini) / 60:.1f} min / {a.periodo:g} s)")
        print(f"  completude          {100 * unicas / esperadas:.1f}%   ({unicas} mensagens unicas de {esperadas})")
        uteis = min(com_grand, unicas)                          # util = com grandezas
        print(f"  completude util     {100 * uteis / esperadas:.1f}%   ({uteis} leituras com grandezas de {esperadas})")

        # lacunas: intervalo entre medicoes maior que 1,5 periodo
        bordas = [ini] + medidas + [fim]
        lacunas = [(t0, t1) for t0, t1 in zip(bordas, bordas[1:]) if t1 - t0 > 1.5 * a.periodo]
        if lacunas:
            total = sum(t1 - t0 for t0, t1 in lacunas)
            print(f"  lacunas             {len(lacunas)}   (somam {total:.0f} s)")
            for t0, t1 in sorted(lacunas, key=lambda l: l[0] - l[1])[:10]:
                print(f"    {hora(t0)} a {hora(t1)}   {t1 - t0:5.0f} s   ~{round((t1 - t0) / a.periodo) - 1} leituras")
    trans = []
    for t, e in estados.get(no, []):
        if not trans or trans[-1][1] != e:
            trans.append((t, e))
    if trans:
        print("  status              " + "  >  ".join(f"{e or '(vazio)'} {hora(t)}" for t, e in trans))
