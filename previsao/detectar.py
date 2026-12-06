# -*- coding: utf-8 -*-
"""
detectar.py - quatro detectores de mudanca brusca de temperatura, avaliados contra os eventos anotados

    python previsao/detectar.py dados/coleta_ap3 --mu0 23
    python previsao/detectar.py dados/coleta_ap3 --mu0 23 --k 1 --h 5 --modelo-surpresa chronos-bolt-tiny

Entrada (PASTA = pasta da campanha, como no grafico_eventos.py):
  PASTA/saida/leituras.csv              pipeline/limpar.py
  PASTA/saida/previsao/previsoes.csv    previsao/avaliar.py (so para a surpresa; ou --previsoes)
  PASTA/eventos_manual.csv e PASTA/mensagens*.csv   os eventos (o gabarito)
Saida em PASTA/saida/deteccao/:
  alarmes.csv     metodo, ts, data_hora, direcao (sobe/desce), valor do indicador no alarme
  avaliacao.csv   uma linha por evento e metodo: detectado, atraso_min, direcao do 1o alarme
  deteccao.png    temperatura com os eventos e os alarmes de cada metodo, a taxa, o CUSUM e o
                  Page-Hinkley

Os quatro metodos (nenhum e treinado; DP-17). Todos usam so o passado de cada instante.

1. TAXA DE VARIACAO. Em cada leitura, a inclinacao de Theil-Sen (mediana das inclinacoes entre
   pares de pontos) das leituras dos ultimos --taxa-janela-min minutos, em degC/min. A mediana
   nao se deixa levar pelos degraus de 0,1 degC do DHT22. Alarme quando |taxa| passa de
   --taxa-limiar (padrao 0,05 degC/min = 3 degC/h); um alarme por episodio (no inicio dele).
   A janela precisa de --taxa-min-pontos leituras cobrindo --taxa-cobertura dela (padrao 80 %):
   logo depois do inicio ou de uma lacuna, uma janela curta pegando um pedaco do ciclo do
   compressor da taxa alta sem a sala estar mudando. Igual ao alertas/mudanca.py do TermoLOG.

2. SURPRESA. Em cada previsao do previsoes.csv (o "agora" foi ts_base, o alvo e ts_alvo), a
   leitura real do alvo cai fora da faixa prevista? Se o modelo tem faixa (p10 < p90, o
   Chronos), vale ela. Se nao tem (persistencia e tendencia dao p10 = p90), a faixa e
   p50 + os quantis --surpresa-quantis dos ultimos --surpresa-historico erros do mesmo modelo
   JA CONHECIDOS em ts_base (alvo <= ts_base). Alarme com --surpresa-consecutivas alvos
   seguidos fora da faixa, no instante do alvo (quando o real chegou); um por episodio.

3. CUSUM tabular, em degC, contra um nivel de referencia fixo mu0 (a media da faixa da sala):
       S+ = max(0, S+ + (x - mu0 - k))      S- = max(0, S- + (mu0 - k - x))
   Alarme quando S+ > h (sobe) ou S- > h (desce). k = metade da mudanca que se quer detectar
   (mudanca de 2 degC -> k = 1). Por padrao a soma volta a 0 no alarme (CUSUM classico): se a
   temperatura continuar fora, o alarme se repete. --cusum-sem-reset da um alarme so por
   episodio (a soma segue e o episodio acaba quando ela volta para baixo de h). A soma e por
   leitura: numa lacuna ela fica parada, nao e "esticada" pelo tempo que faltou.

4. PAGE-HINKLEY: o CUSUM com a referencia ADAPTATIVA. A referencia e a media das leituras desde
   o ultimo alarme (x_med), nao um mu0 fixo; a sala que estabiliza num patamar novo deixa de
   alarmar. Para subir e para descer:
       m+ = m+ + (x - x_med - delta)    alarme quando m+ - min(m+) > lambda   (sobe)
       m- = m- + (x - x_med + delta)    alarme quando max(m-) - m- > lambda   (desce)
   No alarme tudo recomeca (media, somas, minimo e maximo) a partir da leitura seguinte.
   delta e lambda fazem o papel de k e h (padrao 1 e 5, os mesmos do CUSUM).

Avaliacao: um evento conta como detectado por um metodo se houver alarme dele em
[t - erro_s, t + --janela-min]. Alarme fora da janela de todo evento = alarme falso. Eventos cujo
nome comeca com algum dos --ignorar (padrao: "fim", "inicio") nao sao gabarito (ex.: fim da coleta).
"""
import argparse, bisect, csv, os, statistics, sys
from collections import defaultdict
from datetime import datetime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.transforms as mtransforms

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
import lib  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("pasta", help="pasta da campanha")
p.add_argument("--sensor", help="id do sensor, se o leituras.csv tiver mais de um")
p.add_argument("--inicio", help="AAAA-MM-DD HH:MM[:SS] ou epoch")
p.add_argument("--fim", help="AAAA-MM-DD HH:MM[:SS] ou epoch")
g = p.add_argument_group("taxa de variacao")
g.add_argument("--taxa-janela-min", type=float, default=15.0)
g.add_argument("--taxa-limiar", type=float, default=0.05, help="degC/min (padrao 0,05 = 3 degC/h)")
g.add_argument("--taxa-min-pontos", type=int, default=8, help="leituras minimas na janela")
g.add_argument("--taxa-cobertura", type=float, default=0.8,
               help="parte da janela que as leituras precisam cobrir (0,8 = 12 de 15 min); "
                    "evita a taxa de uma janela curta logo depois do inicio ou de uma lacuna")
g.add_argument("--taxa-persistencia", type=int, default=1,
               help="leituras seguidas com |taxa| acima do limiar, no mesmo sentido, para alarmar")
g = p.add_argument_group("surpresa")
g.add_argument("--previsoes", help="padrao: PASTA/saida/previsao/previsoes.csv")
g.add_argument("--modelo-surpresa", help="padrao: chronos-bolt-tiny se houver, senao persistencia")
g.add_argument("--surpresa-quantis", type=float, nargs=2, default=(0.1, 0.9))
g.add_argument("--surpresa-historico", type=int, default=60, help="erros passados na faixa empirica")
g.add_argument("--surpresa-consecutivas", type=int, default=3)
g = p.add_argument_group("CUSUM")
g.add_argument("--mu0", type=float, required=True, help="nivel de referencia em degC (media da faixa)")
g.add_argument("--k", type=float, default=1.0, help="folga, degC (metade da mudanca a detectar)")
g.add_argument("--h", type=float, default=5.0, help="limiar de decisao, degC x leituras")
g.add_argument("--cusum-sem-reset", action="store_true", help="um alarme por episodio")
g = p.add_argument_group("Page-Hinkley")
g.add_argument("--ph-delta", type=float, default=1.0, help="folga, degC (como o k do CUSUM)")
g.add_argument("--ph-lambda", type=float, default=5.0, help="limiar, degC x leituras (como o h)")
g = p.add_argument_group("avaliacao")
g.add_argument("--janela-min", type=float, default=60.0, help="atraso maximo para contar deteccao")
g.add_argument("--ignorar", default="fim,inicio", help="prefixos de eventos que nao sao gabarito")
p.add_argument("-o", "--saida", help="pasta de saida (padrao: PASTA/saida/deteccao)")
a = p.parse_args()

ini = lib.instante(a.inicio) if a.inicio else float("-inf")
fim = lib.instante(a.fim) if a.fim else float("inf")
dentro = lambda t: ini <= t <= fim
quando = lambda t: datetime.fromtimestamp(t)
saida = a.saida or os.path.join(a.pasta, "saida", "deteccao")
os.makedirs(saida, exist_ok=True)

# ------------------------------------------------------------------ dados
leituras = os.path.join(a.pasta, "saida", "leituras.csv")
if not os.path.exists(leituras):
    raise SystemExit(f"falta {leituras}: rode pipeline/limpar.py {a.pasta}")
serie = []
with open(leituras, newline="", encoding="utf-8") as f:
    for ln in csv.DictReader(f):
        if a.sensor and ln["id"] != a.sensor:
            continue
        t = float(ln["ts"])
        if dentro(t):
            serie.append((t, float(ln["temp_c"])))
serie.sort()
if len(serie) < 3:
    raise SystemExit("leituras de menos no intervalo")
ts = [t for t, _ in serie]
xs = [v for _, v in serie]
intervalos = sorted(t1 - t0 for t0, t1 in zip(ts, ts[1:]))
passo = intervalos[len(intervalos) // 2]

eventos_msg = []
try:
    _, arquivos = lib.pasta_da_campanha(a.pasta)
    eventos_msg = lib.ler_mensagens(arquivos)["eventos"]
except SystemExit:
    pass
todos_eventos = [e for e in lib.carregar_eventos(a.pasta, eventos_msg) if dentro(e["ts"])]
prefixos = tuple(s.strip().lower() for s in a.ignorar.split(",") if s.strip())
gabarito = [e for e in todos_eventos if not e["evento"].lower().startswith(prefixos)]

alarmes = []                                   # dict(metodo, ts, direcao, valor)


def alarme(metodo, t, direcao, valor):
    alarmes.append({"metodo": metodo, "ts": t, "direcao": direcao, "valor": valor})


# ------------------------------------------------------------------ 1. taxa de variacao
def theil_sen(pts):
    inc = [(v1 - v0) / (t1 - t0) for i, (t0, v0) in enumerate(pts)
           for t1, v1 in pts[i + 1:] if t1 > t0]
    return statistics.median(inc) if inc else None


janela_s = a.taxa_janela_min * 60
taxa = []                                      # (ts, degC/min) onde deu para calcular
estado = 0                                     # -1 caindo, 0 normal, +1 subindo
sinal_seguido, seguidas_taxa = 0, 0            # persistencia: sentido atual e quantas leituras nele
for i, t in enumerate(ts):
    j = bisect.bisect_left(ts, t - janela_s)
    pts = serie[j:i + 1]
    if len(pts) < a.taxa_min_pontos or pts[-1][0] - pts[0][0] < a.taxa_cobertura * janela_s:
        continue
    s = theil_sen(pts)
    if s is None:
        continue
    r = s * 60
    taxa.append((t, r))
    bruto = 1 if r > a.taxa_limiar else -1 if r < -a.taxa_limiar else 0
    seguidas_taxa = seguidas_taxa + 1 if bruto and bruto == sinal_seguido else (1 if bruto else 0)
    sinal_seguido = bruto
    # o episodio so comeca depois de --taxa-persistencia leituras seguidas no mesmo sentido
    novo = bruto if seguidas_taxa >= a.taxa_persistencia else (estado if bruto == estado else 0)
    if novo and novo != estado:
        alarme("taxa", t, "sobe" if novo > 0 else "desce", round(r, 4))
    estado = novo

# ------------------------------------------------------------------ 2. surpresa
caminho_prev = a.previsoes or os.path.join(a.pasta, "saida", "previsao", "previsoes.csv")
faixa_surpresa = []                            # (ts_alvo, lo, p50, hi, real, fora)
modelo_s = None
if os.path.exists(caminho_prev):
    por_modelo = defaultdict(list)
    with open(caminho_prev, newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            por_modelo[ln["modelo"]].append({k: (ln[k] if k in ("modelo", "conjunto") else float(ln[k]))
                                             for k in ("modelo", "conjunto", "ts_base", "ts_alvo",
                                                       "p10", "p50", "p90", "real", "erro")})
    modelo_s = a.modelo_surpresa or next((m for m in ("chronos-bolt-tiny", "chronos-bolt-small",
                                                      "persistencia") if m in por_modelo), None)
    if modelo_s not in por_modelo:
        raise SystemExit(f"sem previsoes de {modelo_s} em {caminho_prev} "
                         f"(ha: {', '.join(sorted(por_modelo))})")
    linhas = sorted(por_modelo[modelo_s], key=lambda l: l["ts_alvo"])
    alvos = [l["ts_alvo"] for l in linhas]
    q_lo, q_hi = a.surpresa_quantis
    seguidas, em_alarme = 0, False
    for l in linhas:
        if l["p90"] > l["p10"]:
            lo, hi = l["p10"], l["p90"]
        else:                                  # faixa empirica: erros ja conhecidos em ts_base
            n = bisect.bisect_right(alvos, l["ts_base"])
            passados = sorted(x["erro"] for x in linhas[max(0, n - a.surpresa_historico):n])
            if len(passados) < 20:
                continue
            qs = statistics.quantiles(passados, n=100, method="inclusive")
            lo = l["p50"] + qs[round(q_lo * 100) - 1]
            hi = l["p50"] + qs[round(q_hi * 100) - 1]
        fora = l["real"] < lo or l["real"] > hi
        if dentro(l["ts_alvo"]):
            faixa_surpresa.append((l["ts_alvo"], lo, l["p50"], hi, l["real"], fora))
        seguidas = seguidas + 1 if fora else 0
        if seguidas >= a.surpresa_consecutivas and not em_alarme and dentro(l["ts_alvo"]):
            alarme("surpresa", l["ts_alvo"], "sobe" if l["real"] > hi else "desce",
                   round(l["real"] - l["p50"], 4))
            em_alarme = True
        if not fora:
            em_alarme = False
else:
    print(f"aviso: sem {caminho_prev} (rode previsao/avaliar.py): metodo surpresa pulado")

# ------------------------------------------------------------------ 3. CUSUM
cusum = []                                     # (ts, S+, S-)
sp = sm = 0.0
ep_sobe = ep_desce = False
for t, x in serie:
    sp = max(0.0, sp + (x - a.mu0 - a.k))
    sm = max(0.0, sm + (a.mu0 - a.k - x))
    cusum.append((t, sp, sm))
    if sp > a.h:
        if not ep_sobe:
            alarme("cusum", t, "sobe", round(sp, 3))
        if a.cusum_sem_reset:
            ep_sobe = True
        else:
            sp = 0.0
    else:
        ep_sobe = False
    if sm > a.h:
        if not ep_desce:
            alarme("cusum", t, "desce", round(sm, 3))
        if a.cusum_sem_reset:
            ep_desce = True
        else:
            sm = 0.0
    else:
        ep_desce = False

# ------------------------------------------------------------------ 4. Page-Hinkley
ph = []                                        # (ts, estatistica de subida, estatistica de descida)
n_ph = soma_ph = 0.0
m_up = min_up = m_dn = max_dn = 0.0
for t, x in serie:
    n_ph += 1
    soma_ph += x
    media = soma_ph / n_ph                     # media desde o ultimo alarme, ja com x
    m_up += x - media - a.ph_delta
    min_up = min(min_up, m_up)
    m_dn += x - media + a.ph_delta
    max_dn = max(max_dn, m_dn)
    g_up, g_dn = m_up - min_up, max_dn - m_dn
    ph.append((t, g_up, g_dn))
    if g_up > a.ph_lambda or g_dn > a.ph_lambda:
        sobe = g_up > a.ph_lambda and g_up - a.ph_lambda >= g_dn - a.ph_lambda
        alarme("page-hinkley", t, "sobe" if sobe else "desce", round(g_up if sobe else g_dn, 3))
        n_ph = soma_ph = 0.0
        m_up = min_up = m_dn = max_dn = 0.0

# ------------------------------------------------------------------ avaliacao
METODOS = ["taxa", "surpresa", "cusum", "page-hinkley"]
if modelo_s is None:
    METODOS.remove("surpresa")
janela_av = a.janela_min * 60
alarmes.sort(key=lambda x: x["ts"])
for al in alarmes:
    al["perto_de_evento"] = any(e["ts"] - e["erro_s"] <= al["ts"] <= e["ts"] + janela_av for e in gabarito)

avaliacao = []
for e in gabarito:
    for m in METODOS:
        hits = [al for al in alarmes if al["metodo"] == m
                and e["ts"] - e["erro_s"] <= al["ts"] <= e["ts"] + janela_av]
        h0 = hits[0] if hits else None
        # surpresa sem nenhuma previsao em volta do evento: nao da para avaliar (nao e um "perdeu")
        coberto = m != "surpresa" or any(e["ts"] - e["erro_s"] <= q[0] <= e["ts"] + janela_av
                                         for q in faixa_surpresa)
        avaliacao.append({"evento": e["evento"], "data_hora": f"{quando(e['ts']):%Y-%m-%d %H:%M:%S}",
                          "metodo": m, "detectado": int(bool(h0)) if coberto else "",
                          "atraso_min": round((h0["ts"] - e["ts"]) / 60, 1) if h0 else "",
                          "direcao": h0["direcao"] if h0 else ""})

with open(os.path.join(saida, "alarmes.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["metodo", "ts", "data_hora", "direcao", "valor", "perto_de_evento"])
    for al in alarmes:
        w.writerow([al["metodo"], round(al["ts"]), f"{quando(al['ts']):%Y-%m-%d %H:%M:%S}",
                    al["direcao"], al["valor"], int(al["perto_de_evento"])])
with open(os.path.join(saida, "avaliacao.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["evento", "data_hora", "metodo", "detectado", "atraso_min", "direcao"])
    w.writeheader()
    w.writerows(avaliacao)

dias = (ts[-1] - ts[0]) / 86400
print(f"# Deteccao: {len(serie)} leituras ({quando(ts[0]):%d/%m %H:%M} a {quando(ts[-1]):%d/%m %H:%M}, "
      f"{dias * 24:.1f} h), {len(gabarito)} eventos no gabarito, janela {a.janela_min:g} min")
print(f"taxa      janela {a.taxa_janela_min:g} min, limiar {a.taxa_limiar:g} degC/min")
if modelo_s:
    print(f"surpresa  modelo {modelo_s}, quantis {q_lo:g}-{q_hi:g}, {a.surpresa_consecutivas} seguidas")
print(f"cusum     mu0 {a.mu0:g} degC, k {a.k:g}, h {a.h:g}, {'sem reset' if a.cusum_sem_reset else 'reset no alarme'}")
print(f"p-hinkley delta {a.ph_delta:g}, lambda {a.ph_lambda:g}")
print()
print(f"{'metodo':14}{'detectou':>10}{'atraso med.':>13}{'alarmes':>9}{'falsos':>8}{'falsos/dia':>12}")
for m in METODOS:
    av = [x for x in avaliacao if x["metodo"] == m and x["detectado"] != ""]   # so os avaliaveis
    det = [x for x in av if x["detectado"]]
    atrasos = [x["atraso_min"] for x in det]
    ams = [al for al in alarmes if al["metodo"] == m]
    falsos = sum(1 for al in ams if not al["perto_de_evento"])
    med = f"{statistics.median(atrasos):.1f} min" if atrasos else "-"
    print(f"{m:14}{len(det):>5}/{len(av):<4}{med:>13}{len(ams):>9}{falsos:>8}{falsos / dias if dias else 0:>12.1f}")
print()
for x in avaliacao:
    s = (f"{x['atraso_min']:+.1f} min ({x['direcao']})" if x["detectado"]
         else "sem previsao em volta (nao avaliavel)" if x["detectado"] == "" else "nao detectado")
    print(f"  {x['data_hora']}  {x['evento']:<20} {x['metodo']:<13} {s}")

# ------------------------------------------------------------------ grafico
def cortar(pontos, limite):
    tre, atual = [], []
    for pt in pontos:
        if atual and pt[0] - atual[-1][0] > limite:
            tre.append(atual); atual = []
        atual.append(pt)
    if atual:
        tre.append(atual)
    return tre


COR = {"taxa": "tab:blue", "surpresa": "tab:purple", "cusum": "tab:orange", "page-hinkley": "tab:green"}
RAIA = {"taxa": 0.97, "surpresa": 0.91, "cusum": 0.85, "page-hinkley": 0.79}   # marcas no painel de cima
lim = 1.5 * passo
fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(14, 11.5), sharex=True,
                                         gridspec_kw={"height_ratios": [3, 1.1, 1.1, 1.1]})

for i, tre in enumerate(cortar(serie, lim)):
    ax1.plot([quando(t) for t, _ in tre], [v for _, v in tre], color="black", lw=1.3,
             label="real" if i == 0 else None, zorder=3)
if faixa_surpresa:
    for i, tre in enumerate(cortar(faixa_surpresa, lim)):
        x = [quando(q[0]) for q in tre]
        ax1.fill_between(x, [q[1] for q in tre], [q[3] for q in tre], color=COR["surpresa"],
                         alpha=0.12, lw=0, label=f"faixa da surpresa ({modelo_s})" if i == 0 else None)
ax1.axhline(a.mu0, color=COR["cusum"], ls=":", lw=1, label=f"mu0 = {a.mu0:g} degC")
for d in (a.mu0 - 2 * a.k, a.mu0 + 2 * a.k):
    ax1.axhline(d, color=COR["cusum"], ls=":", lw=0.6, alpha=0.6)

trans = mtransforms.blended_transform_factory(ax1.transData, ax1.transAxes)
for m in METODOS:
    for al in (x for x in alarmes if x["metodo"] == m):
        ax1.plot(quando(al["ts"]), RAIA[m], marker="^" if al["direcao"] == "sobe" else "v",
                 color=COR[m], ms=7, transform=trans, clip_on=False, zorder=5)
    ax1.text(1.002, RAIA[m], m, transform=ax1.transAxes, color=COR[m], fontsize=8, va="center")

for e in todos_eventos:
    x = quando(e["ts"])
    for ax in (ax1, ax2, ax3, ax4):
        ax.axvline(x, color="tab:red", ls="--", lw=0.9, alpha=0.8)
        if e.get("erro_s"):
            ax.axvspan(quando(e["ts"] - e["erro_s"]), x, color="tab:red", alpha=0.08, lw=0)
    ax1.text(x, 0.74, f" {e['evento']}", rotation=90, va="top", ha="left", fontsize=8,
             color="tab:red", transform=trans)

for i, tre in enumerate(cortar(taxa, lim)):
    ax2.plot([quando(t) for t, _ in tre], [r for _, r in tre], color=COR["taxa"], lw=1)
for y in (a.taxa_limiar, -a.taxa_limiar):
    ax2.axhline(y, color=COR["taxa"], ls=":", lw=1)
ax2.axhline(0, color="gray", lw=0.5)
ax2.set_ylabel(f"taxa (degC/min)\nTheil-Sen {a.taxa_janela_min:g} min")

ax3.plot([quando(t) for t, _, _ in cusum], [s for _, s, _ in cusum], color="tab:red", lw=1, label="S+ (sobe)")
ax3.plot([quando(t) for t, _, _ in cusum], [s for _, _, s in cusum], color="tab:blue", lw=1, label="S- (desce)")
ax3.axhline(a.h, color=COR["cusum"], ls=":", lw=1, label=f"h = {a.h:g}")
ax3.set_ylabel(f"CUSUM\nk={a.k:g}, h={a.h:g}")
ax3.legend(loc="upper left", fontsize=8)

ax4.plot([quando(t) for t, _, _ in ph], [s for _, s, _ in ph], color="tab:red", lw=1, label="subida (m+ - min)")
ax4.plot([quando(t) for t, _, _ in ph], [s for _, _, s in ph], color="tab:blue", lw=1, label="descida (max - m-)")
ax4.axhline(a.ph_lambda, color=COR["page-hinkley"], ls=":", lw=1, label=f"lambda = {a.ph_lambda:g}")
ax4.set_ylabel(f"Page-Hinkley\ndelta={a.ph_delta:g}, lambda={a.ph_lambda:g}")
ax4.legend(loc="upper left", fontsize=8)

ax1.set_ylabel("temperatura (degC)")
ax1.legend(loc="lower left", fontsize=8)
for ax in (ax1, ax2, ax3, ax4):
    ax.grid(alpha=0.3)
ax4.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))
fig.autofmt_xdate()
ax1.set_title(f"{os.path.basename(os.path.abspath(a.pasta))}: alarmes por metodo "
              f"(triangulo para cima = sobe, para baixo = desce)")
fig.tight_layout()
png = os.path.join(saida, "deteccao.png")
fig.savefig(png, dpi=130)
print(f"\n-> {png}")
