"""Gera as figuras da AP3 em PDF: arquitetura, detecção de mudança brusca e previsão.

Rodar da raiz do repositório (precisa do matplotlib):
    python docs/figuras/gera_figuras_ap3.py

Entradas (todas no repositório):
    dados/coleta_ap3*/saida/leituras.csv                      série limpa
    dados/coleta_ap3*/eventos_manual.csv                      eventos anotados
    dados/coleta_ap3*/saida/deteccao_taxa017/alarmes.csv      alarmes da taxa a 0,17 °C/min
    dados/coleta_ap3_2/saida/previsao_chronos_tamanhos/previsoes.csv
A taxa desenhada é a mesma do previsao/detectar.py e do backend (alertas/mudanca.py):
Theil-Sen das leituras dos últimos 15 min, com >= 8 leituras cobrindo 80 % da janela.
"""
import csv
import statistics
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "docs" / "figuras"
COLETAS = [("coleta_ap3", "Coleta 1 (30/11 a 01/12): 3 eventos, com o ciclo do compressor"),
           ("coleta_ap3_2", "Coleta 2 (05/12 a 06/12): 11 eventos, sem o ciclo do compressor")]
LIMIAR = 0.17
JANELA_S = 15 * 60

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9,
                     "axes.spines.top": False, "axes.spines.right": False})
AZUL, LARANJA, CINZA, VERMELHO, VERDE = "#1f5f99", "#c46a1b", "#6b7280", "#b42318", "#2e7d32"


def ler_serie(pasta):
    with open(RAIZ / "dados" / pasta / "saida" / "leituras.csv", newline="", encoding="utf-8") as f:
        pts = sorted((float(r["ts"]), float(r["temp_c"])) for r in csv.DictReader(f) if r["temp_c"])
    return pts


def ler_eventos(pasta):
    ev = []
    with open(RAIZ / "dados" / pasta / "eventos_manual.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if "fim" in r["evento"]:
                continue
            ev.append((datetime.strptime(r["instante"], "%Y-%m-%d %H:%M:%S"), r["evento"]))
    return ev


def ler_alarmes(pasta):
    with open(RAIZ / "dados" / pasta / "saida" / "deteccao_taxa017" / "alarmes.csv",
              newline="", encoding="utf-8") as f:
        return [(datetime.fromtimestamp(float(r["ts"])), r["direcao"]) for r in csv.DictReader(f)
                if r["metodo"] == "taxa"]


def taxa(pts):
    """Taxa de Theil-Sen (°C/min) em cada leitura, só com o passado."""
    out = []
    ini = 0
    for i, (t, _) in enumerate(pts):
        while pts[ini][0] < t - JANELA_S:
            ini += 1
        jan = pts[ini:i + 1]
        if len(jan) < 8 or jan[-1][0] - jan[0][0] < 0.8 * JANELA_S:
            out.append(None)
            continue
        incl = [(y1 - y0) / (x1 - x0) for k, (x0, y0) in enumerate(jan)
                for x1, y1 in jan[k + 1:] if x1 != x0]
        out.append(statistics.median(incl) * 60)
    return out


def marcar_eventos(ax, eventos, rotulo=False):
    for t, nome in eventos:
        cor = AZUL if "ligado" in nome and "des" not in nome or "religado" in nome else VERMELHO
        ax.axvline(t, color=cor, lw=0.8, ls="--", alpha=0.7)
        if rotulo:
            ax.text(t, 1.0, " ligado" if cor == AZUL else " desligado", color=cor, fontsize=6.5,
                    rotation=90, va="top", ha="right", transform=ax.get_xaxis_transform())


def figura_deteccao():
    fig, eixos = plt.subplots(4, 1, figsize=(7.2, 8.6), gridspec_kw={"height_ratios": [2.2, 1, 2.2, 1]})
    for k, (pasta, titulo) in enumerate(COLETAS):
        pts = ler_serie(pasta)
        ts = [datetime.fromtimestamp(t) for t, _ in pts]
        ev, al = ler_eventos(pasta), ler_alarmes(pasta)
        ax, axt = eixos[2 * k], eixos[2 * k + 1]
        ax.plot(ts, [v for _, v in pts], color="black", lw=1.0, label="temperatura medida")
        topo = max(v for _, v in pts) + 0.6
        for t, d in al:
            ax.plot(t, topo, marker="^" if d == "sobe" else "v", color=LARANJA, ms=6, ls="none")
        ax.plot([], [], marker="^", color=LARANJA, ls="none", label="alerta da taxa (sobe / desce)")
        ax.plot([], [], color=VERMELHO, ls="--", lw=0.8, label="ar desligado (anotado)")
        ax.plot([], [], color=AZUL, ls="--", lw=0.8, label="ar ligado (anotado)")
        marcar_eventos(ax, ev)
        ax.set_title(titulo, loc="left")
        ax.set_ylabel("°C")
        ax.set_ylim(min(v for _, v in pts) - 0.8, topo + 0.9)
        ax.grid(alpha=0.25)
        if k == 0:
            ax.legend(loc="upper left", bbox_to_anchor=(0.30, 0.97), fontsize=6.8, ncol=2, frameon=False)
        tx = taxa(pts)
        axt.plot(ts, [x if x is not None else float("nan") for x in tx], color=LARANJA, lw=0.9)
        for s in (LIMIAR, -LIMIAR):
            axt.axhline(s, color=CINZA, lw=0.8, ls=":")
        axt.axhline(0, color=CINZA, lw=0.5)
        marcar_eventos(axt, ev)
        axt.set_ylabel("°C/min")
        axt.grid(alpha=0.25)
        axt.text(0.995, 0.92, "taxa de Theil-Sen (15 min); limiar ±0,17 °C/min", ha="right",
                 va="top", transform=axt.transAxes, fontsize=6.8, color=CINZA)
        for a in (ax, axt):
            a.xaxis.set_major_locator(mdates.HourLocator(interval=2))
            a.xaxis.set_major_formatter(mdates.DateFormatter("%Hh"))
        ax.tick_params(labelbottom=False)
    fig.tight_layout(h_pad=0.6)
    fig.savefig(SAIDA / "deteccao-ap3.pdf")
    plt.close(fig)


def figura_previsao():
    pasta = "coleta_ap3_2"
    pts = ler_serie(pasta)
    prev = {}
    with open(RAIZ / "dados" / pasta / "saida" / "previsao_chronos_tamanhos" / "previsoes.csv",
              newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            prev.setdefault(r["modelo"], []).append(r)
    fig, (ax, axe) = plt.subplots(2, 1, figsize=(7.2, 4.9), gridspec_kw={"height_ratios": [2.3, 1]},
                                  sharex=True)
    ax.plot([datetime.fromtimestamp(t) for t, _ in pts], [v for _, v in pts], color="black", lw=1.1,
            label="temperatura medida")
    tiny = prev["chronos-bolt-tiny"]
    tt = [datetime.fromtimestamp(float(r["ts_alvo"])) for r in tiny]
    ax.fill_between(tt, [float(r["p10"]) for r in tiny], [float(r["p90"]) for r in tiny],
                    color=AZUL, alpha=0.15, lw=0, label="Chronos-Bolt tiny, faixa p10–p90")
    ax.plot(tt, [float(r["p50"]) for r in tiny], color=AZUL, lw=0.9, label="Chronos-Bolt tiny (p50)")
    pers = prev["persistencia"]
    tp = [datetime.fromtimestamp(float(r["ts_alvo"])) for r in pers]
    ax.plot(tp, [float(r["p50"]) for r in pers], color=LARANJA, lw=0.9, ls="--",
            label="persistência (referência)")
    marcar_eventos(ax, ler_eventos(pasta))
    ax.set_ylabel("°C")
    ax.set_title("Previsão de 30 min, desenhada na hora do alvo (coleta 2, contexto de 1 h)", loc="left")
    ax.legend(loc="lower left", fontsize=6.8, ncol=2, frameon=False)
    ax.grid(alpha=0.25)
    for nome, cor, ls in (("chronos-bolt-tiny", AZUL, "-"), ("persistencia", LARANJA, "--")):
        rs = prev[nome]
        axe.plot([datetime.fromtimestamp(float(r["ts_alvo"])) for r in rs],
                 [abs(float(r["erro"])) for r in rs], color=cor, lw=0.8, ls=ls)
    marcar_eventos(axe, ler_eventos(pasta))
    axe.set_ylabel("|erro| (°C)")
    axe.grid(alpha=0.25)
    axe.xaxis.set_major_locator(mdates.HourLocator(interval=1))
    axe.xaxis.set_major_formatter(mdates.DateFormatter("%Hh"))
    axe.set_xlabel("hora (05/12 a 06/12/2026)")
    fig.tight_layout(h_pad=0.4)
    fig.savefig(SAIDA / "previsao-ap3.pdf")
    plt.close(fig)


def caixa(ax, x, y, w, h, titulo, linhas, cor, borda):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.012",
                                fc=cor, ec=borda, lw=1.0))
    ax.text(x + w / 2, y + h - 0.022, titulo, ha="center", va="top", fontsize=9, weight="bold")
    ax.text(x + w / 2, y + h - 0.058, "\n".join(linhas), ha="center", va="top", fontsize=7.4,
            color="#374151", linespacing=1.35)


def seta(ax, a, b, texto="", cor="#4b5563", estilo="-|>", ls="-", dy=0.012):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=estilo, mutation_scale=10, color=cor, lw=1.0, ls=ls))
    if texto:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + dy, texto, ha="center", va="bottom",
                fontsize=7, color=cor)


def figura_arquitetura():
    fig, ax = plt.subplots(figsize=(10.0, 6.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    camadas = [(0.79, "Percepção"), (0.555, "Rede"), (0.285, "Processamento"), (0.02, "Aplicação")]
    alturas = [0.2, 0.2, 0.235, 0.235]
    for (y, nome), h in zip(camadas, alturas):
        ax.add_patch(FancyBboxPatch((0.0, y), 1.0, h, boxstyle="square,pad=0", fc="#f3f4f6",
                                    ec="none"))
        ax.text(0.012, y + h / 2, nome, rotation=90, va="center", ha="center", fontsize=7.5,
                color=CINZA, weight="bold")
    bd, bc = "#dbeafe", "#1f5f99"
    sv, sc = "#fef3c7", "#a16207"
    caixa(ax, 0.04, 0.80, 0.42, 0.18, "Nó de borda (ESP32 + DHT22)",
          ["rajada de 5 amostras a 2,1 s, mediana (≥ 3 válidas)",
           "deep sleep entre janelas · 600 s (60 s no modo de teste)",
           "log [C]/[E] · contador de boot na NVS · LED IR (GPIO17)"], bd, bc)
    caixa(ax, 0.54, 0.80, 0.42, 0.18, "Ar-condicionado da sala",
          ["recebe os comandos de IR do nó de borda",
           "(ligar, desligar, ajustar), enviados pelo painel",
           "a previsão e o detector não o acionam"], "#ffffff", CINZA)
    caixa(ax, 0.04, 0.565, 0.42, 0.18, "Enlace LoRa 915 MHz",
          ["pacote de 12 B: sensor, seq, temperatura, umidade",
           "ack em até 1 s, até 3 tentativas",
           "RSSI e SNR registrados no nó central ([R])"], bd, bc)
    caixa(ax, 0.54, 0.565, 0.42, 0.18, "Nó central (ESP32, na tomada)",
          ["fila na flash (LittleFS), lote com UUID (idempotente)",
           "hora pelo NTP no recebimento · heartbeat de 60 s",
           "HTTPS com certificado verificado e chave do gateway"], bd, bc)
    caixa(ax, 0.04, 0.295, 0.29, 0.215, "API (FastAPI + PostgreSQL)",
          ["recebe os lotes, grava as leituras", "(imutáveis, gatilhos no banco)",
           "regra de faixa da sala → alerta", "Telegram e e-mail"], sv, sc)
    caixa(ax, 0.355, 0.295, 0.29, 0.215, "Detector de mudança brusca",
          ["taxa de Theil-Sen, últimos 15 min", "|taxa| > 0,17 °C/min → alerta",
           "\"subindo\" ou \"caindo\" no painel", "(calibrado por sessão, Cap. 6)"], sv, sc)
    caixa(ax, 0.67, 0.295, 0.29, 0.215, "Previsão de 30 min",
          ["Chronos-Bolt tiny, pré-treinado", "sem treino com dados da sala",
           "quantis p10, p50 e p90", "a cada 60 s, só informativa"], sv, sc)
    caixa(ax, 0.04, 0.03, 0.45, 0.215, "Painel web",
          ["card por sala, gráfico com a previsão e a faixa", "alertas: pendente → reconhecido → encerrado",
           "controle do ar-condicionado por IR", "relatórios em CSV, XLSX e PDF"], "#dcfce7", VERDE)
    caixa(ax, 0.51, 0.03, 0.45, 0.215, "Pipeline offline (TermoStats)",
          ["importar_api.py → limpar.py → leituras.csv (hash)", "detectar.py e grade_taxa.py: calibração",
           "validacao_sessao.py · avaliar.py (previsão)", "resumo_coleta.py: números do chip e do enlace"],
          "#dcfce7", VERDE)
    seta(ax, (0.25, 0.80), (0.25, 0.745), "")
    seta(ax, (0.46, 0.655), (0.54, 0.655), "lote")
    seta(ax, (0.75, 0.565), (0.19, 0.51), "")
    ax.text(0.64, 0.522, "HTTPS, lotes de até 100 leituras", fontsize=7, color="#4b5563", ha="center")
    seta(ax, (0.33, 0.40), (0.355, 0.40), "")
    seta(ax, (0.645, 0.40), (0.67, 0.40), "")
    seta(ax, (0.19, 0.295), (0.19, 0.245), "")
    seta(ax, (0.81, 0.295), (0.36, 0.245), "", ls=":")
    seta(ax, (0.30, 0.295), (0.70, 0.245), "", ls=":")
    seta(ax, (0.88, 0.745), (0.88, 0.80), "", cor=VERMELHO)
    ax.text(0.89, 0.765, "comando IR", fontsize=7, color=VERMELHO)
    fig.savefig(SAIDA / "arquitetura-ap3.pdf", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    figura_arquitetura()
    figura_deteccao()
    figura_previsao()
    print("figuras em", SAIDA)
