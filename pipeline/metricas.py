# -*- coding: utf-8 -*-
"""
metricas.py - CT-25, CT-27, CT-28: matriz de confusao, revocacao/precisao por classe, MCC

    python metricas.py predicoes.csv                       (colunas: real,predito)
    python metricas.py predicoes.csv --alvo falha --prevalencia 0.002 --janelas-por-dia 144
    python metricas.py --matriz matriz.csv        (so a matriz de confusao, ex.: a do Model testing do Edge Impulse)

--matriz: CSV com a 1a linha ",classeA,classeB,..." (predito) e uma linha por classe real,
"classeA,n,n,...", em CONTAGENS (o Studio mostra porcentagens: multiplique pelo n de janelas
de cada classe do teste antes de digitar).

Como ler:
  acerto (accuracy)  engana quando uma classe e rara: "sempre normal" acerta 99% e nao pega falha
  revocacao (recall) das reais da classe, quantas o modelo achou. A DA CLASSE 'FALHA' E A QUE MANDA:
                     falha nao detectada e o erro mais caro
  precisao           dos alarmes da classe, quantos eram verdade. Depende da PREVALENCIA real
  MCC                -1..1; 0 = no nivel do acaso/baseline; usa as 4 celulas da matriz
  acerto balanceado  media das revocacoes; nao se deixa enganar pela classe majoritaria
  --prevalencia      precisao e alarmes falsos por dia PROJETADOS para a frequencia real da classe
                     alvo (o teste tem proporcao propria, a vida real tem outra): CT-28
"""
import argparse, csv, math, sys


def matriz(reais, preditos, classes=None):
    classes = classes or sorted(set(reais) | set(preditos))
    ix = {c: i for i, c in enumerate(classes)}
    cm = [[0] * len(classes) for _ in classes]
    for r, p_ in zip(reais, preditos):
        cm[ix[r]][ix[p_]] += 1
    return classes, cm


def mcc(cm):
    """MCC multiclasse (Gorodkin); com 2 classes e o MCC usual"""
    k = len(cm)
    s = sum(map(sum, cm))
    c = sum(cm[i][i] for i in range(k))
    t = [sum(cm[i]) for i in range(k)]                       # reais por classe
    p_ = [sum(cm[i][j] for i in range(k)) for j in range(k)]  # preditos por classe
    num = c * s - sum(t[i] * p_[i] for i in range(k))
    den = math.sqrt(s * s - sum(x * x for x in p_)) * math.sqrt(s * s - sum(x * x for x in t))
    return num / den if den else 0.0


def por_classe(cm):
    k = len(cm)
    out = []
    for i in range(k):
        real = sum(cm[i])
        pred = sum(cm[j][i] for j in range(k))
        vp = cm[i][i]
        fp = pred - vp
        fn = real - vp
        vn = sum(map(sum, cm)) - vp - fp - fn
        out.append({"n": real, "revocacao": vp / real if real else None, "precisao": vp / pred if pred else None,
                    "especificidade": vn / (vn + fp) if (vn + fp) else None, "vp": vp, "fp": fp, "fn": fn, "vn": vn})
    return out


def resumo(reais, preditos, classes=None):
    classes, cm = matriz(reais, preditos, classes)
    return resumo_de_matriz(classes, cm)


def ler_matriz(caminho):
    """CSV ',c1,c2,...' + linhas 'real,n1,n2,...' -> (classes, cm); confere que e quadrada"""
    with open(caminho, newline="", encoding="utf-8") as f:
        linhas = [l for l in csv.reader(f) if l]
    classes = [c.strip() for c in linhas[0][1:]]
    cm = [[int(float(x)) for x in l[1:]] for l in linhas[1:]]
    if len(cm) != len(classes) or any(len(l) != len(classes) for l in cm):
        raise SystemExit("matriz nao e quadrada: use as mesmas classes nas linhas e nas colunas")
    if [l[0].strip() for l in linhas[1:]] != classes:
        raise SystemExit("as linhas (real) tem que vir na mesma ordem das colunas (predito)")
    return classes, cm


def resumo_de_matriz(classes, cm):
    pc = por_classe(cm)
    n = sum(map(sum, cm))
    revs = [x["revocacao"] for x in pc if x["revocacao"] is not None]
    return {"classes": classes, "cm": cm, "por_classe": pc, "n": n,
            "acerto": sum(cm[i][i] for i in range(len(cm))) / n if n else 0.0,
            "acerto_balanceado": sum(revs) / len(revs) if revs else 0.0, "mcc": mcc(cm)}


def imprimir(r, titulo=""):
    cl = r["classes"]
    if titulo:
        print(titulo)
    print("matriz de confusao (linha = real, coluna = predito)")
    print(f"{'':<18}" + "".join(f"{c[:14]:>16}" for c in cl))
    for c, lin in zip(cl, r["cm"]):
        print(f"{c[:17]:<18}" + "".join(f"{v:>16}" for v in lin))
    f = lambda v: "   --" if v is None else f"{v:5.3f}"
    print(f"\n{'classe':<18}{'n real':>8}{'revocacao':>11}{'precisao':>10}")
    for c, x in zip(cl, r["por_classe"]):
        print(f"{c[:17]:<18}{x['n']:>8}{f(x['revocacao']):>11}{f(x['precisao']):>10}")
    print(f"\nn={r['n']}   acerto {r['acerto']:.3f}   acerto balanceado {r['acerto_balanceado']:.3f}   MCC {r['mcc']:.3f}")


def projetar(rev, esp, prevalencia, janelas_por_dia):
    """precisao e falsos alarmes/dia se a classe alvo tem 'prevalencia' das janelas"""
    vp, fp = rev * prevalencia, (1 - esp) * (1 - prevalencia)
    return (vp / (vp + fp) if (vp + fp) else None), fp * janelas_por_dia


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("csv", nargs="?", help="CSV com colunas real,predito")
    p.add_argument("--matriz", help="CSV com a matriz de confusao (contagens) em vez de predicoes")
    p.add_argument("--alvo", help="classe a projetar (ex.: falha)")
    p.add_argument("--prevalencia", type=float, help="fracao real de janelas da classe alvo (0-1)")
    p.add_argument("--janelas-por-dia", type=float, default=144, help="janelas avaliadas por dia (padrao 144 = 1 a cada 10 min)")
    a = p.parse_args()
    if a.matriz:
        r = resumo_de_matriz(*ler_matriz(a.matriz))
    elif a.csv:
        with open(a.csv, newline="", encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
        r = resumo([x["real"] for x in linhas], [x["predito"] for x in linhas])
    else:
        sys.exit("informe predicoes.csv ou --matriz matriz.csv")
    imprimir(r)
    if a.alvo:
        if a.alvo not in r["classes"] or a.prevalencia is None:
            sys.exit(f"--alvo precisa ser uma das classes {r['classes']} e vir com --prevalencia")
        x = r["por_classe"][r["classes"].index(a.alvo)]
        pr, fa = projetar(x["revocacao"] or 0, x["especificidade"] or 0, a.prevalencia, a.janelas_por_dia)
        print(f"\nCT-28 · prevalencia assumida {a.prevalencia:g} da classe '{a.alvo}'")
        print(f"  precisao projetada   {'--' if pr is None else f'{pr:.3f}'}")
        print(f"  alarmes falsos/dia   {fa:.2f}   (a {a.janelas_por_dia:g} janelas/dia)")
