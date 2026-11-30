"""Previsão da temperatura da sala h minutos à frente (AP3, DP-17).

`serie` e `previsor` não importam SQLAlchemy nem FastAPI: a avaliação offline do
TermoStats (`previsao/avaliar.py`) usa as mesmas funções, para o número do notebook
ser o mesmo do servidor (paridade, RF-11).
"""
