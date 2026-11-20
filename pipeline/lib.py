# -*- coding: utf-8 -*-
"""
lib.py - funcoes comuns do pipeline da AP3 (so biblioteca padrao do Python)

Convencoes:
  - todo instante e epoch em segundos; texto de hora e no fuso LOCAL do computador;
  - uma "campanha" e uma PASTA com mensagens*.csv (saida do gravador.py), mais, se houver,
    sessoes.csv e eventos_manual.csv; os arquivos gerados vao para PASTA/saida/;
  - lacunas nunca sao interpoladas.
"""
import csv, glob, json, os
from datetime import datetime

FAIXA_TEMP = (-40.0, 80.0)        # faixa de operacao do DHT22
FAIXA_UMID = (0.0, 100.0)
ESTADOS = {"ac_ligado": "ar_ligado", "ac_desligado": "ar_desligado"}   # eventos que mudam o rotulo


def hora(t):
    return datetime.fromtimestamp(t).strftime("%H:%M:%S")


def instante(txt):
    """epoch (numero) ou 'AAAA-MM-DD HH:MM[:SS]' no fuso local -> epoch"""
    txt = str(txt).strip()
    try:
        return float(txt)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(txt, fmt).timestamp()
        except ValueError:
            pass
    raise ValueError(f"instante invalido: {txt!r} (use epoch ou 'AAAA-MM-DD HH:MM:SS')")


def pasta_da_campanha(caminho):
    """aceita a pasta ou um mensagens.csv dentro dela; devolve (pasta, [arquivos de mensagens])"""
    if os.path.isfile(caminho):
        return os.path.dirname(os.path.abspath(caminho)), [caminho]
    arqs = sorted(glob.glob(os.path.join(caminho, "mensagens*.csv")))
    if not arqs:
        raise SystemExit(f"nenhum mensagens*.csv em {caminho}")
    return caminho, arqs


def pasta_saida(pasta):
    saida = os.path.join(pasta, "saida")
    os.makedirs(saida, exist_ok=True)
    return saida


# ----------------------------------------------------------------- 1. mensagens do gravador
def ler_mensagens(arquivos):
    """Le os mensagens*.csv. Devolve um dict:
       linhas      total de linhas de dados lidas
       telemetria  [dict(arquivo, linha, t_chegada, id, seq, boot, ts, temp, umid, rssi, payload)]
       status      [(t_chegada, no, payload)]
       eventos     [dict(ts, evento, erro_s, obs, fonte)]   (do topico .../eventos)
       outros      linhas de topico desconhecido
       ilegiveis   [(arquivo, linha, tipo, motivo, payload)]   payload que nao segue o contrato
    """
    r = {"linhas": 0, "telemetria": [], "status": [], "eventos": [], "outros": 0, "ilegiveis": []}
    for arq in arquivos:
        with open(arq, newline="", encoding="utf-8") as f:
            for n, ln in enumerate(csv.DictReader(f), start=2):
                r["linhas"] += 1
                partes = ln["topico"].split("/")
                tipo, tc, bruto = partes[-1], float(ln["t_chegada"]), ln["payload"]
                if tipo == "status":
                    r["status"].append((tc, f"{partes[1]}-{partes[2]}", bruto))
                elif tipo == "telemetria":
                    try:
                        d = json.loads(bruto)
                        ts = d.get("ts")
                        r["telemetria"].append({
                            "arquivo": os.path.basename(arq), "linha": n, "t_chegada": tc,
                            "id": d["id"], "seq": int(d["seq"]), "boot": d.get("boot"),
                            "ts": None if ts is None else float(ts),
                            "temp": d.get("temp_c"), "umid": d.get("umid_pct"),
                            "rssi": d.get("rssi_dbm"), "payload": bruto})
                    except (ValueError, KeyError, TypeError, AttributeError) as e:
                        r["ilegiveis"].append((os.path.basename(arq), n, tipo, f"fora do contrato: {e!r}", bruto))
                elif tipo == "eventos":
                    try:
                        d = json.loads(bruto)
                        ts = d.get("ts")
                        r["eventos"].append({"ts": tc if ts is None else float(ts), "evento": d["evento"],
                                             "erro_s": float(d.get("erro_s", 0)), "obs": d.get("obs", ""),
                                             "fonte": "mqtt"})
                    except (ValueError, KeyError, TypeError, AttributeError) as e:
                        r["ilegiveis"].append((os.path.basename(arq), n, tipo, f"fora do contrato: {e!r}", bruto))
                else:
                    r["outros"] += 1
    return r


# ----------------------------------------------------------------- 2. eventos e sessoes
def carregar_eventos(pasta, eventos_mqtt=()):
    """junta os eventos do broker com PASTA/eventos_manual.csv (instante,evento,erro_s,observador,obs)"""
    ev = list(eventos_mqtt)
    manual = os.path.join(pasta, "eventos_manual.csv")
    if os.path.exists(manual):
        with open(manual, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                ev.append({"ts": instante(ln["instante"]), "evento": ln["evento"],
                           "erro_s": float(ln.get("erro_s") or 0), "obs": ln.get("obs", ""),
                           "fonte": "manual"})
    # o mesmo evento anotado por dois caminhos (mqtt e manual no mesmo segundo) nao conta duas vezes
    vistos, unicos = set(), []
    for e in sorted(ev, key=lambda e: e["ts"]):
        chave = (e["evento"], round(e["ts"]))
        if chave not in vistos:
            vistos.add(chave); unicos.append(e)
    return unicos


def carregar_sessoes(pasta, tmin, tmax, estado_inicial=None):
    """PASTA/sessoes.csv: sessao,inicio,fim,estado_inicial,posicao_no,obs. Sem o arquivo: uma sessao S1."""
    caminho = os.path.join(pasta, "sessoes.csv")
    if not os.path.exists(caminho):
        return [{"sessao": "S1", "inicio": tmin, "fim": tmax, "estado_inicial": estado_inicial}]
    out = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            est = (ln.get("estado_inicial") or "").strip() or None
            if est and est not in ESTADOS.values():
                raise SystemExit(f"sessoes.csv: estado_inicial {est!r} invalido ({'/'.join(ESTADOS.values())})")
            out.append({"sessao": ln["sessao"], "inicio": instante(ln["inicio"]), "fim": instante(ln["fim"]),
                        "estado_inicial": est})
    return sorted(out, key=lambda s: s["inicio"])


def sessao_de(sessoes, ts):
    for s in sessoes:
        if s["inicio"] <= ts <= s["fim"]:
            return s["sessao"]
    return None


# ----------------------------------------------------------------- 3. rotulos
def rotular_estado(t0, t1, margem, eventos, estado_inicial):
    """Rotulo de ESTADO da janela [t0, t1). Devolve (rotulo, motivo).
    Pura = nenhum evento de estado dentro de [t0 - m, t1 + m], com m = max(margem, erro_s do evento).
    Com evento dentro: 'transicao'. Sem estado conhecido antes da janela: 'sem_rotulo'."""
    est = [e for e in eventos if e["evento"] in ESTADOS]
    for e in est:
        m = max(margem, e["erro_s"])
        if t0 - m <= e["ts"] <= t1 + m:
            return "transicao", "evento de estado perto da janela"
    atual = estado_inicial
    for e in est:
        if e["ts"] <= t0:
            atual = ESTADOS[e["evento"]]
    return (atual, "") if atual else ("sem_rotulo", "sem estado inicial nem evento antes da janela")


def rotular_horizonte(t0, t1, margem, eventos, alvo, horizonte):
    """Rotulo de EVENTO + HORIZONTE: 'antes_do_evento' se o evento-alvo cai em (t1+m, t1+horizonte];
    'ambigua' se cai dentro da janela (com margem); 'sem_evento' nos demais casos."""
    antes = False
    for e in eventos:
        if e["evento"] != alvo:
            continue
        m = max(margem, e["erro_s"])
        if t0 - m <= e["ts"] <= t1 + m:
            return "ambigua", "o evento cai dentro da janela"
        if t1 + m < e["ts"] <= t1 + horizonte:
            antes = True
    return ("antes_do_evento", "") if antes else ("sem_evento", "")


# ----------------------------------------------------------------- 4. caracteristicas da janela
def caracteristicas(ts, valores):
    """media, inclinacao (unidade/min, minimos quadrados), amplitude (max-min), desvio (populacional, ddof=0).
    Tudo calculavel no no com acumuladores (soma, soma dos quadrados, soma de t*v)."""
    n = len(valores)
    if n < 2:
        return None
    media = sum(valores) / n
    tm = sum(ts) / n
    sxx = sum((t - tm) ** 2 for t in ts)
    sxy = sum((t - tm) * (v - media) for t, v in zip(ts, valores))
    incl = 60.0 * sxy / sxx if sxx else 0.0
    desvio = (sum((v - media) ** 2 for v in valores) / n) ** 0.5
    return {"media": media, "incl": incl, "amp": max(valores) - min(valores), "desvio": desvio}


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
