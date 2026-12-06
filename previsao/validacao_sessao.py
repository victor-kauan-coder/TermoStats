# -*- coding: utf-8 -*-
"""
validacao_sessao.py - validacao do detector de taxa por sessao inteira (deixa uma coleta de fora)

    python previsao/validacao_sessao.py      (le dados/coleta_ap3_2/saida/grade_taxa.csv)

Cada coleta e uma sessao inteira. Em cada rodada, os parametros (limiar, janela, persistencia)
sao escolhidos SO com uma coleta (calibracao) e avaliados na outra (teste), sem voltar atras.
A regra de escolha e fixada antes de olhar o teste:
  1. mais eventos detectados na direcao certa na calibracao;
  2. menos alarmes fora de evento na calibracao;
  3. menor atraso mediano na calibracao;
  4. empate: menor limiar, depois menor janela, depois menor persistencia (o mais sensivel).
Nao embaralha nada: as sessoes sao separadas por dias (30/11 e 05/12).
So biblioteca padrao. A grade vem do previsao/grade_taxa.py.
"""
import csv
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRADE = os.path.join(RAIZ, "dados", "coleta_ap3_2", "saida", "grade_taxa.csv")
NOMES = {"c1": "coleta 1 (30/11, 3 eventos, com ciclo do compressor)",
         "c2": "coleta 2 (05/12, 11 eventos, sem ciclo do compressor)"}


def acertos(texto):
    a, b = texto.split("/")
    return int(a), int(b)


def chave(linha, c):
    det, _ = acertos(linha[f"{c}_detectados"])
    atraso = float(linha[f"{c}_atraso_mediano_min"] or 1e9)
    return (-det, int(linha[f"{c}_fora_de_evento"]), atraso,
            float(linha["limiar"]), int(linha["janela_min"]), int(linha["persistencia"]))


def main():
    with open(GRADE, newline="", encoding="utf-8") as f:
        grade = list(csv.DictReader(f))
    print(f"grade: {len(grade)} combinacoes ({GRADE})\n")
    for cal, tes in (("c1", "c2"), ("c2", "c1")):
        melhor = min(grade, key=lambda ln: chave(ln, cal))
        print(f"calibracao: {NOMES[cal]}")
        print(f"  escolhido: limiar {melhor['limiar']} C/min, janela {melhor['janela_min']} min,"
              f" persistencia {melhor['persistencia']}")
        print(f"  na calibracao: {melhor[f'{cal}_detectados']} na direcao certa,"
              f" {melhor[f'{cal}_fora_de_evento']} fora de evento,"
              f" atraso mediano {melhor[f'{cal}_atraso_mediano_min']} min")
        print(f"teste: {NOMES[tes]}")
        print(f"  no teste:      {melhor[f'{tes}_detectados']} na direcao certa,"
              f" {melhor[f'{tes}_fora_de_evento']} fora de evento,"
              f" atraso mediano {melhor[f'{tes}_atraso_mediano_min']} min\n")


if __name__ == "__main__":
    main()
