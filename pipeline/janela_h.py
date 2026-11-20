# -*- coding: utf-8 -*-
"""
janela_h.py - CT-23 (lado do Python): gerar um janela.h com uma janela REAL e as respostas esperadas

    python janela_h.py ../dados/campanha2/saida --listar
    python janela_h.py ../dados/campanha2/saida --indice 3 [--destino ../firmware/sketch/janela.h]

Pega uma janela VALIDA do janelas.csv (completude minima cumprida), usa so os pontos 'ok' com os
seus tempos reais (lacunas ficam de fora, como o no faria com acumuladores), escreve os valores
como arrays C e as 4 caracteristicas esperadas (calculadas por lib.caracteristicas, a MESMA funcao do pipeline).
No ESP32: #include "janela.h", calcular media/inclinacao/amplitude/desvio e imprimir pela serial
com %.6f; comparar com ESPERADO_*. Criterio do CT-23: |diferenca| <= 1e-3 em float32.

A inclinacao usa o tempo em MINUTOS relativo ao 1o ponto (como na formula de minimos quadrados
com acumuladores: n, sum t, sum v, sum t*v, sum t^2). O desvio e populacional (ddof=0).
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

p = argparse.ArgumentParser()
p.add_argument("saida", help="pasta saida/ com janelas.csv e grade.csv (ou a pasta da campanha)")
p.add_argument("--listar", action="store_true", help="lista as janelas validas e sai")
p.add_argument("--indice", type=int, help="numero da janela (de --listar)")
p.add_argument("--destino", help="onde escrever o janela.h (padrao: saida/janela.h)")
a = p.parse_args()

pasta = a.saida if os.path.exists(os.path.join(a.saida, "janelas.csv")) else os.path.join(a.saida, "saida")
ws = lib.ler_csv(os.path.join(pasta, "janelas.csv"))
grade = lib.ler_csv(os.path.join(pasta, "grade.csv"))
completas = []
for w in ws:
    if w["valida"] != "1":
        continue
    t0, t1 = float(w["inicio"]), float(w["fim"])
    pts = [g for g in grade if g["sessao"] == w["sessao"] and t0 <= float(g["ts"]) < t1 and g["estado"] == "ok"]
    if len(pts) >= 2:
        completas.append((w, pts))
if a.listar or a.indice is None:
    print(f"{len(completas)} janelas validas (pontos 'ok' de cada uma):")
    for i, (w, pts) in enumerate(completas):
        print(f"  [{i}] {w['sessao']} {w['inicio_hora']}  n={len(pts)}  rotulo={w['rotulo']}")
    sys.exit(0 if a.listar else "informe --indice")
if not 0 <= a.indice < len(completas):
    sys.exit(f"--indice fora de 0..{len(completas) - 1}")
w, pts = completas[a.indice]
t = [float(g["ts"]) for g in pts]
# o esperado e calculado a partir dos MESMOS numeros que vao para o .h (tempo com 4 casas, 6 ms),
# senao a diferenca de arredondamento apareceria como erro do ESP32
tmin = [round((x - t[0]) / 60.0, 4) for x in t]
fmt = lambda xs: ", ".join(f"{x:.4f}f" for x in xs)
linhas = ["// gerado por pipeline/janela_h.py - NAO editar a mao", f"// janela {w['sessao']} {w['inicio_hora']} rotulo={w['rotulo']}",
          f"#define JANELA_N {len(pts)}",
          f"const float JANELA_T_MIN[JANELA_N] = {{{fmt(tmin)}}};   // minutos desde o 1o ponto",
          f"const float JANELA_TEMP[JANELA_N]  = {{{fmt(float(g['temp_c']) for g in pts)}}};",
          f"const float JANELA_UMID[JANELA_N]  = {{{fmt(float(g['umid_pct']) for g in pts)}}};"]
for nome, col in (("TEMP", "temp_c"), ("UMID", "umid_pct")):
    c = lib.caracteristicas(tmin, [float(g[col]) for g in pts])
    for k, rot in (("media", "MEDIA"), ("incl", "INCL_POR_MIN"), ("amp", "AMP"), ("desvio", "DESVIO")):
        linhas.append(f"const float ESPERADO_{nome}_{rot} = {c[k]:.6f}f;")
destino = a.destino or os.path.join(pasta, "janela.h")
with open(destino, "w", encoding="utf-8") as f:
    f.write("\n".join(linhas) + "\n")
print(f"-> {destino}  ({len(pts)} pontos)")
