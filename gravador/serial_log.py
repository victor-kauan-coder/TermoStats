# -*- coding: utf-8 -*-
"""
serial_log.py - grava a serial de uma placa em arquivo, com a hora do computador (AP3)

Substitui "pio device monitor -f time | tee", que no Windows recusa rodar com a saida num pipe.

    python gravador/serial_log.py COM5 dados/coleta_ap3/logs/borda.txt
    python gravador/serial_log.py COM6 dados/coleta_ap3/logs/central.txt

- Cada linha sai como "AAAA-MM-DD HH:MM:SS.mmm > <linha da placa>", no arquivo (UTF-8,
  acrescentando) e na tela. Ctrl+C encerra.
- Abre a porta com DTR e RTS desligados: abrir ou reabrir NAO reinicia a placa.
- Se o cabo sair ou a porta sumir, avisa no arquivo e tenta de novo a cada 2 s.
"""
import argparse, os, sys, time
from datetime import datetime
import serial

p = argparse.ArgumentParser()
p.add_argument("porta", help="ex.: COM5")
p.add_argument("arquivo", help="arquivo de log (acrescenta se ja existir)")
p.add_argument("-b", "--baud", type=int, default=115200)
a = p.parse_args()

pasta = os.path.dirname(os.path.abspath(a.arquivo))
os.makedirs(pasta, exist_ok=True)
saida = open(a.arquivo, "a", encoding="utf-8", buffering=1)   # buffer por linha


def escrever(texto):
    linha = f"{datetime.now():%Y-%m-%d %H:%M:%S.%f}"[:-3] + f" > {texto}"
    saida.write(linha + "\n")
    print(linha, flush=True)


def abrir():
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = a.porta, a.baud, 1
    s.dtr = False                              # antes do open: nao puxa o EN/BOOT do ESP32
    s.rts = False
    s.open()
    return s


escrever(f"[log] inicio: {a.porta} a {a.baud} baud -> {os.path.abspath(a.arquivo)}")
porta, avisou = None, False
try:
    while True:
        if porta is None:
            try:
                porta = abrir()
                escrever(f"[log] porta {a.porta} aberta")
                avisou = False
            except serial.SerialException as e:
                if not avisou:
                    escrever(f"[log] sem a porta {a.porta} ({e}); tentando a cada 2 s")
                    avisou = True
                time.sleep(2)
                continue
        try:
            bruto = porta.readline()
        except serial.SerialException as e:
            escrever(f"[log] porta {a.porta} caiu ({e})")
            try:
                porta.close()
            except Exception:
                pass
            porta = None
            continue
        if bruto:
            escrever(bruto.decode("utf-8", errors="replace").rstrip("\r\n"))
except KeyboardInterrupt:
    escrever("[log] fim (Ctrl+C)")
finally:
    if porta is not None:
        porta.close()
    saida.close()
