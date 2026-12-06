# -*- coding: utf-8 -*-
"""
resumo_coleta.py - numeros de uma coleta da AP3 a partir dos logs seriais e da serie limpa

Le a pasta de uma coleta (ex.: dados/coleta_ap3) com:
    logs/borda.txt     log do no de borda (linhas [C] por janela e [E] por evento)
    logs/central.txt   log do no central (linhas [R] por pacote e as linhas de lote da API)
    saida/leituras.csv serie limpa pelo pipeline/limpar.py

    python pipeline/resumo_coleta.py dados/coleta_ap3
    python pipeline/resumo_coleta.py dados/coleta_ap3 --periodo 60 --pico 0.3

O que sai (tudo medido; nada e interpolado):
- no de borda: janelas, reinicios (boot), amostras validas por rajada, tempo acordado,
  tentativas de envio, acks perdidos, intervalo entre janelas pela hora do PC, e a
  dispersao das 5 amostras brutas de cada rajada (picos em relacao a mediana);
- no central: pacotes, repetidos (reenvio descartado), RSSI e SNR do LoRa, lotes enviados
  a API (aceitas/rejeitadas) e o maior lote (fila na flash esvaziada de uma vez);
- serie: leituras, janela, passo mediano, lacunas e completude.

O log serial pode ter buracos (computador suspenso): a contagem de referencia e a da serie
(leituras.csv), que vem da API. Bytes nulos e lixo de boot no log sao ignorados.
So biblioteca padrao.
"""
import argparse
import csv
import re
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path

PAR = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s]+)")
HORA_PC = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) > ")
LOTE = re.compile(r"aceitas: (\d+) \| rejeitadas: (\d+)")
LOTE_N = re.compile(r"Lote \d+ \([0-9a-f-]+, (\d+) leituras\): confirmado")


def percentil(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def linhas(caminho, marca):
    """Devolve (hora_pc, dict) de cada linha com a marca, ignorando bytes nulos."""
    saida = []
    with open(caminho, "rb") as f:
        for bruto in f:
            ln = bruto.replace(b"\x00", b"").decode("utf-8", errors="replace").rstrip()
            if marca not in ln:
                continue
            m = HORA_PC.match(ln)
            hora = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S.%f") if m else None
            saida.append((hora, dict(PAR.findall(ln[ln.index(marca):]))))
    return saida


def fmt(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def resumo_borda(caminho, periodo, pico):
    c = linhas(caminho, "[C]")
    e = linhas(caminho, "[E]")
    print(f"## No de borda ({caminho})")
    print(f"janelas [C]: {len(c)}")
    boots = sorted({d.get("boot") for _, d in c})
    print(f"valores de boot: {boots}")
    print(f"amostras validas por rajada: {dict(sorted(Counter(d.get('validas') for _, d in c).items()))}")
    acordado = [float(d["acordado_ms"]) / 1000 for _, d in c if "acordado_ms" in d]
    print(f"tempo acordado (s): min {fmt(min(acordado), 2)} | mediana {fmt(statistics.median(acordado), 2)}"
          f" | p95 {fmt(percentil(acordado, 0.95), 2)} | max {fmt(max(acordado), 2)}"
          f" | fracao acordada a {periodo} s: {fmt(100 * statistics.median(acordado) / periodo)} %")
    print(f"tentativas de envio: {dict(sorted(Counter(d.get('tentativas') for _, d in c).items()))}")
    print(f"ack=0 (leitura perdida no radio depois das tentativas): {sum(d.get('ack') == '0' for _, d in c)}")
    eventos = Counter(d.get("evento") for _, d in e)
    print(f"eventos [E]: {dict(eventos)}")

    # intervalo entre janelas consecutivas pela hora do PC (so pares sem buraco no log)
    horas = [h for h, _ in c if h]
    inter = [(b - a).total_seconds() for a, b in zip(horas, horas[1:])]
    dentro = [x for x in inter if abs(x - periodo) <= 0.1 * periodo]
    fora = [x for x in inter if abs(x - periodo) > 0.1 * periodo]
    print(f"intervalos entre janelas: {len(inter)} | dentro de {periodo} s +- 10 %: {len(dentro)}"
          f" | mediana {fmt(statistics.median(dentro), 2)} s | fora: {len(fora)}"
          f" (maiores: {[round(x) for x in sorted(fora)[-5:]]})")

    # dispersao das amostras brutas da rajada (CT-RNF05)
    amplitudes, desvios, picos = [], [], 0
    for _, d in c:
        if "amostras_t" not in d:
            continue
        vals = [float(v) for v in d["amostras_t"].split(";") if v.lower() != "nan"]
        if len(vals) < 3:
            continue
        med = statistics.median(vals)
        amplitudes.append(round(max(vals) - min(vals), 1))
        dv = max(abs(v - med) for v in vals)
        desvios.append(dv)
        if dv > pico + 1e-9:
            picos += 1
    print(f"rajadas com amostras: {len(amplitudes)} | amplitude (max-min) das 5 amostras em C:"
          f" {dict(sorted(Counter(amplitudes).items()))}")
    print(f"rajadas com alguma amostra a mais de {fmt(pico)} C da mediana: {picos}"
          f" | maior desvio: {fmt(max(desvios), 1)} C")
    print()
    return len(c)


def resumo_central(caminho):
    r = linhas(caminho, "[R]")
    print(f"## No central ({caminho})")
    print(f"pacotes [R]: {len(r)} | guardados: {sum(d.get('guardada') == '1' for _, d in r)}"
          f" | repetidos (descartados): {sum(d.get('repetida') == '1' for _, d in r)}"
          f" | sem hora: {sum(d.get('sem_hora') == '1' for _, d in r)}")
    rssi = [float(d["rssi"]) for _, d in r]
    snr = [float(d["snr"]) for _, d in r]
    print(f"RSSI (dBm): min {fmt(min(rssi), 0)} | p10 {fmt(percentil(rssi, 0.10), 0)}"
          f" | mediana {fmt(statistics.median(rssi), 0)} | max {fmt(max(rssi), 0)}")
    print(f"SNR (dB): min {fmt(min(snr))} | p10 {fmt(percentil(snr, 0.10))}"
          f" | mediana {fmt(statistics.median(snr))} | max {fmt(max(snr))}")

    aceitas = rejeitadas = lotes = 0
    tamanhos = []
    with open(caminho, "rb") as f:
        for bruto in f:
            ln = bruto.replace(b"\x00", b"").decode("utf-8", errors="replace")
            m = LOTE.search(ln)
            if m:
                aceitas += int(m.group(1))
                rejeitadas += int(m.group(2))
            m = LOTE_N.search(ln)
            if m:
                lotes += 1
                tamanhos.append(int(m.group(1)))
    print(f"lotes confirmados pela API: {lotes} | leituras aceitas: {aceitas} | rejeitadas: {rejeitadas}"
          f" | maiores lotes: {sorted(tamanhos)[-8:]}")
    print()


def resumo_serie(caminho, periodo):
    with open(caminho, newline="", encoding="utf-8") as f:
        ts = sorted(float(lin["ts"]) for lin in csv.DictReader(f) if lin.get("temp_c"))
    inter = [b - a for a, b in zip(ts, ts[1:])]
    lacunas = [x for x in inter if x > 1.5 * periodo]
    esperadas = round((ts[-1] - ts[0]) / periodo) + 1
    ini = datetime.fromtimestamp(ts[0]).strftime("%d/%m %H:%M")
    fim = datetime.fromtimestamp(ts[-1]).strftime("%d/%m %H:%M")
    print(f"## Serie ({caminho})")
    print(f"leituras: {len(ts)} | de {ini} a {fim} ({fmt((ts[-1] - ts[0]) / 3600)} h)"
          f" | passo mediano {fmt(statistics.median(inter), 1)} s")
    print(f"esperadas a {periodo} s: {esperadas} | completude {fmt(100 * len(ts) / esperadas)} %"
          f" | lacunas > {fmt(1.5 * periodo, 0)} s: {len(lacunas)}"
          f" | maior intervalo {fmt(max(inter), 0)} s")
    print()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--periodo", type=float, default=60.0, help="janela de envio em s (padrao 60)")
    ap.add_argument("--pico", type=float, default=0.3, help="desvio da mediana que conta como pico (C)")
    a = ap.parse_args()
    resumo_borda(a.pasta / "logs" / "borda.txt", a.periodo, a.pico)
    resumo_central(a.pasta / "logs" / "central.txt")
    resumo_serie(a.pasta / "saida" / "leituras.csv", a.periodo)


if __name__ == "__main__":
    main()
