# -*- coding: utf-8 -*-
"""
grade_taxa.py - grade de parametros do detector de taxa de variacao nas duas coletas da AP3

    python previsao/grade_taxa.py                 (grava dados/coleta_ap3_2/saida/grade_taxa.csv)

Roda o previsao/detectar.py em cada combinacao de limiar x janela x persistencia, nas duas
coletas, e avalia so o metodo "taxa", conferindo a DIRECAO do alarme:
  "ar desligado" -> sobe; "ar ligado" / "ar religado" -> desce.
Detectado = 1o alarme na direcao certa em [t - erro_s, t + 60 min].
Fora de evento = alarme (em qualquer direcao) fora da janela de todos os eventos.
As saidas de cada rodada vao para uma pasta temporaria, apagada no fim.
"""
import csv, itertools, os, shutil, subprocess, sys, tempfile
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLETAS = {
    "c1": ("dados/coleta_ap3", ["--previsoes", "dados/coleta_ap3/saida/previsao_ctx1/previsoes.csv"]),
    "c2": ("dados/coleta_ap3_2", []),
}
LIMIARES = [0.05, 0.10, 0.15, 0.17, 0.20]
JANELAS = [15, 20, 30]
PERSISTENCIAS = [1, 3, 5]
SAIDA = os.path.join(RAIZ, "dados", "coleta_ap3_2", "saida", "grade_taxa.csv")


def eventos(pasta):
    ev = []
    with open(os.path.join(RAIZ, pasta, "eventos_manual.csv"), newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            nome = ln["evento"].lower()
            d = "sobe" if "desligado" in nome else "desce" if "ligado" in nome else None
            if d:
                t = datetime.strptime(ln["instante"], "%Y-%m-%d %H:%M:%S").timestamp()
                ev.append((t, float(ln["erro_s"] or 0), d))
    return ev


EV = {c: eventos(p) for c, (p, _) in COLETAS.items()}
tmp = tempfile.mkdtemp(prefix="grade_taxa_")
linhas = []
try:
    for lim, jan, per in itertools.product(LIMIARES, JANELAS, PERSISTENCIAS):
        linha = {"limiar": lim, "janela_min": jan, "persistencia": per}
        atrasos = []
        for c, (pasta, extra) in COLETAS.items():
            o = os.path.join(tmp, f"{c}_{lim}_{jan}_{per}")
            subprocess.run([sys.executable, "previsao/detectar.py", pasta, "--mu0", "23",
                            "--taxa-limiar", str(lim), "--taxa-janela-min", str(jan),
                            "--taxa-persistencia", str(per), "-o", o] + extra,
                           cwd=RAIZ, check=True, capture_output=True)
            with open(os.path.join(o, "alarmes.csv"), newline="", encoding="utf-8") as f:
                al = [(float(r["ts"]), r["direcao"]) for r in csv.DictReader(f) if r["metodo"] == "taxa"]
            det = 0
            atrasos_c = []
            for t, e, d in EV[c]:
                ok = [ta for ta, da in al if t - e <= ta <= t + 3600 and da == d]
                if ok:
                    det += 1
                    atrasos.append((ok[0] - t) / 60)
                    atrasos_c.append((ok[0] - t) / 60)
            fora = sum(1 for ta, _ in al if not any(t - e <= ta <= t + 3600 for t, e, _ in EV[c]))
            linha[f"{c}_detectados"] = f"{det}/{len(EV[c])}"
            linha[f"{c}_fora_de_evento"] = fora
            atrasos_c.sort()
            linha[f"{c}_atraso_mediano_min"] = round(atrasos_c[len(atrasos_c) // 2], 1) if atrasos_c else ""
        atrasos.sort()
        linha["atraso_min_min"] = round(atrasos[0], 1) if atrasos else ""
        linha["atraso_max_min"] = round(atrasos[-1], 1) if atrasos else ""
        linha["atraso_mediano_min"] = round(atrasos[len(atrasos) // 2], 1) if atrasos else ""
        linhas.append(linha)
        print(f"limiar {lim:.2f} janela {jan:2d} persistencia {per} | c1 {linha['c1_detectados']} "
              f"fora {linha['c1_fora_de_evento']:3d} | c2 {linha['c2_detectados']} fora "
              f"{linha['c2_fora_de_evento']:3d} | atraso mediano {linha['atraso_mediano_min']} min", flush=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
with open(SAIDA, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    w.writerows(linhas)
print(f"-> {SAIDA}")
