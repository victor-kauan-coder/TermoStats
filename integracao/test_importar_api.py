# -*- coding: utf-8 -*-
"""Testes do importar_api.py sem rede: a saída tem que ser lida pelo pipeline como a do gravador.

    python3 -m unittest discover -s integracao -p "test_*.py"
"""
import os
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "..", "pipeline"))
import importar_api as imp  # noqa: E402
import lib  # noqa: E402

ITENS = [  # fora de ordem de propósito
    {"temperatura": 24.1, "umidade": 55.0, "data_hora": "2026-11-26T17:00:30Z"},
    {"temperatura": 24.0, "umidade": 55.2, "data_hora": "2026-11-26T17:00:00Z"},
    {"temperatura": 24.3, "umidade": 54.8, "data_hora": "2026-11-26T14:01:00-03:00"},
]
COMANDOS = [
    {"id": 7, "sensor_id": 1, "acao": "desligar", "temperatura_c": None,
     "criado_em": "2026-11-26T17:00:40.123456Z", "situacao": "entregue"},
    {"id": 8, "sensor_id": 1, "acao": "ligar", "temperatura_c": None,
     "criado_em": "2026-11-26T17:05:00Z", "situacao": "expirado"},
    {"id": 9, "sensor_id": 1, "acao": "ajustar", "temperatura_c": 20,
     "criado_em": "2026-11-26T17:10:00Z", "situacao": "entregue"},
]


class ImportarApi(unittest.TestCase):
    def test_epoch_aceita_z_e_fuso(self):
        self.assertEqual(imp.epoch("2026-11-26T17:00:00Z"), imp.epoch("2026-11-26T14:00:00-03:00"))
        with self.assertRaises(ValueError):
            imp.epoch("2026-11-26T17:00:00")

    def test_telemetria_em_ordem_com_seq_sintetico(self):
        linhas = imp.linhas_de_telemetria(1, ITENS)
        tss = [float(l[0]) for l in linhas]
        self.assertEqual(tss, sorted(tss))
        self.assertIn('"seq":1,', linhas[0][4])
        self.assertIn('"seq":3,', linhas[2][4])

    def test_so_comandos_entregues_viram_evento(self):
        ev = imp.linhas_de_eventos(COMANDOS, erro_s=45)
        self.assertEqual(len(ev), 2)
        self.assertIn('"evento":"ac_desligado"', ev[0][4])
        self.assertIn('"erro_s":45', ev[0][4])
        self.assertIn('"evento":"ac_ajustado"', ev[1][4])

    def test_pipeline_le_a_saida_como_a_do_gravador(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "mensagens_api.csv")
            imp.gravar(caminho, imp.linhas_de_telemetria(1, ITENS) + imp.linhas_de_eventos(COMANDOS, 45))
            m = lib.ler_mensagens([caminho])
            self.assertEqual(m["linhas"], 5)
            self.assertEqual(len(m["telemetria"]), 3)
            self.assertEqual(len(m["eventos"]), 2)
            self.assertEqual(m["ilegiveis"], [])
            self.assertTrue(all(r["temp"] is not None and r["ts"] is not None for r in m["telemetria"]))
            # e o limpar.py roda de ponta a ponta, sem descarte
            r = subprocess.run([sys.executable, os.path.join(AQUI, "..", "pipeline", "limpar.py"), pasta],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("payload ILEGIVEL       0", r.stdout)


if __name__ == "__main__":
    unittest.main()
