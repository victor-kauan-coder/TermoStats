# Firmware do repositório TermoLOG (`main`) × roteiro da AP3

Documento de trabalho (não entra no relatório). Feito em 25/11/2026 sobre `ES2-UFPI/TermoLOG`, `main` em `8b1ad35`. Para o firmware, a `dev` é idêntica ao `main`, e nenhuma branch remota tem commit de firmware mais novo que não esteja no `main`. Todo o código de `firmware/termolog/` foi lido inteiro (`no_borda.ino`, 539 linhas; `no_central.ino`, 1084 linhas; `platformio.ini`, `sketch.yaml`). Também li o README e, no backend, as partes que tocam o nó (ingestão, alertas, climatização). Cada linha abaixo vem do código, salvo quando está marcada como inferência.

Pergunta: **ainda é preciso o firmware unificado da seção 3.1 do roteiro (AP1 + Lab 03)?**
Resposta curta: **não nessa forma.** O firmware do `main` já é o firmware do produto e supera os dois em rede, fila, sono e relógio. O que falta para a AP3 é **acrescentar** peças a ele, não juntar dois firmwares. As decisões da equipe estão na seção 3 e as adaptações preparadas na seção 4.

---

## 1. O que está pronto no `main`

### Arquitetura

```
nó de borda (ESP32 + DHT22 + LoRa + LED IR)  --LoRa 915 MHz-->  nó central (ESP32, Wi-Fi)  --HTTP(S)-->  API FastAPI + Postgres + painel
   bateria, deep sleep                                            na tomada, fila na flash               alertas, e-mail, Telegram
```

### Nó de borda (`no_borda.ino`)

| Item | Como está | Onde |
|---|---|---|
| Pinos | DHT22 no **GPIO22**; LoRa SX1276 em NSS 5, **RST 4**, DIO0 2 (SPI 18/19/23); LED IR no GPIO17 | :21, :25–27, :51 |
| Amostragem | janela de envio `JANELA_ENVIO_S` (padrão **60 s**) com `LEITURAS_POR_JANELA` (padrão **5**, uma a cada 12 s). Envia a **média aritmética** das leituras válidas | :94–99, :454–475 |
| Filtro | descarta NaN e valores fora de −40…80 °C / 0…100 %. **Não há mediana nem EMA** | :214, :441 |
| Sono | **deep sleep entre cada leitura** (acorda 5× por janela), com acumuladores em `RTC_DATA_ATTR`. Estabiliza o DHT por 2 s só no boot a frio | :132–135, :478–517 |
| Mudar o período | só pelo build (`-D JANELA_ENVIO_S=…`; mínimo 10 s). `definirJanela()` grava na NVS, mas **nenhum código a chama**: o repasse pelo gateway (US03) não existe, e o backend manda `config: None` | :202–212; backend `leituras/schemas.py:90` |
| Envio | pacote LoRa de **12 bytes** (`versao, tipo, sensorId u32, seq u16, temp×10, umid×10`), ack em até 1 s, **3 tentativas** com espera aleatória | :152–159, :412–432 |
| Fila no nó | **não tem**: depois de 3 tentativas sem ack, a média da janela **se perde** (só a serial registra) | :465–469 |
| `seq` | `uint16` na RTC: zera no corte de energia e **não vai à API**, serve só para o nó central descartar reenvio | :139 |
| Rádio travado | limite de 500 ms no fim da transmissão, e o módulo é reiniciado | :246–266 |
| Falha do DHT | a leitura com falha conta, mas fica fora da média. Janela sem leitura válida não envia **nada**: não há aviso de falha nem contador de falhas seguidas. A biblioteca é a **Adafruit DHT 1.4.7**, a mesma da AP1 (com ela, o `robustez.md` registrou o travamento até o watchdog no DHT11) | :436–457; `platformio.ini` |
| Ar-condicionado | emite pelo LED IR os comandos do painel (ligar/desligar/ajustar), até 4 por contato. Guarda o id do último comando (não reemite) e a temperatura na NVS. Testado com COOLIX (Carrier) e GREE (Electrolux), segundo os comentários do `platformio.ini` | :284–410 |
| Modo demonstração | `-D MODO_DEMONSTRACAO=1`: sem deep sleep, rádio sempre ouvindo, 2 dBm | :55–60, :519–535 |

### Nó central (`no_central.ino`)

| Item | Como está | Onde |
|---|---|---|
| Fila | **LittleFS**, lotes de até 100 leituras com `lote_id` UUID gravado no arquivo (o reenvio é idempotente). Só apaga com 201 da API. Recupera um registro gravado pela metade, corrige o número do lote depois de uma queda e descarta os mais antigos acima de 85 % da flash, com aviso. **Sobrevive ao corte de energia** | :119–441 |
| Ack | sai **só depois** de gravar a leitura. Reenvio descartado pela última `seq` de até 64 sensores | :1044–1074, :219–263 |
| Relógio | NTP. Sem hora, guarda até 256 leituras na RAM e grava com a hora corrigida (**não publica `ts` nulo**) | :197–213, :458–489 |
| `ts` | é a hora do **recebimento** no nó central, não a da medição. A leitura é a média de uma janela | :1066 |
| API | `POST /gateways/{id}/leituras`, chave Bearer, timeout de 30 s, heartbeat de 60 s, backoff de 30 s a 5 min para 4xx ≠ 422, descarte só no 422 | :156–192, :779–932 |
| TLS | com `https://`, **verifica o certificado** (`setCACert`), sem `setInsecure()` | :994; `segredos.exemplo.h` |
| Núcleos | envio no núcleo 0, LoRa no núcleo 1 (o HTTPS não trava a recepção) | :1004–1006 |
| RSSI/SNR | medidos a cada pacote, mas **só impressos na serial**: não vão à API | :1045–1046, :1076 |
| Ciclo | `CICLO_ENVIO_S` padrão 30 s | :23–25 |

### Backend (só o que importa para a AP3)

- **Faixa da sala**: editada no painel e guardada no banco. É lá que se decide se uma leitura está fora da faixa.
- **Alarme**: é do **servidor**. Cada leitura fora da faixa abre um alerta (um pendente por sala e tipo), avisado por e-mail e Telegram. O nó de borda **não conhece a faixa**.
- **Leituras**: `GET /sensores/{id}/leituras` (paginado, ≤ 1000 por página, com login) e relatório em CSV/XLSX/PDF. A tabela guarda só `sensor_id, sala_id, temperatura, umidade, data_hora`: não guarda `seq`, `boot` nem RSSI.
- **Comandos de climatização**: guardam `criado_em` e `situacao`, mas **não a hora da emissão**. Ela só aparece na serial do nó de borda.

---

## 2. Comparação com o que o roteiro pede (seção 3.1 e grupo A)

Legenda: ✅ pronto · 🟡 pronto de outro jeito (o teste muda) · ❌ falta · ⛔ deixa de se aplicar

| Necessidade da AP3 | AP1 (`victor#sensores`) | Lab 03 (campanha) | **TermoLOG `main`** | Situação |
|---|---|---|---|---|
| Rede até o servidor | — | Wi-Fi + MQTT/TLS (HiveMQ) | LoRa → nó central → HTTPS | ✅ (outra arquitetura) |
| Fila local, 0 perdas com rede caída (CT-40, RF-12) | — | — | na flash do nó central; **no nó de borda, não** | ✅ para queda de Wi-Fi/API; ❌ para falha de LoRa |
| Deep sleep (RNF-01) | ✅ 600 s | — | ✅ entre cada leitura | ✅ |
| Período configurável | NVS via `SET` | fixo | só no build; caminho em tempo de execução existe pela metade | 🟡 |
| Faixa sem recompilar (RF-02, CT-02R) | `SET` pela serial nos 4 s após o boot | — | pelo **painel**, no banco | 🟡 refazer o CT-02R pelo painel |
| Filtro mediana de 5 + EMA (RNF-05) | ✅ | leitura única | média de 5 em 60 s | decidido: mediana de 5 sem EMA (DP-15, patch 1) |
| **Alarme local** buzzer/LED ≤ 2 s (RF-03, RNF-02, CT-03R/04R) | ✅ (GPIO26/27) | — | **não há**; alarme no servidor, latência de até ~janela + ciclo (60 + 30 s) mais a notificação *(inferência a partir dos parâmetros)* | ⛔ decidido: sem alarme local (DP-14) |
| Alarme não depende de rede (RF-13 proposto) | ✅ | — | ❌ depende do LoRa, do nó central e da API | ⛔ decidido: o RF-13 virou "a regra de faixa continua decidindo com o modelo ativo" |
| DHT sem laço de reboot + aviso de falha (CT-05R, H9) | trava (`robustez.md`) | `DHTesp` | mesma biblioteca da AP1; falha silenciosa | ❌ CT-05R continua P0 |
| `boot` persistente (CT-41) | `bootCount` na RTC (não serve) | — | — | ❌ (ver seção 3) |
| `seq` até o dado final | — | ✅ | só entre os nós | ❌ (perda no rádio só aparece como lacuna de tempo) |
| `ts` nunca nulo | — | nulo sem NTP | segura até o NTP | ✅ |
| RSSI contínuo (N2, CT-15) | — | só nas 50 msgs sem leitura | toda leitura, **só na serial** do central | 🟡 basta guardar a serial do nó central |
| TLS com certificado verificado (CT-46) | — | `setInsecure()` | ✅ | ✅ (o CT-46 vira verificação) |
| Timeout MQTT (CT-42, N1) | — | 1 s | não há MQTT; HTTP com 30 s | ⛔ no produto. O N1 fica como explicação histórica da AP2 |
| Comandos `SET`/`SHOW` | ✅ | — | — | ⛔ (a configuração vem do painel ou do build) |
| Leitura da bateria (VBAT GPIO34) | ✅ | — | — | ❌ (útil no CT-07R) |
| Log `[C]`/`[M]`/`[E]` (seção 3.2) | — | — | serial em texto livre | ❌ |
| Características e modelo (CT-23, FW-6, FW-8) | — | — | — | ❌ (mas os acumuladores na RTC já existem) |
| Modo coleta rápida (campanha 2) | — | 5 s | mínimo de **10 s** com 1 leitura por janela (`static_assert`); modo demonstração sem sono | 🟡 10 s bastam: Nyquist de 20 s contra um evento de ~6 min |
| Atuação (desligar/ligar o AC) | — | — | ✅ IR pelo painel | ➕ não estava no roteiro (ver seção 5) |

**Pinos:** o DHT no GPIO4 da AP1 colide com o RST do LoRa. Os GPIOs da AP1 para buzzer (26), LED de alarme (27), LED de status (25) e VBAT (34) estão **livres** no `main`. O alarme local cabe sem trocar a fiação do rádio.

---

## 3. Decisões da equipe (25/11)

| Ponto | Decisão | Efeito no plano |
|---|---|---|
| Alarme | **sem alarme local**; aviso = notificação do servidor (Telegram e e-mail) quando a sala sai da faixa (DP-14) | RF-03, RNF-02 e RF-04 revistos; CT-03R mede a latência até a mensagem; buzzer/LED, H11 e I4 saem |
| Rádio | **LoRa** (DP-8 revista) | MQTT sai do produto; CT-42 cancelado; CT-47 novo (enlace LoRa) |
| Filtro | **mediana de 5 da AP1, sem EMA** (DP-15) | o nó de borda faz uma rajada por janela e envia a mediana |
| Base | firmware do `main` + patches (DP-13) | o "firmware unificado" saiu do roteiro |
| Autoria | os autores dos commits do firmware são da equipe | nada a declarar além do link do repositório |
| Tarefa e local do modelo | **previsão de série temporal** da temperatura da sala, **no servidor** (DP-9, DP-10) | não há modelo no ESP32: os patches não precisam de log `[M]` nem de biblioteca do Edge Impulse; o custo no ESP32 vira estimativa opcional |
| Taxas | **produção a 600 s**; modo de teste a 20 s ou 60 s só para a apresentação (DP-11) | `-D JANELA_ENVIO_S=600` na produção; `=20` ou `=60` numa compilação separada (o mínimo do patch 1 é 15 s) |
| Repositórios | unificação **adiada** (DP-16) | os patches ficam nesta pasta até a decisão; a seção 6 guarda as opções |

**Por que a EMA saiu.** A EMA com α = 0,30 leva 2 a 3 ciclos para acompanhar um degrau: 20 a 30 min a 600 s. Como o servidor decide o alerta pelo valor recebido, ela atrasaria toda notificação. O que ela suavizaria quase não existe. Na campanha da AP2 `[V]`, em 1213 leituras a 5 s:
- não houve nenhum pico isolado maior que 0,3 °C;
- o ruído entre leituras é de σ ≈ 0,03 °C, e 86 % das diferenças são zero (a resolução do DHT22 é 0,1 °C).

A falha típica do DHT22 aparece como leitura inválida (NaN/checksum), não como valor errado. A mediana de 5 da rajada continua como seguro contra uma leitura mal decodificada, sem atraso entre ciclos.

Se aparecer oscilação na borda da faixa (uma leitura sai, a seguinte volta), o remédio é **na decisão, não no sinal**. O servidor já mantém um único alerta pendente por sala e tipo, então não notifica de novo enquanto ele não for encerrado. Se ainda assim incomodar, exigir 2 leituras seguidas fora da faixa custa 1 ciclo **só perto do limite**. Medir antes de mudar (CT-44: notificações falsas em 1 h).

---

## 4. Adaptações preparadas

### 4.1 Firmware (patches sobre o `main` `8b1ad35`)

Ficam em `firmware/termolog-adaptacoes/`, gerados com `git format-patch` num clone temporário. O checkout do TermoLOG em `~/Documents/UFPI/eng2/TermoLOG` não foi tocado. O `LEIAME.md` da pasta tem o commit base, o que cada patch faz, os resultados de compilação e como aplicar.

| Patch | O que muda | Por quê |
|---|---|---|
| 1 — filtro | `no_borda`: um despertar por janela; rajada de 5 amostras a 2,1 s; ≥ 3 válidas; envia a mediana; janela mínima de 15 s | DP-15 |
| 2 — log | `no_borda`: `boot` na NVS, `[C]` por janela (com as amostras brutas), `[E]` para boot, falha do DHT (e persistente após N), ack perdido, rádio reiniciado e comando IR; hash do commit no boot. `no_central`: `[R]` por pacote (RSSI, SNR, repetida, guardada) | CT-05R, CT-07R, CT-40, CT-41, CT-47, CT-RNF05 |

As mensagens de commit seguem o padrão do TermoLOG com `#N` no lugar da issue: troque pelo número quando abrir a issue.

### 4.2 Exportação para o pipeline (no TermoStats)

`integracao/importar_api.py` faz login na API e lê `GET /sensores/{id}/leituras` (paginado). Grava `mensagens_api.csv` no formato do gravador, e o `limpar.py` em diante roda sem mudança. Com `--sala`, os comandos de climatização **entregues** viram eventos (`ac_desligado`, `ac_ligado`, `ac_ajustado`), com `erro_s` = janela + ciclo.

Limitações declaradas no próprio script:
- `ts` = hora do recebimento no nó central;
- `seq` sintético;
- a API não guarda a hora da emissão do IR (ela sai do log do nó de borda).

Testes sem rede em `integracao/test_importar_api.py`, todos passando. **Não testado contra uma API rodando.**

### 4.3 Issues a abrir no TermoLOG (não preparei código)

| Issue | O que | Por quê |
|---|---|---|
| Sensor mudo | o servidor abre alerta e notifica quando um sensor ativo fica sem leitura por *k* janelas | sem alarme local, é o único jeito de o usuário saber que o DHT22 falhou (CT-05R, H9) |
| Previsão no painel (opcional) | o backend guardar e mostrar a previsão do serviço do servidor | apresentação; depende da DP-16 (onde mora o código do modelo) |
| (opcional) hora da emissão do comando | guardar quando o comando foi confirmado (`entregue_em`) | o rótulo de evento pelo painel teria erro de segundos sem precisar do log serial |

---

## 5. O que mudou nos outros documentos

- `AP3-varredura-e-plano-de-testes.md`:
  - decisões no topo;
  - pendências e inconsistências reclassificadas (H2, H3, H9, H11, I4, I6, F1, F4, F5, E5, N1, N3, N8);
  - Ficha (linhas 10–12);
  - seções 5 a 7 reescritas: DPs tomadas e a decidir, requisitos revistos e novos, grupos A, D e E, campanha 2, cronograma a partir de 25/11.
- `AP3-roteiro-de-testes.md`:
  - 0.2, 0.3 e 0.5;
  - 1.2 (DP-11);
  - campanha 2 (2.1 a 2.5) pelo caminho da API;
  - seção 3 inteira (patches no lugar do unificado);
  - 4.A reescrita;
  - 4.D e 4.E;
  - pendências de texto, cronograma e checklist.

---

## 6. Como juntar os repositórios (DP-16, adiada pela equipe em 25/11)

Hoje há dois repositórios públicos. O `ES2-UFPI/TermoLOG` tem o produto: firmware, backend e painel, com DoD, CI e revisão por PR na `dev`. O `victor-kauan-coder/TermoStats` tem o pipeline, os dados, os scripts e o relatório. A AP3 precisa mexer no firmware e congelar tudo numa tag. Opções:

| Opção | Como fica | A favor | Contra |
|---|---|---|---|
| **A. Submódulo** (recomendada) | `git submodule add https://github.com/ES2-UFPI/TermoLOG termolog` no TermoStats. Toda mudança de firmware vai por issue e PR no TermoLOG; o TermoStats só avança o ponteiro | uma só fonte da verdade do firmware; a tag `ap3-rc` fixa o commit exato do TermoLOG; os patches já estão no formato de PR (`git am` no TermoLOG); o produto ganha as melhorias | quem clona precisa de `--recursive`; a URL leva "ES2-UFPI" (o relatório cita o link sem nomear a disciplina); cada mudança passa pela DoD e pela revisão do TermoLOG |
| B. Subtree | `git subtree add --prefix=termolog … --squash`: os arquivos ficam dentro do TermoStats | um clone simples tem tudo; dá para editar direto | duas cópias do firmware que divergem; devolver ao TermoLOG exige `git subtree push`/PR à mão; o TermoLOG segue mudando (último commit de firmware em 23/11) |
| C. Tudo no TermoLOG | mover pipeline, dados e relatório para uma pasta do TermoLOG | um repositório só | a DoD, o CI e os CODEOWNERS do TermoLOG valem para cada commit de dados e de relatório; CSV e LaTeX misturados ao produto; o histórico do TermoLOG é avaliado na outra disciplina |
| D. Separados, com patches | como está agora | nada a configurar | sincronização manual; risco de testar um firmware e citar outro |

**Recomendação: A.** As mudanças da AP3 no firmware (filtro, log, `boot`) são do produto, e os dois cursos usam o mesmo produto. Elas devem morar onde o produto mora. O TermoStats guarda o que é só da AP3 (pipeline, dados, relatório, `importar_api.py`) e aponta para o commit do firmware que foi testado.

Passos, depois do seu "sim":
1. Abrir as issues no TermoLOG e aplicar os patches numa branch `nome#issue` (`git am firmware/termolog-adaptacoes/*.patch`). Trocar o `#N` das mensagens e fazer o PR para a `dev`.
2. No TermoStats, `git submodule add` apontando para o commit do PR aprovado, e apagar `firmware/termolog-adaptacoes/`.
3. Na entrega, `tag ap3-rc` no TermoStats, com o submódulo no commit testado. O Cap. 4 cita esse commit.

Nenhum desses passos foi executado: todos envolvem commit ou push.
