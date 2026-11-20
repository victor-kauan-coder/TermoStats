# -*- coding: utf-8 -*-
"""
test_pipeline.py - testa o pipeline com dados SINTETICOS de 3 sessoes (a campanha da AP2 so tem 1)

    python -m unittest test_pipeline -v        (dentro de pipeline/)

Cada teste monta uma campanha em pasta temporaria, roda os scripts como o usuario roda e confere
contagens conhecidas. Cobre: duplicata entre dois gravadores, ts nulo, sem_grandezas, evento por
MQTT, rotulo por estado, nada interpolado, determinismo (hash), vazamento aprovado e reprovado,
e as formulas de metricas.
"""
import csv, hashlib, json, os, subprocess, sys, tempfile, unittest
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
T0 = datetime(2026, 11, 28, 14, 0, 0).timestamp()          # base fixa (fuso local)


def roda(script, *args):
    return subprocess.run([sys.executable, "-I", os.path.join(AQUI, script), *args],
                          capture_output=True, text=True)


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def msg(tc, topico, payload):
    return [f"{tc:.3f}", "00:00:00", topico, "0", payload if isinstance(payload, str) else json.dumps(payload)]


def campanha(pasta, sessoes=((0, 1800), (7200, 9000), (14400, 16200)), com_evento_mqtt=True):
    """3 sessoes de 30 min a 5 s. Em cada uma o 'ar' desliga aos 900 s; a temperatura sobe depois."""
    linhas, seq = [], 0
    evs = []
    for i, (a, b) in enumerate(sessoes):
        for k in range(0, b - a, 5):
            seq += 1
            t = T0 + a + k
            if k % 100 == 95:                                # sem grandezas a cada 20 leituras
                pl = {"id": "eq01-no02", "seq": seq, "ts": int(t), "rssi_dbm": -20}
            elif k == 40 and i == 0:                         # ts nulo (so na sessao 1)
                pl = {"id": "eq01-no02", "seq": seq, "ts": None, "temp_c": 25.0, "umid_pct": 40.0}
            elif 300 <= k < 360:                             # lacuna de 60 s (12 passos)
                continue
            else:
                temp = 25.0 if k < 900 else 25.0 + (k - 900) * 0.004
                pl = {"id": "eq01-no02", "seq": seq, "ts": int(t), "temp_c": round(temp, 1), "umid_pct": 40.0}
            linhas.append(msg(t + 1, "ufpi-iot26/eq01/no02/telemetria", pl))
        if com_evento_mqtt:
            linhas.append(msg(T0 + a + 900, "ufpi-iot26/eq01/no02/eventos",
                              {"ts": int(T0 + a + 900), "evento": "ac_desligado", "erro_s": 5, "sessao": f"S{i + 1}"}))
    with open(os.path.join(pasta, "mensagens.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_chegada", "chegada", "topico", "retido", "payload"])
        w.writerows(sorted(linhas, key=lambda x: float(x[0])))
    with open(os.path.join(pasta, "sessoes.csv"), "w", encoding="utf-8") as f:
        f.write("sessao,inicio,fim,estado_inicial,posicao_no,obs\n")
        for i, (a, b) in enumerate(sessoes):
            f.write(f"S{i + 1},{datetime.fromtimestamp(T0 + a - 1):%Y-%m-%d %H:%M:%S},"
                    f"{datetime.fromtimestamp(T0 + b):%Y-%m-%d %H:%M:%S},ar_ligado,,\n")
    return linhas


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = self.tmp.name
        campanha(self.pasta)

    def tearDown(self):
        self.tmp.cleanup()

    def completo(self):
        for s in (["limpar.py"], ["sincronizar.py"], ["janelar.py"]):
            r = roda(s[0], self.pasta)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_limpeza_conta_cada_descarte(self):
        r = roda("limpar.py", self.pasta)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("payload ILEGIVEL       0", r.stdout)
        self.assertIn("ts_nulo            1", r.stdout)
        self.assertIn("eventos                3", r.stdout)
        desc = ler_csv(os.path.join(self.pasta, "saida", "descartes.csv"))
        n_sem = sum(1 for d in desc if d["motivo"] == "sem_grandezas")
        self.assertGreater(n_sem, 0)
        self.assertEqual(len(desc), n_sem + 1)

    def test_dois_gravadores_nao_duplicam(self):
        conteudo = ler(os.path.join(self.pasta, "mensagens.csv"))
        with open(os.path.join(self.pasta, "mensagens_outro_pc.csv"), "w", encoding="utf-8") as f:
            f.write(conteudo)                                # segundo gravador viu tudo igual
        r = roda("limpar.py", self.pasta)
        self.assertEqual(r.returncode, 0, r.stderr)
        sozinho = tempfile.TemporaryDirectory()
        campanha(sozinho.name)
        roda("limpar.py", sozinho.name)
        leit = lambda p: len(ler(os.path.join(p, "saida", "leituras.csv")).splitlines())
        self.assertEqual(leit(self.pasta), leit(sozinho.name))
        self.assertIn("duplicada", r.stdout)
        sozinho.cleanup()

    def test_nada_interpolado_e_lacunas(self):
        self.assertEqual(roda("limpar.py", self.pasta).returncode, 0)
        r = roda("sincronizar.py", self.pasta)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("interpolados             0", r.stdout)
        grade = ler_csv(os.path.join(self.pasta, "saida", "grade.csv"))
        self.assertEqual({g["sessao"] for g in grade}, {"S1", "S2", "S3"})
        for g in grade:
            if g["estado"] != "ok":
                self.assertEqual(g["temp_c"], "")             # lacuna e sem_leitura ficam vazias

    def test_janelas_rotulos_e_determinismo(self):
        self.completo()
        caminho = os.path.join(self.pasta, "saida", "janelas.csv")
        h1 = hashlib.sha256(ler(caminho).encode()).hexdigest()
        self.completo()
        h2 = hashlib.sha256(ler(caminho).encode()).hexdigest()
        self.assertEqual(h1, h2)
        ws = ler_csv(caminho)
        self.assertEqual({w["sessao"] for w in ws}, {"S1", "S2", "S3"})
        for w in ws:                                          # nenhuma janela atravessa sessao
            self.assertLessEqual(float(w["fim"]) - float(w["inicio"]), 300.0 + 1e-6)
        uti = [w for w in ws if w["utilizavel"] == "1"]
        self.assertEqual({w["rotulo"] for w in uti}, {"ar_ligado", "ar_desligado"})
        # o estado nao vaza entre sessoes: toda sessao comeca 'ar_ligado' (antes do evento aos 900 s)
        for sess in ("S1", "S2", "S3"):
            primeira = [w for w in ws if w["sessao"] == sess][0]
            self.assertEqual(primeira["rotulo"], "ar_ligado", sess)
        # janelas que contem o evento (aos 900 s) sao transicao, nunca rotulo puro
        for w in ws:
            t0, t1 = float(w["inicio"]), float(w["fim"])
            for a, _ in ((0, 0), (7200, 0), (14400, 0)):
                if t0 <= T0 + a + 900 < t1:
                    self.assertEqual(w["rotulo"], "transicao", w["inicio_hora"])

    def test_vazamento_aprovado_e_reprovado(self):
        self.completo()
        jan = os.path.join(self.pasta, "saida", "janelas.csv")
        ok = roda("vazamento.py", jan, "--treino", "S1,S2", "--teste", "S3")
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("APROVADO", ok.stdout)
        sem = roda("vazamento.py", jan, "--treino", "S1", "--teste", "S3")      # S2 ficou sem dono
        self.assertEqual(sem.returncode, 1)
        dup = roda("vazamento.py", jan, "--treino", "S1,S2", "--teste", "S2,S3")
        self.assertEqual(dup.returncode, 1)

    def test_vazamento_pega_sobreposicao_no_tempo(self):
        # duas "sessoes" coladas no mesmo trecho: janelas de particoes diferentes se sobrepoem
        tmp = tempfile.TemporaryDirectory()
        campanha(tmp.name, sessoes=((0, 1800), (1500, 3300), (14400, 16200)))
        for s in ("limpar.py", "sincronizar.py", "janelar.py"):
            roda(s, tmp.name)
        r = roda("vazamento.py", os.path.join(tmp.name, "saida", "janelas.csv"), "--treino", "S1", "--teste", "S2,S3")
        self.assertEqual(r.returncode, 1, r.stdout)
        tmp.cleanup()

    def test_baseline_particionado(self):
        self.completo()
        jan = os.path.join(self.pasta, "saida", "janelas.csv")
        r = roda("baseline.py", jan, "--treino", "S1,S2", "--teste", "S3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("RESUBSTITUICAO", r.stdout)
        self.assertIn("MCC", r.stdout)


class Metricas(unittest.TestCase):
    def test_mcc_e_revocacao_conhecidos(self):
        sys.path.insert(0, AQUI)
        import metricas
        # 2 classes: VP=6 FN=2 FP=1 VN=11  -> MCC = (6*11 - 1*2) / sqrt(7*8*13*12)
        reais = ["falha"] * 8 + ["ok"] * 12
        pred = ["falha"] * 6 + ["ok"] * 2 + ["falha"] * 1 + ["ok"] * 11
        r = metricas.resumo(reais, pred, ["falha", "ok"])
        esp = (6 * 11 - 1 * 2) / ((7 * 8 * 13 * 12) ** 0.5)
        self.assertAlmostEqual(r["mcc"], esp, places=9)
        self.assertAlmostEqual(r["por_classe"][0]["revocacao"], 6 / 8)
        self.assertAlmostEqual(r["por_classe"][0]["precisao"], 6 / 7)
        self.assertAlmostEqual(r["acerto"], 17 / 20)
        # maioria no conjunto desbalanceado: acerto alto, MCC zero, revocacao da falha zero
        m = metricas.resumo(reais, ["ok"] * 20, ["falha", "ok"])
        self.assertEqual(m["mcc"], 0.0)
        self.assertEqual(m["por_classe"][0]["revocacao"], 0.0)
        self.assertAlmostEqual(m["acerto"], 0.6)

    def test_matriz_pronta_do_studio(self):
        # mesma matriz do teste anterior (VP=6 FN=2 FP=1 VN=11), agora lida de um CSV de contagens
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "m.csv")
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(",falha,ok\nfalha,6,2\nok,1,11\n")
            r = roda("metricas.py", "--matriz", caminho)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            esp = (6 * 11 - 1 * 2) / ((7 * 8 * 13 * 12) ** 0.5)
            self.assertIn(f"MCC {esp:.3f}", r.stdout)
            with open(caminho, "w", encoding="utf-8") as f:   # matriz com linhas em outra ordem: erro claro
                f.write(",falha,ok\nok,1,11\nfalha,6,2\n")
            self.assertNotEqual(roda("metricas.py", "--matriz", caminho).returncode, 0)

    def test_projecao_pela_prevalencia(self):
        sys.path.insert(0, AQUI)
        import metricas
        prec, falsos = metricas.projetar(0.9, 0.95, 0.001, 144)
        self.assertAlmostEqual(prec, 0.9 * 0.001 / (0.9 * 0.001 + 0.05 * 0.999))
        self.assertAlmostEqual(falsos, 0.05 * 0.999 * 144)
        self.assertLess(prec, 0.02)          # a precisao despenca quando a falha e rara

    def test_caracteristicas(self):
        sys.path.insert(0, AQUI)
        import lib
        t = [0, 60, 120, 180]                # segundos; v sobe 1 por minuto
        c = lib.caracteristicas(t, [20.0, 21.0, 22.0, 23.0])
        self.assertAlmostEqual(c["incl"], 1.0)
        self.assertAlmostEqual(c["media"], 21.5)
        self.assertAlmostEqual(c["amp"], 3.0)
        self.assertAlmostEqual(c["desvio"], (1.25) ** 0.5)


class StatsLog(unittest.TestCase):
    def test_percentil_intervalos_e_tendencia(self):
        sys.path.insert(0, AQUI)
        import stats_log
        self.assertAlmostEqual(stats_log.percentil([1, 2, 3, 4, 5], 0.5), 3)
        self.assertAlmostEqual(stats_log.percentil(list(range(1, 101)), 0.95), 95.05)
        self.assertEqual(stats_log.maior_sequencia([1, 1, 0, 1, 1, 1, 0]), 3)
        # 3600 s, 'heap_min' cai 1000 por hora -> -1000/hora
        self.assertAlmostEqual(stats_log.tendencia([0, 1800, 3600], [100000, 99500, 99000]), -1000.0)

    def test_cli_log_de_exemplo(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "log.txt")
            with open(log, "w", encoding="utf-8") as f:
                f.write("boot ok\n")
                for i in range(20):                       # ciclos a 600 s, um deles atrasado
                    f.write(f"[C] ciclo={i} t_ms={i * 600000 + (90000 if i == 10 else 0)} inf_us={3000 + i}\n")
            r = roda("stats_log.py", log, "--chave", "inf_us", "--intervalos", "t_ms", "--esperado", "600000",
                     "--linha", "[C]", "--limite-p95", "inf_us=4000")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("19 intervalos", r.stdout)
            self.assertIn("17/19", r.stdout)             # o intervalo antes e o depois do atrasado saem da faixa
            r2 = roda("stats_log.py", log, "--limite-p95", "inf_us=100")
            self.assertEqual(r2.returncode, 1)


if __name__ == "__main__":
    unittest.main()
