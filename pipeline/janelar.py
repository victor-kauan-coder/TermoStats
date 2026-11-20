# -*- coding: utf-8 -*-
"""
janelar.py - CT-21 e CT-22: rotular e janelar (duracao, passo, completude, pureza declarados)

    python janelar.py ../dados/campanha_24-10-26                       (300 s, passo 150 s)
    python janelar.py PASTA --janela 300 --passo 150 --completude 0.8 --margem 60
    python janelar.py PASTA --sensibilidade 30,60,120                  (CT-21: o rotulo muda quanto?)
    python janelar.py PASTA --rotulo horizonte --evento-alvo ac_desligado --horizonte 600

Entrada : PASTA/saida/grade.csv (sincronizar.py), PASTA/eventos_manual.csv e os eventos .../eventos
          do mensagens*.csv; PASTA/sessoes.csv (estado_inicial por sessao)
Saida   : PASTA/saida/janelas.csv  (uma linha por janela POSSIVEL, valida ou nao, com o motivo)

Janela [t0, t0+W): comeca no 1o ponto da sessao e anda de S em S; nunca atravessa sessoes.
  O estado tambem nao atravessa: cada sessao parte do seu estado_inicial e so ve os seus eventos.
  completude  pontos 'ok' / (W / periodo). Valida se >= --completude (padrao 0,8).
  rotulo      --rotulo estado (padrao): ar_ligado / ar_desligado / transicao / sem_rotulo
              --rotulo horizonte: antes_do_evento / sem_evento / ambigua   (DP-10 decide qual usar)
              Evento de estado perto da janela (+-max(margem, erro_s do evento)) -> 'transicao'/'ambigua'.
  utilizavel  valida E rotulo puro. Janela mista e DESCARTADA do treino/teste, nunca "arrumada".
Caracteristicas (temperatura e umidade): media, inclinacao (unidade/min, minimos quadrados),
amplitude (max-min) e desvio (populacional, ddof=0): as quatro saem de acumuladores no ESP32.

Reprodutivel: mesmas entradas e parametros -> mesmo arquivo; o sha256 impresso prova isso (RF-09).
"""
import argparse, csv, hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

p = argparse.ArgumentParser()
p.add_argument("campanha")
p.add_argument("--janela", type=float, default=300, help="W em s (padrao 300)")
p.add_argument("--passo", type=float, default=150, help="S em s (padrao 150)")
p.add_argument("--periodo", type=float, default=5, help="periodo_s do no (padrao 5)")
p.add_argument("--completude", type=float, default=0.8, help="fracao minima de pontos ok (padrao 0,8)")
p.add_argument("--margem", type=float, default=60, help="margem de borda do rotulo, s (padrao 60)")
p.add_argument("--sensibilidade", help="lista de margens, ex.: 30,60,120 (so imprime a tabela)")
p.add_argument("--rotulo", choices=["estado", "horizonte"], default="estado")
p.add_argument("--evento-alvo", default="ac_desligado", help="evento que o rotulo 'horizonte' antecipa")
p.add_argument("--horizonte", type=float, default=600, help="quanto antes do evento a janela ja e positiva, s")
a = p.parse_args()

pasta = a.campanha if os.path.isdir(a.campanha) else os.path.dirname(os.path.abspath(a.campanha))
saida = os.path.join(pasta, "saida")
if not os.path.exists(os.path.join(saida, "grade.csv")):
    raise SystemExit(f"rode antes: limpar.py e sincronizar.py em {a.campanha}")

# ---- entradas
grade = {}                                   # sessao -> [(ts, estado, temp, umid)]
for r in lib.ler_csv(os.path.join(saida, "grade.csv")):
    grade.setdefault(r["sessao"], []).append(
        (float(r["ts"]), r["estado"], float(r["temp_c"]) if r["temp_c"] else None,
         float(r["umid_pct"]) if r["umid_pct"] else None))
_, arquivos = lib.pasta_da_campanha(a.campanha)
eventos = lib.carregar_eventos(pasta, lib.ler_mensagens(arquivos)["eventos"])
todos = [g for gs in grade.values() for g in gs]
sessoes = lib.carregar_sessoes(pasta, min(g[0] for g in todos), max(g[0] for g in todos))
esperados = a.janela / a.periodo


def janelar(margem):
    """todas as janelas possiveis de todas as sessoes, com rotulo e motivo"""
    out = []
    for s in sessoes:
        gs = grade.get(s["sessao"], [])
        if not gs:
            continue
        t_ini, t_fim, t0 = gs[0][0], gs[-1][0], gs[0][0]
        # o estado NAO atravessa sessoes: cada sessao so enxerga os eventos do seu proprio intervalo
        ev_s = [e for e in eventos if s["inicio"] <= e["ts"] <= s["fim"]]
        while t0 + a.janela <= t_fim + 1e-9:
            t1 = t0 + a.janela
            pts = [g for g in gs if t0 <= g[0] < t1 and g[1] == "ok"]
            comp = min(1.0, len(pts) / esperados)
            if a.rotulo == "estado":
                rot, why = lib.rotular_estado(t0, t1, margem, ev_s, s["estado_inicial"])
            else:
                rot, why = lib.rotular_horizonte(t0, t1, margem, ev_s, a.evento_alvo, a.horizonte)
            valida = comp >= a.completude
            puro = rot not in ("transicao", "sem_rotulo", "ambigua")
            motivo = "" if (valida and puro) else ("completude baixa" if not valida else why or rot)
            out.append({"sessao": s["sessao"], "inicio": t0, "fim": t1, "n_ok": len(pts), "completude": comp,
                        "valida": valida, "rotulo": rot, "utilizavel": valida and puro, "motivo": motivo,
                        "temp": lib.caracteristicas([g[0] for g in pts], [g[2] for g in pts]),
                        "umid": lib.caracteristicas([g[0] for g in pts], [g[3] for g in pts])})
            t0 += a.passo
    return out


def tabela(ws, titulo):
    classes = sorted({w["rotulo"] for w in ws})
    print(f"\n{titulo}")
    print(f"  janelas possiveis        {len(ws)}")
    print(f"  validas (completude)     {sum(w['valida'] for w in ws)}   (>= {a.completude:.0%} de {esperados:.0f} pontos)")
    for c in classes:
        print(f"    rotulo {c:<16} {sum(1 for w in ws if w['valida'] and w['rotulo'] == c):>4}   (entre as validas)")
    print(f"  UTILIZAVEIS (puras)      {sum(w['utilizavel'] for w in ws)}")
    for c in classes:
        n = sum(1 for w in ws if w["utilizavel"] and w["rotulo"] == c)
        if n:
            print(f"    {c:<22} {n:>4}")


print(f"# CT-21/22 · W={a.janela:g} s  S={a.passo:g} s  periodo={a.periodo:g} s  completude>={a.completude:.0%}  "
      f"rotulo={a.rotulo}  eventos={len(eventos)}")
for e in eventos:
    print(f"  evento {lib.hora(e['ts'])} {e['evento']} (+-{e['erro_s']:g} s, {e['fonte']})")
if not eventos:
    print("  ATENCAO: nenhum evento; so janelas do 'estado_inicial' da sessao tem rotulo")

if a.sensibilidade:                          # CT-21: so a tabela, uma coluna por margem
    margens = [float(x) for x in a.sensibilidade.split(",")]
    res = {m: janelar(m) for m in margens}
    classes = sorted({w["rotulo"] for ws in res.values() for w in ws})
    print(f"\nSensibilidade do rotulo a margem de borda (janelas VALIDAS por rotulo)")
    print(f"{'margem (s)':<12}" + "".join(f"{c:>18}" for c in classes) + f"{'utilizaveis':>13}")
    for m, ws in res.items():
        print(f"{m:<12g}" + "".join(f"{sum(1 for w in ws if w['valida'] and w['rotulo'] == c):>18}" for c in classes)
              + f"{sum(w['utilizavel'] for w in ws):>13}")
    raise SystemExit(0)

ws = janelar(a.margem)
tabela(ws, f"margem {a.margem:g} s")

caminho = os.path.join(saida, "janelas.csv")
cab = ["sessao", "inicio", "fim", "inicio_hora", "n_ok", "completude", "valida", "rotulo", "utilizavel", "motivo"]
for v in ("temp", "umid"):
    cab += [f"{v}_media", f"{v}_incl_por_min", f"{v}_amp", f"{v}_desvio"]
with open(caminho, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(cab)
    for x in ws:
        lin = [x["sessao"], f"{x['inicio']:.1f}", f"{x['fim']:.1f}", lib.hora(x["inicio"]), x["n_ok"],
               f"{x['completude']:.4f}", int(x["valida"]), x["rotulo"], int(x["utilizavel"]), x["motivo"]]
        for v in ("temp", "umid"):
            c = x[v]
            lin += [f"{c[k]:.6f}" for k in ("media", "incl", "amp", "desvio")] if c else ["", "", "", ""]
        w.writerow(lin)
with open(caminho, "rb") as f:
    h = hashlib.sha256(f.read()).hexdigest()
print(f"\n-> {caminho}\n   sha256 {h[:16]}...  (rode de novo: tem que ser igual)")
