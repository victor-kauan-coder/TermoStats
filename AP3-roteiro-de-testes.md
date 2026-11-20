# TermoLOG · AP3 — roteiro de testes e de coleta

Documento de trabalho da equipe (não entra no relatório). Atualizado em 20/11/2026, **depois** dos ajustes de código que não dependem da placa. Complementa `AP3-varredura-e-plano-de-testes.md` (que diz *o que* está pendente e *por quê*); este diz **como fazer, o que medir, como olhar o número e o que guardar**.

Tudo roda da raiz do repositório com Python 3 e só a biblioteca padrão (o `gravador.py` e o `evento.py` precisam de `pip install paho-mqtt`).

---

## 0. Antes de tudo

### 0.1 Legenda

| Selo | Significado |
|---|---|
| **[PLACA]** | precisa do ESP32/DHT22 (ou de medidor, cronômetro etc.) na mão |
| **[SCRIPT]** | roda no computador, com código que já existe e foi testado |
| **[FALTA CÓDIGO]** | precisa de código novo (firmware ou script) antes de testar |
| **P0 / P1 / P2** | P0 bloqueia o relatório; P1 necessário para a nota de robustez; P2 desejável |

### 0.2 O que já está pronto (verificado)

| Peça | Onde | Estado |
|---|---|---|
| Gravador assina `…/+/eventos` | `gravador/gravador.py` | alterado; **não testado contra o broker** (sem `paho` nem credencial nesta máquina). Testar na sessão piloto |
| Anotar eventos | `gravador/evento.py` | `--simular` e `--local` testados; publicação MQTT **não testada contra o broker** |
| Relatório de qualidade | `gravador/qualidade.py` | agora separa mensagens com/sem grandezas, mostra `ts` nulo sempre, RSSI com o n e o aviso de amostra viesada, completude útil, reinício por `boot` |
| Pipeline CT-18…CT-24 | `pipeline/limpar.py`, `sincronizar.py`, `janelar.py`, `vazamento.py` | rodam na campanha da AP2 e reproduzem os números da varredura; 13 testes automáticos (`python3 -m unittest discover -s pipeline -p "test_*.py"`), incluindo 3 sessões sintéticas |
| Baseline e métricas | `pipeline/baseline.py`, `metricas.py` | testados com contas feitas à mão; `metricas.py --matriz` lê direto a matriz de confusão do Edge Impulse (Lab 04) |
| Gerador de `janela.h` | `pipeline/janela_h.py` | gera a janela e as respostas esperadas; o lado do ESP32 ainda não existe |
| Estatística de log serial | `pipeline/stats_log.py` | testado com log sintético |
| Wokwi | `firmware/diagram.json` | DHT22 movido do GPIO15 para o GPIO4, igual ao sketch (F3) |

### 0.3 O que NÃO está pronto

- **Firmware unificado** (DP-13 / CT-39): fila local, `boot`, timeout do DHT, `setTimeout` do MQTT, alarme da AP1 + modelo. O `firmware/sketch/sketch.ino` desta branch é só o do Lab 03 (162 linhas, sem alarme e sem sono). A base da AP1 **foi localizada** na branch `victor#sensores` (seção 0.5); falta juntar as duas. **Plano de construção, etapa a etapa: seção 3.1.**
- **Lab 04 (Edge Impulse)**: **ainda não foi feito**. A ficha e o `.zip` não existem; planejamento na seção 4.F. O projeto do TermoLOG no Edge Impulse (modelo próprio) vem depois dele.
- **Log serial no firmware**: o "contrato de log" (3.2) ainda não foi implementado.
- **CT-31** (apagar pontos das janelas de teste): falta código (P2).

### 0.4 Números de conferência (campanha da AP2, 24/10)

Rode o pipeline na campanha da AP2 e confira. Se algum número não bater, **o código quebrou**, não os dados.

| Etapa | Esperado |
|---|---|
| `limpar.py` (CT-18) | 2597 linhas · 1263 telemetria · 1334 status · 0 eventos · 0 ilegíveis |
| `limpar.py` (CT-19) | 50 `sem_grandezas`, 0 dos demais · **1213** leituras com grandezas |
| `sincronizar.py` (CT-20) | 2003 esperadas · 138 lacunas · 4387 s perdidos · maior 570 s · completude de mensagens **63,1 %** · útil **60,6 %** · 0 interpolados |
| `janelar.py` (300 s, passo 150 s, ≥ 80 %, margem 60 s) | 65 possíveis · 26 válidas (11 ligado, 13 desligado, 2 transição) · 24 utilizáveis · sha256 `23bbadb442f097f0…` |
| `janelar.py --janela 60 --passo 15` | 664 possíveis · 308 válidas (118 / 182 / 8) |
| `baseline.py` (resubstituição) | maioria: acerto 0,542, MCC 0 · limiar de inclinação: MCC 0,919 (**não vale como teste**) |

O hash do `janelas.csv` usa a hora local; confira só entre computadores no mesmo fuso.

### 0.5 Onde está cada firmware (varredura de todas as branches, 20/11)

| Branch | O que tem | Papel |
|---|---|---|
| `victor#sensores` | `esp32_dht22.ino` (592 linhas): DHT22 no GPIO4, buzzer GPIO26, LED GPIO27, VBAT GPIO34, mediana de 5 + EMA (α = 0,30), NVS, comandos `SET`/`SHOW`/`RESET`/`CONFIG`, deep sleep; **sem rede**. Também `DHT11/src/main.cpp` (a mesma lógica com DHT11 e `TESTE_100_CICLOS 1`, modo acelerado de 1 s de sono), `DHT11/robustez.md`, `DHT11/teste_100_ciclos.log` e `Relatorio-TermoLOG-AP1.zip` | **firmware do produto (AP1, L1)**: base do firmware unificado |
| `entrega-ap2`, `entrega-ap3`, `origin/lab3` | firmware do Lab 03: WiFi + MQTT/TLS, biblioteca `DHTesp`, leitura única, sem alarme, sem sono (em `lab3` fica em `wokwi/sketch/`) | **firmware da campanha (L2)** |
| `origin/apendice_b` | ferramenta de medição HTTP/NTP do Apêndice B (menu serial, módulos `relogio`, `payload`, `calculo` com teste) | referência para NTP e JSON; não tem alarme |
| `teste-ble`, `teste-esp-now` | testes de rádio (`sensor`, `gateway`, `pacote.h`) | L3–L5; não entram no unificado |
| `atividades`, `felipe#lab2`, `victor#aula5` | labs 1 e 2 | sem relação com a AP3 |

Para trazer a base da AP1 sem trocar de branch: `git show 'victor#sensores:esp32_dht22.ino' > firmware/ap1/esp32_dht22.ino` (o arquivo é o mesmo da branch; o último commit dele é de 19/09).

**Fatos do firmware da AP1 que mudam os testes** (lidos no código):

- Os comandos só são lidos nos **~4 s depois do boot** (`CONFIG_JANELA_MS`): `SET INTERVALO|INTERVALO_ALARME|TEMP_MIN|TEMP_MAX|UMID_MIN|UMID_MAX=<valor>`, `SHOW`, `CONFIG` e `RESET`. **`RESET` restaura os padrões de fábrica** (600 s, alarme a 60 s, 15–25 °C, 40–70 %): não é o botão de reinício.
- `avaliarAlarme()` usa a **mediana**, não a EMA, e tem `delay(3000)` bloqueante: a latência do CT-03R não pode incluir esse pulso (I4 confirmado no código).
- Tempo acordado antes de qualquer rede: 4 s de janela serial + 4 × 2,1 s entre as 5 amostras ≈ **12,4 s** (I6).
- `bootCount`, a EMA e `falhasConsecutivas` ficam em `RTC_DATA_ATTR`: **zeram no corte de energia e no botão EN**. O `bootCount` conta despertares, não é um id de boot persistente. Para o campo `boot` (CT-41) é preciso um contador na NVS incrementado só quando o despertar **não** for do temporizador (`esp_sleep_get_wakeup_cause()`).
- `falhasConsecutivas` é contada, mas **nada acontece** quando ela cresce (H9).
- Laço de reboot do CT-05: segundo o `robustez.md` (ensaio com DHT11), a leitura trava até o watchdog reiniciar e o código nunca chega ao "Falha de leitura". A AP1 usa a biblioteca da Adafruit; o firmware do Lab 03 usa outra (`DHTesp`). Trocar a biblioteca ou limitar o tempo de leitura é o caminho, **mas é hipótese a testar** (CT-05R).
- Ponto de extensão da rede: o comentário "publicar ANTES de dormir", depois de `avaliarAlarme()` e antes de `dormir()`. É ali que entram WiFi, MQTT/TLS e a inferência. Na campanha, o TLS levou ~3,2 s de mediana, que somam ao tempo acordado.

---

## 1. Duas decisões que travam a campanha 2

Decidir **antes** de coletar, porque definem o rótulo e o protocolo. Posso redigir as DPs no formato do Cap. 3 para vocês ratificarem.

### 1.1 DP-10 — o que o modelo deve prever? (a mais importante)

Na AP2, o rótulo era `ar_ligado`/`ar_desligado`: o **estado** do cômodo. O `baseline.py` mostrou o problema: um limiar numa só característica (a inclinação da temperatura) já separa os dois estados com MCC 0,92 em resubstituição, porque a inclinação *é o efeito* do estado. Um modelo que só "reconhece" o estado vence um baseline trivial sem ser útil. A meta do produto é **avisar antes de a leitura sair da faixa**.

| Opção | Rótulo (`janelar.py`) | Quando faz sentido |
|---|---|---|
| Estado | `--rotulo estado` | só para mostrar o pipeline funcionando; o baseline vai quase empatar |
| Evento + horizonte | `--rotulo horizonte --evento-alvo ac_desligado --horizonte 600` | a janela é positiva se o desligamento vem nos próximos 600 s: é o que o produto precisa |
| Anomalia | treinar só em "normal" | poucos eventos; o rótulo vira só "normal" |

Recomendação: **evento + horizonte**, com o estado como controle. Exige eventos espaçados mais que o horizonte (≥ 15 min entre desligamentos, com horizonte de 10 min).

### 1.2 DP-11 — janela, passo e taxa

- Coletar a **5 s** (para estudar a janela) e reamostrar a **600 s offline** para mostrar o que o produto veria. A 600 s, Nyquist = 20 min: um desligamento que sobe 2 °C em 6 min cabe em uma amostra.
- **Reamostrar a 600 s offline não reproduz o sinal do produto.** O firmware da AP1 lê 5 amostras com 2,1 s entre elas (≈ 8,4 s), tira a mediana e aplica EMA; a 5 s de período isso é impossível (a mediana de 5 leva mais que o período). Então: coletar a 5 s com leitura única (firmware do Lab 03) e, para mostrar o que o produto veria, **ou** aplicar mediana + EMA offline sobre a série (declarando que é simulação) **ou** gravar um trecho a 600 s no próprio nó, com deep sleep. Declarar qual dos dois.
- Janela inicial: 300 s, passo 150 s, completude ≥ 80 %. Variar uma coisa por vez no CT-29.
- Se vocês adotarem outro horizonte ou janela, o `janelar.py` já aceita (`--janela --passo --horizonte`).

---

## 2. Campanha 2: protocolo e como juntar os dados

### 2.1 Requisitos mínimos (propostos — ratificar com o docente)

- **≥ 3 sessões em ≥ 2 dias**, cada uma com ≥ 1 h sem evento e ≥ 3 desligamentos; **≥ 10 eventos no total** (2 sessões de treino, 1 de validação, 1 de teste).
- **Termômetro de referência** ao lado do DHT22 (serve também ao CT-RNF04).
- **RSSI contínuo**, não só nas falhas (exige o firmware publicar `rssi_dbm` em toda mensagem).
- **Diário e ficha** como no Apêndice F da AP2, mais início/fim de cada sessão e distância do nó ao aparelho.
- Completude ≥ 95 % das leituras esperadas, **só contando leituras com grandezas** (RNF-13). Na AP2 foram 60,6 %. A hipótese é o timeout de 1 s do cliente MQTT (N1/CT-42); sem corrigir, a campanha 2 repete a AP2.

### 2.2 Sessão piloto (fazer primeiro, 1 h, 1 desligamento)

Não depende do firmware unificado: roda com o firmware do Lab 03 e testa a cadeia nova de ponta a ponta.

1. Sincronizar o relógio do computador (`timedatectl`; no Windows "sincronizar agora").
2. Terminal 1: `python3 gravador/gravador.py --host ENDERECO --usuario eq01`
   Confirmar a linha `assinando … .../eventos`.
3. Terminal 2, no instante em que o ar desligar: `python3 gravador/evento.py ac_desligado --host ENDERECO --usuario eq01 --no no02 --sessao S0`
   Se esqueceu: `--atraso 20` (o evento foi há 20 s; vira incerteza do rótulo).
4. Conferir que o evento apareceu no `gravador/dados/mensagens.csv` (topico `…/eventos`).
5. Passar o pipeline (seção 2.4) e ver se `janelar.py` lista o evento e rotula janelas.

**Passa se:** o evento aparece no CSV com o `ts` do relógio do computador e o `janelar.py` imprime `evento HH:MM:SS ac_desligado (+-0 s, mqtt)`. Se o broker recusar o tópico (ACL do usuário da equipe), usar `--local` e avisar o docente.

### 2.3 Estrutura de pastas

```
dados/campanha2/
  mensagens_<quem>.csv      cada gravador, copiado de gravador/dados/mensagens.csv (nome único por computador)
  eventos_manual.csv        cópia de gravador/dados/eventos_manual.csv (só se usaram --local)
  sessoes.csv               uma linha por sessão (modelo abaixo)
  diario.md                 horários, posição do nó, quem anotou, imprevistos
  saida/                    gerada pelo pipeline (não editar à mão)
```

`sessoes.csv` (horários no fuso local; `estado_inicial` é obrigatório para rotular antes do 1º evento):

```
sessao,inicio,fim,estado_inicial,posicao_no,obs
S1,2026-11-28 14:00:00,2026-11-28 15:30:00,ar_ligado,1 m do split,
S2,2026-11-28 16:00:00,2026-11-28 17:30:00,ar_ligado,1 m do split,
S3,2026-11-29 10:00:00,2026-11-29 11:30:00,ar_ligado,2 m do split,
```

Regras ao coletar:
- **Dois computadores gravando ao mesmo tempo é bom**: o `limpar.py` remove a duplicata por `(id, ts)` e uma queda de um gravador é coberta pelo outro. Cada um copia o seu CSV com nome próprio.
- O gravador **acrescenta** ao mesmo arquivo em toda execução: copiar ao fim de cada dia, não apagar o original antes de conferir.
- Nunca editar o `mensagens*.csv`. Erros de anotação se corrigem em `eventos_manual.csv` (com observação).

### 2.4 Rodar o pipeline (sempre nesta ordem)

```bash
mkdir -p dados/campanha2/saida
python3 pipeline/limpar.py      dados/campanha2 | tee dados/campanha2/saida/limpeza.txt
python3 pipeline/sincronizar.py dados/campanha2 | tee dados/campanha2/saida/grade.txt
python3 pipeline/janelar.py     dados/campanha2 --rotulo horizonte --evento-alvo ac_desligado --horizonte 600 | tee dados/campanha2/saida/janelas.txt
python3 pipeline/janelar.py     dados/campanha2 --rotulo horizonte --evento-alvo ac_desligado --horizonte 600 --sensibilidade 5,10,30 | tee dados/campanha2/saida/sensibilidade.txt
python3 gravador/qualidade.py   dados/campanha2/mensagens_<quem>.csv --de 14:00 --ate 15:30 | cut -c1-160 | tee dados/campanha2/saida/qualidade_S1.txt
```

(O `cut` evita a linha enorme de `status`.) Guardar os `.txt` em `saida/`: são a evidência dos CT-18 a CT-22 e CT-45.

**Cuidado com a completude do `qualidade.py`:** ela conta do primeiro ao último ponto do arquivo, **inclusive o tempo parado entre sessões**. Com várias sessões no mesmo CSV o número despenca e engana (numa simulação de 4 sessões deu 29 % para dados com 92 % de completude real). Para a completude **por sessão** use a tabela do `sincronizar.py`; use o `qualidade.py` só com `--de`/`--ate` (mesmo dia) apontando a uma sessão, como acima, ou para checar `faltam`, `repetidas`, `ts` nulo, reinícios e RSSI.

### 2.5 O que olhar em cada saída

| Saída | Métrica | Como ler | Alarme |
|---|---|---|---|
| `limpar.py` | **payload ilegível** | tem que ser 0 | > 0: ver as 5 linhas impressas; o firmware mandou fora do contrato |
| | descartes por motivo | cada motivo contado; `sem_grandezas` é falha do DHT22 | `ts_nulo` > 0: relógio do nó sem NTP |
| | duplicadas | se há 2 gravadores, deve ser > 0 | 0 com 2 gravadores: um não gravou |
| `sincronizar.py` | completude **útil**, **por sessão** | a que vale (só leituras com temp e umid); a tabela mostra uma linha por sessão | < 95 % (RNF-13) |
| | maior lacuna e lacunas | uma lacuna grande derruba janelas inteiras | > 300 s dentro de sessão: investigar (CT-42) |
| | `interpolados 0` | prova de que nada foi inventado | qualquer outro valor é bug |
| `janelar.py` | utilizáveis por rótulo | precisa de **ambas as classes** em treino e em teste | classe com < 10 janelas |
| | `transicao`/`ambigua` | são descartadas por pureza | muitas = margem grande demais |
| | sensibilidade | contagens por margem; se mudam muito, o rótulo é frágil (CT-21) | |
| | sha256 | rodar duas vezes: iguais (RF-09) | |
| `qualidade.py` | RSSI | mostra o n; se vier "AMOSTRA VIESADA", não concluir nada sobre o rádio | |

---

## 3. Firmware unificado: plano e contrato de log

### 3.1 Plano de construção do firmware unificado (para quem for testar com a ESP)

**Situação:** o código **não existe** [FALTA CÓDIGO]. Hoje há dois firmwares que não se falam: o do produto (AP1: alarme, sem rede) e o da campanha (Lab 03: rede, sem alarme). A AP3 não pode medir custo, autonomia nem latência num firmware que não é o do produto (DP-13). Este plano é para quem vai escrever **e testar na placa**: cada etapa termina com um teste e um commit.

**Bancada:** ESP32 + DHT22 + buzzer (GPIO26) + LED de alarme (GPIO27) + LED de status (GPIO25); divisor de bateria no GPIO34 (opcional); medidor de corrente **na linha da bateria** para a etapa FW-7. Computador com o `gravador.py` e `pio` (ou Arduino IDE). `secrets.h` **fora do Git**.

#### O que vem de onde

| Peça | Vem de | O que muda |
|---|---|---|
| Pinos, mediana de 5, EMA, alarme por limiar, NVS e comandos `SET`/`SHOW` | AP1 (`victor#sensores:esp32_dht22.ino`) | o `delay(3000)` do alarme não pode bloquear a rede (usar `millis()`); janela de comandos de 4 s só no boot por energização (decisão 9) |
| WiFi, NTP, MQTT com TLS, testamento, tópicos, payload JSON | Lab 03 (`firmware/sketch/sketch.ino`) | `seq` não pode voltar a 1 sem `boot`; `rssi_dbm` em toda mensagem; `setTimeout` configurável |
| Fila, `boot` em NVS, características, modelo, log `[C]`/`[M]`/`[E]` | **novo** | seção 3.2 |

#### Decisões de projeto (propostas; a equipe ratifica antes da FW-1)

1. **Dois modos no mesmo código** (`#define MODO_CAMPANHA` / `MODO_PRODUTO`).
   CAMPANHA: período 5 s, leitura única, rede sempre ligada, sem deep sleep (campanha 2 e testes de rede).
   PRODUTO: período 600 s, mediana de 5 + EMA, deep sleep, publica antes de dormir.
   Por quê: a mediana de 5 amostras leva 8,4 s, mais que o período de 5 s (DP-11); um modo único não existe.
2. **O alarme por limiar não depende de rede nem de modelo** (RF-13). Roda logo depois da leitura, antes de qualquer conexão; usa a mediana no PRODUTO e a leitura única na CAMPANHA.
3. **`boot` em NVS**, incrementado quando o despertar **não** for do temporizador (`esp_sleep_get_wakeup_cause()`). O `seq` recomeça a cada `boot` e `(id, boot, seq)` identifica a leitura. O `bootCount` da AP1 fica na RTC e não serve (0.5).
4. **Fila local sem desgaste de flash e sem silêncio:** buffer circular de leituras compactas (`ts`, temperatura, umidade; ~8 B cada). CAMPANHA: em RAM, com ≥ 10 min de folga (120 posições a 5 s). PRODUTO: em `RTC_DATA_ATTR` (sobrevive ao sono, **não** ao corte de energia: declarar). Fila cheia = descarta a mais antiga **e conta** (`descartes=` no log). Drena em ordem, com o `ts` original, QoS 1.
5. **Timeout do MQTT em tempo de execução** (`SET MQTT_TIMEOUT_MS=`; padrão 1000, como no Lab 03, até o CT-42 decidir), para o A/B sem recompilar.
6. **DHT sem laço de reboot:** leitura com tempo limitado e erro devolvido; contagem de falhas seguidas (`SET FALHAS_N=`, proposta: 3). Ao atingir N: `[E] evento=falha_dht` e mensagem em `…/alerta`. Biblioteca: começar pela `DHTesp` (a do Lab 03); se o CT-05R ainda travar, limitar o tempo por tarefa/watchdog.
7. **Payload:** `id`, `boot`, `seq`, `ts`, `temp_c`, `umid_pct` e `rssi_dbm` (este em **toda** mensagem). Mensagem sem leitura válida mantém `rssi_dbm` e some `temp_c`/`umid_pct` (como hoje; o `qualidade.py` já separa). Tópico novo `…/alerta` para falha do sensor e, depois, para a classe do modelo.
8. **Características no nó com acumuladores** (n, Σt, Σv, Σtv, Σt², Σv², mín, máx): média, inclinação, amplitude e desvio sem guardar a série. É a mesma conta do `lib.caracteristicas` e vale **antes** de existir modelo (CT-23).
9. **Janela de comandos do PRODUTO só no boot por energização:** economiza 4 s por ciclo (cerca de um terço dos ≈ 12,4 s acordado). Contrapartida: trocar a faixa exige EN ou corte de energia. Ratificar, porque mexe no CT-02R e na autonomia.

#### Etapas (não pular; um commit por etapa)

| Etapa | O que construir | Teste que fecha | Já destrava |
|---|---|---|---|
| **FW-0** | pasta `firmware/unificado/` (PlatformIO) com o Lab 03 compilando; AP1 trazida de `victor#sensores` | compila; liga e publica como no Lab 03 | — |
| **FW-1** | AP1 portada para o modo CAMPANHA: leitura única, alarme por limiar, NVS, comandos; **sem rede** | **CT-02R, CT-03R, CT-04R** na bancada | grupo A |
| **FW-2** | falha do DHT sem reboot + contador de falhas | **CT-05R** (DHT22 desconectado, 10 min) | H4, H9 |
| **FW-3** | `boot` em NVS, `seq` por boot, log `[C]` | **CT-41** (EN e corte de energia); `stats_log.py --reinicios boot` | RF-12 |
| **FW-4** | rede do Lab 03 integrada, `rssi_dbm` sempre, timeout configurável, log `[E]` | 1 h sem reboot espúrio (CT-39 parcial); **CT-42** (A/B 1 s × 5 s) | N1 |
| **FW-5** | fila e drenagem | **CT-40** (WiFi caído 2 min: 0 perdas, contador local × CSV) | RF-12 |
| **FW-6** | características no nó (+ `janela.h`) | **CT-23** (\|Δ\| ≤ 1e-3) | Cap. 5 |
| **FW-7** | modo PRODUTO: mediana de 5, EMA, deep sleep, publicar antes de dormir, fila na RTC | **CT-01R** (≥ 25 ciclos a 600 s), **CT-07R**, CT-36 | RNF-01, RNF-12 |
| **FW-8** | biblioteca do Edge Impulse: primeiro o `.zip` do Lab 04 (teste de fumaça: compila, cabe, roda), depois o modelo do TermoLOG; log `[M]` | **CT-32 a CT-35, CT-38** | Cap. 7 |
| **FW-9** | tópico `…/alerta`, integração final | **CT-39** (1 h), **CT-43, CT-44**, `tag ap3-rc` | Cap. 9 |

Os testes do grupo A (FW-1 e FW-2) e o CT-23 (FW-6) **não precisam de rede nem de modelo**: dá para fazê-los antes de o resto estar pronto.

#### Para quem testa com a ESP

- Antes de cada teste, anotar o hash do commit gravado (`git rev-parse --short HEAD`) e a etapa. Imprimir o hash no boot (passando `-D COMMIT=\"abc123\"` no `platformio.ini`) é a forma de não errar.
- Guardar o log serial **inteiro** de cada ensaio (`pio device monitor | tee log_CTxx.txt`); os números do relatório saem dele com `stats_log.py`.
- Falha também é resultado: anotar causa provável e próximo passo; não repetir até dar certo e esconder o que falhou.
- Não editar à mão faixa, período ou timeout no código: usar `SET`/`SHOW`, para o log provar a configuração do ensaio.

#### Riscos e pontos em aberto

- **Core do Arduino:** o `platformio.ini` fixa `espressif32@8.0.0`; a biblioteca do Edge Impulse pode exigir o core 2.0.x (Lab 04). Resolver antes da FW-8.
- **RAM com TLS:** o TLS é o maior consumidor suspeito de heap. Medir `heap_min` na FW-4 para saber se sobram os ≥ 100 KB do RNF-10 antes de colocar o modelo.
- **`setInsecure()`:** vale na campanha; o certificado entra no CT-46 (30/11).
- **ACL do broker:** `…/alerta` e `…/eventos` precisam ser permitidos ao usuário da equipe; conferir no piloto.
- **Relógio:** sem NTP o `ts` fica nulo. O firmware deve **segurar** a leitura até o relógio acertar (com limite de tentativas) e contar `ts_nulo`, em vez de publicar nulo em silêncio.
- **Fila na RTC** não sobrevive a corte de energia; declarar no Cap. 10.

### 3.2 Contrato de log serial

Para os testes de custo e integração produzirem números comparáveis, **toda medição sai por linhas `chave=valor`** que o `pipeline/stats_log.py` lê. Proposta (a equipe ratifica e o firmware implementa):

```
[M] t_ms=612345 boot=2 dsp_us=820 inf_us=3100 heap_free=187000 heap_min=171000 classe=1 score=0.93
[C] ciclo=7 t_ms=4200000 boot=2 acordado_ms=12100 seq=1234
[E] t_ms=612400 evento=falha_dht n=3
```

- `[M]` uma linha por **janela inferida**; `[C]` uma por **ciclo de leitura**; `[E]` eventos do firmware.
- `t_ms` = `millis()`; `boot` = contador em NVS incrementado a cada reinício; `heap_*` = `esp_get_free_heap_size()` e `esp_get_minimum_free_heap_size()`.
- Sem espaço em volta do `=` e sem vírgulas.

---

## 4. Testes pendentes

Numeração: continua a da AP2 (CT-18 em diante); reexecuções levam `R`. Todo CT cita requisito, **hash do commit** e arquivo de evidência. Vereditos: *atende* (critério numérico cumprido, evidência arquivada), *atende em parte* (condição declarada), *não atende* (**documentar causa e próximo passo**), *não executado* (nunca disfarçar).

Limiares em *itálico* são propostas da varredura, não regras do curso.

### 4.A Regressão das pendências da AP1/AP2 — **todos [PLACA]**

**CT-02R · RF-02 · P0 · trocar faixa sem recompilar**
- Fazer: nos ~4 s depois do boot, `SET TEMP_MIN=…` / `SET TEMP_MAX=…` (ou `UMID_*`), conferir com `SHOW`, reiniciar pelo botão **EN** (**não** pelo comando `RESET`, que restaura os padrões de fábrica) e conferir com `SHOW` de novo. 10 trocas, com valores diferentes a cada uma.
- Olhar: quantas das 10 persistiram após o reinício.
- Passa se: 10/10. Se falhar, registrar **a causa** (a AP1 só disse "não atende").
- Guardar: captura serial de cada tentativa.

**CT-03R · RF-03, RNF-02 · P0 · latência do alarme ≤ 2 s**
- Fazer: aquecer o sensor com faixa estreita, 10 ensaios. Medir com cronômetro externo ou GPIO/osciloscópio, ou LED + vídeo a 60 fps. Medir do **fim da leitura que cruza o limite** até o **início** do buzzer — não até o fim do pulso (o `delay(3000)` em `avaliarAlarme()` deixa a medida ambígua, I4).
- Olhar: planilha de 10 linhas; **mediana e máximo** em segundos.
- Passa se: disparo 10/10 e máximo ≤ 2 s, ou meta revista **com justificativa**.
- Guardar: planilha e vídeo.

**CT-04R · RF-04 · P1 · cessação do alarme**
- Fazer: repetir o CT-03 e retirar a fonte de calor.
- Olhar: ciclos até o alarme parar, no log serial com horas.
- Passa se: para em ≤ 1 ciclo.

**CT-05R · CT-05 + H9/H10 · P0 · sensor desconectado**
- Pré-requisito **[FALTA CÓDIGO]**: a causa do laço (AP1, `robustez.md`) é a leitura travar até o watchdog; testar uma biblioteca que devolva erro por timeout (a `DHTesp` do Lab 03) ou limitar o tempo de leitura, e agir quando `falhasConsecutivas` chegar a N (hoje só é contada).
- Fazer: com **DHT22** (não DHT11), desconectar o dado e deixar 10 min.
- Olhar: nº de reinícios no log (`boot` mudando, ou `rst:` no monitor); linha "falha de leitura"; após N falhas, alarme/aviso no tópico.
- Passa se: 0 laços de reinício, falha impressa, aviso publicado após N falhas.
- Guardar: log e hash do commit do timeout.

**CT-01R · RF-01 · P1 · período real de 600 s**
- Fazer: ≥ 25 ciclos a 600 s reais (deep sleep real, não o modo acelerado).
- Olhar: `python3 pipeline/stats_log.py log.txt --linha "[C]" --intervalos t_ms --esperado 600000 --tolerancia 0.10` → **maior sequência consecutiva** dentro de 600 s ± 10 %. Atenção: N linhas dão N−1 intervalos (I5).
- Passa se: ≥ 20 intervalos consecutivos dentro da faixa.

**CT-07R · RNF-01 · P0 · autonomia com corrente de bateria**
- Fazer: medidor **na linha da bateria**, ≥ 3 ciclos completos, anotando corrente e duração de cada fase (sono, leitura, rádio, alarme). **Não** usar o medidor USB em 5 V (E3: misturou 5 V com 3,7 V).
- Olhar: `I_média = Σ(I_i · Δt_i) / Σ Δt_i`; `mAh/dia = I_média[mA] · 24`; `autonomia[dias] = C_nominal[mAh] · 0,8 / mAh_dia` (o 0,8 é o derating declarado no Apêndice B). Uma linha por fase, cada uma com procedência (medido / folha de dados / estimado).
- Passa se: ≥ *30 d*, ou declarar o déficit com a conta.
- Guardar: planilha e foto do arranjo.
- Junto, medir a corrente do alarme (buzzer + LED, hoje 35 mA estimados, H11).

**CT-RNF04 · P2 · extremos do DHT22**
- Fazer: ≥ 2 pontos fora do típico (ambiente frio/quente) com termômetro de referência ao lado.
- Olhar: `erro = leitura DHT22 − referência`; **erro médio e máximo em módulo**, por ponto.
- Passa se: |erro| ≤ ±0,5 °C (incerteza declarada).

**CT-RNF05 · P1 · interferência do compressor/AC**
- Fazer: nó junto ao compressor/AC, ligado × desligado, **DHT22**. Gravar série bruta e filtrada (mediana de 5).
- Olhar: gráfico "antes e depois" prometido na AP1; nº de outliers na série bruta × filtrada. Declarar o limiar de outlier **antes** (ex.: |x − mediana móvel| > 1 °C).
- Passa se: nenhum outlier na série filtrada.

### 4.B Dados e pipeline — **[SCRIPT]**, já funcionam

| ID | Comando | Critério | Pri. |
|---|---|---|---|
| **CT-18** | `limpar.py PASTA` (bloco CT-18) | contagens iguais às do `qualidade.py`; 0 ilegíveis | P0 |
| **CT-19** | `limpar.py PASTA` (bloco CT-19) | cada descarte contado e com motivo; saída em `saida/descartes.csv`. Na AP2: 1213 | P0 |
| **CT-20** | `sincronizar.py PASTA` | 138 lacunas / 4387 s / 63,1 % na AP2; **0 interpolados** | P0 |
| **CT-21** | `janelar.py PASTA --sensibilidade 5,10,30` | tabela de janelas por margem; janela mista descartada. O erro de cada evento (`erro_s`) vale se for maior que a margem | P0 |
| **CT-22** | `janelar.py PASTA` com (W, S) variados | tabela de janelas por (W, S, rótulo). **Controle**: rodar nos dados de demonstração do notebook da aula (4094 → 4075 leituras e 142 → 127 janelas); sem o notebook, marcar *não executado* | P1 |
| **CT-23** | `janela_h.py PASTA/saida --listar` e `--indice N --destino firmware/sketch/janela.h` | **[FALTA CÓDIGO]** no ESP32: calcular média, inclinação, amplitude e desvio e imprimir com `%.6f`; \|Δ\| ≤ *1e-3* contra os `ESPERADO_*` | P0 |
| **CT-24** | `vazamento.py PASTA/saida/janelas.csv --treino S1,S2 --validacao S3 --teste S4` | nenhum par sobreposto, folga ≥ 1 janela, classes nas duas pontas. Sai com código 1 se reprovar | P0 |

Notas:
- **N6 (AP2)**: a conferência de contagens foi feita "por contagem independente no mesmo CSV". Para CT-18/20, o segundo caminho independente é o contador local do nó (`seq`, `[C] ciclo=`) × o CSV. Registrar as duas colunas.
- Duplicata se remove por `(id, ts)`, **nunca por `seq`** (o `seq` recomeça em 1 a cada reinício).
- Lacuna nunca é interpolada; fases "degradada/estável" definidas depois no CSV **não podem virar rótulo** (D12, vazamento).

### 4.C Modelo

| ID | Como fazer | Como olhar | Critério | Pri. |
|---|---|---|---|---|
| **CT-25** | `baseline.py JANELAS --treino S1,S2 --teste S4` → `maioria` e `limiar`; ver também `saida/predicoes_baseline.csv` | acerto **e MCC** do baseline **ao lado** do modelo, mesma partição de teste | publicados juntos. Sem partição o script avisa "RESUBSTITUIÇÃO": não usar como resultado | P0 |
| **CT-26** | treino / validação / teste **por sessão**; hiperparâmetros escolhidos só na validação; teste aberto **uma vez** | tabela do protocolo: sessões de cada parte, data, hash do commit, o que foi decidido na validação | sem retreino depois de ver o teste | P0 |
| **CT-27** | salvar as predições do modelo em CSV (`real,predito`) e rodar `python3 pipeline/metricas.py predicoes.csv` | matriz de confusão; **revocação da classe de falha** (a que manda), precisão, MCC, acerto balanceado | revocação da falha ≥ *0,90*; MCC acima do baseline por margem ≥ *0,2*; erros comentados | P0 |
| **CT-28** | `metricas.py predicoes.csv --alvo antes_do_evento --prevalencia P --janelas-por-dia 144` | precisão projetada e **alarmes falsos por dia** com a prevalência real assumida (declarar de onde veio P) | número reportado com P declarada | P1 |
| **CT-29** | uma mudança por vez (como o Lab 04): janela (V1), passo (V2), características × *raw* (V3), rede mínima/grande (V4/V5), taxa (V6) | tabela acerto × custo (flash, RAM, tempo); dizer se a mudança mexeu mais no acerto ou no custo | tabela completa | P1 |
| **CT-30** | leave-one-session-out: para cada sessão `Sk`, `vazamento.py` e `baseline.py --treino <as outras> --teste Sk` | MCC **por sessão** e a dispersão entre elas (média ± desvio) | dispersão relatada; se uma sessão destoa, dizer por quê | P1 |
| **CT-31** | apagar 20 % e 40 % dos pontos das janelas de teste e reavaliar | queda de acerto/MCC (liga com a fase degradada da AP2) | **[FALTA CÓDIGO]** (P2) | P2 |

Observação sobre o Edge Impulse: se a `janelas.csv` for usada como entrada, lembrar que as características dela são as quatro do `lib.caracteristicas`; se vocês usarem *raw* ou *spectral*, justificar (numa série quase DC, características espectrais tendem a ser pouco úteis — ressalva de Arablouei).

### 4.D Custo no ESP32 (a "Tabela 8" de vocês) — **[PLACA]** e firmware com o contrato da seção 3

Medido × estimado × afirmado: cada célula diz de qual dos três vem.

| ID | Como fazer | Como olhar | Critério | Pri. |
|---|---|---|---|---|
| **CT-32** | `pio run` e `pio run -t size` com e sem a biblioteca do modelo | bytes de **código** e de **parâmetros** separados (saída do build) | números dos dois binários | P0 |
| **CT-33** | log `[M]` com WiFi + MQTT + fila + modelo ligados | **RAM de pico** = `heap_total − heap_min`, **com o resto ligado** (não só a do modelo). `stats_log.py … --chave heap_min` | RAM livre ≥ *100 KB* | P0 |
| **CT-34** | `micros()` em volta do DSP e da inferência, ≥ 100 janelas | `python3 pipeline/stats_log.py log.txt --linha "[M]" --chave dsp_us --chave inf_us --limite-p95 inf_us=<10% do passo, em µs>` | p95 ≤ *10 %* do passo da janela | P0 |
| **CT-35** | int8 × float32; EON × TFLite | tabela com as duas colunas (Studio estima, vocês medem) e o **erro da estimativa** `(medido − estimado)/estimado` | Lab 04, E7 e Opcional A | P1 |
| **CT-36** | corrente durante a inferência e em repouso, ≥ 3 repetições | **energia por inferência** = `I[mA] · V[V] · t[s]` (mJ). Recalcular autonomia (como no CT-07R, mesma disciplina de 5 V × 3,7 V) | procedência por linha | P1 |
| **CT-37** | contar bytes por mensagem × mensagens por dia: bruto × características × só classe | tabela; comparar com o limite do canal (Aula 14/15). Conferir que o JSON de "73 bytes" tem 74–75 (F5) | tabela | P1 |
| **CT-38** | ≥ 3 h de inferência contínua, `heap_min` a cada janela | `stats_log.py log.txt --linha "[M]" --tendencia heap_min` → inclinação em bytes/h e queda total | sem tendência de queda (fecha N7) | P1 |

### 4.E Integração e campo

| ID | Como fazer | Como olhar | Critério | Pri. |
|---|---|---|---|---|
| **CT-39** | **[FALTA CÓDIGO]** firmware unificado (mediana+EMA+alarme+NVS+MQTT+fila+boot+modelo) num **único** commit; rodar 1 h | `stats_log.py log.txt --reinicios boot` | compila e roda 1 h sem reinício espúrio | P0 |
| **CT-40** | **[PLACA]** derrubar o WiFi por 2 min; comparar o contador local (`seq` no log) com o CSV | `qualidade.py … --de HH:MM --ate HH:MM` na janela do teste: `faltam` = 0, completude útil = 100 % | 0 leituras perdidas | P0 |
| **CT-41** | **[PLACA]** EN pelo botão e corte de energia | `boot` muda; 0 duplicata e 0 perda falsa no `qualidade.py`; reinício detectado **sem** depender do `seq` voltar a 1. Atenção: o `bootCount` da AP1 fica na RTC e zera em EN/corte, então o `boot` precisa de contador na NVS (seção 0.5) | `boot` distinto por reinício | P1 |
| **CT-42** | **[PLACA]** A/B do timeout MQTT: 1 s × 5 s, mesma carga, ≥ 1 h cada. Em `256dpi/MQTT`, `mqtt.setTimeout(ms)` (padrão 1000; conferir na biblioteca) | `python3 integracao/conta_reconexoes.py CSV` → **quedas por hora** antes e depois; latência ao broker | causa confirmada **ou refutada** (hoje é hipótese, N1) | P0 |
| **CT-43** | **[PLACA]** evento real (AC desligado) → inferência no nó → publicação → painel | `latência = t_chegada(alerta no CSV) − ts(evento anotado com evento.py)`, ambos no relógio do computador; o erro é o tempo de reação de quem anotou (± 1–2 s) | classe correta e latência cronometrada | P0 |
| **CT-44** | **[PLACA]** com o modelo ativo, forçar leitura fora da faixa | alarme local em 10/10; **nenhum falso alarme em 1 h estável** | 10/10 e 0 falsos | P1 |
| **CT-45** | **[PLACA]** campanha 2 (seção 2) | `sincronizar.py`: completude **útil** por sessão; `qualidade.py` com ts nulo, boot, sem-grandezas e RSSI separados | ≥ 95 %; eventos via canal de eventos; ≥ 10 eventos | P0 |
| **CT-46** | opcional (30/11): broker próprio com autenticação; certificado verificado em vez de `setInsecure()` | conexão rejeitada sem credencial | P2 | P2 |

Fecham-se junto: **N8** (o servidor derruba o lote com vários desvios — HTTP 500; corrigir ou declarar) e **N3** (CT-15 "atende" sem medir a farmácia: medir no local ou rebaixar para "atende em parte").

### 4.F Lab 04 (Edge Impulse) — **ainda não feito**, só computador

Aula 18, 16/11. Não tem entrega, mas a **ficha e o `.zip` são o ponto de partida do Lab 05 (23/11)** e alimentam os Caps. 6 e 7 (`Roteiro_Lab04_Edge_Impulse_16-11-2026.pdf`). Precisa de notebook com navegador e uma conta gratuita (studio.edgeimpulse.com) de **uma** pessoa da equipe; ~80 min. **Não usa dados do TermoLOG**: é um projeto público de reconhecimento de movimento (acelerômetro, 4 classes: `idle`, `snake`, `wave`, `updown`; `studio.edgeimpulse.com/public/14299/latest`).

- **Variação da equipe:** equipe 1 faz a **V1 — janela curta** (*Window size* de 2000 para 1000 ms). Regra de ouro: só uma coisa muda.
- Papéis sugeridos: piloto (mexe no Studio), leitor (lê o roteiro), escrivão (preenche a ficha).

| ID | Etapa (tempo) | O que fazer | O que anotar | Pri. |
|---|---|---|---|---|
| **L04-REF** | E0–E5 (~47 min) | clonar o projeto como `lab04-eq01` e escolher o ESP32 como placa-alvo; ver a divisão Train/Test; no *Impulse* confirmar janela 2000 ms, passo 80 ms, 62,5 Hz e **apagar o bloco *Anomaly Detection (K-means)*** (*Save impulse*); *Spectral features* → *Generate features* e olhar o *Feature explorer*; treinar o *Classifier* **sem mudar nada**; *Model testing* → *Classify all* | placa-alvo; divisão Train/Test e se foi **por gravação ou por janela**; tempo e RAM das características; camadas e neurônios; acurácia de validação, matriz, **classe que mais erra e com qual**; tempo de inferência, RAM de pico e flash em **int8 e float32**; acurácia de teste | P0 |
| **L04-VAR** | E6 (~25 min) | aplicar a **V1** (1000 ms), *Save impulse* → E3 → E4 → E5 | os mesmos números da referência; nº de janelas; **uma frase**: a mudança mexeu mais no acerto ou no custo? | P0 |
| **L04-DEP** | E7 (~8 min) | *Deployment* → *Arduino library*; comparar *Quantized (int8)* × *Unoptimized (float32)* e *EON Compiler* × *TensorFlow Lite*; **Build** com int8 + EON | linha int8 + EON (tempo, RAM, flash); guardar o `.zip` (`ei-lab04-eq01-arduino-1.0.1.zip`) **fora do Git** (o `.gitignore` já ignora `*.zip`) e fotografar a ficha | P0 |
| **L04-ESP32** | Opcional A, no Lab 05 **[PLACA]** | Arduino IDE com o pacote **esp32 2.0.x** (a 3.x dá erro de compilação com a biblioteca); exemplo `static_buffer`; colar uma janela real (*Live classification* → *Classify existing sample* → *Copy to clipboard*); monitor serial a 115200 | tempo de DSP e de classificação **medidos** ao lado do estimado do E7 (o "medido × estimado" do CT-35) | P1 |
| **L04-PESSOA** | Bônus B (~10 min) | celular como dispositivo (*Devices* → *Connect a new device*), aceno de `wave` por 10 s | janelas de `wave` do celular classificadas como `wave`, de quantas | P2 |

O projeto do PlatformIO fixa `espressif32@8.0.0`: **conferir qual core do Arduino isso traz** antes de usar a biblioteca do Edge Impulse no firmware (o Lab 04 avisa que a 3.x não compila).

**Como o Lab 04 alimenta a AP3**

| Do Lab 04 | Entra em | Como |
|---|---|---|
| V1 + frase "acerto ou custo" | CT-29, Cap. 6 | uma linha da tabela "mudança × acerto × custo"; a AP3 repete a lógica com os dados do TermoLOG |
| int8 × float32, EON × TFLite (E4, E7) | CT-35 | são as colunas **estimadas**; o Lab 05 e o `L04-ESP32` dão o **medido** |
| "Para os mestrandos" 1 (baseline) | CT-25 | acerto de quem responde sempre a classe mais frequente do teste (contagens em *Data acquisition*); comparar com a acurácia da referência |
| "Para os mestrandos" 2 (MCC) | CT-27 | digitar a matriz do E5 **em contagens** (porcentagem × nº de janelas de cada classe de teste) num CSV e rodar `python3 pipeline/metricas.py --matriz matriz.csv`, uma para a referência e outra para a variação; a diferença de MCC é maior que a de acurácia? |
| "Para os mestrandos" 3 (sobreposição) | CT-24 | janela de 2000 ms com passo de 80 ms se sobrepõe em **96 %**: por isso a divisão tem que ser por gravação/sessão, e é o que o `vazamento.py` confere |

**Aviso de escopo:** os números do Lab 04 são de **outro problema** (acelerômetro). Citar como referência de método e de ordem de grandeza do custo, nunca como desempenho do TermoLOG.

**Projeto próprio do TermoLOG no Edge Impulse** (depois do Lab 04):

| ID | O que fazer | Pendência | Pri. |
|---|---|---|---|
| **EI-TERMOLOG** | criar o projeto e subir os trechos rotulados da campanha 2; repetir a receita do Lab 04 (janela → características → rede → teste) | **[FALTA CÓDIGO]** exportar do `pipeline/` um CSV por trecho rotulado (tempo em ms, `temp_c`, `umid_pct`); **conferir o formato do *uploader* na documentação do Edge Impulse**. O Studio faz o próprio janelamento, então janela e passo dele têm que bater com os do `janelar.py` (DP-11) para as contagens e o `vazamento.py` valerem. Fazer **cada amostra = um trecho de uma sessão**, para o Train/Test do Studio separar por sessão. Definir depois da DP-10 e da DP-12 | P0 |

---

## 5. Pendências que não são teste (texto e rastreabilidade)

Não bloqueiam a coleta, mas entram no relatório da AP3:

| Pendência | O que fazer |
|---|---|
| **I3 / DP-9** | criar a DP da inferência e reescrever a DP-5 (trata do dado agregado, não do alarme) |
| **F1 / F2** | separar sempre L1 (AP1: alarme) e L2 (campanha: comunicação); todo número de comunicação é do L2, todo de alarme é do L1 |
| **D1, D2** | já tratados pelo `qualidade.py`; usar **1213** leituras e 60,6 % como baseline; não citar o RSSI "−15 a −29 dBm" como contínuo |
| **D4, D5** | reconciliar 553 × 570 × 764 quedas e as fases que somam 2019 em vez de 2003 antes de citar |
| **E1…E4** | autonomia com procedência por linha e uma só base (com derating, 2080 mAh) |
| **R1** | tabela de rastreabilidade: CT-06/RF-02, CT-16 sem requisito, "Seção 6.3" onde seria 6.2 |
| **R2** | declaração de IA atualizada: ML/Edge Impulse e qualquer apoio no pipeline |
| **R3 / R4** | registro de eventos agora vem do canal de eventos (várias linhas, resolução de segundos); papéis: quem anotou os eventos |
| **R5** | `observações.txt` pede remover menções a "Engenharia de Software II": conferir no PDF/LaTeX antes de enviar |
| **Referências do módulo** | Arablouei et al. (2023), Fouda et al. (2022), Warden e Situnayake (2019), David et al. (2021), Banbury et al. (2021), Zhou et al. (2019), Hammerla e Plötz (2015), docs do Edge Impulse |

---

## 6. Cronograma e quem precisa do quê

AP3 em **07/12**. Hoje, 20/11, a campanha 2 já está três dias atrasada em relação ao plano.

| Quando | O que | Precisa de |
|---|---|---|
| 20–21/11 | ratificar DP-10 e DP-11 (seção 1); trazer o firmware da AP1 de `victor#sensores` para a base do unificado (0.5) | reunião da equipe |
| 20–22/11 | **fazer o Lab 04** (4.F): ficha, `.zip` e a V1; é pré-requisito do Lab 05 | notebook, conta no Edge Impulse; sem placa |
| 21–22/11 | **sessão piloto** (2.2): valida `evento.py`, gravador e pipeline com dados reais | placa + broker + 2 pessoas |
| 22/11 | etapas FW-0 a FW-5 do firmware unificado (3.1): timeout, `boot` e fila, para a campanha 2 não repetir a AP2 | firmware e placa |
| 23/11 (Lab 05) | medir latência, RAM e consumo no ESP32 com a biblioteca do Lab 04 (`L04-ESP32`, CT-32…CT-36, CT-38) | placa, medidor, o `.zip` do Lab 04 |
| 23–29/11 | **campanha 2** (≥ 3 sessões, ≥ 2 dias, ≥ 10 eventos) + CT-42 (A/B do timeout) | placa, ar-condicionado, termômetro |
| 24/11–03/12 | pipeline + modelo (CT-18…CT-31) e regressões do grupo A | só computador (exceto grupo A) |
| 25/11, 30/11 | aulas de operação e de segurança → discussão de CT-31 e CT-46 | — |
| 04–06/12 | congelar (`tag ap3-rc`), compilar o PDF, checklist de envio | — |

**Por tipo de tarefa** (distribuir como a equipe preferir):

| Tipo | Itens |
|---|---|
| Só computador | **Lab 04** (4.F), pipeline (seção 2.4), CT-24 a CT-30, redação (seção 5), Edge Impulse |
| Placa / firmware | firmware unificado (plano em 3.1), CT-05R, CT-23 (lado ESP32), CT-39…CT-44 |
| Bancada e medição | CT-02R, CT-03R, CT-04R, CT-01R, CT-07R, CT-RNF04/05, CT-32…CT-38 |
| Campo / campanha | sessões da campanha 2 (CT-45), diário, termômetro de referência, eventos |

---

## 7. Checklist de fechamento (antes de enviar)

- [ ] `tag ap3-rc` no firmware, `gravador/` e `pipeline/`; hash do commit citado no Cap. 4
- [ ] `python3 -m unittest discover -s pipeline -p "test_*.py"` passando
- [ ] Cada CT: requisito, commit, evidência, veredito (*atende* / *em parte* / *não atende com causa* / *não executado*)
- [ ] Lab 04: ficha preenchida (foto), `.zip` guardado, V1 e a frase "acerto ou custo" no Cap. 6
- [ ] Baseline publicado ao lado do modelo; teste aberto uma vez; `vazamento.py` aprovado
- [ ] Tabela de custo com *medido × estimado × afirmado* e energia por inferência
- [ ] Todo número com procedência e unidade; nenhuma lacuna interpolada
- [ ] Declaração de IA atualizada; referências do módulo; "Engenharia de Software II" removido
- [ ] `dados/campanha2/` com `mensagens*.csv`, `sessoes.csv`, `eventos_manual.csv` (se houver), `diario.md` e `saida/`
