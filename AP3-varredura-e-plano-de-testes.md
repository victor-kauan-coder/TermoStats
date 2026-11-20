# TermoLOG · AP3 — varredura das AP1/AP2 e plano de testes

Documento de trabalho (não é parte do relatório). Entrada: `Relatorio-TermoLOG-AP1.pdf`, `AP2_eq01_relatorio.pdf` (96 p.), dados em `dados/`, e a base do Módulo 3 (Aulas 15, 16, 17, Ficha do Pipeline, Roteiro do Lab 04, artigos de Arablouei et al. e Fouda et al.).

**Como ler os selos.** `[V]` = conferi eu mesmo nos arquivos/CSV. `[A]` = vem da leitura de um agente auxiliar sobre o PDF; conferir a página antes de corrigir o texto. Seções e tabelas citadas são as do PDF da AP2.

**Ressalva de escopo.** Não há, nos arquivos, o documento de instruções da AP3 (só o da AP2). A estrutura abaixo supõe o mesmo modelo LaTeX com `\CICLO{3}` e as pistas das aulas: a Ficha do Pipeline "vira rascunho do Capítulo 5 da AP3" e o checklist de 11/11 "é o esqueleto do capítulo de implantação". Quando houver instruções, os limiares e a rubrica devem ser reconferidos.

---

## 1. Resumo executivo

1. **O conjunto de dados da AP2 não serve para treinar nem validar.** Um único evento (ar-condicionado desligado às 16:35), uma tarde, um cômodo, um observador. O próprio relatório admite isso (Seção 7.3, item 5; Seção 8.2).
2. **O nó que coletou não é o nó do produto.** Campanha: firmware do Lab 03, 5 s, leitura única, sem alarme, sem fila, sem boot, sem deep sleep. Produto/AP1: 600 s, mediana de 5 + EMA, alarme, NVS, deep sleep, sem rede. Janela, taxa e custo de inferência medidos num não valem para o outro.
3. **Nenhuma pendência da AP1 foi fechada na AP2** (RF-02, RNF-02, RF-04, timeout do DHT/CT-05, autonomia com bateria, RNF-04, RNF-05). Seguem abertas e entram no plano como regressão.
4. **Há números que não fecham dentro da AP2** (1263 × 1213 leituras; 553 × 570 × 764 quedas; fases que somam 2019 em vez de 2003; autonomia com bases diferentes). Corrigir antes de usar esses números como baseline da AP3.
5. **Nada do Módulo 3 está feito**: sem rótulos utilizáveis, sem janelas, sem características, sem baseline, sem custo de flash/RAM/tempo no ESP32, sem decisão de onde roda a inferência. O Cap. 5 da AP3 deve nascer da Ficha do Pipeline (pré-preenchida na seção 4).
6. **Falta uma segunda campanha**, e ela é o item de maior prazo. Sem ela, o plano de testes de modelo (grupo C) não tem o que testar.

---

## 2. Pendências herdadas da AP1 que a AP2 não resolveu

| # | Pendência | Estado na AP1 | Estado na AP2 | Ação / teste AP3 |
|---|---|---|---|---|
| H1 | RF-02: trocar faixa sem recompilar (10/10) | CT-02 "não atende", sem causa | igual; "nenhuma captura arquivada", sem dizer quantas das 10 funcionaram [A] | refazer com log: CT-02R |
| H2 | RNF-02: latência ≤ 2 s | "≈5 s", sem cronômetro externo | igual | CT-03R com cronômetro/GPIO |
| H3 | RF-04: log formal da cessação | só constatação informal | igual | CT-04R |
| H4 | CT-05: sensor desconectado → laço de reboot (watchdog) | reprovado; correção prevista: timeout | **não tratado**; continua no Cap. 8 | CT-05R depois de implementar o timeout |
| H5 | RNF-01: autonomia com bateria real | estimada (30 d) | recalculada com rádio (21 d), nunca medida | CT-07R |
| H6 | RNF-04: extremos da faixa do DHT22 | não testado | não testado | CT-RNF04 |
| H7 | RNF-05: interferência (compressor/AC) | não testado | "parcial" por 33 min de AC ligado, sem compressor, nó fora do fluxo de ar | CT-RNF05 |
| H8 | RF-01 em velocidade real (600 s) | só modo acelerado (1 s de sono) | estimado: 608,7 s (+1,5 %) por dedução | CT-01R |
| H9 | Falha do sensor não aciona alarme (N falhas seguidas) | "previsto" | não feito | CT-05R (critério inclui alarme) |
| H10 | Ensaios de robustez feitos com **DHT11**, produto usa DHT22 | declarado | declarado como limitação | repetir H4/H7 com DHT22 |
| H11 | Corrente do alarme (buzzer + LED = 35 mA) é estimativa | estimada | estimada; fora da conta | CT-ENERGIA (medir) |

## 3. Inconsistências

### 3.1 Dentro da AP1 (algumas já corrigidas na AP2; as demais devem ser evitadas na AP3)

| # | Inconsistência | Estado |
|---|---|---|
| I1 `[V]` | Tab. 3 diz RNF-04 → CT-05 "não testado — sensor não desconectado", mas Tab. 8 e §5.2 mostram o sensor desconectado (CT-05 reprovado, laço de reboot). | corrigida na AP2 (Tab. 3: "CT-05 é teste de robustez") |
| I2 `[V]` | Tab. 3 aponta RNF-01 → CT-07; o Apêndice C só tem CT-01 a CT-06. | corrigida na AP2 (CT-07 criado) |
| I3 `[V]` | DP-5 decide "processamento em servidor central" enquanto §3.1 diz "processamento inteiramente na borda". O texto da AP2 repete "decisão de alarme na borda (DP-5)". DP-5 trata de dado *agregado*; o alarme é outra coisa. | **aberta**: criar DP nova para a inferência (seção 5) e reescrever DP-5 |
| I4 `[V]` | "Pulso a cada 5 s" (Tab. 8, Apêndice B, CT-03) × "60 s de sono, pulso de 3 s por ciclo" (Cap. 4). O `delay(3000)` bloqueante dentro de `avaliarAlarme()` torna a medida de latência ambígua. | aberta |
| I5 `[V]` | CT-01: 961 s ÷ 99 ciclos, mas 99 registros dão 98 intervalos (9,81 s, não 9,7 s). Conclusão não muda. | aberta (baixa) |
| I6 `[V]` | Tempo acordado "≈12 s" (4 + 8,4/8,5 + 0). | aberta (baixa) |
| I7 `[V]` | Commit "0000000" e fonte "(data)" na Figura 3; 6 referências sem uso no texto. | placeholders corrigidos na AP2; referências continuam periféricas |

### 3.2 Dentro da AP2

**Dados e campanha**

| # | Inconsistência | Evidência |
|---|---|---|
| D1 `[V]` | **1263 "leituras" × 1213 válidas.** 50 mensagens de telemetria só têm `id, seq, ts, rssi_dbm` (sem temp/umid). Resumo, Tab. 17 e `qualidade.py` contam 1263 como leituras; o relatório usa 1213 em CT-16 e Seção 7.1. Completude útil = 1213/2003 = **60,6 %**, não 63,1 %. | CSV: 1213 + 50 = 1263 |
| D2 `[V]` | **O RSSI "−15 a −29 dBm" vem só das 50 mensagens em que o DHT22 falhou** (Tab. 12: `rssi_dbm` só nesse caso). Mediana −18 dBm. Não é RSSI contínuo; amostra viesada. A conclusão "o rádio não é suspeito" (Seção 5.7) e o CT-15 "atende" se apoiam nisso. | CSV: n = 50; mín −29, máx −15, mediana −18 |
| D3 `[V]` | A 1ª linha da campanha (seq 33, 16:01:32) é **anterior** ao reinício (seq 1 às 16:01:41); é resíduo dos testes de falha. As 2003 "esperadas" e a janela começam nela. | CSV |
| D4 `[A]` | **553 × 570 × 764 "quedas".** 764 offline e 570 online (soma 1334 = linhas de status `[V]`); o Cap. 6 cronometra 553; "reconectou sozinho em todas as 764" não tem base (194 offline sem online seguinte; 1 queda levou 48,5 s, acima dos 30 s do RF-06). "Queda" não é definida. | Tab. 18–21, CT-09 |
| D5 `[A]` | Fases (Tab. 18): esperadas 344 + 1210 + 465 = 2019 ≠ 2003; perdidas 756 ≠ "≈740". "De 18:20 ao fim, 100 %" × fase C com 95,9 % desde 18:10. | Tab. 18 |
| D6 `[A]` | Fase "estável" A tem ≈50 offline em 29 min. | Tab. 18 |
| D7 `[A]` | 1120 intervalos de exatamente 5 s; "os outros são lacunas" (142), mas são 138 lacunas + 4 intervalos de 6–7 s que fogem de "5 s ± 10 %", e o CT-08 diz "atende". | CT-08 |
| D8 `[A]` | Atraso mediano: "1 s" (qualidade.py) × "0,8 s" (Seção 7.3, Tab. 20). | |
| D9 `[A]` | "33 min de AC ligado" × 16:01–16:35 = 34 min. | |
| D10 `[A]` | CT-11: "dois reinícios (15:56:11 e ≈15:56:47)"; o primeiro horário é o *online* que fecha a lacuna do CT-10 (alimentação cortada). Horários dos CT-09 a CT-13 foram reconstruídos do CSV (±5 s), sem anotação na hora. | Seção 6.3 |
| D11 `[A]` | CT-09: roteador "por cerca de 2 min" × lacuna de 101 s; hora de volta do roteador não anotada; reconexão "≈8 s" é estimativa. | |
| D12 `[A]` | Fases "degradada/estável" foram definidas **depois**, no CSV. Se virarem rótulo → vazamento. | Apêndice F |

**Arquitetura e firmware**

| # | Inconsistência | Evidência |
|---|---|---|
| F1 `[V]` | §3.1: "o alarme continua na borda nas duas versões" × mesma seção: o firmware da campanha "não tem alarme local"; Fig. 1 (linha da campanha) diz "sem alarme nem fila local". | PDF §3.1 |
| F2 `[A]` | §3.1 do produto chama o firmware da campanha de "branch lab3"; o relatório mistura L1 (AP1) e L2 (campanha) como "o sistema" (confirmado pela sua própria nota em `observações.txt`, tabela L1–L5). Todo número de comunicação é do L2; todo número de alarme, do L1. | Cap. 8 |
| F3 `[V]` | §4.6/Wokwi: `diagram.json` liga o DHT22 ao GPIO15 e o sketch lê o GPIO4 (`PINO_DHT = 4`). Simular no Wokwi "como está" não lê o sensor. | `firmware/diagram.json`, `sketch.ino:53` |
| F4 `[A]` | Tempo de acordado: 12 s no orçamento, mas 4 s da janela serial não entram nas contas de "11,4 s sem `mqtt.loop()`" (seriam ≈15,4 s), o que muda o limite do keepalive. | §4.6, Apêndice A |
| F5 `[A]` | LoRa de 8 bytes (id 2 + boot 2 + seq 2 + grandezas 4?) perde o `ts` do nó, mas Tab. 8 valoriza "a hora é a da medição". JSON "de 73 bytes" tem 74–75 com seq de 2–4 dígitos. | §5.3 |

**Energia e custo**

| # | Inconsistência | Evidência |
|---|---|---|
| E1 `[V]` | Autonomia: 30 d (AP1), 21 d (WiFi), 19 d (TLS), 29 d (LoRa), 7 d (alarme contínuo). Fecham com 2600 × 0,8 = 2080 mAh (declarado no Apêndice B) — **sem derating seria 26,3 d** para 98,9 mAh/dia. O agente alegou que o derating não estava declarado; está (Apêndice B, item 3). | Apêndice B |
| E2 `[A]` | Os 21 d usam o "pior de 10 ciclos HTTP" (2,48 s). A campanha usou MQTT/TLS (mediana 3,16 s → 19 d). O máximo medido foi 8,99 s (≈12 d). Ciclos citados: 10, 12, 26 e 35, sem reconciliação. | Tab. 15, CT-07 |
| E3 `[A]` | 300 mA do rádio = corrente da placa inteira em 5 V no medidor USB, digitada à mão no processamento (log mostrava 120 mA); somada com 45 mA da folha de dados (bateria 3,7 V). Com 120 mA, autonomia 26 d. | Seção 5.5, Cap. 8 |
| E4 `[A]` | Tab. 10: estimativa de 22/09 (20–30 mAh/dia) "confirmada" por 29,7 mAh/dia (no teto da faixa; com TLS, 37,9, estoura). | Tab. 10, 15 |
| E5 `[A]` | Custo: "no limite do teto, ou acima" para R$ 140,90–160,90 (140,90 < 150); 165,20 passa do teto; o nó central LoRa fica fora do custo por ponto; "custo por sala" × "por ponto". | Seção 3.5 |
| E6 `[A]` | "Autonomia de dias a meses" (DP-4) × 30/21/7 dias. | DP-4 |

**Afirmado, não medido**

| # | Afirmação | Falta |
|---|---|---|
| N1 `[A]` | "Fase degradada causada por timeout de 1 s do cliente MQTT" tratada como fato (§5.7) e como hipótese (§5.7/§8). | teste A/B com `setTimeout(5000)`; latência ao broker |
| N2 `[A]` | CT-14 esperava "todas as lacunas explicadas"; o resultado diz "coincidem com quedas" e causa em hipótese; Checklist (Apêndice E) marca "sim". | reconciliar Apêndice E |
| N3 `[A]` | CT-15 "atende" mas a farmácia não foi medida; critério (−86 dBm p10) calibrado em ESP-NOW/BLE, nó usa WiFi. | medir no local ou rebaixar a "parcial" |
| N4 `[A]` | RNF-05 "parcial": sem limiar de "salto"; falha do DHT 4,7 % com AC × 3,6 % sem, sem teste estatístico. A degradação de conexão começa ≈16:30, *antes* do AC desligar. | ensaio dedicado |
| N5 `[A]` | CT-07: bateria real não usada; "autonomia" é conta. | CT-07R |
| N6 `[A]` | Testes automatizados de `gravador.py`/`qualidade.py` "não foram executados para este relatório"; conferência feita "por contagem independente no mesmo CSV". | CT-18/20 com segundo caminho independente |
| N7 `[A]` | Memória livre não registrada; vazamento não avaliável em 3 h. | CT-38 |
| N8 `[A]` | CT-16: servidor derruba o lote com vários desvios (HTTP 500), defeito não corrigido; "alertas abertos" não verificados. | corrigir ou declarar |

**Rastreabilidade e redação**

| # | Item |
|---|---|
| R1 `[A]` | CT-06 sem RF-02 na Tab. 21 mas com RF-02 no Apêndice C; CT-16 sem requisito; "Seção 6.3" onde seria 6.2 (Tab. 41). |
| R2 `[A]` | Declaração de IA diz "todos os testes feitos pela equipe", mas lista Claude para reexecutar testes automatizados e escrever `conta_reconexoes.py`. Na AP3, declarar ML/Edge Impulse e qualquer apoio no pipeline. |
| R3 `[A]` | Registro de eventos (Tab. 44) tem **2 linhas** (AC ligado 16:01–16:35; desligado 16:35–"—"), 1 observador, resolução de 1 min; segunda linha mistura evento e efeito e não tem fim. Seção 5.8 fala em "eventos" no plural. |
| R4 `[A]` | Papéis: "Luanderson = dados (campanha e registro de eventos)", mas quem anotou os eventos foi João Pedro. Commits todos por um integrante (já declarado). |
| R5 `[A]` | `observações.txt` pede remover menções a "Engenharia de Software II"; conferir se ainda há no PDF/LaTeX antes de submeter a AP3. |

---

## 4. Lacunas frente ao Módulo 3 e Ficha do Pipeline pré-preenchida

A Ficha do Pipeline pede as respostas por escrito e diz que ela vira rascunho do Cap. 5. Abaixo, o que **já dá para responder com os dados da AP2** (verificado no CSV onde marcado) e o que falta.

| # | Pergunta (Ficha) | Resposta com os dados de 24/10 | Falta |
|---|---|---|---|
| 1 | período e duração | `periodo_s` = 5 s; 16:01:32–18:48:26 = 10 014 s = 166,9 min `[V]` | — |
| 2 | completude e maior lacuna | 63,1 % (1263/2003); **60,6 % com grandezas** (1213); maior lacuna 17:52:52–18:02:22 = 570 s ≈ 113 leituras `[V]`; explicação: queda da conexão ao broker (hipótese, não confirmada) | confirmar causa (CT-42) |
| 3 | ts nulo e duplicatas | 0 e 0 `[V]`; **50 leituras sem grandezas** e 1 resíduo pré-reinício (seq 33). Política: marcar `sem_leitura`, nunca interpolar; remover duplicata por `(id, ts)`, não por `seq` (que recomeça no reinício) | decidir e testar (CT-19) |
| 4 | rótulos e contagem | `ar_ligado` (16:01–16:35) e `ar_desligado` (16:35–fim). **1 transição**, 0 repetições | ≥ 10 eventos (CT-45) |
| 5 | evento ou efeito? | O rótulo atual é *estado* (efeito: "cômodo com AC desligado há X"), não o instante do desligamento. A meta da AP3 ("detectar antes de a leitura sair da faixa") exige rótulo de **evento + horizonte** | definir tarefa (seção 5) |
| 6 | erro da hora e quem anotou | ±~1 min (registro em minutos, "hora do relógio"); João Pedro, único observador. No CSV a temperatura é 24,1 °C às 16:35 e 26,0 °C às 16:41 `[V]` | canal de eventos com `ts` do mesmo relógio (CT-21) |
| 7 | duração da janela | Fenômeno: +2 °C em ≈6 min e deriva > 2 h `[V]`. Janela ≥ 5 min (60 leituras) enxerga a inclinação | validar por sensibilidade (CT-29) |
| 8 | passo e pureza | Janela 300 s / passo 150 s / completude ≥ 80 % / margem ±60 s no evento: **65 janelas possíveis, 26 válidas (11 ligado, 13 desligado, 2 de transição)** `[V]`. Janela 60/15: 308 válidas (118/182/8), porém com 75 % de sobreposição. Todas dependem de **um** evento | — |
| 9 | três características | média de temperatura; **inclinação** (°C/min, mínimos quadrados); amplitude (máx–mín) ou desvio; para umidade, média e inclinação. Todas calculáveis no nó com acumuladores (Aula 15) | paridade nó × Python (CT-23) |
| 10 | taxa basta? (Nyquist) | 5 s → só se vê o mais lento que 10 s: serve para uma subida de 6 min. **A 600 s do produto, Nyquist = 20 min**: o mesmo evento caberia em 1 amostra; a tarde inteira teria 17 leituras `[V]`. A EMA (α = 0,30, ≈3 ciclos) o suaviza ainda mais | decidir taxa do modelo × taxa do produto (seção 5) |
| 11 | critério que decide onde infere | candidatos: *conectividade* (a fila e a reconexão falharam 764 vezes), *custo do rádio* (LoRa: 8 B, ~144 msg/dia) e *capacidade*. Latência não decide: o evento dura minutos | formalizar (DP-9) |
| 12 | RAM da janela no nó | janela ÷ período × grandezas × bytes. Campanha: 300 s ÷ 5 s × 2 × 4 B = **480 B**. Produto a 600 s: janela de 1 h = 6 × 2 × 4 = **48 B** | confirmar no ESP32 (CT-33) |
| 13 | veredito | **precisa de mais coleta** (1 evento, lacunas de até 570 s, 1 observador, 1 cômodo) | — |

### Lacunas adicionais do Módulo 3 sem nenhuma cobertura na AP2

- **Baseline** (Aula 16, checklist 1). Na campanha, "sempre ar desligado" acerta ≈ 80 % das leituras após 16:35 `[V]` (2 h 13 min de 2 h 47 min); o modelo precisa vencer isso.
- **Separação honesta** (checklist 2 e 3): por sessão/dia, hiperparâmetros só na validação, teste aberto uma vez.
- **Métrica pelo erro mais caro** (checklist 4–6): falha climática não detectada. MCC e revocação por classe (Arablouei usa MCC; Fouda mostra que 95 % de acurácia esconde 1 em cada 5–7 incêndios perdidos).
- **Prevalência**: precisão que depende da frequência real de falhas.
- **Tabela de custo estilo Tabela 8** (Aula 17): flash, RAM, tempo, energia, rádio, com "medido × afirmado".
- **Resultado do Lab 04** (acerto × custo, int8 × float32, EON). Não há ficha nem números nos arquivos; o relatório deve citar a variação da equipe e conclusões.
- **Onde roda cada etapa** (Parte D da Ficha): sincronizar, janelar, rotular, treinar, inferir; nó × gateway × nuvem.
- **Referências do módulo**: Arablouei et al. (2023), Fouda et al. (2022), Warden e Situnayake (2019), David et al. (2021, TFLM), Banbury et al. (2021, MLPerf Tiny), Zhou et al. (2019), Hammerla e Plötz (2015), docs do Edge Impulse. As 6 referências atuais (ESP32/MQTT/ESP-NOW) não cobrem ML.
- **Declaração de IA** atualizada para o ciclo (R2).

---

## 5. Decisões a tomar antes de testar (cada uma vira DP no Cap. 3)

| DP | Decisão | Opções | Recomendação da varredura |
|---|---|---|---|
| DP-9 | Onde roda a inferência | nó / gateway / nuvem (Colab) / cascata | Nó, com cascata: limiar barato (AP1) decide o caso comum; modelo só nas janelas suspeitas. Critérios: conectividade, rádio, capacidade (Aula 15). Registrar o descarte da nuvem **com número** |
| DP-10 | Tarefa de ML | classificação (ligado/desligado/falha) · detecção de anomalia (só "normal") · regressão (taxa de subida) | Com poucos eventos, anomalia ou regressão sobre a inclinação são mais defensáveis que classificação supervisionada (Aula 16, pergunta 3). Decidir **antes** da campanha 2, pois define o rótulo |
| DP-11 | Janela, passo, taxa | W, S, `periodo_s` | Coletar a 5 s para estudar a janela; reamostrar a 600 s *offline* para mostrar o que o produto veria; escolher taxa do nó pelo fenômeno, não pela conveniência (Nyquist) |
| DP-12 | Ferramenta até o chip | Edge Impulse · TFLM à mão · CMSIS/limiar estatístico | Edge Impulse reproduz o Lab 04 e gera a biblioteca Arduino; ressalva de Arablouei: características fixas (*spectral*) podem ser pouco úteis numa série quase DC, então justificar *raw*/estatísticas |
| DP-13 | Firmware unificado | L1 + L2 + fila + boot + modelo | obrigatório: a AP3 não pode medir custo num firmware que não é o do produto |

---

## 6. Plano de testes da AP3

### 6.1 Identificação e escopo

- **Objeto**: pipeline de dados, modelo e firmware unificado do TermoLOG (nó ESP32 + DHT22), mais regressão das pendências da AP1/AP2.
- **Fora do escopo declarado**: LoRa em hardware (módulo não chegou; se chegar, entra como CT-L1/L2 opcional), painel/servidor além do que já foi testado no CT-16.
- **Numeração**: continua a da AP2 (CT-18 em diante) para a Tabela de rastreabilidade não perder o histórico. Reexecuções levam o sufixo `R`.
- **Congelamento**: tag `ap3-rc` no firmware, `gravador/` e script de pipeline antes de qualquer teste "oficial"; o commit entra no Cap. 4.

### 6.2 Níveis de veredito e evidência

| Veredito | Regra |
|---|---|
| **atende** | critério numérico cumprido, com evidência arquivada (log, CSV, captura, hash do commit) |
| **atende em parte** | cumprido sob condição declarada (ex.: bancada em vez de campo), ou n pequeno; dizer qual |
| **não atende** | critério não cumprido; **documentar causa provável e próximo passo** (conforme instruções AP2: teste que falhou e está documentado vale mais que teste não feito) |
| **não executado** | prazo/hardware; nunca disfarçar de "atende" |

Regras gerais: (a) todo CT cita o requisito, o commit e o arquivo de evidência; (b) todo número reportado tem procedência e unidade; (c) contagem sempre por **segundo caminho independente** quando possível (contador local do nó × CSV), lição do CT-17/bateria de rádio da AP2; (d) lacunas nunca interpoladas.

### 6.3 Requisitos novos (propostos; limiares em itálico a ratificar pela equipe)

| ID | O sistema deve… | Critério de aceitação |
|---|---|---|
| RF-09 | gerar `janelas.csv` a partir de `mensagens.csv` + `eventos.csv` por um script reprodutível | mesmas entradas → mesmo hash; contagens iguais às do `qualidade.py` |
| RF-10 | janelar com duração, passo, completude e pureza declarados | janela válida: *≥ 80 %* dos pontos, 1 só rótulo, margem de borda declarada |
| RF-11 | inferir a classe/anomalia **no nó** e publicar só o resultado (e características, se for o caso) | N janelas de teste: saída do nó = saída do modelo em Python (paridade) |
| RF-12 | guardar leituras em fila local durante quedas e identificar o boot (fecha RF-06/RF-08 da AP2) | queda de 2 min → 0 leituras perdidas; boot muda após EN |
| RF-13 | manter o alarme por limiar (AP1) ativo mesmo com o modelo | alarme dispara em 10/10 ensaios |
| RNF-09 | acerto no **teste separado por sessão** | revocação da classe "falha" ≥ *0,90* e MCC acima do baseline por margem *≥ 0,2*; reportar por classe |
| RNF-10 | caber no ESP32 com o firmware completo (WiFi + MQTT + modelo) | flash e RAM pico medidos; RAM livre ≥ *100 KB* com tudo ligado |
| RNF-11 | latência de inferência pequena frente ao passo da janela | p95 ≤ *10 %* do passo |
| RNF-12 | autonomia recalculada com inferência e rádio, com procedência por linha | ≥ *30 d* ou declarar o déficit; sem misturar mA de 5 V com mA de bateria |
| RNF-13 | completude da campanha 2 | ≥ 95 % das leituras esperadas (RNF-07 da AP2), contando só leituras com grandezas |
| RNF-14 | rótulo com erro de hora conhecido | erro de borda ≤ *10 s* (canal de eventos) |

### 6.4 Casos de teste

Prioridade: **P0** bloqueia o relatório; **P1** necessário para a nota de robustez; **P2** desejável.

#### Grupo A — Regressão das pendências (AP1/AP2)

| ID | Req. | Procedimento resumido | Critério | Evidência | Pri. |
|---|---|---|---|---|---|
| CT-02R | RF-02 | 10 mudanças de faixa via SET, SHOW antes/depois, reiniciar sem RESET | 10/10 persistem | captura serial de cada tentativa; se falhar, **a causa** | P0 |
| CT-03R | RF-03, RNF-02 | aquecer o sensor com a faixa estreita; cronômetro externo ou GPIO/osciloscópio/LED+vídeo; 10 ensaios | disparo 10/10; latência medida (mediana, máx.) ≤ 2 s ou meta revista com justificativa | planilha 10 linhas + vídeo | P0 |
| CT-04R | RF-04 | repetir CT-03 e retirar a fonte | alarme cessa em ≤ 1 ciclo; log serial com horas | log | P1 |
| CT-05R | CT-05 + H9 | implementar timeout < watchdog; desconectar DHT22 (não DHT11) | sem laço de reboot; "falha de leitura" impressa; **após N falhas, alarme/aviso no tópico** | log, commit do timeout | P0 |
| CT-01R | RF-01 | rodar ≥ 25 ciclos a 600 s reais (ou log com marca de sono e de parte ativa) | 20 ciclos consecutivos em 600 s ± 10 % | log com `millis()` por fase | P1 |
| CT-07R | RNF-01 | bateria 18650 real **ou** medição de corrente média em ≥ 3 ciclos completos com medidor na linha da bateria | autonomia calculada com corrente de bateria; sem mistura 5 V/3,7 V | planilha, foto do arranjo | P0 |
| CT-RNF04 | RNF-04 | ensaio nos extremos da faixa (câmara fria/ambiente quente), pelo menos 2 pontos fora do típico | leitura dentro da incerteza declarada (±0,5 °C) vs. termômetro de referência | tabela de pares | P2 |
| CT-RNF05 | RNF-05 | nó junto ao compressor/AC ligado vs. desligado, DHT22, mediana ligada vs. desligada | nenhum outlier com mediana; mostrar gráfico "antes e depois" prometido na AP1 | série bruta e filtrada | P1 |

#### Grupo B — Dados e pipeline

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-18 | RF-09 | abrir `mensagens.csv` (2597 linhas: 1263 telemetria, 1334 status), uma coluna por grandeza | contagens iguais às de `qualidade.py` e às deste documento; 0 payload ilegível | P0 |
| CT-19 | RF-09 | limpar: `ts` nulo, duplicatas por `(id, ts)` (e `(id, boot, seq)` quando houver boot), 50 `sem_leitura`, resíduo seq 33 | 1213 leituras com grandezas; cada descarte contado e justificado em tabela | P0 |
| CT-20 | RF-09 | sincronizar no `ts` (não na chegada), grade de 5 s, lacunas como NaN | reproduz 138 lacunas / 4387 s / 63,1 %; **0 valores interpolados** | P0 |
| CT-21 | RF-10, RNF-14 | rotular pelo `eventos.csv`; sensibilidade do rótulo a ±30/60/120 s | relatar nº de janelas e métricas para cada erro; janela mista descartada | P0 |
| CT-22 | RF-10 | janelar (W, S, completude, pureza); **controle**: rodar o mesmo script nos dados de demonstração do notebook da aula, se disponíveis | demo: 4094 → 4075 leituras limpas e 142 janelas → 127 válidas (valores da Aula 15); campanha: tabela de janelas por (W, S, rótulo) | P1 |
| CT-23 | RF-11 | mesma janela calculada em Python e no ESP32 (média, inclinação, amplitude, desvio) | |Δ| ≤ *1e-3* (float32); janela vinda de `janela.h` colada no sketch | P0 |
| CT-24 | RNF-09 | separação sem vazamento: verificação automática | nenhum par treino-teste com sobreposição temporal; folga ≥ 1 janela entre sessões | P0 |

#### Grupo C — Modelo

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-25 | RNF-09 | baselines: classe majoritária e limiar de inclinação | acerto e MCC do baseline publicados **ao lado** do modelo | P0 |
| CT-26 | RNF-09 | treino/validação/teste por sessão; hiperparâmetros escolhidos só na validação; teste aberto uma vez (data, hash do commit) | protocolo em tabela; sem retreino após ver o teste | P0 |
| CT-27 | RNF-09 | matriz de confusão do teste; revocação, precisão e MCC por classe | revocação da falha ≥ *0,90*; erros comentados | P0 |
| CT-28 | RNF-09 | precisão projetada para a prevalência real (falhas/mês) e alarmes falsos por dia | número reportado com a prevalência assumida | P1 |
| CT-29 | RNF-09, RNF-10 | uma mudança por vez (como o Lab 04): janela (V1), passo (V2), características × raw (V3), rede mínima/grande (V4/V5), taxa (V6) | tabela acerto × custo; dizer se a mudança mexeu mais no acerto ou no custo | P1 |
| CT-30 | RNF-09 | leave-one-session-out e, se houver, outro cômodo/nó | MCC por sessão com dispersão (Arablouei: separar por animal) | P1 |
| CT-31 | RNF-09 | robustez a lacunas: apagar 20 %/40 % dos pontos das janelas de teste | acerto cai quanto? (liga com a fase degradada da AP2) | P2 |

#### Grupo D — Custo no ESP32 (a "Tabela 8" de vocês)

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-32 | RNF-10 | flash: binário com e sem modelo (saída do build) | bytes de código e de parâmetros separados | P0 |
| CT-33 | RNF-10 | RAM: `esp_get_free_heap_size()` e `esp_get_minimum_free_heap_size()` com WiFi + MQTT + fila + modelo | RAM pico medida **com o resto ligado**, não só a do modelo | P0 |
| CT-34 | RNF-11 | tempo de DSP e de inferência por `micros()` em ≥ 100 janelas | mediana, p95, máx.; p95 ≤ 10 % do passo | P0 |
| CT-35 | RNF-10 | int8 × float32; EON × TFLite; estimativa do Studio × medido | tabela com as duas colunas e o erro da estimativa (Lab 04, E7/Opcional A) | P1 |
| CT-36 | RNF-12 | corrente durante a inferência e em repouso, ≥ 3 repetições; recalcular autonomia | procedência por linha; **energia por inferência** (a coluna que falta na Tabela 8 do artigo) | P1 |
| CT-37 | RNF-12 | rádio: bytes por mensagem e mensagens/dia: bruto × características × só classe | comparar com o limite do canal (Aula 14/15) | P1 |
| CT-38 | RNF-10 | 3 h+ de inferência contínua com `min_free_heap` registrado a cada janela | sem tendência de queda (fecha N7) | P1 |

#### Grupo E — Integração e campo

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-39 | RF-12, RF-13 | build do firmware unificado (mediana+EMA+alarme+NVS+MQTT+fila+boot+modelo) | compila e roda 1 h sem reboot espúrio; um único commit para tudo | P0 |
| CT-40 | RF-12 | derrubar o WiFi por 2 min; comparar contador local × CSV | 0 leituras perdidas; completude 100 % na janela | P0 |
| CT-41 | RF-12 | EN pelo botão e corte de energia; reinício com primeira leitura perdida | `boot` muda; 0 duplicata, 0 perda falsa; reinício detectado sem depender de `seq` voltar a 1 | P1 |
| CT-42 | RNF-13 | A/B do timeout MQTT (1 s × 5 s), mesma carga, ≥ 1 h cada; medir latência ao broker | contagem de offline/h antes e depois; causa confirmada ou refutada | P0 |
| CT-43 | RF-11 | evento real (AC desligado) → inferência no nó → publicação → painel | latência evento→alerta cronometrada com relógio externo; classe correta | P0 |
| CT-44 | RF-13 | com o modelo ativo, forçar leitura fora da faixa | alarme local 10/10; nenhum falso alarme em 1 h estável | P1 |
| CT-45 | RNF-13, RNF-14 | **campanha 2** (ver 6.5) | ≥ 95 % de completude (leituras com grandezas); eventos via canal de eventos; `qualidade.py` com ts nulo, boot, sem-grandezas e rssi separados | P0 |
| CT-46 | — | (opcional, 30/11) broker próprio com autenticação; certificado verificado em vez de `setInsecure()` | conexão rejeitada sem credencial | P2 |

### 6.5 Campanha 2 (o item de maior prazo)

Requisitos mínimos *propostos* para o conjunto poder treinar e validar:

- **≥ 3 sessões** em **≥ 2 dias** diferentes, cada uma com ≥ 1 h sem evento e ≥ 3 desligamentos; **≥ 10 eventos no total** (para haver ao menos 2 sessões de treino, 1 de validação e 1 de teste). Ratificar com o docente.
- **Canal de eventos**: tópico MQTT `…/eventos` (ou botão/serial no nó) publicado no instante do desligamento, com o mesmo relógio do `ts`; o gravador passa a assinar o tópico. Reduz o erro de rótulo de ≈1 min para segundos e atende RNF-14.
- **Firmware unificado** (CT-39) já com fila e boot; período 5 s para estudo da janela, mais um trecho a 600 s com deep sleep para mostrar o que o produto veria.
- **Diário e ficha** como na AP2 (Apêndice F), mais: horários de início/fim de cada sessão, posição do nó (distância do aparelho), **termômetro de referência** ao lado do DHT22 e RSSI contínuo (não só nas falhas).
- **Qualidade**: `qualidade.py` passa a separar leituras sem grandezas e a contar `ts` nulo explicitamente (hoje não aparece na saída).

### 6.6 Rastreabilidade (modelo para o Cap. 2 da AP3)

| Origem | Requisito | CT | Observação |
|---|---|---|---|
| AP1 | RF-01…RF-04, RNF-01…RNF-05 | CT-01R…CT-07R, CT-RNF04/05 | grupo A |
| AP2 | RF-05…RF-08, RNF-06…RNF-08 | CT-08…CT-17 (herdados), CT-40/41/42/45 | grupo E |
| AP3 | RF-09…RF-13, RNF-09…RNF-14 | CT-18…CT-46 | grupos B–E |

### 6.7 Cronograma (hoje é 17/11; AP3 em 07/12)

| Data | Marco | Testes que destrava |
|---|---|---|
| 17–19/11 | decidir DP-9 a DP-13; implementar firmware unificado; **começar campanha 2** (o prazo longo) | CT-39, CT-40, CT-41, CT-45 (início) |
| 18/11 | aula de quantização/poda/destilação | CT-35 |
| já ocorreu: 16/11 (Lab 04) | recuperar a ficha (acerto × custo, int8 × float32, EON) e o `.zip` da biblioteca; se faltar, refazer antes do Lab 05 | CT-29 (modelo de referência), CT-35 |
| 23/11 (Lab 05) | medir latência, RAM e consumo no ESP32 com a biblioteca do Lab 04 | CT-32…CT-36, CT-38 |
| 25/11 | operação de modelos na borda (versões, OTA, deriva) | discussão de DP-9/CT-31 |
| 30/11 | segurança e privacidade | CT-46 |
| 24/11–03/12 | pipeline + modelo sobre a campanha 2; regressões do grupo A | CT-18…CT-31, CT-02R…CT-RNF05 |
| 04–06/12 | congelar (`tag ap3-rc`), compilar o PDF, checklist de envio | — |

### 6.8 Esqueleto do relatório AP3 que sai deste plano

| Cap. | Conteúdo | Vem de |
|---|---|---|
| 1 | acrescentar onde roda a inferência e por quê (cenário de referência) | DP-9 |
| 2 | requisitos novos RF-09…RNF-14 e tabela de rastreabilidade | 6.3, 6.6 |
| 3 | DP-9…DP-13 com alternativas, critério, evidência e consequência | seção 5 |
| 4 | firmware unificado: fila, boot, modelo; commit da entrega | CT-39 |
| 5 | **pipeline**: Ficha do Pipeline (13 respostas), tabela de janelas, rótulo evento×efeito, Nyquist | seção 4, CT-18…CT-24 |
| 6 | **modelo**: baseline, protocolo de separação, matriz de confusão, MCC por classe, variações do Lab 04 | CT-25…CT-31 |
| 7 | **implantação**: "Tabela 8" de vocês (flash, RAM, tempo, energia, rádio; medido × estimado × afirmado) e checklist de 6 perguntas da Aula 17 | CT-32…CT-38 |
| 8 | testes (todos os CTs), incluindo falhas | 6.4 |
| 9 | resultados: série da campanha 2 com lacunas; placar; discussão "o modelo cabe? vale o custo?" | CT-43, CT-45 |
| 10 | limitações: sem copiar as da AP2; declarar o que a campanha 2 ainda não cobre | — |
| Apêndices | B (energia com a nova linha), D (IA atualizada), E (checklist), F (campanha 2 + `eventos.csv`) | — |

---

## 7. O que esta varredura não cobre

- Não vi as instruções da AP3, o notebook da aula (dados de demonstração), nem a ficha preenchida do Lab 04; os valores do CT-22 e a seção 4 usam o que está nas aulas e nos seus dados.
- Os itens `[A]` vieram de leitura delegada do PDF; as contas que refiz estão marcadas `[V]`. O `Relatorio-TermoLOG-AP2-rascunho.pdf` não foi comparado com a versão final.
- Os limiares em itálico são propostas, não regras do curso.
