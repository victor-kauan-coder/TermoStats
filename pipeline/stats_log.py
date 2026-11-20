# -*- coding: utf-8 -*-
"""
stats_log.py - estatisticas de um log serial do ESP32 (CT-01R, CT-34, CT-35, CT-36, CT-38, CT-39)

Le linhas com pares chave=valor, em qualquer lugar da linha (o "contrato de log" esta no roteiro):
    [M] t_ms=612345 dsp_us=820 inf_us=3100 heap_free=187000 heap_min=171000 boot=2
    [C] ciclo=7 t_ms=4200000

    python stats_log.py log.txt --chave inf_us --chave dsp_us
    python stats_log.py log.txt --chave inf_us --limite-p95 inf_us=15000       (p95 <= 10% do passo de 150 s? ajuste)
    python stats_log.py log.txt --intervalos t_ms --esperado 600000 --tolerancia 0.10 --linha "[C]"   (CT-01R)
    python stats_log.py log.txt --tendencia heap_min --tempo t_ms               (CT-38: cai com o tempo?)
    python stats_log.py log.txt --reinicios boot                                (CT-39: quantas vezes o boot mudou)

Por chave: n, min, mediana, p95, max, media. p95 = percentil 95 por interpolacao linear.
--intervalos: diferenca entre valores consecutivos (N linhas dao N-1 intervalos); mostra quantos
              caem em esperado +- tolerancia e a MAIOR sequencia consecutiva dentro da faixa.
--tendencia : inclinacao por minimo quadrados (unidade/hora) e queda total primeiro->ultimo.
"""
import argparse, re, statistics, sys

PAR = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(-?\d+(?:\.\d+)?)")


def percentil(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def ler(caminho, prefixo=None):
    linhas = []
    with open(caminho, encoding="utf-8", errors="replace") as f:
        for ln in f:
            if prefixo and prefixo not in ln:
                continue
            d = {k: float(v) for k, v in PAR.findall(ln)}
            if d:
                linhas.append(d)
    return linhas


def resumo(valores):
    return {"n": len(valores), "min": min(valores), "mediana": statistics.median(valores),
            "p95": percentil(valores, 0.95), "max": max(valores), "media": sum(valores) / len(valores)}


def tendencia(tempo_s, valores):
    n = len(valores)
    tm, vm = sum(tempo_s) / n, sum(valores) / n
    sxx = sum((t - tm) ** 2 for t in tempo_s)
    inc = sum((t - tm) * (v - vm) for t, v in zip(tempo_s, valores)) / sxx if sxx else 0.0
    return inc * 3600.0


def maior_sequencia(flags):
    melhor = atual = 0
    for f in flags:
        atual = atual + 1 if f else 0
        melhor = max(melhor, atual)
    return melhor


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("log")
    p.add_argument("--linha", help="so linhas que contem este texto (ex.: '[M]')")
    p.add_argument("--chave", action="append", default=[], help="chave a resumir; pode repetir")
    p.add_argument("--limite-p95", action="append", default=[], metavar="CHAVE=VALOR", help="p95 tem que ser <= VALOR")
    p.add_argument("--intervalos", metavar="CHAVE", help="intervalos entre valores consecutivos desta chave (ms)")
    p.add_argument("--esperado", type=float, help="intervalo esperado, na unidade da chave")
    p.add_argument("--tolerancia", type=float, default=0.10, help="fracao (padrao 0,10)")
    p.add_argument("--tendencia", metavar="CHAVE")
    p.add_argument("--tempo", default="t_ms", help="chave de tempo em ms para --tendencia (padrao t_ms)")
    p.add_argument("--reinicios", metavar="CHAVE", help="conta mudancas desta chave (ex.: boot)")
    a = p.parse_args()
    dados = ler(a.log, a.linha)
    print(f"# {a.log} · {len(dados)} linhas com chave=valor")
    ruim = False

    for k in a.chave:
        v = [d[k] for d in dados if k in d]
        if not v:
            print(f"\n{k}: nenhuma ocorrencia")
            ruim = True
            continue
        r = resumo(v)
        print(f"\n{k}: n={r['n']}  min={r['min']:g}  mediana={r['mediana']:g}  p95={r['p95']:g}  max={r['max']:g}  media={r['media']:.2f}")
    for par in a.limite_p95:
        k, lim = par.split("=")
        v = [d[k] for d in dados if k in d]
        p95 = percentil(v, 0.95) if v else None
        ok = p95 is not None and p95 <= float(lim)
        print(f"limite p95({k}) <= {lim}: {'p95=' + format(p95, 'g') if p95 is not None else 'sem dados'}  {'ATENDE' if ok else 'NAO ATENDE'}")
        ruim |= not ok

    if a.intervalos:
        v = [d[a.intervalos] for d in dados if a.intervalos in d]
        iv = [y - x for x, y in zip(v, v[1:])]
        if not iv:
            print("\nintervalos: sem dados"); ruim = True
        else:
            r = resumo(iv)
            print(f"\nintervalos de {a.intervalos}: {len(v)} linhas -> {len(iv)} intervalos  min={r['min']:g}  "
                  f"mediana={r['mediana']:g}  max={r['max']:g}")
            if a.esperado:
                dentro = [abs(x - a.esperado) <= a.tolerancia * a.esperado for x in iv]
                print(f"  dentro de {a.esperado:g} +-{a.tolerancia:.0%}: {sum(dentro)}/{len(iv)}   "
                      f"maior sequencia consecutiva: {maior_sequencia(dentro)}")

    if a.tendencia:
        pts = [(d[a.tempo] / 1000.0, d[a.tendencia]) for d in dados if a.tendencia in d and a.tempo in d]
        if len(pts) < 3:
            print(f"\ntendencia: dados insuficientes ({len(pts)} pontos)"); ruim = True
        else:
            t, v = zip(*pts)
            print(f"\ntendencia de {a.tendencia} em {(t[-1] - t[0]) / 3600:.2f} h ({len(v)} pontos): "
                  f"{tendencia(t, v):+.1f} /hora   primeiro={v[0]:g}  ultimo={v[-1]:g}  queda total={v[0] - v[-1]:g}")

    if a.reinicios:
        v = [d[a.reinicios] for d in dados if a.reinicios in d]
        mud = sum(1 for x, y in zip(v, v[1:]) if y != x)
        print(f"\nreinicios (mudancas de {a.reinicios}): {mud}   (valores vistos: {sorted(set(v))})")
    sys.exit(1 if ruim else 0)
