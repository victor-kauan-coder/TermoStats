# -*- coding: utf-8 -*-
"""
sincronizar.py - CT-20: sincronizar no ts (nao na chegada), grade de periodo_s, lacunas como vazio

    python sincronizar.py ../dados/campanha_24-10-26 [--periodo 5] [--no eq01-no02]

Entrada : PASTA/saida/leituras.csv e descartes.csv (de limpar.py); PASTA/sessoes.csv, se houver
Saida   : PASTA/saida/grade.csv   sessao, ts, hora, estado, temp_c, umid_pct
              estado = ok            leitura com grandezas
                       sem_leitura   o no estava vivo, mas o sensor falhou (so rssi)
                       ausente       nada chegou naquele passo (lacuna)
          Nas linhas que nao sao 'ok', temp_c e umid_pct ficam VAZIOS: nada e interpolado.

A grade nao e uma regua fixa ancorada no 1o ponto (o periodo real do no passa de 5 s por
alguns decimos e a regua derivaria): entre duas medicoes vizinhas com intervalo maior que
1,5 periodo, entram round(intervalo/periodo) - 1 passos 'ausente' (no minimo 1). E o mesmo
criterio de lacuna do qualidade.py, para os numeros baterem.
"""
import argparse, csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

p = argparse.ArgumentParser()
p.add_argument("campanha")
p.add_argument("--periodo", type=float, default=5, help="periodo_s do no (padrao 5)")
p.add_argument("--no", help="id do no (obrigatorio se houver mais de um)")
a = p.parse_args()

pasta, _ = lib.pasta_da_campanha(a.campanha) if os.path.isdir(a.campanha) else (a.campanha, None)
saida = os.path.join(pasta, "saida")
if not os.path.exists(os.path.join(saida, "leituras.csv")):
    raise SystemExit(f"rode antes: python limpar.py {a.campanha}")

pontos = []                                        # (ts, id, estado, temp, umid)
for r in lib.ler_csv(os.path.join(saida, "leituras.csv")):
    pontos.append((float(r["ts"]), r["id"], "ok", float(r["temp_c"]), float(r["umid_pct"])))
for r in lib.ler_csv(os.path.join(saida, "descartes.csv")):
    if r["motivo"] == "sem_grandezas":
        pontos.append((float(r["ts"]), r["id"], "sem_leitura", None, None))
ids = sorted({x[1] for x in pontos})
if len(ids) > 1 and not a.no:
    raise SystemExit(f"ha mais de um no ({', '.join(ids)}): informe --no")
alvo = a.no or ids[0]
pontos = sorted((x for x in pontos if x[1] == alvo), key=lambda x: x[0])
sessoes = lib.carregar_sessoes(pasta, pontos[0][0], pontos[-1][0])

linhas, resumo = [], []
fora = 0
for s in sessoes:
    ps = [x for x in pontos if s["inicio"] <= x[0] <= s["fim"]]
    if not ps:
        resumo.append((s["sessao"], 0, 0, 0, 0, 0, 0, 0, 0))
        continue
    grade = [(ps[0][0], ps[0][2], ps[0][3], ps[0][4])]
    lacunas = []                                   # (t_antes, t_depois, passos_ausentes)
    for ant, atual in zip(ps, ps[1:]):
        delta = atual[0] - ant[0]
        if delta > 1.5 * a.periodo:
            n = max(1, round(delta / a.periodo) - 1)
            lacunas.append((ant[0], atual[0], n))
            for k in range(1, n + 1):
                grade.append((ant[0] + k * delta / (n + 1), "ausente", None, None))
        grade.append((atual[0], atual[2], atual[3], atual[4]))
    for t, est, tp, um in grade:
        linhas.append((s["sessao"], f"{t:.1f}", lib.hora(t), est, "" if tp is None else tp, "" if um is None else um))
    ok = sum(1 for g in grade if g[1] == "ok")
    sl = sum(1 for g in grade if g[1] == "sem_leitura")
    au = sum(1 for g in grade if g[1] == "ausente")
    esperadas = int((ps[-1][0] - ps[0][0]) // a.periodo) + 1          # conta pelo tempo, como o qualidade.py
    resumo.append((s["sessao"], esperadas, ok, sl, au, len(lacunas),
                   sum(b - a_ for a_, b, _ in lacunas), max((b - a_ for a_, b, _ in lacunas), default=0)))
fora = len(pontos) - sum(1 for l in linhas if l[3] in ("ok", "sem_leitura"))

with open(os.path.join(saida, "grade.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["sessao", "ts", "hora", "estado", "temp_c", "umid_pct"])
    w.writerows(linhas)

print(f"# CT-20 · grade de {a.periodo:g} s do no {alvo}")
print(f"{'sessao':<8}{'esperadas':>10}{'ok':>7}{'sem_leit':>9}{'ausente*':>9}{'lacunas':>8}{'s_perdidos':>11}{'maior_s':>8}")
tot = [0] * 7
for s, n, ok, sl, au, nl, perd, mx in resumo:
    print(f"{s:<8}{n:>10}{ok:>7}{sl:>9}{au:>9}{nl:>8}{perd:>11.0f}{mx:>8.0f}")
    for i, v in enumerate((n, ok, sl, au, nl, perd)):
        tot[i] += v
    tot[6] = max(tot[6], mx)
n, ok, sl, au, nl, perd, mx = tot
print(f"{'TOTAL':<8}{n:>10}{ok:>7}{sl:>9}{au:>9}{nl:>8}{perd:>11.0f}{mx:>8.0f}")
print("* 'ausente' = marcadores da grade (arredondados por lacuna); a completude usa 'esperadas', que e a conta pelo tempo")
if n:
    print(f"\ncompletude de mensagens  {100 * (ok + sl) / n:.1f}%   (ok + sem_leitura; e a do qualidade.py)")
    print(f"completude util          {100 * ok / n:.1f}%   (so ok; e a que vale para janela e modelo)")
if fora:
    print(f"pontos fora de qualquer sessao (ignorados): {fora}")
# prova de que nada foi interpolado
com_valor = sum(1 for l in linhas if l[4] != "")
assert com_valor == ok, "ERRO: ha linha com valor que nao e leitura medida"
print(f"interpolados             0   ({com_valor} linhas com valor = {ok} leituras ok)")
