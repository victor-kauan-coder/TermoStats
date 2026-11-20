# -*- coding: utf-8 -*-
"""
baseline.py - CT-25: o que um modelo burro acerta (o modelo precisa vencer isso, e dizer por quanto)

    python baseline.py ../dados/campanha2/saida/janelas.csv --treino S1,S2 --teste S4
    python baseline.py ../dados/campanha_24-10-26/saida/janelas.csv            (sem particoes: ver aviso)

Dois baselines, ambos ajustados SO no treino e medidos no teste:
  maioria   sempre prediz a classe mais frequente do treino
  limiar    1 numero: compara a inclinacao da temperatura (--carac, padrao temp_incl_por_min) com um
            limiar escolhido no treino (o de maior MCC); so para 2 classes
Sem --treino/--teste (uma sessao so, como a campanha da AP2), os dois lados sao as MESMAS janelas:
e RESUBSTITUICAO, serve para ver a ordem de grandeza e NAO vale como resultado de teste.
Escreve saida/predicoes_baseline.csv (colunas particao, baseline, sessao, inicio, real, predito).
"""
import argparse, csv, os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, metricas

p = argparse.ArgumentParser()
p.add_argument("janelas")
p.add_argument("--treino", default="")
p.add_argument("--teste", default="")
p.add_argument("--carac", default="temp_incl_por_min", help="coluna do janelas.csv usada pelo limiar")
a = p.parse_args()

ws = [w for w in lib.ler_csv(a.janelas) if w["utilizavel"] == "1"]
if not ws:
    sys.exit("nenhuma janela utilizavel")
tr_s = [s for s in a.treino.split(",") if s]
te_s = [s for s in a.teste.split(",") if s]
resub = not tr_s and not te_s
if resub:
    treino = teste = ws
    print("AVISO: sem particoes -> RESUBSTITUICAO (treino = teste). Nao use este numero como resultado de teste.\n")
else:
    if not tr_s or not te_s:
        sys.exit("informe --treino E --teste")
    treino = [w for w in ws if w["sessao"] in tr_s]
    teste = [w for w in ws if w["sessao"] in te_s]
    if not treino or not teste:
        sys.exit("treino ou teste sem janelas utilizaveis")

classes = sorted({w["rotulo"] for w in ws})
print(f"# CT-25 · treino {len(treino)} janelas · teste {len(teste)} janelas · classes {classes}")
print("distribuicao no teste: " + ", ".join(f"{c}={n}" for c, n in sorted(Counter(w['rotulo'] for w in teste).items())))

preds = []                                      # (baseline, janela, predito)
# ---- maioria
maior = Counter(w["rotulo"] for w in treino).most_common(1)[0][0]
for w in teste:
    preds.append(("maioria", w, maior))
r = metricas.resumo([w["rotulo"] for w in teste], [maior] * len(teste), classes)
metricas.imprimir(r, f"\n== baseline 'maioria' (sempre '{maior}')")

# ---- limiar de 1 caracteristica
if len(classes) == 2:
    valor = lambda w: float(w[a.carac])
    vs = sorted({valor(w) for w in treino})
    melhor = None
    for lo, hi in zip(vs, vs[1:]):
        lim = (lo + hi) / 2
        for sinal, (c_alto, c_baixo) in enumerate([(classes[0], classes[1]), (classes[1], classes[0])]):
            pr = [c_alto if valor(w) > lim else c_baixo for w in treino]
            m = metricas.mcc(metricas.matriz([w["rotulo"] for w in treino], pr, classes)[1])
            if melhor is None or m > melhor[0]:
                melhor = (m, lim, c_alto, c_baixo)
    if melhor is None:
        print("\nlimiar: treino sem variacao na caracteristica; pulado")
    else:
        m_tr, lim, c_alto, c_baixo = melhor
        pr = [c_alto if valor(w) > lim else c_baixo for w in teste]
        for w, x in zip(teste, pr):
            preds.append(("limiar", w, x))
        r = metricas.resumo([w["rotulo"] for w in teste], pr, classes)
        metricas.imprimir(r, f"\n== baseline 'limiar': {a.carac} > {lim:.4f} -> '{c_alto}', senao '{c_baixo}'  (MCC no treino {m_tr:.3f})")
else:
    print(f"\nlimiar so para 2 classes (ha {len(classes)}); pulado")

caminho = os.path.join(os.path.dirname(os.path.abspath(a.janelas)), "predicoes_baseline.csv")
with open(caminho, "w", newline="", encoding="utf-8") as f:
    w_ = csv.writer(f, lineterminator="\n")
    w_.writerow(["particao", "baseline", "sessao", "inicio_hora", "real", "predito"])
    for b, w, x in preds:
        w_.writerow(["resubstituicao" if resub else "teste", b, w["sessao"], w["inicio_hora"], w["rotulo"], x])
print(f"\n-> {caminho}")
