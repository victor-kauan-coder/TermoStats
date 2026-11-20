# -*- coding: utf-8 -*-
"""
limpar.py - CT-18 e CT-19: abrir o mensagens.csv e limpar, contando cada descarte

    python limpar.py ../dados/campanha_24-10-26
    python limpar.py PASTA --inicio "2026-10-24 16:01:41"       (corta o que veio antes do inicio oficial)

Entrada : PASTA/mensagens*.csv  (varios arquivos = varios gravadores; a duplicata sai por (id, ts))
Saida   : PASTA/saida/leituras.csv   so leituras com temp_c e umid_pct, ordenadas por ts
          PASTA/saida/descartes.csv  uma linha por mensagem descartada, com o motivo

Motivos, nesta ordem de teste (cada mensagem recebe o PRIMEIRO que se aplicar):
  ts_nulo             o no ainda nao tinha hora; sem ts nao ha como sincronizar
  duplicada           mesmo (id, ts) ja visto (ou mesmo (id, boot, seq), se o no mandar boot).
                      NUNCA por seq sozinho: o seq recomeca em 1 a cada reinicio
  sem_grandezas       o DHT22 falhou: so id, seq, ts, rssi_dbm. Marcada, nunca interpolada
  fora_da_faixa       temperatura/umidade fora da faixa fisica do sensor
  fora_da_campanha    antes de --inicio ou depois de --fim
Mensagens de payload ilegivel nao entram em nada: aparecem no CT-18 (devem ser 0).
"""
import argparse, csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

p = argparse.ArgumentParser()
p.add_argument("campanha", help="pasta com mensagens*.csv (ou o proprio mensagens.csv)")
p.add_argument("--inicio", help="descarta leituras com ts anterior (AAAA-MM-DD HH:MM:SS ou epoch)")
p.add_argument("--fim", help="descarta leituras com ts posterior")
a = p.parse_args()

pasta, arquivos = lib.pasta_da_campanha(a.campanha)
saida = lib.pasta_saida(pasta)
ini = lib.instante(a.inicio) if a.inicio else None
fim = lib.instante(a.fim) if a.fim else None
m = lib.ler_mensagens(arquivos)

# ---- CT-18: o que ha no arquivo
print(f"# CT-18 · {', '.join(os.path.basename(x) for x in arquivos)}")
print(f"linhas de dados          {m['linhas']}")
print(f"  telemetria (legivel)   {len(m['telemetria'])}")
print(f"  status                 {len(m['status'])}")
print(f"  eventos                {len(m['eventos'])}")
print(f"  outros topicos         {m['outros']}")
print(f"  payload ILEGIVEL       {len(m['ilegiveis'])}   (criterio: 0)")
for arq, ln, tipo, motivo, bruto in m["ilegiveis"][:5]:
    print(f"    {arq}:{ln} [{tipo}] {motivo} {bruto[:60]}")
if len(m["telemetria"]) + len(m["status"]) + len(m["eventos"]) + m["outros"] + len(m["ilegiveis"]) != m["linhas"]:
    raise SystemExit("ERRO: as categorias nao somam o total de linhas")

# ---- CT-19: limpeza
descartes, validas = [], []
vistos_ts, vistos_boot = set(), set()
for r in sorted(m["telemetria"], key=lambda r: r["t_chegada"]):      # ordem de chegada: a 1a copia fica
    motivo = None
    chave_boot = (r["id"], r["boot"], r["seq"]) if r["boot"] is not None else None
    if r["ts"] is None:
        motivo = "ts_nulo"
    elif (r["id"], r["ts"]) in vistos_ts or (chave_boot and chave_boot in vistos_boot):
        motivo = "duplicada"
    elif r["temp"] is None or r["umid"] is None:
        motivo = "sem_grandezas"
    elif not (lib.FAIXA_TEMP[0] <= r["temp"] <= lib.FAIXA_TEMP[1] and lib.FAIXA_UMID[0] <= r["umid"] <= lib.FAIXA_UMID[1]):
        motivo = "fora_da_faixa"
    elif (ini is not None and r["ts"] < ini) or (fim is not None and r["ts"] > fim):
        motivo = "fora_da_campanha"
    if r["ts"] is not None:
        vistos_ts.add((r["id"], r["ts"]))
        if chave_boot:
            vistos_boot.add(chave_boot)
    (descartes if motivo else validas).append((motivo, r))

with open(os.path.join(saida, "leituras.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["id", "boot", "seq", "ts", "temp_c", "umid_pct", "rssi_dbm"])
    for _, r in sorted(validas, key=lambda x: (x[1]["ts"], x[1]["seq"])):
        w.writerow([r["id"], "" if r["boot"] is None else r["boot"], r["seq"], f"{r['ts']:.0f}",
                    r["temp"], r["umid"], "" if r["rssi"] is None else r["rssi"]])
with open(os.path.join(saida, "descartes.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["arquivo", "linha", "motivo", "id", "seq", "ts", "rssi_dbm", "payload"])
    for motivo, r in descartes:
        w.writerow([r["arquivo"], r["linha"], motivo, r["id"], r["seq"],
                    "" if r["ts"] is None else f"{r['ts']:.0f}", "" if r["rssi"] is None else r["rssi"], r["payload"]])

print(f"\n# CT-19 · limpeza (cada descarte contado e com motivo)")
print(f"telemetria legivel       {len(m['telemetria'])}")
por = {}
for motivo, _ in descartes:
    por[motivo] = por.get(motivo, 0) + 1
for motivo in ("ts_nulo", "duplicada", "sem_grandezas", "fora_da_faixa", "fora_da_campanha"):
    print(f"  - {motivo:<18} {por.get(motivo, 0)}")
print(f"leituras com grandezas   {len(validas)}   <- saida/leituras.csv")
assert len(validas) + len(descartes) == len(m["telemetria"])

# ---- informativo: residuo antes do primeiro reinicio (o seq cai para <= 2) ou boot que muda
ordem = sorted(m["telemetria"], key=lambda r: r["t_chegada"])
for i in range(1, len(ordem)):
    a_, b_ = ordem[i - 1], ordem[i]
    reiniciou = (a_["boot"] != b_["boot"]) if (a_["boot"] is not None and b_["boot"] is not None) \
        else (b_["seq"] < a_["seq"] and b_["seq"] <= 2)
    if reiniciou:
        print(f"\ninfo: 1o reinicio na mensagem {i + 1}; antes dele ha {i} mensagem(ns) "
              f"(seq {ordem[0]['seq']}{'...' if i > 1 else ''}, ts {lib.hora(ordem[0]['ts']) if ordem[0]['ts'] else '?'}).")
        if i <= 5:
            print("      Poucas mensagens antes do reinicio costumam ser residuo de teste anterior: "
                  "use --inicio se nao fizerem parte da campanha.")
        break
