# -*- coding: utf-8 -*-
"""
grafico_eventos.py - temperatura real, previsao dos modelos e eventos anotados, no mesmo eixo

    python previsao/grafico_eventos.py dados/coleta_ap3
    python previsao/grafico_eventos.py dados/coleta_ap3 --modelos chronos-bolt-tiny,persistencia \\
        --inicio "2026-12-01 08:00" --fim "2026-12-01 20:00" -o janela.png

Entrada (PASTA = pasta da campanha):
  PASTA/saida/leituras.csv              pipeline/limpar.py      (a serie real)
  PASTA/saida/previsao/previsoes.csv    previsao/avaliar.py     (ou --previsoes)
  PASTA/eventos_manual.csv              gravador/evento.py --pasta PASTA
  PASTA/mensagens*.csv                  eventos do ar-condicionado vindos do importar_api.py

Painel de cima: temperatura real (cortada nas lacunas, nada interpolado), previsao p50 de cada
modelo no instante do ALVO e a faixa p10-p90 do primeiro modelo da lista.
Painel de baixo: |erro| = |real - p50| no instante do alvo. Num evento que mexe na sala, o erro
sobe por alguns passos ate o modelo "alcancar" a mudanca: e isso que o grafico mostra.
Eventos: linhas verticais tracejadas nos dois paineis, com o nome em cima.
"""
import argparse, csv, os, sys
from collections import defaultdict
from datetime import datetime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
import lib  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("pasta", help="pasta da campanha")
p.add_argument("--previsoes", help="padrao: PASTA/saida/previsao/previsoes.csv")
p.add_argument("--modelos", help="lista separada por virgula (padrao: todos do previsoes.csv)")
p.add_argument("--conjunto", help="so as previsoes deste conjunto (validacao/teste)")
p.add_argument("--sensor", help="id do sensor, se o leituras.csv tiver mais de um")
p.add_argument("--inicio", help="AAAA-MM-DD HH:MM[:SS] ou epoch")
p.add_argument("--fim", help="AAAA-MM-DD HH:MM[:SS] ou epoch")
p.add_argument("-o", "--saida", help="padrao: PASTA/saida/previsao/eventos.png")
a = p.parse_args()

ini = lib.instante(a.inicio) if a.inicio else float("-inf")
fim = lib.instante(a.fim) if a.fim else float("inf")
dentro = lambda t: ini <= t <= fim
quando = lambda t: datetime.fromtimestamp(t)

# --- serie real
leituras = os.path.join(a.pasta, "saida", "leituras.csv")
if not os.path.exists(leituras):
    raise SystemExit(f"falta {leituras}: rode pipeline/limpar.py {a.pasta}")
real = []
with open(leituras, newline="", encoding="utf-8") as f:
    for ln in csv.DictReader(f):
        if a.sensor and ln["id"] != a.sensor:
            continue
        t = float(ln["ts"])
        if dentro(t):
            real.append((t, float(ln["temp_c"])))
real.sort()
if not real:
    raise SystemExit("nenhuma leitura no intervalo")
intervalos = sorted(t1 - t0 for (t0, _), (t1, _) in zip(real, real[1:]))
passo = intervalos[len(intervalos) // 2] if intervalos else 60.0

# --- previsoes
caminho_prev = a.previsoes or os.path.join(a.pasta, "saida", "previsao", "previsoes.csv")
prev = defaultdict(list)                       # modelo -> [(ts_alvo, p10, p50, p90, erro)]
if os.path.exists(caminho_prev):
    with open(caminho_prev, newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            if a.conjunto and ln["conjunto"] != a.conjunto:
                continue
            t = float(ln["ts_alvo"])
            if dentro(t):
                prev[ln["modelo"]].append((t, float(ln["p10"]), float(ln["p50"]),
                                           float(ln["p90"]), float(ln["erro"])))
else:
    print(f"aviso: sem {caminho_prev} (rode previsao/avaliar.py); so a serie real e os eventos")
modelos = a.modelos.split(",") if a.modelos else sorted(prev)
faltam = [m for m in modelos if m not in prev]
if faltam:
    print(f"aviso: sem previsoes de {', '.join(faltam)} no intervalo")
modelos = [m for m in modelos if m in prev]

# --- eventos: os anotados (eventos_manual.csv) e os do ar-condicionado (mensagens*.csv)
eventos_msg = []
try:
    _, arquivos = lib.pasta_da_campanha(a.pasta)
    eventos_msg = lib.ler_mensagens(arquivos)["eventos"]
except SystemExit:
    pass                                       # sem mensagens*.csv: so os eventos manuais
eventos = [e for e in lib.carregar_eventos(a.pasta, eventos_msg) if dentro(e["ts"])]


def cortar(pontos, limite):
    """quebra a serie onde o intervalo passa de limite s (lacuna fica visivel)"""
    tre, atual = [], []
    for pt in pontos:
        if atual and pt[0] - atual[-1][0] > limite:
            tre.append(atual); atual = []
        atual.append(pt)
    if atual:
        tre.append(atual)
    return tre


fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 7), sharex=True,
                               gridspec_kw={"height_ratios": [3, 1.3]})
for i, tre in enumerate(cortar(real, 1.5 * passo)):
    ax1.plot([quando(t) for t, _ in tre], [v for _, v in tre], color="black", lw=1.4,
             label="real" if i == 0 else None, zorder=3)

cores = plt.rcParams["axes.prop_cycle"].by_key()["color"]
for k, m in enumerate(modelos):
    pts = sorted(prev[m])
    cor = cores[k % len(cores)]
    for i, tre in enumerate(cortar(pts, 1.5 * passo)):
        x = [quando(q[0]) for q in tre]
        ax1.plot(x, [q[2] for q in tre], color=cor, lw=1, label=f"{m} (p50)" if i == 0 else None)
        if k == 0:
            ax1.fill_between(x, [q[1] for q in tre], [q[3] for q in tre], color=cor, alpha=0.15,
                             lw=0, label=f"{m} p10-p90" if i == 0 else None)
        ax2.plot(x, [abs(q[4]) for q in tre], color=cor, lw=1, label=m if i == 0 else None)

topo = ax1.get_ylim()[1]
for e in eventos:
    x = quando(e["ts"])
    for ax in (ax1, ax2):
        ax.axvline(x, color="tab:red", ls="--", lw=0.9, alpha=0.8)
        if e.get("erro_s"):                    # incerteza do instante anotado
            ax.axvspan(quando(e["ts"] - e["erro_s"]), x, color="tab:red", alpha=0.08, lw=0)
    ax1.text(x, topo, f" {e['evento']}", rotation=90, va="top", ha="left", fontsize=8,
             color="tab:red")

ax1.set_ylabel("temperatura (°C)")
ax1.legend(loc="upper left", fontsize=8)
ax1.grid(alpha=0.3)
ax2.set_ylabel("|erro| (°C)")
ax2.grid(alpha=0.3)
if modelos:
    ax2.legend(loc="upper left", fontsize=8)
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))
fig.autofmt_xdate()
ax1.set_title(f"{os.path.basename(os.path.abspath(a.pasta))}: {len(real)} leituras, "
              f"{len(eventos)} eventos, passo ~{passo:.0f} s")
fig.tight_layout()

saida = a.saida or os.path.join(a.pasta, "saida", "previsao", "eventos.png")
os.makedirs(os.path.dirname(os.path.abspath(saida)), exist_ok=True)
fig.savefig(saida, dpi=130)
print(f"{len(real)} leituras, {len(modelos)} modelos, {len(eventos)} eventos -> {saida}")
