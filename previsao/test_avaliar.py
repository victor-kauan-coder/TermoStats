# -*- coding: utf-8 -*-
"""
test_avaliar.py - testa o previsao/avaliar.py com series SINTETICAS (sem torch)

    python -m unittest discover -s previsao -p "test_*.py"

Cobre: origem so com alvo medido, lacuna nunca interpolada, minimo de leituras e completude,
passo da janela de cada origem (como o servidor), nada do futuro na entrada, separacao
validacao/fronteira/teste, trecho rapido so pelo passado, metricas contra a persistencia e
paridade com o servidor (termolog/backend/previsoes).
"""
import csv, os, subprocess, sys, tempfile, unittest
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import avaliar  # noqa: E402

T0 = datetime(2026, 12, 1, 12, 0, 0).timestamp()        # base fixa (fuso local)
PASSO = 600


def serie(n, faltando=(), valor=lambda k: 20.0 + 0.1 * k, passo=PASSO):
    return [(T0 + k * passo, valor(k)) for k in range(n) if k not in faltando]


def gravar_leituras(pasta, leituras, sensor="no01"):
    caminho = os.path.join(pasta, "leituras.csv")
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "boot", "seq", "ts", "temp_c", "umid_pct", "rssi_dbm"])
        for k, (ts, v) in enumerate(leituras):
            w.writerow([sensor, "", k + 1, int(ts), v, 50.0, ""])
    return caminho


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class TestOrigens(unittest.TestCase):
    def test_descartes_e_bases_com_lacuna(self):
        leituras = serie(12, faltando=(6,))
        lista, descartes = avaliar.origens(leituras, contexto_s=1800, horizonte_s=1800,
                                           minimo_leituras=1, completude_min=0.75)
        bases = [round((leituras[i][0] - T0) / PASSO) for i, *_ in lista]
        # k=0: um instante so, passo indefinido. Alvo em k+3: k=3 cai na lacuna (6) e
        # k=9, 10, 11 nao tem alvo. Contexto de 4 pontos: k=1 tem 2/4 (< 75 %); k=2 tem
        # 3/4; k=7 e k=8 perdem o 6 e ficam com 3/4.
        self.assertEqual(descartes, {"passo_indefinido": 1, "sem_alvo": 4,
                                     "contexto_incompleto": 1})
        self.assertEqual(bases, [2, 4, 5, 7, 8])

    def test_lacuna_vira_none_e_nao_e_interpolada(self):
        leituras = serie(10, faltando=(4,), valor=float)
        lista, _ = avaliar.origens(leituras, 3600, 600, minimo_leituras=1)
        (entrada,) = [e for i, e, _ in lista if leituras[i][0] == T0 + 6 * PASSO]
        self.assertEqual(entrada.grade, [0.0, 1.0, 2.0, 3.0, None, 5.0, 6.0])

    def test_entrada_nao_usa_leitura_depois_da_origem(self):
        leituras = serie(10, valor=float)
        lista, _ = avaliar.origens(leituras, 3600, 600, minimo_leituras=1)
        for i, e, _ in lista:
            self.assertEqual(e.grade[-1], leituras[i][1])
            self.assertTrue(all(v is None or v <= leituras[i][1] for v in e.grade))

    def test_passo_vem_da_janela_de_cada_origem(self):
        # 2 h a 600 s e depois o modo de teste a 60 s: com contexto de 30 min, as
        # origens do fim ja estao so no passo de 60 s, como no servidor.
        lenta = serie(13)
        rapida = [(lenta[-1][0] + 60 * k, 21.2) for k in range(1, 61)]
        lista, _ = avaliar.origens(lenta + rapida, 1800, 600, minimo_leituras=1)
        passos = {round(e.passo_s) for _, e, _ in lista}
        self.assertIn(600, passos)
        self.assertIn(60, passos)

    def test_conjuntos_com_fronteira(self):
        corte = T0 + 10 * PASSO
        self.assertEqual(avaliar.conjunto_de(T0, T0 + 3 * PASSO, corte), "validacao")
        self.assertEqual(avaliar.conjunto_de(T0 + 8 * PASSO, T0 + 11 * PASSO, corte), "fronteira")
        self.assertEqual(avaliar.conjunto_de(corte, corte + 3 * PASSO, corte), "teste")
        self.assertEqual(avaliar.conjunto_de(T0, T0 + 3 * PASSO, None), "teste")


class TestScript(unittest.TestCase):
    def roda(self, *args):
        return subprocess.run([sys.executable, os.path.join(AQUI, "avaliar.py"), *args],
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "PYTHONUTF8": "1"})

    def test_tendencia_vence_persistencia_numa_rampa_e_separa_validacao(self):
        with tempfile.TemporaryDirectory() as pasta:
            # Rampa de +0,1 C a cada 10 min: a tendencia acerta, a persistencia erra 0,3 C.
            caminho = gravar_leituras(pasta, serie(60))
            corte = datetime.fromtimestamp(T0 + 30 * PASSO).strftime("%Y-%m-%d %H:%M:%S")
            r = self.roda(caminho, "--modelos", "persistencia,tendencia", "--contexto-h", "2",
                          "--validacao-ate", corte, "--saida", pasta)
            self.assertEqual(r.returncode, 0, r.stderr)
            metricas = {(l["modelo"], l["conjunto"], l["trecho"]): l
                        for l in ler_csv(os.path.join(pasta, "metricas.csv"))}
            pers = metricas[("persistencia", "teste", "tudo")]
            tend = metricas[("tendencia", "teste", "tudo")]
            self.assertAlmostEqual(float(pers["mae"]), 0.3, places=6)
            self.assertAlmostEqual(float(tend["mae"]), 0.0, places=6)
            self.assertAlmostEqual(float(tend["mae_sobre_persistencia"]), 0.0, places=6)
            # Baseline pontual: sem cobertura de intervalo.
            self.assertEqual(pers["cobertura_p10_p90"], "")
            previsoes = ler_csv(os.path.join(pasta, "previsoes.csv"))
            for l in previsoes:
                ts, alvo = float(l["ts_base"]), float(l["ts_alvo"])
                esperado = ("teste" if ts >= T0 + 30 * PASSO else
                            "validacao" if alvo < T0 + 30 * PASSO else "fronteira")
                self.assertEqual(l["conjunto"], esperado)
            self.assertEqual(sum(l["conjunto"] == "fronteira" for l in previsoes), 2 * 3)
            self.assertIn("sha256=", r.stdout)
            # A data entra na hora da origem (a coleta dura dias).
            self.assertTrue(previsoes[0]["data_hora_base"].startswith("2026-12-01T"))

    def test_trecho_rapido_usa_so_o_passado(self):
        with tempfile.TemporaryDirectory() as pasta:
            # Estavel por 3 h e depois um degrau de +2 C: as origens logo antes do degrau
            # tem erro grande da persistencia, mas sao "estavel" pelo passado.
            valores = [20.0] * 18 + [22.0] * 18
            caminho = gravar_leituras(pasta, serie(36, valor=lambda k: valores[k]))
            r = self.roda(caminho, "--modelos", "persistencia", "--contexto-h", "2",
                          "--saida", pasta)
            self.assertEqual(r.returncode, 0, r.stderr)
            previsoes = ler_csv(os.path.join(pasta, "previsoes.csv"))
            antes = [l for l in previsoes if 15 <= (float(l["ts_base"]) - T0) / PASSO < 18]
            self.assertTrue(antes)
            for l in antes:
                self.assertEqual(l["rapida"], "False")
                self.assertAlmostEqual(abs(float(l["erro"])), 2.0)
            depois = [l for l in previsoes if 18 <= (float(l["ts_base"]) - T0) / PASSO < 21]
            self.assertTrue(all(l["rapida"] == "True" for l in depois))

    def test_varios_sensores_exigem_sensor(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = gravar_leituras(pasta, serie(10))
            with open(caminho, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(["no02", "", 1, int(T0), 21.0, 50.0, ""])
            r = self.roda(caminho, "--modelos", "persistencia", "--saida", pasta)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("--sensor", r.stderr)


class TestParidade(unittest.TestCase):
    def test_entrada_igual_a_do_servidor(self):
        """A entrada da ultima origem e a que o servidor montaria com as mesmas leituras."""
        from previsoes.previsor import CONTEXTO_MAXIMO_CHRONOS
        from previsoes.serie import preparar_entrada

        leituras = serie(40, faltando=(5, 6, 20))
        leituras += [(leituras[-1][0] + 20 * k, 24.0) for k in range(1, 30)]  # muda a taxa
        lista, _ = avaliar.origens(leituras, 6 * 3600, 1800, minimo_leituras=1)
        i, entrada, _ = lista[-1]
        servidor = preparar_entrada([(datetime.fromtimestamp(t, tz=timezone.utc), v)
                                     for t, v in leituras[:i + 1]],
                                    6 * 3600, 1800, None, CONTEXTO_MAXIMO_CHRONOS)
        self.assertEqual(entrada, servidor)

    def test_servidor_usa_a_mesma_funcao(self):
        caminho = os.path.join(AQUI, "..", "termolog", "backend", "previsoes", "service.py")
        with open(caminho, encoding="utf-8") as f:
            self.assertTrue("preparar_entrada(" in f.read(),
                            "service.py precisa montar a entrada com preparar_entrada")


if __name__ == "__main__":
    unittest.main()
