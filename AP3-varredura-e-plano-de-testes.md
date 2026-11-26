# TermoLOG · AP3 — varredura das AP1/AP2 e plano de testes

Documento de trabalho (não é parte do relatório). Entrada: `Relatorio-TermoLOG-AP1.pdf`, `AP2_eq01_relatorio.pdf` (96 p.), dados em `dados/`, e a base do Módulo 3 (Aulas 15, 16, 17, Ficha do Pipeline, Roteiro do Lab 04, artigos de Arablouei et al. e Fouda et al.).

**Como ler os selos.** `[V]` = conferi eu mesmo nos arquivos/CSV. `[A]` = vem da leitura de um agente auxiliar sobre o PDF; conferir a página antes de corrigir o texto. Seções e tabelas citadas são as do PDF da AP2.

**Decisões da equipe em 25/11 (já incorporadas neste documento).**
1. **Sem alarme local.** O produto avisa por **notificação do servidor** (Telegram e e-mail) quando uma sala sai da faixa. Buzzer e LED de alarme saem do projeto.
2. **DP-8 revista: o rádio é LoRa** (nó de borda → nó central → API por HTTPS). O módulo chegou, e o firmware do produto já usa LoRa.
3. **Filtro: a mediana de 5 da AP1, sem a EMA.** O nó de borda lê 5 amostras em rajada (2,1 s entre elas), exige ≥ 3 válidas e envia a mediana. A EMA (α = 0,30) saiu: o alerta agora é decidido no servidor com o valor enviado, e ela o atrasaria 2 a 3 ciclos (20–30 min a 600 s). Nos dados da AP2 ela também não tinha o que filtrar: 0 picos isolados > 0,3 °C em 1213 leituras, ruído entre leituras σ ≈ 0,03 °C `[V]`.
4. **Base do firmware:** o firmware do produto TermoLOG (`ES2-UFPI/TermoLOG`, `main` em `8b1ad35`), com as adaptações da AP3. O "firmware unificado" AP1 + Lab 03 foi abandonado. Detalhes em `AP3-firmware-ES2-x-roteiro.md`.
5. **Tarefa (DP-10): previsão de série temporal** da temperatura da sala a partir das leituras anteriores, **no servidor** (DP-9).
6. **Taxas (DP-11): produção a 600 s**; modo de teste a 60 s ou 20 s, só para a apresentação.
7. **Unificação dos repositórios (DP-16): adiada.**

**Ressalva de escopo.** Não há, nos arquivos, o documento de instruções da AP3 (só o da AP2). A estrutura abaixo supõe o mesmo modelo LaTeX com `\CICLO{3}` e as pistas das aulas: a Ficha do Pipeline "vira rascunho do Capítulo 5 da AP3" e o checklist de 11/11 "é o esqueleto do capítulo de implantação". Quando houver instruções, os limiares e a rubrica devem ser reconferidos.

---

## 1. Resumo executivo

1. **O conjunto de dados da AP2 não serve para treinar nem validar.** Um único evento (ar-condicionado desligado às 16:35), uma tarde, um cômodo, um observador. O próprio relatório admite isso (Seção 7.3, item 5; Seção 8.2).
2. **O nó que coletou não é o nó do produto.** Campanha: firmware do Lab 03, 5 s, leitura única, sem alarme, sem fila, sem boot, sem deep sleep. Produto/AP1: 600 s, mediana de 5 + EMA, alarme, NVS, deep sleep, sem rede. Janela, taxa e custo de inferência medidos num não valem para o outro. **Resolução (25/11):** o produto passa a ser o firmware do TermoLOG (LoRa + nó central + API) com o filtro da AP1; a coleta da AP3 roda **nele**, a 600 s, que é a taxa de produção (DP-11).
3. **Nenhuma pendência da AP1 foi fechada na AP2** (RF-02, RNF-02, RF-04, timeout do DHT/CT-05, autonomia com bateria, RNF-04, RNF-05). Seguem abertas e entram no plano como regressão.
4. **Há números que não fecham dentro da AP2** (1263 × 1213 leituras; 553 × 570 × 764 quedas; fases que somam 2019 em vez de 2003; autonomia com bases diferentes). Corrigir antes de usar esses números como baseline da AP3.
5. **Nada do Módulo 3 está feito**: sem rótulos utilizáveis, sem janelas, sem características, sem baseline, sem custo de flash/RAM/tempo no ESP32, sem decisão de onde roda a inferência. O Cap. 5 da AP3 deve nascer da Ficha do Pipeline (pré-preenchida na seção 4).
6. **Falta coleta**, e ela é o item de maior prazo. Com a DP-10 (previsão) e a DP-11 (600 s), o modelo precisa de **dias** de série contínua (144 leituras/dia). Sem ela, o grupo C não tem o que testar.

---

## 2. Pendências herdadas da AP1 que a AP2 não resolveu

| # | Pendência | Estado na AP1 | Estado na AP2 | Ação / teste AP3 |
|---|---|---|---|---|
| H1 | RF-02: trocar faixa sem recompilar (10/10) | CT-02 "não atende", sem causa | igual; "nenhuma captura arquivada", sem dizer quantas das 10 funcionaram [A] | refazer com log: CT-02R |
| H2 | RNF-02: latência ≤ 2 s | "≈5 s", sem cronômetro externo | igual | **requisito revisto** (sem alarme local): latência da notificação, CT-03R |
| H3 | RF-04: log formal da cessação | só constatação informal | igual | **requisito revisto**: a sala volta a "ok" no painel; CT-04R |
| H4 | CT-05: sensor desconectado → laço de reboot (watchdog) | reprovado; correção prevista: timeout | **não tratado**; continua no Cap. 8 | CT-05R depois de implementar o timeout |
| H5 | RNF-01: autonomia com bateria real | estimada (30 d) | recalculada com rádio (21 d), nunca medida | CT-07R |
| H6 | RNF-04: extremos da faixa do DHT22 | não testado | não testado | CT-RNF04 |
| H7 | RNF-05: interferência (compressor/AC) | não testado | "parcial" por 33 min de AC ligado, sem compressor, nó fora do fluxo de ar | CT-RNF05 |
| H8 | RF-01 em velocidade real (600 s) | só modo acelerado (1 s de sono) | estimado: 608,7 s (+1,5 %) por dedução | CT-01R |
| H9 | Falha do sensor não aciona alarme (N falhas seguidas) | "previsto" | não feito | CT-05R: o nó registra a falha; o **aviso** depende de o servidor detectar sensor mudo (issue no TermoLOG) |
| H10 | Ensaios de robustez feitos com **DHT11**, produto usa DHT22 | declarado | declarado como limitação | repetir H4/H7 com DHT22 |
| H11 | Corrente do alarme (buzzer + LED = 35 mA) é estimativa | estimada | estimada; fora da conta | **deixa de se aplicar**: sem buzzer/LED no produto. A linha "alarme" sai do orçamento de energia |

## 3. Inconsistências

### 3.1 Dentro da AP1 (algumas já corrigidas na AP2; as demais devem ser evitadas na AP3)

| # | Inconsistência | Estado |
|---|---|---|
| I1 `[V]` | Tab. 3 diz RNF-04 → CT-05 "não testado — sensor não desconectado", mas Tab. 8 e §5.2 mostram o sensor desconectado (CT-05 reprovado, laço de reboot). | corrigida na AP2 (Tab. 3: "CT-05 é teste de robustez") |
| I2 `[V]` | Tab. 3 aponta RNF-01 → CT-07; o Apêndice C só tem CT-01 a CT-06. | corrigida na AP2 (CT-07 criado) |
| I3 `[V]` | DP-5 decide "processamento em servidor central" enquanto §3.1 diz "processamento inteiramente na borda". O texto da AP2 repete "decisão de alarme na borda (DP-5)". DP-5 trata de dado *agregado*; o alarme é outra coisa. | **aberta**: criar DP nova para a inferência (seção 5) e reescrever DP-5 |
| I4 `[V]` | "Pulso a cada 5 s" (Tab. 8, Apêndice B, CT-03) × "60 s de sono, pulso de 3 s por ciclo" (Cap. 4). O `delay(3000)` bloqueante dentro de `avaliarAlarme()` torna a medida de latência ambígua. | **encerrada pela decisão 1** (sem alarme local); o relatório diz por que o alarme saiu |
| I5 `[V]` | CT-01: 961 s ÷ 99 ciclos, mas 99 registros dão 98 intervalos (9,81 s, não 9,7 s). Conclusão não muda. | aberta (baixa) |
| I6 `[V]` | Tempo acordado "≈12 s" (4 + 8,4/8,5 + 0). | aberta (baixa); no firmware novo não há janela serial de 4 s: medir de novo pelo `acordado_ms` do log `[C]` |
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
| F1 `[V]` | §3.1: "o alarme continua na borda nas duas versões" × mesma seção: o firmware da campanha "não tem alarme local"; Fig. 1 (linha da campanha) diz "sem alarme nem fila local". Na AP3 some a contradição: **nenhuma** versão tem alarme local (decisão 1). | PDF §3.1 |
| F2 `[A]` | §3.1 do produto chama o firmware da campanha de "branch lab3"; o relatório mistura L1 (AP1) e L2 (campanha) como "o sistema" (confirmado pela sua própria nota em `observações.txt`, tabela L1–L5). Todo número de comunicação é do L2; todo número de alarme, do L1. | Cap. 8 |
| F3 `[V]` | §4.6/Wokwi: `diagram.json` liga o DHT22 ao GPIO15 e o sketch lê o GPIO4 (`PINO_DHT = 4`). Simular no Wokwi "como está" não lê o sensor. | `firmware/diagram.json`, `sketch.ino:53` |
| F4 `[A]` | Tempo de acordado: 12 s no orçamento, mas 4 s da janela serial não entram nas contas de "11,4 s sem `mqtt.loop()`" (seriam ≈15,4 s), o que muda o limite do keepalive. | §4.6, Apêndice A. Histórico: o produto não usa mais MQTT |
| F5 `[A]` | LoRa de 8 bytes (id 2 + boot 2 + seq 2 + grandezas 4?) perde o `ts` do nó, mas Tab. 8 valoriza "a hora é a da medição". JSON "de 73 bytes" tem 74–75 com seq de 2–4 dígitos. **O pacote real do produto tem 12 bytes** (versão, tipo, sensor 4 B, seq 2 B, temp 2 B, umid 2 B) e o `ts` é a hora do **recebimento** no nó central (NTP). O texto da AP3 cita o pacote real e declara essa semântica do `ts`. | §5.3; `no_borda.ino:152` |

**Energia e custo**

| # | Inconsistência | Evidência |
|---|---|---|
| E1 `[V]` | Autonomia: 30 d (AP1), 21 d (WiFi), 19 d (TLS), 29 d (LoRa), 7 d (alarme contínuo). Fecham com 2600 × 0,8 = 2080 mAh (declarado no Apêndice B) — **sem derating seria 26,3 d** para 98,9 mAh/dia. O agente alegou que o derating não estava declarado; está (Apêndice B, item 3). | Apêndice B |
| E2 `[A]` | Os 21 d usam o "pior de 10 ciclos HTTP" (2,48 s). A campanha usou MQTT/TLS (mediana 3,16 s → 19 d). O máximo medido foi 8,99 s (≈12 d). Ciclos citados: 10, 12, 26 e 35, sem reconciliação. | Tab. 15, CT-07 |
| E3 `[A]` | 300 mA do rádio = corrente da placa inteira em 5 V no medidor USB, digitada à mão no processamento (log mostrava 120 mA); somada com 45 mA da folha de dados (bateria 3,7 V). Com 120 mA, autonomia 26 d. | Seção 5.5, Cap. 8 |
| E4 `[A]` | Tab. 10: estimativa de 22/09 (20–30 mAh/dia) "confirmada" por 29,7 mAh/dia (no teto da faixa; com TLS, 37,9, estoura). | Tab. 10, 15 |
| E5 `[A]` | Custo: "no limite do teto, ou acima" para R$ 140,90–160,90 (140,90 < 150); 165,20 passa do teto; o nó central LoRa fica fora do custo por ponto; "custo por sala" × "por ponto". Com a DP-8 revista, **o nó central entra no custo** (rateado pelos nós de borda que atende). | Seção 3.5 |
| E6 `[A]` | "Autonomia de dias a meses" (DP-4) × 30/21/7 dias. | DP-4 |

**Afirmado, não medido**

| # | Afirmação | Falta |
|---|---|---|
| N1 `[A]` | "Fase degradada causada por timeout de 1 s do cliente MQTT" tratada como fato (§5.7) e como hipótese (§5.7/§8). | o MQTT saiu do produto: o A/B (CT-42) foi cancelado. Na AP3, citar como **hipótese não testada** da AP2 |
| N2 `[A]` | CT-14 esperava "todas as lacunas explicadas"; o resultado diz "coincidem com quedas" e causa em hipótese; Checklist (Apêndice E) marca "sim". | reconciliar Apêndice E |
| N3 `[A]` | CT-15 "atende" mas a farmácia não foi medida; critério (−86 dBm p10) calibrado em ESP-NOW/BLE, nó usa WiFi. | o enlace do produto agora é LoRa: medir RSSI/SNR e perda de pacote **do LoRa** no local (CT-47) |
| N4 `[A]` | RNF-05 "parcial": sem limiar de "salto"; falha do DHT 4,7 % com AC × 3,6 % sem, sem teste estatístico. A degradação de conexão começa ≈16:30, *antes* do AC desligar. | ensaio dedicado |
| N5 `[A]` | CT-07: bateria real não usada; "autonomia" é conta. | CT-07R |
| N6 `[A]` | Testes automatizados de `gravador.py`/`qualidade.py` "não foram executados para este relatório"; conferência feita "por contagem independente no mesmo CSV". | CT-18/20 com segundo caminho independente |
| N7 `[A]` | Memória livre não registrada; vazamento não avaliável em 3 h. | CT-38 |
| N8 `[A]` | CT-16: servidor derruba o lote com vários desvios (HTTP 500), defeito não corrigido; "alertas abertos" não verificados. | conferir no `main` do TermoLOG (o `AlertaService.abrir` foi refeito com `ON CONFLICT`); repetir o CT-16 com a `ponte_api.py` |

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
| 4 | rótulos e contagem | Na AP2: `ar_ligado` (16:01–16:35) e `ar_desligado` (16:35–fim), **1 transição**. Na AP3 (DP-10) o alvo é a **própria temperatura** *h* min à frente: não há rótulo manual. Os eventos do AC ficam como contexto para explicar o erro | dias de série a 600 s (CT-45) |
| 5 | evento ou efeito? | Não se aplica ao alvo da AP3 (previsão). Vale para a análise do erro: anotar o **evento** (instante da troca do AC) e olhar o erro do modelo nos minutos seguintes | — |
| 6 | erro da hora e quem anotou | AP2: ±~1 min, João Pedro, único observador. Na AP3, o alvo é medido pelo próprio sensor (o erro de hora é o do NTP do nó central, segundos); os eventos anotados só explicam o erro | — |
| 7 | duração da janela | Fenômeno: +2 °C em ≈6 min e deriva > 2 h `[V]`. A 600 s, janela de entrada de 30–120 min = 3–12 leituras; horizonte *h* de 10–60 min | escolher no CT-22/CT-29 |
| 8 | passo e pureza | Um par por leitura (passo = 600 s); par válido com ≥ 80 % da entrada e o alvo medido, sem atravessar lacuna. Na AP2 (5 s, uma tarde) não há série a 600 s que baste: 17 leituras `[V]` | contagem por dia (CT-21) |
| 9 | três características | última leitura; **inclinação** (°C/min) dos últimos 30 min; média dos últimos 30 min; umidade como entrada extra. Em tempo físico, para o mesmo modelo servir à taxa de teste (DP-11) | CT-29 |
| 10 | taxa basta? (Nyquist) | 5 s → só se vê o mais lento que 10 s: serve para uma subida de 6 min. **A 600 s do produto, Nyquist = 20 min**: o mesmo evento caberia em 1 amostra; a tarde inteira teria 17 leituras `[V]`. Consequência da DP-11 para a DP-10: a 600 s o modelo prevê a **tendência lenta** (deriva de dezenas de minutos a horas), não o degrau de 6 min logo depois de uma troca do AC. Declarar no Cap. 5 e medir o erro perto das trocas (CT-27) | — |
| 11 | critério que decide onde infere | **capacidade** (decidido: servidor, DP-9). O nó de borda dorme 98 % do tempo e vê só o seu sensor; o modelo usa dias de histórico. Latência não decide (600 s); o rádio não muda (a leitura já vai inteira) | justificar com o CT-35/CT-37 |
| 12 | RAM da janela no nó | não se aplica: a previsão roda no servidor. Referência: a 600 s, 2 h de entrada = 12 × 2 × 4 B = 96 B, o que mostra que caberia no nó; não foi para lá pela capacidade de histórico | — |
| 13 | veredito | **precisa de mais coleta**: a AP2 tem uma tarde a 5 s; o modelo da AP3 precisa de ≥ 5 dias a 600 s | coleta contínua (6.5) |

### Lacunas adicionais do Módulo 3 sem nenhuma cobertura na AP2

- **Baseline** (Aula 16, checklist 1). Para previsão, a **persistência** ("a temperatura daqui a *h* é a de agora") é o baseline que o modelo precisa vencer, junto com a média recente e a tendência linear.
- **Separação honesta** (checklist 2 e 3): **temporal** (o teste vem depois do treino), hiperparâmetros só na validação, teste aberto uma vez.
- **Métrica pelo erro mais caro** (checklist 4–6): MAE, RMSE e **erro máximo**, porque um erro grande perto do limite da faixa é o que custa. Olhar o erro perto das trocas do AC (o modelo não prevê o clique do controle).
- **Uso da previsão**: quantas saídas de faixa ela anunciaria com antecedência, e quantos avisos falsos por dia (CT-28).
- **Tabela de custo estilo Tabela 8** (Aula 17): com a inferência no servidor, vira a justificativa da DP-9: custo medido no servidor e custo **estimado** no ESP32 (CT-35), mais o rádio (CT-37).
- **Resultado do Lab 04** (acerto × custo, int8 × float32, EON). Não há ficha nem números nos arquivos; o relatório deve citar a variação da equipe e conclusões.
- **Onde roda cada etapa** (Parte D da Ficha): sincronizar, janelar, rotular, treinar, inferir; nó × gateway × nuvem. Com a DP-8 revista, o "gateway" da Ficha é o **nó central**, e a sincronização (hora NTP no recebimento) já roda nele.
- **Referências do módulo**: Arablouei et al. (2023), Fouda et al. (2022), Warden e Situnayake (2019), David et al. (2021, TFLM), Banbury et al. (2021, MLPerf Tiny), Zhou et al. (2019), Hammerla e Plötz (2015), docs do Edge Impulse. As 6 referências atuais (ESP32/MQTT/ESP-NOW) não cobrem ML.
- **Declaração de IA** atualizada para o ciclo (R2).

---

## 5. Decisões de projeto da AP3 (cada uma vira DP no Cap. 3)

### 5.1 Tomadas (25/11)

| DP | Decisão | Alternativas descartadas | Por quê | Consequência |
|---|---|---|---|---|
| **DP-8 (revista)** | rádio **LoRa 915 MHz**: nó de borda → nó central → API por HTTPS | ESP-NOW (proposta da AP2); Wi-Fi direto em cada nó (campanha da AP2) | o módulo chegou; o firmware do produto já usa LoRa com ack, 3 tentativas e fila no nó central; o nó de borda não sobe Wi-Fi nem TLS, e o pacote tem 12 B | o nó central entra no custo (E5); `ts` = hora do recebimento no nó central; o RSSI é do LoRa e é medido no nó central (CT-47); MQTT e broker saem do produto, e a campanha da AP2 vira histórico |
| **DP-9** | a previsão roda **no servidor** | no nó de borda; no nó central (*gateway*); cascata | ver o quadro abaixo | o grupo D (custo no ESP32) perde o objeto e vira justificativa da DP-9; RF-11 passa a ser do servidor |
| **DP-10** | tarefa = **previsão de série temporal**: prever a temperatura da sala *h* minutos à frente a partir das leituras anteriores (regressão) | classificação de estado; evento + horizonte; anomalia | o produto quer saber **para onde a temperatura vai**, não reconhecer o que já aconteceu. A regressão também não depende de ter muitos eventos anotados | sai o rótulo de evento; o alvo é a própria série. Métricas: MAE, RMSE e erro máximo contra a **persistência** e outros baselines. A separação é **temporal** (o teste vem depois do treino) |
| **DP-11** | **produção a 600 s** (RF-01 da AP1); **modo de teste a 60 s ou 20 s**, só para a apresentação | 60 s em produção | autonomia: a rajada ocupa 1,6 % do tempo a 600 s e 16 % a 60 s | o modelo é treinado na série de 600 s, que precisa de **dias** de coleta contínua (6.5). O modo de teste é uma compilação com `-D JANELA_ENVIO_S=20` ou `60`; ver "Taxa de teste e modelo" abaixo |
| **DP-13** | base do firmware = **TermoLOG `main` `8b1ad35`** + adaptações da AP3 | "firmware unificado" AP1 + Lab 03 | o firmware do produto já tem rede, fila, sono, relógio e idempotência | as etapas FW-0 a FW-9 saem; ficam os patches de `firmware/termolog-adaptacoes/` |
| **DP-14** | **sem alarme local**; aviso = notificação do servidor (Telegram e e-mail) quando a sala sai da faixa | buzzer/LED no nó (AP1) | a faixa vive no servidor e é editada no painel; o aviso chega a quem age | RF-03, RNF-02 e RF-04 da AP1 revistos (6.3); H11 e I4 deixam de se aplicar |
| **DP-15** | filtro = **mediana de 5** em rajada (2,1 s entre amostras, ≥ 3 válidas), **sem EMA** | média de 5 espaçadas (`main`); mediana + EMA (AP1) | a mediana rejeita uma leitura mal decodificada sem atraso entre ciclos; a EMA atrasaria o alerta 2–3 ciclos e não tinha o que filtrar (AP2: 0 picos > 0,3 °C, σ ≈ 0,03 °C) | ~9 s acordado por ciclo; o CT-RNF05 confere se perto do compressor aparecem picos |

**Por que o servidor (DP-9), pelos cinco critérios da Aula 15:**
- **Latência:** não decide. Uma leitura a cada 10 min e uma previsão de dezenas de minutos à frente toleram segundos de rede.
- **Custo do rádio:** não muda. A leitura já vai inteira ao servidor (12 B a cada 600 s), porque a regra de faixa roda lá.
- **Conectividade:** pesa contra o servidor. Sem rede não há previsão, mas também não há notificação, e as leituras esperam na fila do nó central e chegam depois.
- **Privacidade:** a temperatura de uma sala não é dado sensível.
- **Capacidade:** decide a favor do servidor. O nó de borda passa 98 % do tempo em deep sleep e vê só o seu sensor; o modelo usa o histórico (dias) e pode ser retreinado sem regravar placas.

Para o Módulo 3 não ficar sem a parte de borda, o relatório traz **com números** por que o ESP32 não foi escolhido (CT-35 opcional: estimativa do Edge Impulse de tempo, RAM e flash do mesmo modelo no ESP32).

**Taxa de teste e modelo (DP-11):** um modelo treinado com passos de 10 min não pode ser aplicado tal qual a leituras de 20 s, porque "3 passos à frente" deixaria de ser 30 min. Recomendação: definir as entradas e o horizonte **em tempo físico**, e não em número de leituras. Exemplos: última leitura, média e inclinação (°C/min) dos últimos 30 min, horizonte *h* = 30 min. Assim o mesmo modelo serve às duas taxas, e o CT-48 confere o erro nas duas. Se não funcionar, a apresentação mostra a cadeia ao vivo no modo de teste (leitura → painel → notificação) e a previsão sobre a série de 600 s gravada.

### 5.2 A decidir

| DP | Decisão | Opções | Recomendação da varredura |
|---|---|---|---|
| DP-12 | Modelo e ferramenta | persistência / média móvel / tendência linear (baselines) · regressão linear com atrasos · árvore (*gradient boosting*) · MLP pequena; Python no servidor (scikit-learn) | começar pelos baselines e por uma regressão linear com atrasos; só subir de complexidade se o MAE cair de forma clara no teste temporal. O Edge Impulse fica opcional, para a estimativa de borda (CT-35) |
| DP-16 | Como juntar os repositórios | submódulo · subtree · tudo no TermoLOG · separados | **adiada pela equipe**; opções em `AP3-firmware-ES2-x-roteiro.md`, seção 6. Até lá, o firmware vale como os patches desta pasta e o commit-base citado |
| — | Horizonte *h* e entradas | *h* = 10, 30, 60 min; janela de entrada de 30 a 120 min | escolher *h* pelo uso: com 30 min, dá tempo de agir antes de a sala sair da faixa. Variar uma coisa por vez (CT-29) |

---

## 6. Plano de testes da AP3

### 6.1 Identificação e escopo

- **Objeto**:
  - o firmware do produto TermoLOG: o nó de borda (ESP32 + DHT22 + LoRa) e o nó central (ESP32, LoRa + Wi-Fi), com as adaptações da AP3;
  - a API até a notificação (Telegram e e-mail);
  - o pipeline de dados e o **modelo de previsão no servidor**;
  - a regressão das pendências da AP1/AP2, com os requisitos revistos.
- **Fora do escopo declarado**:
  - inferência no ESP32 (DP-9): só a estimativa de custo para justificar a decisão;
  - o painel, além do que os testes usam;
  - o controle do ar-condicionado por infravermelho, usado só como fonte de evento;
  - ESP-NOW/BLE (L4), cujo resultado fica na AP2.
- **Numeração**: continua a da AP2 (CT-18 em diante). Reexecuções levam o sufixo `R`, e um CT cancelado mantém o número com o motivo.
- **Congelamento**: tag `ap3-rc` no TermoStats, com o commit do firmware citado (commit-base + patches, até a DP-16), antes de qualquer teste "oficial". O commit entra no Cap. 4.

### 6.2 Níveis de veredito e evidência

| Veredito | Regra |
|---|---|
| **atende** | critério numérico cumprido, com evidência arquivada (log, CSV, captura, hash do commit) |
| **atende em parte** | cumprido sob condição declarada (ex.: bancada em vez de campo), ou n pequeno; dizer qual |
| **não atende** | critério não cumprido; **documentar causa provável e próximo passo** (conforme instruções AP2: teste que falhou e está documentado vale mais que teste não feito) |
| **não executado** | prazo/hardware; nunca disfarçar de "atende" |
| **cancelado** | o objeto do teste saiu do produto por uma DP; citar a DP |

Regras gerais:
- (a) todo CT cita o requisito, o commit e o arquivo de evidência;
- (b) todo número reportado tem procedência e unidade;
- (c) contagem sempre por **segundo caminho independente** quando possível: o log `[C]` do nó de borda × o log `[R]` do nó central × as leituras na API;
- (d) lacunas nunca são interpoladas;
- (e) todo log serial é gravado com a hora do computador (`pio device monitor -f time | tee log_CTxx.txt`);
- (f) **em série temporal, nada de embaralhar**: o teste é sempre um trecho posterior ao treino.

### 6.3 Requisitos

**Revistos da AP1 (por causa da DP-14)**

| ID | O sistema deve… | Critério de aceitação |
|---|---|---|
| RF-01 | ler e enviar a cada 600 s em produção | ≥ 20 intervalos consecutivos dentro de 600 s ± 10 % |
| RF-02 | permitir trocar a faixa da sala sem recompilar | troca pelo painel; 10/10 persistem e a leitura seguinte é classificada pela faixa nova |
| RF-03 (revisto) | notificar por Telegram e e-mail toda saída de faixa da sala | 10/10 saídas notificadas nos dois canais |
| RNF-02 (revisto) | notificar a tempo | latência (fim da rajada que saiu da faixa → mensagem recebida) ≤ janela + ciclo + *60 s* |
| RF-04 (revisto) | refletir o retorno à faixa | o status da sala volta a "ok" na primeira leitura dentro da faixa; o alerta fica pendente até alguém encerrá-lo com a ação corretiva, sem nova notificação enquanto pendente |
| RNF-05 | filtrar leitura espúria | nenhum pico isolado na série da mediana perto do compressor (limiar declarado antes) |

**Novos da AP3** (limiares em itálico a ratificar)

| ID | O sistema deve… | Critério de aceitação |
|---|---|---|
| RF-09 | gerar o conjunto de treino (pares entradas → alvo) a partir de `mensagens*.csv` por um script reprodutível | mesmas entradas → mesmo hash; contagens iguais às do `qualidade.py` |
| RF-10 | montar os pares com janela de entrada, horizonte *h* e completude declarados, sem atravessar lacunas | par válido: *≥ 80 %* dos pontos da janela de entrada e o alvo medido (nunca interpolado) |
| RF-11 | prever no servidor a temperatura *h* min à frente a cada leitura nova | previsão disponível antes da leitura seguinte; mesma saída que o modelo no notebook (paridade) |
| RF-12 | não perder leitura com o Wi-Fi ou a API fora do ar e identificar reinícios do nó de borda | Wi-Fi fora por 2 min → 0 leituras perdidas (fila do nó central); `boot` muda após EN e corte de energia |
| RF-13 | manter a regra de faixa decidindo a notificação com o modelo ativo | a previsão não suprime nem atrasa a notificação de faixa |
| RF-14 | oferecer o modo de teste (20 s ou 60 s) para a apresentação | a cadeia leitura → API → painel → previsão funciona na taxa de teste |
| RNF-09 | prever melhor que o óbvio | no **teste temporal**, MAE do modelo ≤ *0,8* × MAE da persistência no horizonte *h*; reportar MAE, RMSE e erro máximo, também perto das trocas de estado do AC |
| RNF-10 | caber folgado no servidor | tempo por previsão e memória medidos; tempo ≪ 600 s |
| RNF-12 | autonomia do nó de borda a 600 s com a rajada e o LoRa, com procedência por linha | ≥ *30 d* ou declarar o déficit; sem misturar mA de 5 V com mA de bateria |
| RNF-13 | completude da coleta | ≥ 95 % das leituras esperadas por dia, contando as gravadas na API |
| RNF-15 | enlace LoRa confiável no local | perda de leitura (depois das 3 tentativas) ≤ *1 %*; RSSI e SNR (p10, mediana) declarados |

RNF-11 (latência de inferência no ESP32) e RNF-14 (erro do rótulo de evento) saem: a inferência não roda no ESP32 (DP-9), e o alvo não é mais um evento (DP-10). Os eventos anotados continuam úteis para **explicar** o erro (CT-27).

### 6.4 Casos de teste

Prioridade: **P0** bloqueia o relatório; **P1** necessário para a nota de robustez; **P2** desejável.

#### Grupo A — Regressão das pendências (AP1/AP2)

| ID | Req. | Procedimento resumido | Critério | Evidência | Pri. |
|---|---|---|---|---|---|
| CT-02R | RF-02 | 10 trocas de faixa pelo painel (valores diferentes); conferir em `GET /salas` e na classificação da leitura seguinte; reiniciar o backend e conferir de novo | 10/10 persistem | capturas + respostas da API | P0 |
| CT-03R | RF-03, RNF-02 | 10 saídas de faixa (aquecer o sensor ou baixar o máximo da faixa no painel); anotar o fim da rajada (`[C]` com hora do PC), a `data_hora` do alerta na API e a chegada no Telegram e no e-mail. Pode rodar no modo de teste (20 s), declarando a janela usada | 10/10 nos dois canais; mediana e máximo ≤ janela + ciclo + *60 s*; decompor rajada → nó central → API → mensagem | planilha 10 linhas + capturas | P0 |
| CT-04R | RF-04 | repetir o CT-03R e retirar a fonte de calor | status "ok" na primeira leitura dentro; 0 notificações novas enquanto o alerta está pendente; encerrar registra quem, quando e a ação | capturas do painel + API | P1 |
| CT-05R | CT-05, H9 | DHT22 (não DHT11) desconectado por 10 min (modo de teste) | 0 reinícios (`boot` igual); `[E] evento=falha_dht` a cada janela e `falha_dht_persistente` após N; sem a issue "sensor mudo" no TermoLOG, **atende em parte** | log + hash | P0 |
| CT-01R | RF-01 | ≥ 25 ciclos a **600 s** reais (sai da própria coleta contínua, 6.5) | ≥ 20 intervalos consecutivos dentro de ± 10 % (intervalos entre as `data_hora` da API ou hora do PC no log) | log / CSV | P1 |
| CT-07R | RNF-01, RNF-12 | medidor na linha da bateria do **nó de borda**, ≥ 3 ciclos; fases: sono, rajada, rádio (TX + espera do ack) | autonomia a 600 s com procedência por linha; sem alarme no orçamento | planilha + foto | P0 |
| CT-RNF04 | RNF-04 | ≥ 2 pontos fora do típico, com termômetro de referência | \|erro\| ≤ ±0,5 °C | tabela de pares | P2 |
| CT-RNF05 | RNF-05 | nó junto ao compressor, AC ligado × desligado; série bruta = as 5 amostras de cada rajada no `[C]` | picos contados na série bruta com limiar declarado antes; nenhum pico na mediana | séries bruta e filtrada | P1 |

#### Grupo B — Dados e pipeline

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-18 | RF-09 | abrir os `mensagens*.csv` (AP2: 2597 linhas; coleta da AP3: `mensagens_api.csv` do `importar_api.py`) | contagens iguais às do `qualidade.py`; 0 payload ilegível | P0 |
| CT-19 | RF-09 | limpar: `ts` nulo, duplicatas por `(id, ts)`, `sem_grandezas`, faixa física | cada descarte contado (AP2: 1213 leituras com grandezas) | P0 |
| CT-20 | RF-09 | sincronizar no `ts`, na grade de 600 s, com lacunas como NaN | completude por dia; **0 interpolados** | P0 |
| CT-21 | RF-10 | montar os pares (janela de entrada → alvo em *h*) **[FALTA CÓDIGO]** (`pipeline/pares.py`) | par só com alvo medido e entrada ≥ 80 % completa; contagem de pares por dia; hash reprodutível | P0 |
| CT-22 | RF-10 | sensibilidade: janela de entrada 30/60/120 min × *h* 10/30/60 min | tabela de pares por combinação | P1 |
| CT-23 | — | **cancelado** (DP-9): a paridade nó × Python era para a inferência no ESP32 | — | — |
| CT-24 | RNF-09 | separação temporal sem vazamento: o teste começa depois do fim do treino, com folga ≥ janela de entrada + *h* (`vazamento.py` adaptado **[FALTA CÓDIGO]**) | nenhum alvo de treino dentro do período de teste; nenhum ponto do teste na entrada de um par de treino | P0 |

#### Grupo C — Modelo (previsão)

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-25 | RNF-09 | baselines no mesmo teste: **persistência** (ŷ(t+h) = y(t)), média dos últimos 30 min, tendência linear | MAE, RMSE e erro máximo publicados **ao lado** do modelo | P0 |
| CT-26 | RNF-09 | protocolo temporal: treino nos primeiros dias, validação no seguinte, teste nos últimos; hiperparâmetros só na validação; teste aberto **uma vez** (data, hash) | tabela do protocolo; sem retreino depois de ver o teste | P0 |
| CT-27 | RNF-09 | erro no teste: MAE, RMSE, erro máximo; gráfico previsto × real; erro separado perto das trocas do AC (eventos anotados) e longe delas | MAE ≤ *0,8* × persistência; dizer onde o modelo erra | P0 |
| CT-28 | RF-13 | uso da previsão para aviso antecipado: quantas saídas de faixa do teste a previsão anunciou com ≥ *h*/2 de antecedência, e quantos avisos falsos por dia | número reportado; a regra de faixa continua decidindo a notificação | P1 |
| CT-29 | RNF-09 | uma mudança por vez (como o Lab 04): janela de entrada, *h*, entradas (só atrasos × atrasos + inclinação + umidade), modelo (linear × árvore × MLP) | tabela erro × complexidade; dizer se a mudança valeu | P1 |
| CT-30 | RNF-09 | *walk-forward*: treinar até o dia *d*, testar no dia *d*+1, para cada *d* | MAE por dia, com média ± desvio | P1 |
| CT-31 | RNF-09 | robustez a lacunas: apagar 1, 2 e 3 leituras seguidas na entrada | quanto o MAE piora; o que o serviço faz quando falta leitura | P2 |

#### Grupo D — Custo (justificativa da DP-9)

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-32 | RNF-10 | tempo por previsão e memória do serviço no servidor, ≥ 100 previsões | mediana, p95, máx.; tempo ≪ 600 s | P1 |
| CT-33…CT-34 | — | **cancelados** (DP-9): RAM e tempo de inferência no ESP32 | — | — |
| CT-35 | — | opcional: o mesmo modelo no Edge Impulse (regressão), placa-alvo ESP32: tempo, RAM e flash **estimados** | tabela "caberia no ESP32? quanto custaria?" para justificar a DP-9 com número | P2 |
| CT-36 | — | **cancelado** (DP-9): energia por inferência no nó | — | — |
| CT-37 | DP-9 | rádio: 12 B por leitura × 144 leituras/dia no LoRa; comparar com "só a previsão" | tabela; mostra que inferir na borda não economizaria rádio | P1 |
| CT-38 | — | **cancelado** (DP-9): vazamento de heap durante a inferência no ESP32 | — | — |

#### Grupo E — Integração e campo

| ID | Req. | Procedimento | Critério | Pri. |
|---|---|---|---|---|
| CT-39 | RF-12, RF-13 | os dois nós gravados com o commit da entrega, rodando ≥ 24 h a 600 s (parte da coleta) | 0 reinícios espúrios (`[E] evento=boot`); leituras chegando à API | P0 |
| CT-40 | RF-12 | desligar o Wi-Fi do nó central por 2 min (modo de teste) | leituras com ack no `[C]` = leituras na API no intervalo; 0 perdas; lotes reenviados com o mesmo `lote_id` | P0 |
| CT-41 | RF-12 | EN e corte de energia no nó de borda e no nó central | nó de borda: `boot` muda e o motivo sai no `[E]`. Nó central: lotes pendentes sobrevivem e chegam sem duplicar | P1 |
| CT-42 | — | **cancelado** (DP-8): o produto não usa MQTT; o N1 fica como hipótese não testada da AP2 | — | — |
| CT-43 | RF-11 | previsão em operação: o serviço lê cada leitura nova, prevê e guarda; ≥ 24 h | previsões geradas para ≥ 95 % das leituras; MAE em operação comparável ao do CT-27 | P0 |
| CT-44 | RF-13 | com a previsão ativa, 10 saídas de faixa + 1 h estável | 10/10 notificadas; 0 notificações falsas; a previsão não muda a notificação de faixa | P1 |
| CT-45 | RNF-13 | **coleta contínua** (6.5) | completude ≥ 95 % por dia; dias suficientes para treino, validação e teste | P0 |
| CT-46 | — | (30/11) API em `https://` com `API_CA_CERT`; trocar por um certificado errado | o nó central recusa o servidor errado e mantém a fila | P2 |
| CT-47 | RNF-15 | enlace LoRa no local, ≥ 1 h (ou a própria coleta), na distância real | perda = janelas com `ack=0` ÷ janelas; RSSI/SNR do `[R]` (p10, mediana). Fecha N3 | P1 |
| CT-48 | RF-14 | **ensaio da apresentação** no modo de teste (20 s ou 60 s): leitura → API → painel → previsão → notificação de faixa | roteiro cronometrado sem falha; se o modelo usa entradas em tempo físico, o erro na taxa de teste é comparável ao de 600 s | P1 |

### 6.5 Coleta da AP3 (o item de maior prazo)

Com a DP-10 (previsão) e a DP-11 (600 s), o que importa é **tempo de série**: cada dia rende 144 leituras. Requisitos mínimos *propostos*:

- **Coleta contínua a 600 s** com o firmware de produção (patches aplicados), começando **já**: ≥ **5 dias** completos (≈ 720 leituras) para treino (3), validação (1) e teste (1). Com menos, usar *walk-forward* (CT-30) e declarar.
- **Uso normal da sala**: o AC ligado e desligado como no dia a dia, sem roteiro. A variação é o que o modelo precisa aprender. Anotar as trocas do AC (`evento.py --local` ou pelo painel) só para explicar o erro.
- **Backend e nó central ligados o tempo todo**; o `importar_api.py` roda uma vez por dia e o CSV é guardado (`dados/coleta_ap3/mensagens_api.csv`).
- **Logs seriais**: o do nó central por pelo menos 1 dia (RSSI contínuo, CT-47); o do nó de borda quando houver computador ligado a ele.
- **Termômetro de referência** ao lado do DHT22 em pelo menos uma sessão (CT-RNF04).
- **Sessões curtas no modo de teste** (20 s ou 60 s) só para os testes de bancada (CT-03R, CT-05R, CT-40) e o ensaio da apresentação (CT-48), **em outro sensor ou em outro período**, para não misturar taxas na série de produção.

### 6.6 Rastreabilidade (modelo para o Cap. 2 da AP3)

| Origem | Requisito | CT | Observação |
|---|---|---|---|
| AP1 | RF-01, RF-02, RF-03 (revisto), RF-04 (revisto), RNF-01, RNF-02 (revisto), RNF-04, RNF-05 | CT-01R…CT-07R, CT-RNF04/05 | grupo A; a revisão sai da DP-14 |
| AP2 | RF-05…RF-08, RNF-06…RNF-08 | CT-08…CT-17 (herdados), CT-40/41/45/47 | CT-42 cancelado (DP-8) |
| AP3 | RF-09…RF-14, RNF-09, RNF-10, RNF-12, RNF-13, RNF-15 | CT-18…CT-48 | CT-23, CT-33, CT-34, CT-36 e CT-38 cancelados (DP-9) |

### 6.7 Cronograma (hoje é 25/11; AP3 em 07/12)

| Data | Marco | Testes que destrava |
|---|---|---|
| 25–26/11 | aplicar os patches, compilar e gravar os dois nós a **600 s**; subir o backend; **iniciar a coleta contínua** | CT-39, CT-45 (início), CT-01R |
| 26–28/11 | bancada em outro sensor, no modo de teste: notificação, sensor desconectado, Wi-Fi fora, reinícios | CT-02R…CT-05R, CT-40, CT-41 |
| 26–29/11 | código: `pares.py`, separação temporal, baselines de previsão e métricas de regressão; serviço de previsão no servidor | CT-21, CT-24, CT-25 |
| até 29/11 | **Lab 04** (se ainda não feito); opcional, estimativa de borda no Edge Impulse | CT-35 |
| 30/11 | aula de segurança | CT-46 |
| 01/12 | medir a corrente do nó de borda; enlace LoRa no local | CT-07R, CT-47 |
| 01–04/12 | treinar e avaliar com os dias coletados; previsão em operação | CT-26…CT-32, CT-43, CT-44 |
| 04–05/12 | ensaio da apresentação no modo de teste | CT-48 |
| 05–06/12 | congelar (`tag ap3-rc`), compilar o PDF, checklist de envio | — |

### 6.8 Esqueleto do relatório AP3 que sai deste plano

| Cap. | Conteúdo | Vem de |
|---|---|---|
| 1 | arquitetura atual (nó de borda → LoRa → nó central → API → previsão e notificação) | DP-8, DP-9 |
| 2 | requisitos revistos e novos; tabela de rastreabilidade | 6.3, 6.6 |
| 3 | DP-8 revista e DP-9…DP-16, com alternativas, critério, evidência e consequência | seção 5 |
| 4 | firmware do produto (os dois nós), filtro, log, taxa de produção × de teste, commit da entrega | CT-39 |
| 5 | **pipeline**: Ficha do Pipeline, montagem dos pares, separação temporal, Nyquist a 600 s | seção 4, CT-18…CT-24 |
| 6 | **modelo**: baselines, protocolo temporal, MAE/RMSE, previsto × real, variações | CT-25…CT-31 |
| 7 | **implantação**: por que no servidor (cinco critérios + custo estimado no ESP32), serviço de previsão, custo medido no servidor | DP-9, CT-32, CT-35, CT-37 |
| 8 | testes (todos os CTs), incluindo falhas e cancelados | 6.4 |
| 9 | resultados: série da coleta, previsões em operação, "o modelo vale o custo?" | CT-43, CT-45 |
| 10 | limitações: o que a coleta não cobre e o que mudou desde a AP2 (rádio, alarme, filtro, tarefa) | — |
| Apêndices | B (energia a 600 s), D (IA), E (checklist), F (coleta + eventos) | — |

---

## 7. O que esta varredura não cobre

- Não vi as instruções da AP3, o notebook da aula (dados de demonstração), nem a ficha preenchida do Lab 04; os valores do CT-22 e a seção 4 usam o que está nas aulas e nos seus dados.
- Os itens `[A]` vieram de leitura delegada do PDF; as contas que refiz estão marcadas `[V]`. O `Relatorio-TermoLOG-AP2-rascunho.pdf` não foi comparado com a versão final.
- Os limiares em itálico são propostas, não regras do curso.
- O firmware do TermoLOG e os patches não foram rodados em placa por mim; ver `firmware/termolog-adaptacoes/LEIAME.md` para o que foi compilado.
