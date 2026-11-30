# -*- coding: utf-8 -*-
"""
avaliar.py - CT-21, CT-25, CT-27 e CT-29: previsao da temperatura h min a frente, sem treino

    python previsao/avaliar.py dados/coleta/saida/leituras.csv --validacao-ate "2026-12-03 00:00"
    python previsao/avaliar.py LEITURAS.csv --modelos persistencia,tendencia,chronos-bolt-tiny,chronos-bolt-small
    python previsao/avaliar.py LEITURAS.csv --horizonte-min 10 --contexto-h 6 --saida /tmp/aval

Entrada : o leituras.csv do pipeline/limpar.py (colunas id, ts, temp_c). Uma coleta da API
          vira esse arquivo com integracao/importar_api.py seguido de pipeline/limpar.py.
Saida   : PASTA/previsoes.csv  uma linha por origem e modelo (previsto, real, erro, conjunto)
          PASTA/metricas.csv   MAE, RMSE, erro maximo, cobertura p10-p90 e tempo, por modelo
          e a tabela de metricas impressa no terminal, com o hash da entrada (CT-26).

Como funciona (DP-17: nenhum modelo e treinado com os dados da equipe):
  - cada leitura e uma ORIGEM: o "agora" de uma previsao;
  - a entrada da origem e montada por preparar_entrada (termolog/backend/previsoes/serie.py),
    A MESMA funcao do servidor (paridade do RF-11): so leituras ate a origem, das ultimas
    --contexto-h horas, numa grade cujo passo e a mediana dos intervalos DESSA janela (ou
    --passo-s). Ponto sem leitura e lacuna (None/NaN): nada e interpolado;
  - o alvo e a leitura mais proxima de origem + passos x passo, a no maximo meio passo.
    Origem sem leitura no alvo nao conta (o alvo precisa ser medido);
  - a origem conta com >= --minimo-leituras leituras (o criterio do servidor, padrao 3),
    contexto >= --completude-min (padrao 0,8 = 80 %, proposta do CT-21; o servidor usa 0) e
    horizonte efetivo (passos x passo) a no maximo 25 % do pedido (como o servidor);
  - --validacao-ate separa as origens: validacao = alvo antes do corte; teste = origem no
    corte ou depois (aberto uma vez); "fronteira" = origem antes e alvo depois do corte,
    fica de fora das metricas. Sem a opcao, tudo e "teste";
  - trecho "rapido" = a temperatura ja vinha mudando: |atual - leitura de h atras| >=
    --limiar-rapida (padrao 0,5 C, proposta). So usa o passado, para nao favorecer nenhum
    modelo. O modelo usa so a temperatura; a previsao nao mexe no controle do AC (DP-17).

Persistencia e tendencia usam so a biblioteca padrao. O Chronos-Bolt precisa de
previsao/requirements.txt (torch so de CPU + chronos-forecasting).
"""
import argparse, bisect, csv, hashlib, math, os, sys, time
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(RAIZ, "termolog", "backend"))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))

import lib  # noqa: E402  (pipeline/lib.py: instante no fuso local)
from previsoes.previsor import (  # noqa: E402
    CONTEXTO_MAXIMO_CHRONOS,
    VARIANTES_CHRONOS,
    criar_previsor,
)
from previsoes.serie import preparar_entrada  # noqa: E402

CAMPOS_PREVISOES = ["modelo", "conjunto", "ts_base", "data_hora_base", "ts_alvo", "passo_s",
                    "atual", "p10", "p50", "p90", "real", "erro", "rapida", "duracao_ms"]
CAMPOS_METRICAS = ["modelo", "conjunto", "trecho", "n", "mae", "rmse", "erro_max",
                   "mae_sobre_persistencia", "cobertura_p10_p90", "tempo_mediana_ms",
                   "tempo_p95_ms"]


def ler_leituras(caminho, sensor=None):
    """(ts, temp_c) de um sensor, em ordem de ts; mesmo ts repetido fica a ultima linha
    (como no servidor, que ordena por data_hora e id e fica com a mais recente)."""
    with open(caminho, newline="", encoding="utf-8") as f:
        linhas = [l for l in csv.DictReader(f) if l.get("temp_c") not in (None, "")]
    ids = sorted({l["id"] for l in linhas})
    if sensor is None:
        if len(ids) > 1:
            raise SystemExit(f"ERRO: varios sensores no arquivo ({', '.join(ids)}); use --sensor")
        sensor = ids[0] if ids else None
    por_ts = {}
    for l in linhas:
        if l["id"] == sensor:
            por_ts[float(l["ts"])] = float(l["temp_c"])
    return sensor, sorted(por_ts.items())


def hash_arquivo(caminho):
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def quando(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def data_hora(ts):
    """Data e hora locais, com o deslocamento do fuso (a coleta dura dias)."""
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def leitura_no_alvo(instantes, leituras, alvo, folga):
    """Leitura mais proxima de `alvo`, a no maximo `folga` s; empate fica a anterior."""
    j = bisect.bisect_left(instantes, alvo)
    real, melhor = None, None
    for k in (j - 1, j):
        if 0 <= k < len(instantes):
            d = abs(instantes[k] - alvo)
            if d <= folga and (melhor is None or d < melhor):
                real, melhor = leituras[k][1], d
    return real


def origens(leituras, contexto_s, horizonte_s, passo_s=None, minimo_leituras=3,
            completude_min=0.0):
    """Uma origem por leitura com passo conhecido, alvo medido e contexto suficiente.

    Devolve (lista de (i, entrada, real), descartes). A entrada so usa leituras[:i+1].
    """
    instantes = [ts for ts, _ in leituras]
    descartes = {"passo_indefinido": 0, "sem_alvo": 0, "contexto_incompleto": 0}
    saida = []
    for i, (ts, _) in enumerate(leituras):
        inicio = bisect.bisect_left(instantes, ts - contexto_s)
        janela = [(quando(t), v) for t, v in leituras[inicio:i + 1]]
        entrada = preparar_entrada(janela, contexto_s, horizonte_s, passo_s,
                                   CONTEXTO_MAXIMO_CHRONOS)
        if entrada is None:
            descartes["passo_indefinido"] += 1
            continue
        alvo = ts + entrada.passos * entrada.passo_s
        real = leitura_no_alvo(instantes, leituras, alvo, entrada.passo_s / 2)
        if real is None:
            descartes["sem_alvo"] += 1
            continue
        if not entrada.suficiente(minimo_leituras, completude_min):
            descartes["contexto_incompleto"] += 1
            continue
        saida.append((i, entrada, real))
    return saida, descartes


def conjunto_de(ts, ts_alvo, corte):
    if corte is None or ts >= corte:
        return "teste"
    return "validacao" if ts_alvo < corte else "fronteira"


def variacao_recente(entrada):
    """|atual - valor de h atras| na grade (so passado); None se o ponto for lacuna."""
    k = len(entrada.grade) - 1 - entrada.passos
    if k < 0 or entrada.grade[k] is None:
        return None
    return abs(entrada.grade[-1] - entrada.grade[k])


def percentil(valores, p):
    if not valores:
        return None
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p
    a, b = math.floor(k), math.ceil(k)
    return ordenados[a] + (ordenados[b] - ordenados[a]) * (k - a)


def metricas(linhas, mae_persistencia=None):
    erros = [l["erro"] for l in linhas]
    if not erros:
        return None
    mae = sum(abs(e) for e in erros) / len(erros)
    tempos = [l["duracao_ms"] for l in linhas]
    # Previsor pontual (p10 = p90 sempre): cobertura nao se aplica.
    pontual = all(l["p10"] == l["p90"] for l in linhas)
    return {
        "n": len(erros),
        "mae": mae,
        "rmse": math.sqrt(sum(e * e for e in erros) / len(erros)),
        "erro_max": max(abs(e) for e in erros),
        "mae_sobre_persistencia": (mae / mae_persistencia) if mae_persistencia else None,
        "cobertura_p10_p90": None if pontual else
        sum(l["p10"] <= l["real"] <= l["p90"] for l in linhas) / len(linhas),
        "tempo_mediana_ms": percentil(tempos, 0.5),
        "tempo_p95_ms": percentil(tempos, 0.95),
    }


def parametros_do_modelo(previsor):
    """Numero de parametros do Chronos-Bolt (ja carregado), ou 0 para os baselines."""
    pipeline = getattr(previsor, "_pipelines", {}).get(previsor.nome)
    if pipeline is None:
        return 0
    return sum(p.numel() for p in pipeline.model.parameters())


def fmt(v, casas=3):
    if v is None:
        return "-"
    return f"{v:.{casas}f}" if isinstance(v, float) else str(v)


def main(argv=None):
    p = argparse.ArgumentParser(description="Avaliacao da previsao sem treino (DP-17)")
    p.add_argument("leituras", help="leituras.csv do pipeline/limpar.py")
    p.add_argument("--sensor", help="id do sensor (coluna id), se o arquivo tiver mais de um")
    p.add_argument("--modelos", default="persistencia,tendencia,chronos-bolt-tiny",
                   help="lista separada por virgula: persistencia, tendencia, "
                        + ", ".join(VARIANTES_CHRONOS))
    p.add_argument("--horizonte-min", type=float, default=30.0)
    p.add_argument("--contexto-h", type=float, default=24.0)
    p.add_argument("--passo-s", type=float,
                   help="padrao: mediana dos intervalos da janela de cada origem (como o servidor)")
    p.add_argument("--minimo-leituras", type=int, default=3, help="o mesmo do servidor")
    p.add_argument("--completude-min", type=float, default=0.8,
                   help="fracao minima da grade com leitura (CT-21; o servidor usa 0)")
    p.add_argument("--validacao-ate",
                   help="corte validacao/teste: AAAA-MM-DD HH:MM[:SS] no fuso local, ou epoch")
    p.add_argument("--limiar-rapida", type=float, default=0.5,
                   help="|atual - leitura de h atras| em C para o trecho 'rapida'")
    p.add_argument("--saida", help="pasta de saida (padrao: ao lado do leituras.csv, em previsao/)")
    a = p.parse_args(argv)

    sensor, leituras = ler_leituras(a.leituras, a.sensor)
    if len(leituras) < 3:
        raise SystemExit(f"ERRO: so {len(leituras)} leituras do sensor {sensor}")
    horizonte_s, contexto_s = a.horizonte_min * 60, a.contexto_h * 3600
    corte = lib.instante(a.validacao_ate) if a.validacao_ate else None
    lista, descartes = origens(leituras, contexto_s, horizonte_s, a.passo_s,
                               a.minimo_leituras, a.completude_min)
    saida = a.saida or os.path.join(os.path.dirname(os.path.abspath(a.leituras)), "previsao")
    os.makedirs(saida, exist_ok=True)

    print(f"# Avaliacao da previsao · sensor {sensor} · {len(leituras)} leituras")
    print(f"entrada       {a.leituras}  sha256={hash_arquivo(a.leituras)[:16]}")
    print(f"periodo       {data_hora(leituras[0][0])} .. {data_hora(leituras[-1][0])} "
          f"({(leituras[-1][0] - leituras[0][0]) / 3600:.1f} h)")
    print(f"origens       {len(lista)} validas; descartadas: passo indefinido "
          f"{descartes['passo_indefinido']}, sem alvo medido {descartes['sem_alvo']}, "
          f"contexto incompleto ou horizonte fora {descartes['contexto_incompleto']}")
    if not lista:
        raise SystemExit("ERRO: nenhuma origem valida (coleta curta demais para o contexto e o horizonte?)")
    passos_vistos = sorted({round(e.passo_s, 1) for _, e, _ in lista})
    e0 = lista[-1][1]
    print(f"passo         {'configurado' if a.passo_s else 'mediana da janela de cada origem'}: "
          f"{', '.join(f'{x:g}' for x in passos_vistos[:8])}{' ...' if len(passos_vistos) > 8 else ''} s")
    print(f"horizonte     {a.horizonte_min:g} min = {e0.passos} passos na ultima origem")
    print(f"contexto      {a.contexto_h:g} h pedido; {e0.pontos} pontos = "
          f"{(e0.pontos - 1) * e0.passo_s / 3600:.2f} h efetivas na ultima origem "
          f"(limite de {CONTEXTO_MAXIMO_CHRONOS} pontos); minimo {a.minimo_leituras} leituras, "
          f"completude >= {a.completude_min:.0%}")
    if corte is not None:
        cont = {}
        for i, e, _ in lista:
            ts = leituras[i][0]
            c = conjunto_de(ts, ts + e.passos * e.passo_s, corte)
            cont[c] = cont.get(c, 0) + 1
        print(f"separacao     corte {data_hora(corte)} (epoch {corte:.0f}): validacao "
              f"{cont.get('validacao', 0)}, fronteira {cont.get('fronteira', 0)} (fora das "
              f"metricas), teste {cont.get('teste', 0)}")

    todas = []
    resumo_modelos = []
    for nome in [m.strip() for m in a.modelos.split(",") if m.strip()]:
        primeira = lista[0][1]
        carga = time.perf_counter()
        try:
            previsor = criar_previsor(nome)
            previsor.prever(primeira.grade, primeira.passo_s, primeira.passos)   # carrega fora da medida
        except (ImportError, OSError) as erro:
            print(f"AVISO: {nome} pulado: {erro} (instale previsao/requirements.txt; "
                  f"os pesos vem do Hugging Face no primeiro uso)")
            continue
        carga_s = time.perf_counter() - carga
        for i, e, real in lista:
            ts, atual = leituras[i]
            ts_alvo = ts + e.passos * e.passo_s
            t0 = time.perf_counter()
            q = previsor.prever(e.grade, e.passo_s, e.passos)
            dur = (time.perf_counter() - t0) * 1000
            variacao = variacao_recente(e)
            todas.append({
                "modelo": nome, "conjunto": conjunto_de(ts, ts_alvo, corte),
                "ts_base": ts, "data_hora_base": data_hora(ts), "ts_alvo": ts_alvo,
                "passo_s": e.passo_s, "atual": atual, "p10": q.p10, "p50": q.p50, "p90": q.p90,
                "real": real, "erro": real - q.p50,
                "rapida": None if variacao is None else variacao >= a.limiar_rapida,
                "duracao_ms": dur,
            })
        resumo_modelos.append((nome, parametros_do_modelo(previsor), carga_s))

    with open(os.path.join(saida, "previsoes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_PREVISOES)
        w.writeheader()
        for l in todas:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in l.items()})

    trechos = (("tudo", lambda l: True), ("rapida", lambda l: l["rapida"] is True),
               ("estavel", lambda l: l["rapida"] is False))
    tabela = []
    for conjunto in ("validacao", "teste"):
        for trecho, filtro in trechos:
            base = [l for l in todas if l["modelo"] == "persistencia" and l["conjunto"] == conjunto
                    and filtro(l)]
            mae_p = metricas(base)["mae"] if base else None
            for nome, *_ in resumo_modelos:
                sel = [l for l in todas if l["modelo"] == nome and l["conjunto"] == conjunto
                       and filtro(l)]
                m = metricas(sel, mae_p)
                if m:
                    tabela.append({"modelo": nome, "conjunto": conjunto, "trecho": trecho, **m})

    with open(os.path.join(saida, "metricas.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_METRICAS)
        w.writeheader()
        for l in tabela:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in l.items()})

    print()
    print("| modelo | conjunto | trecho | n | MAE (C) | RMSE (C) | erro max (C) | MAE / persist. "
          "| cobertura p10-p90 | tempo mediana (ms) | tempo p95 (ms) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for l in tabela:
        print(f"| {l['modelo']} | {l['conjunto']} | {l['trecho']} | {l['n']} | {fmt(l['mae'])} "
              f"| {fmt(l['rmse'])} | {fmt(l['erro_max'])} | {fmt(l['mae_sobre_persistencia'], 2)} "
              f"| {fmt(l['cobertura_p10_p90'], 2)} | {fmt(l['tempo_mediana_ms'], 2)} "
              f"| {fmt(l['tempo_p95_ms'], 2)} |")
    print()
    for nome, parametros, carga_s in resumo_modelos:
        print(f"{nome:20s} parametros={parametros:,}  carga={carga_s:.1f} s")
    print(f"\nsaida: {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
