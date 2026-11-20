# -*- coding: utf-8 -*-
"""
vazamento.py - CT-24: separacao treino/validacao/teste SEM vazamento (verificacao automatica)

    python vazamento.py ../dados/campanha2/saida/janelas.csv --treino S1,S2 --validacao S3 --teste S4

Vazamento aqui = janelas que o modelo "ve" no treino e "descobre" no teste porque estao coladas
no tempo (janelas de 300 s com passo de 150 s se sobrepoem em 50%: sortear janelas ao acaso poe
a mesma meia janela dos dois lados). A separacao correta e POR SESSAO, e este script confere:
  1. toda sessao com janela utilizavel esta em exatamente uma particao
  2. nenhuma janela de particoes diferentes se sobrepoe no tempo
  3. folga entre particoes >= --folga janelas (padrao 1): o fim de uma e o inicio da outra
  4. cada particao tem janelas utilizaveis (e mais de uma classe, para poder treinar/avaliar)
Sai com codigo 1 se algo falhar; o resultado e a evidencia do CT-24.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

p = argparse.ArgumentParser()
p.add_argument("janelas", help="saida/janelas.csv do janelar.py")
for nome in ("treino", "validacao", "teste"):
    p.add_argument(f"--{nome}", default="", help="sessoes separadas por virgula")
p.add_argument("--folga", type=float, default=1.0, help="folga minima entre particoes, em janelas (padrao 1)")
a = p.parse_args()

part = {"treino": [s for s in a.treino.split(",") if s], "validacao": [s for s in a.validacao.split(",") if s],
        "teste": [s for s in a.teste.split(",") if s]}
ws = [w for w in lib.ler_csv(a.janelas) if w["utilizavel"] == "1"]
sessoes = sorted({w["sessao"] for w in ws})
falhas = []

dono = {}
for nome, ss in part.items():
    for s in ss:
        if s in dono:
            falhas.append(f"sessao {s} em duas particoes ({dono[s]} e {nome})")
        dono[s] = nome
print(f"# CT-24 · {a.janelas}")
print(f"sessoes com janelas utilizaveis: {', '.join(sessoes) or '(nenhuma)'}")
for s in sessoes:
    if s not in dono:
        falhas.append(f"sessao {s} tem janelas e nao foi atribuida a nenhuma particao")
for s in dono:
    if s not in sessoes:
        falhas.append(f"sessao {s} foi atribuida mas nao tem janela utilizavel")

por_part = {nome: [w for w in ws if dono.get(w["sessao"]) == nome] for nome in part}
for nome, lista in por_part.items():
    classes = sorted({w["rotulo"] for w in lista})
    print(f"  {nome:<10} {len(lista):>4} janelas   classes: {', '.join(classes) or '-'}")
    if not lista and (part[nome] or nome in ("treino", "teste")):      # validacao pode ficar vazia
        falhas.append(f"particao '{nome}' sem janelas utilizaveis")
    elif lista and len(classes) < 2:
        falhas.append(f"particao '{nome}' tem so uma classe ({classes[0]}): nao da para avaliar")

if ws:
    larg = max(float(w["fim"]) - float(w["inicio"]) for w in ws)
    nomes = [n for n in part if por_part[n]]
    for i, n1 in enumerate(nomes):
        for n2 in nomes[i + 1:]:
            menor = None
            for x in por_part[n1]:
                for y in por_part[n2]:
                    x0, x1, y0, y1 = float(x["inicio"]), float(x["fim"]), float(y["inicio"]), float(y["fim"])
                    if x0 < y1 and y0 < x1:
                        falhas.append(f"{n1} x {n2}: janelas se sobrepoem ({x['sessao']} {x['inicio_hora']} e {y['sessao']} {y['inicio_hora']})")
                    dist = max(y0 - x1, x0 - y1)             # >0 = folga entre elas
                    menor = dist if menor is None else min(menor, dist)
            if menor is not None:
                ok = menor >= a.folga * larg
                print(f"  folga {n1} x {n2}: {menor:.0f} s (minimo {a.folga * larg:.0f} s)  {'ok' if ok else 'INSUFICIENTE'}")
                if not ok and menor >= 0:
                    falhas.append(f"{n1} x {n2}: folga {menor:.0f} s < {a.folga * larg:.0f} s")

print()
if falhas:
    print("REPROVADO:")
    for f in dict.fromkeys(falhas):
        print(f"  - {f}")
    sys.exit(1)
print("APROVADO: nenhum par treino/validacao/teste se sobrepoe nem fica colado; separacao por sessao.")
