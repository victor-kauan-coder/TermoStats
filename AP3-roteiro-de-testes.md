# TermoLOG · AP3 — roteiro de testes e de coleta

Documento de trabalho da equipe (não entra no relatório). Atualizado em 20/11/2026, **depois** dos ajustes de código que não dependem da placa, e revisto em **25/11** com as decisões da equipe: **sem alarme local** (só notificação do servidor por Telegram e e-mail), **rádio LoRa** (DP-8 revista), **filtro = mediana de 5 da AP1, sem EMA**, **firmware do produto TermoLOG como base** (o "firmware unificado" saiu), **previsão de série temporal da temperatura, no servidor** (DP-9, DP-10), **produção a 600 s e modo de teste a 20/60 s só para a apresentação** (DP-11).

**Revisto em 06/12** com as decisões das duas coletas (30/11 e 05/12) e do relatório final:
- **DP-10 revista: duas tarefas.** Além da previsão de 30 min (regressão), o servidor **classifica cada leitura** como estável, subindo ou caindo (detecção de mudança brusca). Motivo: nas duas coletas, o Chronos-Bolt empata com a persistência (MAE 1,16 e 1,99 °C contra 1,03 e 2,07), porque o erro está nos 30 min depois de cada liga/desliga do ar, que nada na série antecipa.
- **DP-18 (nova): detector = taxa de Theil-Sen dos últimos 15 min, alarme acima de 0,17 °C/min**, um por episódio, só no painel (não notifica). Comparado com Page-Hinkley, CUSUM e "surpresa" (`dados/coleta_ap3_2/deteccao-analise-3.md`). **Validação por sessão inteira** (`previsao/validacao_sessao.py`): calibrado na coleta 1, acertou 11/11 na coleta 2 sem alarme falso; calibrado na coleta 2, deu 32 alarmes falsos na coleta 1.
- **Modelo do painel: Chronos-Bolt tiny** (o mesmo erro do base, 24 vezes menor, 6 a 8 vezes mais rápido).
- Testes feitos e números estão no relatório (`docs/`, Caps. 5 a 8). Não executados: CT-01R a 600 s, CT-07R (corrente), latência da notificação cronometrada; CT-05R reprovado (o nó reinicia com o DHT22 solto).

**Revisto em 30/11** com as decisões seguintes:
- **o TermoLOG fica intocado (DP-16).** O `8b1ad35` foi copiado para `termolog/` no TermoStats, com os patches já aplicados. Issues, PRs e contrato de API passam a ficar no TermoStats e na wiki dele;
- **modelo pronto, sem treino (DP-17)**: o Chronos-Bolt, só com a temperatura;
- **a previsão não afeta o controle do AC** (correção de 30/11, à tarde). O controle do AC pelo painel continua como no TermoLOG. O modelo usa só a temperatura. Os comandos registrados aparecem só como contexto descritivo, e o erro é analisado só nos trechos de variação rápida da própria série;
- **passo da série inferido das leituras** (DP-10 revista);
- **DP-11 revista**: produção (tempo prático de aplicação) a 600 s. O teste é a **60 s**, o padrão do firmware, e é a taxa da **coleta** e da **apresentação**. O caso real a 600 s sai da mesma coleta por reamostragem. Coleta de *≥ 2 dias*, com o nó de borda no USB.

Complementa `AP3-varredura-e-plano-de-testes.md` (que diz *o que* está pendente e *por quê*); este diz **como fazer, o que medir, como olhar o número e o que guardar**.

Tudo roda da raiz do repositório com Python 3 e só a biblioteca padrão, com duas exceções:
- o `gravador.py` e o `evento.py` sem `--local` precisam de `pip install paho-mqtt`. No produto da AP3 não há broker, então eles ficam para os dados da AP2;
- desde 30/11, o `previsao/avaliar.py` (Chronos-Bolt) precisa de `previsao/requirements.txt` (torch + chronos-forecasting), num ambiente separado. Os baselines rodam sem essas dependências.

O backend copiado (`termolog/backend/`) tem as dependências e os testes dele (pytest, PostgreSQL).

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
| Gravador assina `…/+/eventos` | `gravador/gravador.py` | alterado; **não testado contra o broker**. Na AP3 só serve para o firmware do Lab 03 (histórico); a coleta da AP3 usa o `importar_api.py` |
| Anotar eventos | `gravador/evento.py` | `--simular` e `--local` testados; publicação MQTT **não testada contra o broker** |
| Relatório de qualidade | `gravador/qualidade.py` | agora separa mensagens com/sem grandezas, mostra `ts` nulo sempre, RSSI com o n e o aviso de amostra viesada, completude útil, reinício por `boot` |
| Pipeline CT-18…CT-24 | `pipeline/limpar.py`, `sincronizar.py`, `janelar.py`, `vazamento.py` | rodam na campanha da AP2 e reproduzem os números da varredura; 13 testes automáticos (`python3 -m unittest discover -s pipeline -p "test_*.py"`), incluindo 3 sessões sintéticas |
| Baseline e métricas | `pipeline/baseline.py`, `metricas.py` | testados com contas feitas à mão; `metricas.py --matriz` lê direto a matriz de confusão do Edge Impulse (Lab 04) |
| Gerador de `janela.h` | `pipeline/janela_h.py` | gera a janela e as respostas esperadas; o lado do ESP32 ainda não existe |
| Estatística de log serial | `pipeline/stats_log.py` | testado com log sintético |
| Wokwi | `firmware/diagram.json` | DHT22 movido do GPIO15 para o GPIO4, igual ao sketch (F3). Vale só para o firmware do Lab 03 (histórico): no produto, o DHT22 fica no GPIO22 |
| Importar da API | `integracao/importar_api.py` | leituras da API do TermoLOG (e do backend copiado, que tem as mesmas rotas) → `mensagens_api.csv` no formato do gravador. Com `--sala`, os comandos de climatização **entregues** viram eventos `ac_ligado`/`ac_desligado`/`ac_ajustado` (`erro_s` = janela + ciclo), usados só como contexto descritivo (ex.: marcados no gráfico da série), sem métrica por comando e nunca como entrada (DP-17); 4 testes sem rede (`python3 -m unittest discover -s integracao -p "test_*.py"`), incluindo o `limpar.py` de ponta a ponta. **Não testado contra uma API rodando** |
| Firmware do produto | **`termolog/firmware/termolog/`**: cópia do `ES2-UFPI/TermoLOG` `8b1ad35`, com os patches de `firmware/termolog-adaptacoes/` **já aplicados** (30/11) | base pronta (rede LoRa, fila, NTP, HTTPS); patches da AP3 compilados no clone temporário (`LEIAME.md`), **não testados em placa**; a cópia não foi recompilada (seção 3) |
| Backend e painel do produto | `termolog/backend/`, `termolog/frontend/`, `termolog/docker-compose.yml` (cópia do `8b1ad35`; origem em `termolog/ORIGEM.md`) | copiados em 30/11, sem commit. O TermoLOG original não muda mais (DP-16) |
| Previsão (DP-17) | `termolog/backend/previsoes/` (tabela `previsoes`, migration `0022`, thread, rotas) e `previsao/avaliar.py` | **pronto em 30/11**: 904 testes do backend e 10 do `avaliar.py` passando; ainda não rodou com os nós reais. Rotas novas documentadas na wiki do TermoStats (`Contrato-de-API-AP3`) |

### 0.3 O que NÃO está pronto

- **Coleta contínua a 60 s** (DP-11 revista): não tinha começado em 30/11, e é o caminho crítico. Cada dia rende 1440 leituras. Sem treino (DP-17), o plano pede *≥ 2 dias*: 1 de validação e 1 de teste.
- **Reamostragem a 600 s** no `previsao/avaliar.py` (`--reamostrar-s 600`), para tirar o caso real da mesma coleta: **[FALTA CÓDIGO]**.
- **Firmware testado em placa** (seção 3.1): os patches estão aplicados na cópia `termolog/`, mas falta compilar a partir dela, gravar os dois nós e conferir o filtro da DP-15 e o log estruturado.
- **Previsão** (pronta em 30/11; ainda sem os nós reais): o módulo `termolog/backend/previsoes/` (CT-43) e o `previsao/avaliar.py`, que faz as origens (CT-21), a separação (CT-24), os baselines (CT-25), as métricas (CT-27) e o benchmarking (CT-29).
- **Issue no TermoStats** (não no TermoLOG): o backend copiado avisar quando um sensor fica mudo (CT-05R).
- **Pergunta ao docente** sobre o item "treinamento" da AP3 com um modelo pronto (risco da DP-17).
- **Tela da previsão** no frontend copiado (`termolog/frontend/`): depois.
- **Lab 04 (Edge Impulse)**: **ainda não foi feito** em 20/11 (confirmar). É atividade do curso; para o TermoLOG, serve só à estimativa opcional do CT-35.
- **Leitor das amostras brutas** do `[C]` para o CT-RNF05.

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
| **`ES2-UFPI/TermoLOG` `main` (`8b1ad35`)** → copiado para **`termolog/`** neste repositório (30/11) | `firmware/termolog/no_borda` (DHT22 no GPIO22, LoRa, IR, deep sleep, média de 5 em 60 s) e `no_central` (LoRa, fila LittleFS, NTP, HTTPS, heartbeat, backoff); backend com faixa por sala, alertas, Telegram e e-mail | **firmware do produto** (L5 atualizado): base da AP3. Na cópia, os patches da seção 3 já estão aplicados; o repositório original não muda (DP-16) |
| `victor#sensores` | `esp32_dht22.ino` (592 linhas): DHT22 no GPIO4, buzzer GPIO26, LED GPIO27, VBAT GPIO34, mediana de 5 + EMA (α = 0,30), NVS, comandos `SET`/`SHOW`/`RESET`/`CONFIG`, deep sleep; **sem rede**. Também `DHT11/src/main.cpp` (a mesma lógica com DHT11 e `TESTE_100_CICLOS 1`, modo acelerado de 1 s de sono), `DHT11/robustez.md`, `DHT11/teste_100_ciclos.log` e `Relatorio-TermoLOG-AP1.zip` | **firmware da AP1 (L1)**: origem do filtro (mediana de 5); o alarme e os comandos `SET` não seguem |
| `entrega-ap2`, `entrega-ap3`, `origin/lab3` | firmware do Lab 03: WiFi + MQTT/TLS, biblioteca `DHTesp`, leitura única, sem alarme, sem sono (em `lab3` fica em `wokwi/sketch/`) | **firmware da campanha (L2)** |
| `origin/apendice_b` | ferramenta de medição HTTP/NTP do Apêndice B (menu serial, módulos `relogio`, `payload`, `calculo` com teste) | referência para NTP e JSON; não tem alarme |
| `teste-ble`, `teste-esp-now` | testes de rádio (`sensor`, `gateway`, `pacote.h`) | L4; histórico da AP2 |
| `atividades`, `felipe#lab2`, `victor#aula5` | labs 1 e 2 | sem relação com a AP3 |

Para trazer a base da AP1 sem trocar de branch: `git show 'victor#sensores:esp32_dht22.ino' > firmware/ap1/esp32_dht22.ino` (o arquivo é o mesmo da branch; o último commit dele é de 19/09).

**Fatos do firmware da AP1** (lidos no código; valem para entender a AP1 e o filtro, já que alarme e comandos `SET` saíram do produto):

- Os comandos só são lidos nos **~4 s depois do boot** (`CONFIG_JANELA_MS`): `SET INTERVALO|INTERVALO_ALARME|TEMP_MIN|TEMP_MAX|UMID_MIN|UMID_MAX=<valor>`, `SHOW`, `CONFIG` e `RESET`. **`RESET` restaura os padrões de fábrica** (600 s, alarme a 60 s, 15–25 °C, 40–70 %): não é o botão de reinício.
- `avaliarAlarme()` usa a **mediana**, não a EMA, e tem `delay(3000)` bloqueante: explica a ambiguidade da latência medida na AP1 (I4). O alarme saiu do produto (DP-14).
- Tempo acordado antes de qualquer rede: 4 s de janela serial + 4 × 2,1 s entre as 5 amostras ≈ **12,4 s** (I6).
- `bootCount`, a EMA e `falhasConsecutivas` ficam em `RTC_DATA_ATTR`: **zeram no corte de energia e no botão EN**. O `bootCount` conta despertares, não é um id de boot persistente. Para o campo `boot` (CT-41) é preciso um contador na NVS incrementado só quando o despertar **não** for do temporizador (`esp_sleep_get_wakeup_cause()`).
- `falhasConsecutivas` é contada, mas **nada acontece** quando ela cresce (H9).
- Laço de reboot do CT-05: segundo o `robustez.md` (ensaio com DHT11), a leitura trava até o watchdog reiniciar e o código nunca chega ao "Falha de leitura". A AP1 usa a biblioteca da Adafruit; o firmware do Lab 03 usa outra (`DHTesp`). Trocar a biblioteca ou limitar o tempo de leitura é o caminho, **mas é hipótese a testar** (CT-05R).
- Ponto de extensão da rede: o comentário "publicar ANTES de dormir", depois de `avaliarAlarme()` e antes de `dormir()`. É ali que entram WiFi, MQTT/TLS e a inferência. Na campanha, o TLS levou ~3,2 s de mediana, que somam ao tempo acordado.

---

## 1. Decisões que definem a coleta e o modelo (tomadas em 25/11, revistas em 30/11)

### 1.1 DP-10 e DP-17 — o que o modelo prevê e com qual modelo

**Previsão de série temporal:** a temperatura da sala *h* minutos à frente, a partir das leituras anteriores da própria série (regressão). **Desde 30/11, com um modelo pronto, sem treino (DP-17).**

Na AP2, o rótulo era o **estado** do cômodo (`ar_ligado`/`ar_desligado`). O `baseline.py` mostrou o problema: um limiar só na inclinação já separava os estados com MCC 0,92 em resubstituição, porque a inclinação *é o efeito* do estado. A previsão foge disso:
- o alvo é a própria temperatura medida, e não há rótulo manual;
- o baseline honesto é a **persistência** ("daqui a *h* min a temperatura é a de agora");
- o modelo só vale se errar menos que ela.

| Item | Escolha inicial | Onde muda |
|---|---|---|
| Alvo | temperatura em *t* + *h* | — |
| Horizonte *h* | ***30 min*** (3 passos a 600 s; 30 a 60 s): dá tempo de agir antes de a sala sair da faixa. A 20 s, usar *h* = 10 min (30 passos), porque 30 min dariam 90, acima dos 64 que o Chronos-Bolt recomenda `[A]` | CT-22, CT-29 |
| Entrada | só a **série de temperatura** do sensor (univariada): o contexto das últimas *24 h* (`PREVISAO_CONTEXTO_H`), com as lacunas como ausentes, nunca interpoladas. Nem umidade nem comandos do AC entram (DP-17) | CT-22, CT-29 |
| Passo | **inferido das leituras** (mediana dos intervalos; `PREVISAO_PASSO_S` força um valor), porque o `intervalo_leitura_s` vem nulo (US03 não feita); *h* e contexto em tempo físico (DP-11) | CT-48 |
| Baselines | sem treino: **persistência** e **tendência linear dos últimos 30 min** | CT-25 |
| Modelo | **Chronos-Bolt** (Amazon), pré-treinado, *zero-shot*; saída = quantis 0,1/0,5/0,9; variantes tiny/mini/small/base (`[A]`). Descartados: regressão própria, árvore e MLP (exigem treino), TimesFM (maior), TTM (contexto mínimo longo demais a 600 s `[A]`) | DP-17, CT-29 |
| Métricas | MAE, RMSE, **erro máximo** (sobre a mediana q0,5); à parte: o erro nos **trechos de variação rápida** da própria série (\|Δ*T*\| nos *h* min **antes** da origem > *0,5 °C*; só o passado). Não há métrica por comando do AC | CT-27 |
| Separação | **temporal**, sem treino: **validação** no primeiro dia (escolhas de variante, contexto e *h*), **teste** nos dias seguintes, aberto uma vez; erro por dia de teste | CT-24, CT-26, CT-30 |
| Onde roda | **no servidor** (DP-9): módulo `termolog/backend/previsoes/` do backend copiado, a cada leitura nova; offline em `previsao/avaliar.py` com as mesmas funções (paridade, RF-11) | CT-32, CT-43 |

**A previsão e o AC (correção de 30/11, à tarde):**
- **O controle não muda:** o AC continua sendo controlado pelo painel, como no TermoLOG (`POST /salas/{id}/climatizacao` → nó central → LED IR no GPIO17).
- **A previsão é só informativa:** não aciona nem altera o controle do AC, nem os alertas.
- **O AC não é entrada nem rótulo:** os comandos não entram no modelo.
- **São só contexto descritivo:** os comandos registrados no backend (`importar_api.py --sala`) podem ser marcados no gráfico da série, por exemplo quando o AC foi ligado, mas não há métrica por comando.
- **A análise do erro (decidida em 30/11)** fica só nos trechos de variação rápida **detectados na própria série** (já no `previsao/avaliar.py`).

**Risco (DP-17):** a descrição da AP3 (Aula 01) diz "pipeline completo, **treinamento**, otimização, implantação e benchmarking". O modelo pronto não é treinado pela equipe.
- **Ação:** perguntar ao docente (reposição de 02/12).
- **Argumento:**
  - o modelo foi pré-treinado por terceiros;
  - os dados da AP2 e a coleta da AP3 não bastam para treinar;
  - otimização e benchmarking são feitos de verdade (CT-29, CT-32).
- **Fallback:** uma regressão linear treinada nos dias coletados, como comparação.

### 1.2 DP-11 — taxas (revista em 30/11)

- **Produção (tempo prático de aplicação): 600 s** (10 min, RF-01 da AP1), build `-D JANELA_ENVIO_S=600`.
  - É o caso real que o relatório reporta.
  - A 600 s o modelo vê a **tendência lenta** (Nyquist de 20 min), não um degrau de poucos minutos. Declarar isso no Cap. 5.
  - Os números a 600 s saem da **mesma coleta a 60 s**, ficando com 1 leitura a cada 600 s: as outras são descartadas, nunca interpoladas. Para isso, o `previsao/avaliar.py` precisa de `--reamostrar-s 600` (**[FALTA CÓDIGO]**).
- **Teste: 60 s**, o padrão do firmware (`JANELA_ENVIO_S = 60`, sem flag). É a taxa da **coleta da AP3** e da **apresentação** (CT-48). Nyquist de 2 min: a 60 s o degrau de ~6 min aparece.
  - **20 s é possível** (`-D JANELA_ENVIO_S=20`; o mínimo é 15 s), mas com *h* = 30 min dá 90 passos, acima dos 64 que o Chronos-Bolt recomenda `[A]`. Se a apresentação usar 20 s, usar *h* = 10 min.
- **Cuidados:**
  - a 60 s o nó de borda fica acordado ≈ 9 s por minuto: **alimentar pelo USB** durante a coleta, não pela bateria;
  - a autonomia do caso real (CT-07R) e o período real (CT-01R) se medem num build a 600 s, numa sessão própria fora da coleta;
  - não misturar 60 s e 600 s no mesmo sensor durante a coleta.
- **Modelo nas duas taxas:**
  - o serviço infere o passo das leituras e converte *h* e o contexto, dados em tempo físico, em número de passos: a 600 s, 30 min são 3 passos; a 60 s, 30; a 20 s, 90;
  - o contexto máximo do Chronos-Bolt é de 2048 passos `[A]`: 24 h a 60 s são 1440 passos, e cabem; a 20 s, só ≈ 11 h;
  - assim o mesmo modelo serve às duas taxas, e o CT-48 confere o erro.

  Se não servir, a apresentação mostra a cadeia ao vivo a 60 s e a previsão sobre a série reamostrada a 600 s.

---

## 2. Coleta da AP3: protocolo e como juntar os dados

### 2.1 Requisitos mínimos (propostos — ratificar com o docente)

- **Coleta contínua a 60 s** (DP-11 revista) com o firmware de `termolog/firmware/termolog/` no padrão, sem flag, começando **já**.
  - Cada dia rende 1440 leituras; a série do caso real (600 s, 144/dia) sai dela por reamostragem.
  - Sem treino (DP-17): *≥ 2 dias* completos, 1 de validação e 1 de teste. Com 1 dia só, declarar como limitação. Cada dia a mais vira teste.
  - A taxa maior dá mais origens, mas a variedade de situações (manhã/tarde/noite, sala cheia/vazia) só vem com o tempo.
- **Nó de borda no USB** durante a coleta: a 60 s ele fica acordado ≈ 9 s por minuto. **Uma taxa só** no sensor da coleta: nada de 600 s nele até o fim.
- **Uso normal da sala**, sem roteiro. O AC é usado como no dia a dia, inclusive pelo painel. Os comandos do painel ficam registrados no backend sozinhos (`importar_api.py --sala` os exporta). O uso pelo controle remoto pode ir para o diário. Tudo isso é só contexto descritivo para o relatório.
- **Backend copiado (`termolog/`, Docker) e nó central ligados o tempo todo**, com a previsão ativa (CT-43). O `importar_api.py` roda uma vez por dia, e o CSV é guardado.
- **Completude ≥ 95 % por dia**, contando as leituras gravadas na API (RNF-13). Há fila no nó central e 3 tentativas com ack no LoRa; a perda que sobra é a do enlace, contada no `[C]` (`ack=0`) e no CT-47.
- **RSSI contínuo**: log `[R]` do nó central por pelo menos 1 dia.
- **Termômetro de referência** ao lado do DHT22 em pelo menos uma sessão (CT-RNF04).
- **Diário**: início, quedas de energia, mudanças de posição dos nós, uso do AC pelo controle remoto, lembrado depois (com o erro estimado). Os comandos dados pelo painel já ficam no backend.

### 2.2 Primeiro dia (fazer já)

1. Compilar, a partir de `termolog/firmware/termolog/` (patches já aplicados, seção 3.1), o nó de borda a **60 s** (o padrão, sem flag; a produção a 600 s fica para o CT-01R/CT-07R, em outro nó) e o nó central, e gravar os dois. Nó de borda no USB.
2. Subir o backend copiado (`docker compose up` em `termolog/`, com a previsão configurada) e cadastrar sala, sensor e gateway. Conferir no painel a primeira leitura.
3. Por 1 h, gravar a serial dos dois nós (`pio device monitor -f time | tee logs/borda_D1.txt`, idem `central_D1.txt`). Conferir:
   - `[E] evento=boot` e `[E] evento=firmware`;
   - um `[C]` por minuto com `ack=1`;
   - um `[R]` por pacote no nó central.
4. Depois de 24 h: `python3 integracao/importar_api.py --api URL --email EMAIL --sensor ID --inicio "…" --fim "…" --sala SALA dados/coleta_ap3` e passar o pipeline (2.4).

**Passa se:** ≈ 1440 leituras em 24 h, `limpar.py` com 0 ilegíveis e `sincronizar.py --periodo 60` com completude ≥ 95 %.

### 2.3 Estrutura de pastas

```
dados/coleta_ap3/
  mensagens_api.csv         gerado pelo integracao/importar_api.py (um por dia: mensagens_api_DD-MM.csv);
                            com --sala, inclui os comandos do AC entregues como eventos (só contexto descritivo)
  logs/                     serial dos nós, gravada com -f time
  diario.md                 quedas, mudanças, anotações
  saida/                    gerada pelo pipeline (não editar à mão)
dados/teste_bancada/        sessões no modo de teste (20 s/60 s), separadas da série de produção
```

Regras:
- A fonte da verdade das leituras é o **banco da API**. Os CSV diários se sobrepõem sem problema: o `limpar.py` tira a duplicata por `(id, ts)`.
- Nunca editar o `mensagens*.csv`. Os comandos do AC dados pelo painel vêm do backend (`--sala`). O uso pelo controle remoto, se lembrado, vai para o `diario.md` ou para um `eventos_manual.csv` (`evento.py --local`, com observação), só como contexto descritivo.
- O `--janela` padrão do script (60 s) já é o da coleta: dá o `erro_s` = janela + ciclo dos eventos do AC. Numa série a 600 s, use `--janela 600`.
- Guardar os logs seriais **brutos**: eles são o segundo caminho de contagem (`[C]` com `ack=1` × leituras na API).

### 2.4 Rodar o pipeline (sempre nesta ordem)

```bash
mkdir -p dados/coleta_ap3/saida
python3 integracao/importar_api.py --api URL --email EMAIL --sensor ID --inicio "…" --fim "…" --sala SALA dados/coleta_ap3
python3 pipeline/limpar.py      dados/coleta_ap3 | tee dados/coleta_ap3/saida/limpeza.txt
python3 pipeline/sincronizar.py dados/coleta_ap3 --periodo 60 | tee dados/coleta_ap3/saida/grade.txt
# série reamostrada a 600 s (caso real): --periodo 600 sobre a saída do --reamostrar-s 600 [FALTA CÓDIGO]
python3 pipeline/stats_log.py   dados/coleta_ap3/logs/central_D1.txt --linha "[R]" --chave rssi --chave snr | tee dados/coleta_ap3/saida/radio.txt
# previsão (seções 4.B/4.C): origens, baselines, Chronos-Bolt, métricas e tempo
# escolher a data do corte validação/teste antes de olhar o teste (CT-26)
python previsao/avaliar.py dados/coleta_ap3/saida/leituras.csv \
    --modelos persistencia,tendencia,chronos-bolt-tiny,chronos-bolt-small \
    --horizonte-min 30 --contexto-h 24 --validacao-ate "AAAA-MM-DD HH:MM" \
    | tee dados/coleta_ap3/saida/previsao.txt
```

O `janelar.py`, o `vazamento.py`, o `baseline.py` e o `metricas.py` atuais são de **classificação** (rótulo de evento). Eles continuam valendo para os dados da AP2. A previsão da AP3 usa o `previsao/avaliar.py`, que importa as funções de série e de previsão do `termolog/backend/previsoes/`; o `pipeline/pares.py` do plano antigo não será feito.

**Cuidado com a completude do `qualidade.py`:** ela conta do primeiro ao último ponto do arquivo, inclusive paradas. Para a completude **por dia**, use o `sincronizar.py`.

### 2.5 O que olhar em cada saída

| Saída | Métrica | Como ler | Sinal de problema |
|---|---|---|---|
| `limpar.py` | **payload ilegível** | tem que ser 0 | > 0: o `importar_api.py` ou a API mudaram de formato |
| | descartes por motivo | cada motivo contado | `fora_da_faixa` > 0: leitura absurda chegou à API |
| | duplicadas | com CSV diários sobrepostos, > 0 é normal | — |
| `sincronizar.py` | completude **útil** por dia | a que vale | < 95 % (RNF-13) |
| | maior lacuna | a 60 s, uma lacuna de 1 leitura tira 1 min da série (a 600 s, 10 min) | > *10 min* seguidos: conferir `ack=0` no `[C]`, a fila e a energia do nó central |
| | `interpolados 0` | prova de que nada foi inventado | qualquer outro valor é bug |
| `stats_log.py` `[R]` | RSSI e SNR | contínuo, um por pacote; p10 e mediana entram no CT-47 | RSSI p10 perto da sensibilidade do SF7: risco de perda |

---

## 3. Firmware do produto: adaptações e contrato de log

### 3.1 Plano (substitui o "firmware unificado"; DP-13)

**Situação:** o firmware do produto **existe**: `ES2-UFPI/TermoLOG`, `main` em `8b1ad35`, pasta `firmware/termolog/`, com dois sketches. **Desde 30/11 (DP-16)** ele foi copiado para `termolog/firmware/termolog/` neste repositório, e o TermoLOG original não muda mais. A comparação completa com AP1 e Lab 03 está em `AP3-firmware-ES2-x-roteiro.md`.

- **`no_borda`**: ESP32 + DHT22 (GPIO22) + LoRa SX1276 (NSS 5, RST 4, DIO0 2) + LED IR (GPIO17), em deep sleep.
- **`no_central`**: ESP32 com LoRa + Wi-Fi, fila de lotes na flash, NTP, HTTPS para a API.

As adaptações da AP3 estão em **`firmware/termolog-adaptacoes/`**, como patches sobre esse commit. Desde 30/11 elas estão **aplicadas** na cópia `termolog/`, e os `.patch` ficam como registro. O `LEIAME.md` da pasta diz o que foi compilado.

| Patch / etapa | O que faz | Teste que fecha | Pri. |
|---|---|---|---|
| **P1 — filtro (DP-15)** | um despertar por janela; rajada de 5 amostras a 2,1 s; ≥ 3 válidas; envia a **mediana**; sem EMA; janela mínima de 15 s | CT-RNF05, CT-01R, CT-07R | P0 |
| **P2 — log estruturado** | nó de borda: `boot` na NVS, `[C]` por janela (com as 5 amostras brutas), `[E]` para boot, falha do DHT, ack perdido, rádio reiniciado e comando IR. Nó central: `[R]` por pacote (RSSI, SNR) | CT-05R, CT-40, CT-41, CT-47 | P0 |
| **Exportação** | `integracao/importar_api.py` (no TermoStats): API → `mensagens_api.csv` no formato do gravador | CT-18…CT-21 | P0 |
| **Issue: sensor mudo** (no TermoStats) | o backend copiado avisa (Telegram/e-mail) quando um sensor ativo fica sem leitura por *k* janelas | CT-05R completo | P1 |
| **Previsão no servidor** | módulo `termolog/backend/previsoes/`: tabela `previsoes` (migration `0022`); thread que, a cada `PREVISAO_INTERVALO_S` (60 s), prevê para os sensores com leitura nova e grava; `GET /salas/{id}/previsao` (última previsão por sensor ativo + `risco` baixo/possivel/provavel/alto a partir dos quantis × faixa) e `GET /sensores/{id}/previsoes?inicio&fim` (previsto × real com erro). Configuração: `PREVISAO_MODELO` (`persistencia`, `tendencia`, `chronos-bolt-tiny`…), `PREVISAO_HORIZONTE_MIN` (30), `PREVISAO_CONTEXTO_H` (24), `PREVISAO_PASSO_S` (opcional). Rotas documentadas na wiki do TermoStats. Tela no painel copiado: depois | CT-43, CT-48 | P0 |

Não há modelo no ESP32 (DP-9): o log `[M]` da seção 3.2 não é mais necessário.

**Bancada:**
- dois ESP32 com módulo LoRa e antena (**nunca transmitir sem antena**), DHT22 no nó de borda;
- medidor de corrente **na linha da bateria** do nó de borda (CT-07R);
- backend rodando (`docker compose up` em `termolog/`, a cópia), com uma sala, um sensor e um gateway cadastrados (o `SENSOR_ID` e a chave vêm do painel);
- `segredos.h` do nó central **fora do Git**.

**Para quem testa com a ESP:**
- Anotar o hash gravado. O boot imprime `[E] evento=firmware commit=…` quando compilado com `-D COMMIT=\"$(git rev-parse --short HEAD)\"`.
- Gravar o log serial **inteiro** de cada ensaio, com a hora do computador: `pio device monitor -f time | tee log_CTxx.txt`. O nó de borda não tem relógio de parede; a hora vem do PC.
- Falha também é resultado: anotar causa provável e próximo passo.
- Faixa da sala: **só pelo painel** (é o que o CT-02R testa). Período: pelo build (`-D JANELA_ENVIO_S=…`), registrado no log.

**Riscos e pontos em aberto:**
- **Energia da rajada:** ~9 s acordado por ciclo, ou 1,6 % do tempo a 600 s. O CT-07R confirma com corrente medida.
- **A 60 s (coleta e apresentação)**, ~15 % do tempo acordado; **a 20 s**, ~45 %. Em ambos, usar fonte USB, não bateria.
- **Sem fila no nó de borda:** depois de 3 tentativas sem ack, a leitura se perde. Isso é contado no `[C]` (`ack=0`) e entra no CT-47.

### 3.2 Contrato de log serial

Toda medição sai por linhas `[X] chave=valor`, lidas pelo `pipeline/stats_log.py`. O formato exato das linhas está no `LEIAME.md` dos patches. Em resumo:

```
[C] boot=2 ciclo=7 seq=1234 validas=5 t_c=24.1 u_pct=55.0 amostras_t=24.1;24.1;24.2;24.1;24.1 ... tentativas=1 ack=1 acordado_ms=9100
[E] evento=falha_dht n=3
[R] sensor=1 seq=1234 rssi=-71 snr=9.5 repetida=0 guardada=1
```

- `[C]` uma por janela do nó de borda; `[E]` eventos do firmware; `[R]` uma por pacote recebido no nó central.
- `boot` = contador na NVS, incrementado quando o despertar **não** é do temporizador.
- Sem espaço em volta do `=` e sem vírgulas.

---

## 4. Testes pendentes

Numeração: continua a da AP2 (CT-18 em diante); reexecuções levam `R`. Todo CT cita requisito, **hash do commit** e arquivo de evidência. Vereditos: *atende* (critério numérico cumprido, evidência arquivada), *atende em parte* (condição declarada), *não atende* (**documentar causa e próximo passo**), *não executado* (nunca disfarçar).

Limiares em *itálico* são propostas da varredura, não regras do curso.

### 4.A Regressão das pendências da AP1/AP2 — **todos [PLACA]**

Com a DP-14 (sem alarme local), RF-03, RNF-02 e RF-04 foram revistos: o "alarme" virou **notificação do servidor** (Telegram e e-mail). A definição está na varredura, seção 6.3.

**CT-02R · RF-02 · P0 · trocar a faixa sem recompilar**
- Fazer: 10 trocas da faixa da sala **pelo painel**, com valores diferentes a cada vez. Depois de cada uma, conferir em `GET /salas` e esperar a leitura seguinte. No fim, reiniciar o backend (`docker compose restart`) e conferir de novo.
- Olhar: quantas das 10 persistiram e se a leitura seguinte foi classificada pela faixa nova (status da sala).
- Passa se: 10/10. Se falhar, registrar **a causa**.
- Guardar: capturas e respostas da API.

**CT-03R · RF-03, RNF-02 · P0 · notificação de saída de faixa**
- Fazer: 10 saídas de faixa, aquecendo o sensor ou baixando o máximo da faixa no painel abaixo da temperatura atual. Para cada uma, anotar:
  - **t0**: o fim da rajada que saiu da faixa (`[C]` do nó de borda, hora do PC);
  - **t1**: a `data_hora` do alerta na API;
  - **t2**: a chegada da mensagem no Telegram;
  - **t3**: a chegada no e-mail.
- Olhar: planilha de 10 linhas; latência t2 − t0 e t3 − t0 (mediana e máximo), decomposta em rajada → nó central (≤ ciclo) → API → canal.
- Passa se: 10/10 nos dois canais e máximo ≤ janela + ciclo + *60 s*.
- Guardar: planilha, capturas do Telegram e do e-mail.

**CT-04R · RF-04 · P1 · retorno à faixa**
- Fazer: repetir o CT-03R e retirar a fonte de calor.
- Olhar:
  - o status da sala volta a "ok" na primeira leitura dentro da faixa;
  - nenhuma notificação nova enquanto o alerta está pendente;
  - encerrar o alerta com a ação corretiva registra quem e quando.
- Passa se: os três itens.

**CT-05R · CT-05 + H9/H10 · P0 · sensor desconectado**
- Fazer: com **DHT22** (não DHT11), desconectar o dado e deixar 10 min.
- Olhar:
  - nº de reinícios: `boot` igual no `[C]`/`[E]`, nenhum `rst:` no monitor;
  - `[E] evento=falha_dht` a cada janela e `falha_dht_persistente` depois de N;
  - no servidor, o sensor para de receber leitura.
- Passa se: 0 laços de reinício e as falhas registradas. O **aviso ao usuário** depende da issue "sensor mudo" no TermoStats (backend copiado); sem ela, o veredito é **atende em parte**, declarado.
- Guardar: log e hash.

**CT-01R · RF-01 · P1 · período real**
- Fazer: ≥ 25 ciclos a **600 s** (≈ 4,2 h), com deep sleep real, numa **sessão própria** com o build de produção (`-D JANELA_ENVIO_S=600`), fora da coleta (que é a 60 s, DP-11 revista).
- Olhar: `python3 pipeline/stats_log.py log.txt --linha "[C]" --intervalos <coluna de hora> --esperado <período em ms> --tolerancia 0.10` sobre a hora do PC, ou os intervalos entre as `data_hora` da API. **Maior sequência consecutiva** dentro de ± 10 %. N linhas dão N−1 intervalos (I5).
- Passa se: ≥ 20 intervalos consecutivos dentro da faixa.

**CT-07R · RNF-01, RNF-12 · P0 · autonomia do nó de borda**
- Fazer: num build a **600 s** (fora da coleta), medidor **na linha da bateria** do nó de borda, ≥ 3 ciclos completos, anotando corrente e duração de cada fase. Se não der para medir a 600 s, calcular a partir do tempo acordado medido (`acordado_ms` do `[C]`):
  - sono;
  - rajada (5 amostras, ~8,4 s);
  - rádio (TX + espera do ack + comandos).
  **Não** usar o medidor USB em 5 V (E3). O nó central fica na tomada e não entra.
- Olhar: `I_média = Σ(I_i · Δt_i) / Σ Δt_i`; `mAh/dia = I_média[mA] · 24`; `autonomia[dias] = C_nominal[mAh] · 0,8 / mAh_dia`, no período do produto. Uma linha por fase, cada uma com procedência. Repetir a conta para 60 s e 600 s: mostra por que a produção é a 600 s e a coleta a 60 s vai no USB.
- Passa se: ≥ *30 d* no período escolhido, ou declarar o déficit com a conta.
- Guardar: planilha e foto do arranjo.

**CT-RNF04 · P2 · extremos do DHT22**
- Fazer: ≥ 2 pontos fora do típico (ambiente frio/quente) com termômetro de referência ao lado.
- Olhar: `erro = leitura DHT22 − referência`; **erro médio e máximo em módulo**, por ponto.
- Passa se: |erro| ≤ ±0,5 °C (incerteza declarada).

**CT-RNF05 · RNF-05 · P1 · interferência do compressor/AC**
- Fazer: nó de borda junto ao compressor/AC, ligado × desligado, **DHT22**. A série bruta são as 5 amostras de cada rajada (`amostras_t`/`amostras_u` no `[C]`); a filtrada, a mediana enviada.
- Olhar: nº de picos isolados na série bruta × na mediana, com o limiar declarado **antes** (ex.: amostra a mais de 0,5 °C da mediana da própria rajada). Comparar com a AP2, onde não houve nenhum pico > 0,3 °C em 1213 leituras.
- Passa se: nenhum pico na série da mediana.
- **[FALTA CÓDIGO]** o `stats_log.py` lê só a primeira amostra de `amostras_t` (e descarta a linha se ela for `nan`). Para contar os picos, é preciso um leitor que separe a lista por `;`.

### 4.B Dados e pipeline

| ID | Comando | Critério | Pri. |
|---|---|---|---|
| **CT-18** | `limpar.py PASTA` (bloco CT-18) | contagens iguais às do `qualidade.py`; 0 ilegíveis | P0 |
| **CT-19** | `limpar.py PASTA` (bloco CT-19) | cada descarte contado e com motivo; saída em `saida/descartes.csv`. Na AP2: 1213 | P0 |
| **CT-20** | `sincronizar.py PASTA --periodo 60` na coleta; `--periodo 600` na série reamostrada | completude por dia; **0 interpolados**. Na AP2 (5 s): 138 lacunas / 4387 s / 63,1 % | P0 |
| **CT-21** | (alterado, DP-17) `previsao/avaliar.py` monta as **origens de previsão** | uma origem por leitura: contexto (série de temperatura das últimas *24 h*, lacunas como ausentes) → temperatura em *t* + *h*; origem só com alvo medido e contexto ≥ *80 %* completo; contagem por dia; sha256 reprodutível | P0 |
| **CT-22** | `previsao/avaliar.py` com contexto *6/12/24 h* × *h* 10/30/60 min, **na validação** | tabela de origens válidas (e erro) por combinação | P1 |
| **CT-23** | **cancelado** (DP-9): a paridade nó × Python era para a inferência no ESP32 | — | — |
| **CT-24** | (alterado, DP-17) separação temporal sem treino: validação até o dia *a*, teste a partir de *a* + 1 | nenhum alvo da validação dentro do teste; folga ≥ *h* entre as partes; nenhuma escolha (variante, contexto, *h*) feita olhando o teste | P0 |

Notas:
- **N6 (AP2)**: o segundo caminho independente de contagem é o log do nó de borda (`[C]` com `ack=1`) × as leituras da API.
- Duplicata se remove por `(id, ts)`, **nunca por `seq`**. No `mensagens_api.csv` o `seq` é sintético (a API não guarda o do LoRa).
- Lacuna nunca é interpolada. Uma origem cujo alvo cai numa lacuna é descartada e contada. A lacuna dentro do contexto entra como ausente (NaN), que o Chronos-Bolt aceita `[A]`; com menos de *80 %* de contexto, a origem é descartada.
- **Nada de embaralhar.** Em série temporal, um sorteio põe o minuto seguinte na validação e o anterior no teste, o mesmo vazamento das janelas sobrepostas da Aula 16.

### 4.C Modelo (previsão no servidor)

| ID | Como fazer | Como olhar | Critério | Pri. |
|---|---|---|---|---|
| **CT-25** | baselines sem treino no mesmo teste (`previsao/avaliar.py`): **persistência** e **tendência linear dos últimos 30 min** | MAE, RMSE e erro máximo **ao lado** do modelo | publicados juntos | P0 |
| **CT-26** | (alterado, DP-17) validação / teste **por tempo**, sem treino; variante, contexto e *h* escolhidos só na validação; teste aberto **uma vez** | tabela do protocolo: dias de cada parte, data, hash do commit, o que foi decidido na validação | nenhuma escolha refeita depois de ver o teste | P0 |
| **CT-27** | métricas de regressão (`previsao/avaliar.py`) sobre `real,previsto` | MAE, RMSE, erro máximo; gráfico previsto × real com a faixa q10–q90; erro nos **trechos de variação rápida** (\|Δ*T*\| nos *h* min **antes** da origem > *0,5 °C*, detectados na própria série; só o passado, para não favorecer a persistência) × no resto. Os comandos do AC (`--sala`) podem ser marcados no gráfico como contexto, sem métrica por comando | MAE ≤ *0,8* × persistência; dizer onde o modelo erra | P0 |
| **CT-28** | com a faixa da sala, contar as saídas de faixa do teste que a previsão (ou o `risco` dos quantis) anunciou com antecedência ≥ *h*/2, e os avisos falsos por dia | tabela | números reportados; a regra de faixa continua decidindo a notificação (RF-13) | P1 |
| **CT-29** | (alterado, DP-17) **otimização e benchmarking**, uma mudança por vez (como o Lab 04), na validação: variante tiny × mini × small × base, contexto *6/12/24 h*, *h* | tabela erro × tempo por previsão × tamanho/memória ("Tabela 8" no servidor); dizer se a mudança valeu | tabela completa; escolher a menor variante que não piora o MAE de forma clara | P1 |
| **CT-30** | (alterado, DP-17) erro **por dia de teste** (sem retreino: não há treino) | MAE por dia (média ± desvio) | dispersão relatada | P1 |
| **CT-31** | apagar 1, 2 e 3 leituras seguidas no contexto (entram como ausentes, nunca interpoladas) | quanto o MAE piora; o que o serviço faz quando falta leitura | número reportado | P2 |

### 4.D Custo — justificativa da DP-9

A previsão roda no servidor. A "Tabela 8" da AP3 mostra **por que** não roda no ESP32: o custo medido no servidor, o custo **estimado** no ESP32 e o rádio.

| ID | Como fazer | Como olhar | Critério | Pri. |
|---|---|---|---|---|
| **CT-32** | medir o serviço de previsão, por variante do Chronos-Bolt: `time.perf_counter()` em ≥ 100 previsões e memória do processo | mediana, p95, máx.; MB | tempo ≪ 600 s | P1 |
| **CT-33, CT-34, CT-36, CT-38** | **cancelados** (DP-9): RAM, tempo, energia e heap da inferência **no ESP32** | — | — | — |
| **CT-35** | (alterado, DP-17) opcional: conta de parâmetros × bytes por parâmetro (float32 e int8) de cada variante do Chronos-Bolt contra a flash (4 MB) e a RAM (520 kB) do ESP32. O Edge Impulse não se aplica a um modelo pronto desse tipo | tabela "caberia? quanto custaria?" | número que sustenta a DP-9 | P2 |
| **CT-37** | rádio: 12 B por leitura × 144 leituras/dia a 600 s e × 1440 a 60 s no LoRa; comparar com mandar só a previsão | tabela | mostra que inferir na borda não economizaria rádio | P1 |

### 4.E Integração e campo

| ID | Como fazer | Como olhar | Critério | Pri. |
|---|---|---|---|---|
| **CT-39** | **[PLACA]** os dois nós com o commit da entrega, ≥ 24 h sem reinício (pode ser a própria coleta a 60 s) | `stats_log.py borda.txt --reinicios boot`; leituras chegando à API | 0 reinícios espúrios | P0 |
| **CT-40** | **[PLACA]** modo de teste: desligar o Wi-Fi do nó central por 2 min | `[C]` com `ack=1` no intervalo × leituras na API (`importar_api.py --inicio --fim`); lotes reenviados com o mesmo `lote_id` | 0 leituras perdidas | P0 |
| **CT-41** | **[PLACA]** EN e corte de energia, primeiro no nó de borda e depois no nó central | borda: `boot` muda e `[E] evento=boot` traz o motivo. Central: os lotes pendentes sobrevivem e chegam sem duplicar | os dois | P1 |
| **CT-42** | **cancelado** (DP-8): o produto não usa MQTT; o N1 fica como hipótese não testada da AP2 | — | — | — |
| **CT-43** | previsão em operação no backend copiado (módulo `previsoes`): a thread prevê a partir da última leitura de cada sensor e grava na tabela `previsoes` por ≥ 24 h; previsto × real em `GET /sensores/{id}/previsoes` | previsões por leitura; MAE em operação × MAE do CT-27 | ≥ 95 % das leituras com previsão; erro comparável | P0 |
| **CT-44** | **[PLACA]** com a previsão ativa, 10 saídas de faixa e depois 1 h estável | notificações recebidas × saídas | 10/10 e 0 falsas; a previsão não muda a notificação | P1 |
| **CT-45** | **[PLACA]** coleta contínua (seção 2) | `sincronizar.py --periodo 60`: completude por dia | ≥ 95 %; dias suficientes para validação + teste (*≥ 2*) | P0 |
| **CT-46** | opcional (30/11): API em `https://` com `API_CA_CERT`; trocar por um certificado errado | o nó central recusa a conexão e mantém a fila | recusa + fila intacta | P2 |
| **CT-47** | **[PLACA]** enlace LoRa no local (pode ser a própria coleta) | perda = janelas com `ack=0` ÷ janelas; `stats_log.py central.txt --linha "[R]" --chave rssi --chave snr` | perda ≤ *1 %*; RSSI/SNR declarados | P1 |
| **CT-48** | **[PLACA]** ensaio da apresentação no modo de teste (60 s; 20 s só com *h* = 10 min): leitura → API → painel → previsão (`GET /salas/{id}/previsao`) → notificação de faixa | roteiro cronometrado; erro da previsão na taxa de teste × a 600 s (passo inferido) | sem falha; erro comparável (ou declarar o plano B da DP-11) | P1 |

Fecham-se junto:
- **N8**: o servidor derrubava o lote com vários desvios (HTTP 500). Repetir o CT-16 com a `ponte_api.py` contra o backend copiado em `termolog/`.
- **N3**: o CT-15 dizia "atende" sem medir a farmácia. O CT-47 mede o enlace que o produto usa de fato.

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
| V1 + frase "acerto ou custo" | CT-29, Cap. 6 | uma linha da tabela "mudança × acerto × custo"; a AP3 repete a lógica com as variantes do Chronos-Bolt (DP-17) |
| int8 × float32, EON × TFLite (E4, E7) | CT-35 | referência de ordem de grandeza: quanto a quantização int8 reduz o tamanho, aplicada à conta de parâmetros do Chronos-Bolt |
| "Para os mestrandos" 1 (baseline) | CT-25 | acerto de quem responde sempre a classe mais frequente do teste (contagens em *Data acquisition*); comparar com a acurácia da referência |
| "Para os mestrandos" 2 (MCC) | CT-27 | digitar a matriz do E5 **em contagens** (porcentagem × nº de janelas de cada classe de teste) num CSV e rodar `python3 pipeline/metricas.py --matriz matriz.csv`, uma para a referência e outra para a variação; a diferença de MCC é maior que a de acurácia? |
| "Para os mestrandos" 3 (sobreposição) | CT-24 | janela de 2000 ms com passo de 80 ms se sobrepõe em **96 %**: por isso a divisão tem que ser por gravação/sessão, e é o que o `vazamento.py` confere |

Essas ligações são de **método**: o Lab 04 é classificação, e a AP3 do TermoLOG é previsão (DP-10). O que se transfere é a disciplina de baseline, separação sem vazamento e uma mudança por vez. MCC e matriz de confusão ficam no Lab 04; no TermoLOG, MAE contra a persistência.

**Aviso de escopo:** os números do Lab 04 são de **outro problema** (acelerômetro). Citar como referência de método e de ordem de grandeza do custo, nunca como desempenho do TermoLOG.

~~**TermoLOG no Edge Impulse** (opcional, depois do Lab 04): só para o CT-35.~~ **Não se aplica desde 30/11.** O modelo é pronto (DP-17) e não sai de um treino no Edge Impulse. O CT-35 virou a conta de parâmetros contra a memória do ESP32. O modelo do produto roda no servidor (DP-9).

---

## 5. Pendências que não são teste (texto e rastreabilidade)

Não bloqueiam a coleta, mas entram no relatório da AP3:

| Pendência | O que fazer |
|---|---|
| **I3 / DP-9** | redigir a DP-9 (previsão no servidor, pelos cinco critérios) e reescrever a DP-5 (trata do dado agregado, não do alarme) |
| **DP-8 revista, DP-10…DP-17** | redigir no formato do Cap. 3 (varredura, seção 5.1): rádio LoRa, previsão de série temporal (DP-10 revista: passo inferido), taxas (DP-11 revista: produção 600 s, teste e coleta 60 s), base do firmware, sem alarme local, filtro sem EMA, **cópia do TermoLOG em `termolog/`** (DP-16, 30/11) e **modelo pronto sem treino** (DP-17, 30/11, com o risco do item "treinamento") |
| **Wiki do TermoStats** | `Contrato-de-API-AP3` (rotas novas em relação ao contrato do TermoLOG, etapa por etapa), `Modelo-de-Previsao`, `Origem-do-TermoLOG`. O relatório cita a wiki; a wiki do TermoLOG não é tocada |
| **O que a AP3 exige** | conferir o relatório contra o quadro do topo da varredura: pipeline completo, treinamento (risco), otimização, implantação, benchmarking, apresentação pública e a rubrica 30/25/25/20 |
| **F1 / F2** | separar L1 (AP1), L2 (campanha da AP2: Wi-Fi/MQTT) e o produto da AP3 (LoRa); todo número de comunicação da AP2 é do L2. O relatório diz o que mudou e por quê (alarme e EMA saíram, rádio virou LoRa) |
| **D1, D2** | já tratados pelo `qualidade.py`; usar **1213** leituras e 60,6 % como baseline; não citar o RSSI "−15 a −29 dBm" como contínuo |
| **D4, D5** | reconciliar 553 × 570 × 764 quedas e as fases que somam 2019 em vez de 2003 antes de citar |
| **E1…E4** | autonomia com procedência por linha e uma só base (com derating, 2080 mAh) |
| **R1** | tabela de rastreabilidade: CT-06/RF-02, CT-16 sem requisito, "Seção 6.3" onde seria 6.2 |
| **R2** | declaração de IA atualizada: ML/Edge Impulse e qualquer apoio no pipeline |
| **R3 / R4** | na AP2, o registro de eventos tinha 2 linhas (histórico); na AP3 os comandos do AC pelo painel vêm do backend (`importar_api.py --sala`, várias linhas, erro de até janela + ciclo) e servem só como contexto descritivo; papéis: quem anotou os eventos |
| **R5** | `observações.txt` pede remover menções a "Engenharia de Software II": conferir no PDF/LaTeX antes de enviar |
| **Referências do módulo** | Arablouei et al. (2023), Fouda et al. (2022), Warden e Situnayake (2019), David et al. (2021), Banbury et al. (2021), Zhou et al. (2019), Hammerla e Plötz (2015), docs do Edge Impulse |

---

## 6. Cronograma e quem precisa do quê

AP3 em **07/12**. Revisto em **30/11**. A **coleta contínua** (a 60 s, DP-11 revista) ainda não tinha começado e é o caminho crítico: cada dia que ela atrasa é um dia a menos de teste.

| Quando | O que | Precisa de |
|---|---|---|
| 30/11 | cópia do TermoLOG em `termolog/` com os patches (feito, sem commit); módulo `previsoes` no backend copiado; `previsao/avaliar.py`; wiki do TermoStats; aula de segurança → CT-46 | só computador |
| 30/11–01/12 | compilar a partir de `termolog/firmware/termolog/`, gravar os dois nós (borda a **60 s**, no USB), subir o backend copiado com a previsão ativa e **iniciar a coleta** (2.2) | placas, backend, fonte USB |
| 01/12 | em **outro** nó de borda, build a **600 s**: período real (CT-01R, ≈ 4,2 h) e corrente (CT-07R); enlace LoRa no local (CT-47) | placa extra, medidor |
| 01–03/12 | bancada em **outro sensor**, no modo de teste: CT-02R…CT-05R, CT-40, CT-41 | placa extra, fonte USB |
| 02/12 | (reposição) **perguntar ao docente** sobre "treinamento" com modelo pronto (DP-17) | — |
| 02–03/12 | fechar o dia de **validação**: escolher variante, contexto e *h* (CT-22, CT-26, CT-29) | computador |
| 04–05/12 | **teste** nos dias seguintes, aberto uma vez (CT-25, CT-27, CT-28, CT-30…CT-32); previsão em operação ≥ 24 h (CT-43, CT-44) | computador + backend |
| até 05/12 | **Lab 04** (4.F), se ainda não feito | notebook, conta no Edge Impulse |
| 04–05/12 | ensaio da apresentação no modo de teste (CT-48) | placas |
| 05–06/12 | congelar (`tag ap3-rc`), compilar o PDF, checklist de envio | — |

**Por tipo de tarefa** (distribuir como a equipe preferir):

| Tipo | Itens |
|---|---|
| Só computador | previsão (`termolog/backend/previsoes/`, `previsao/avaliar.py`), CT-21 a CT-32, wiki do TermoStats, tela da previsão no painel copiado, Lab 04, redação (seção 5) |
| Placa / firmware | compilar e gravar a partir de `termolog/firmware/termolog/`, issue "sensor mudo" (no TermoStats), CT-05R, CT-39…CT-41, CT-48 |
| Bancada e medição | CT-02R, CT-03R, CT-04R, CT-07R, CT-RNF04/05, CT-47 |
| Coleta | manter os nós e o backend copiado ligados, `importar_api.py` diário (com `--sala`), diário de bordo (inclui o uso do AC pelo controle remoto) |

---

## 7. Checklist de fechamento (antes de enviar)

- [ ] `tag ap3-rc` no TermoStats, que fixa a cópia `termolog/` (origem `8b1ad35` citada no Cap. 4 e em `termolog/ORIGEM.md`)
- [ ] `python3 -m unittest discover -s pipeline -p "test_*.py"` e `python3 -m unittest discover -s integracao -p "test_*.py"` passando; testes do backend copiado (com o módulo `previsoes`) passando
- [ ] Wiki do TermoStats com `Contrato-de-API-AP3`, `Modelo-de-Previsao` e `Origem-do-TermoLOG`; nada alterado no TermoLOG
- [ ] Resposta do docente sobre "treinamento" com modelo pronto registrada (DP-17)
- [ ] Cada CT: requisito, commit, evidência, veredito (*atende* / *em parte* / *não atende com causa* / *não executado*)
- [ ] Lab 04: ficha preenchida (foto), `.zip` guardado, V1 e a frase "acerto ou custo" no Cap. 6
- [ ] Persistência e tendência publicadas ao lado do Chronos-Bolt; validação antes do teste; teste aberto uma vez; tabela de variantes (otimização/benchmarking)
- [ ] Justificativa da DP-9 com números: custo no servidor, custo estimado no ESP32 (se feito) e rádio
- [ ] Todo número com procedência e unidade; nenhuma lacuna interpolada
- [ ] Declaração de IA atualizada; referências do módulo; "Engenharia de Software II" removido
- [ ] `dados/coleta_ap3/` com os `mensagens_api*.csv` (com os comandos do AC, `--sala`), `eventos_manual.csv` (se houver), `logs/`, `diario.md` e `saida/`
- [ ] Texto deixa claro que a previsão é só informativa: não aciona nem altera o controle do AC nem os alertas (DP-17)
- [ ] CTs cancelados (CT-23, CT-33, CT-34, CT-36, CT-38, CT-42), CTs alterados pela DP-17 (CT-21, CT-24, CT-26, CT-27, CT-29, CT-30, CT-35 e RNF-09), e requisitos revistos (RF-03, RNF-02, RF-04) explicados no texto, com a DP que os mudou
