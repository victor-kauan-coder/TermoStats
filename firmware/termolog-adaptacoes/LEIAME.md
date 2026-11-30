# Adaptações do firmware do TermoLOG para a AP3

Série de patches sobre o firmware do repositório TermoLOG, commit base **`8b1ad35`** (`main` de 24/11/2026, que já contém a `dev` `1ebbcd7`). Os caminhos dentro dos patches são `firmware/termolog/...` e `README.md`, ou seja, os do TermoLOG.

> **Estado em 30/11/2026 (DP-16 decidida):** o repositório do TermoLOG **não muda mais**. O TermoLOG do `8b1ad35` foi **copiado** para `termolog/` neste repositório (origem em `termolog/ORIGEM.md`), e os dois patches **já estão aplicados** nessa cópia, em `termolog/firmware/termolog/` e `termolog/README.md`. O comando usado foi `git apply --directory=termolog`, um patch por vez. **Não é preciso aplicar de novo.** Os arquivos `.patch` ficam aqui só como **registro** do que mudou sobre o `8b1ad35`. Nenhuma issue ou PR será aberta no TermoLOG: a seção "Como aplicar" abaixo vale só como histórico.

| Patch | O que faz |
|---|---|
| `0001-…filtro-da-AP1…` | **Filtro da AP1 no nó de borda.** Um despertar por janela, com uma rajada de 5 leituras do DHT22 separadas por 2,1 s. A janela exige maioria válida (3 de 5), senão é falha e nada é enviado. O nó envia a **mediana** ao nó central. Sai a média de leituras espaçadas (`LEITURAS_POR_JANELA`). A janela mínima sobe de 10 para 15 s. No modo de demonstração, os comandos de IR também são aplicados entre as amostras. A EMA da AP1 **ficou de fora**: na AP2 não houve pico isolado acima de 0,3 °C, o σ entre leituras é ≈ 0,03 °C, e a EMA atrasaria os alertas do servidor em 2 a 3 ciclos. O README do TermoLOG foi atualizado. |
| `0002-…log-estruturado…` | **Log `chave=valor` para os testes.** <br>• Nó de borda, `[C]` por janela: `t_ms`, `boot`, `ciclo`, `seq`, `validas`, `t_c`, `u_pct`, `tentativas`, `ack`, `acordado_ms`, `amostras_t`, `amostras_u`. <br>• Nó de borda, `[E]`: `boot` (com `reset` e `despertar`), `firmware` (com `commit`), `falha_dht`, `falha_dht_persistente` (após `FALHAS_N`, padrão 3), `sem_ack`, `radio_reiniciado`, `comando_ir`, `comando_ir_falhou`. <br>• Nó central, `[R]` por pacote: `sensor`, `seq`, `rssi`, `snr`, `repetida`, `guardada`, `sem_hora`. <br>• Nó central, `[E] evento=firmware` no boot. <br>• Contador `boot` na NVS, que só sobe quando o despertar não vem do deep sleep. <br>• Commit gravado via `-D COMMIT=\"…\"`. <br>• README do TermoLOG atualizado. |

As mensagens de commit seguem o padrão do TermoLOG e trazem **`#N`** literal. Como não haverá PR no TermoLOG (30/11), o `#N` fica como está.

## Como aplicar (histórico: já aplicado em `termolog/`)

Na cópia dentro do TermoStats, que foi o que se fez em 30/11, rodando da raiz do repositório:

```bash
git apply --directory=termolog firmware/termolog-adaptacoes/0001-*.patch
git apply --directory=termolog firmware/termolog-adaptacoes/0002-*.patch
```

O `git apply --check` com os dois patches juntos falha, porque o segundo depende do primeiro. Aplique um por vez.

Plano original, antes de 30/11: no TermoLOG, numa branch `nome#issue` criada a partir da `dev` (ou do `8b1ad35`):

```bash
git am /caminho/para/TermoStats/firmware/termolog-adaptacoes/*.patch
```

Para aplicar numa cópia do firmware dentro do TermoStats, onde os arquivos ficam em outro diretório, use `git am --directory=<prefixo>` ou `-p<n>` conforme o caminho da cópia.

Testado aqui: os dois patches aplicam sem conflito sobre o `8b1ad35` com `git am`.

## Compilação (arduino-cli 1.5.1, core esp32 3.3.12, bibliotecas nas versões do `sketch.yaml`)

| Build | Flags | Antes (programa / RAM global) | Depois | Δ programa |
|---|---|---|---|---|
| `no_borda` | `-DSENSOR_ID=1 -DAC_PROTOCOLO=COOLIX` | 405 227 B / 22 644 B | 407 535 B / 22 644 B | +2 308 B |
| `no_borda` demonstração | `… -DMODO_DEMONSTRACAO=1` | 398 411 B / 22 564 B | 400 775 B / 22 564 B | +2 364 B |
| `no_central` | (`segredos.h` = cópia do exemplo) | 1 126 028 B / 54 688 B | 1 126 400 B / 54 688 B | +372 B |
| `no_central` demonstração | `-DMODO_DEMONSTRACAO=1 -DCICLO_ENVIO_S=2` | 1 127 024 B / 54 704 B | 1 127 424 B / 54 704 B | +400 B |

Os quatro builds compilaram sem erro antes e depois, com o nível de avisos padrão do arduino-cli; não compilei com `--warnings all`. A RAM global não mudou porque as variáveis novas ficam na RTC (`RTC_DATA_ATTR`) ou na pilha.

## O que NÃO foi testado

Nada disto rodou numa placa. Falta conferir na bancada:

1. **Rajada e mediana com o DHT22 real:**
   - o `[C]` traz 5 amostras;
   - a janela com 2 ou menos amostras válidas não envia nada;
   - o tempo acordado (`acordado_ms`) fica em torno de 8,5 a 9 s sem falha de rádio.
2. **`t_ms` através do deep sleep:** confirmar que o relógio do sistema continua contando no sono. Ele segue o oscilador RC interno, que pode errar alguns por cento, então a hora de referência é a do computador (`pio device monitor -f time`).
3. **Contador `boot`:** confirmar que sobe com o botão EN e com o corte de energia, e não sobe no despertar do temporizador.
4. **`falha_dht_persistente`** com o DHT22 desconectado. É o CT-05R. Se a biblioteca travar até o watchdog, como no `robustez.md` da AP1, o log vai mostrar `evento=boot` repetido com `reset` de watchdog.
5. **Janela de 15 s:** caber a rajada mais 3 tentativas sem ack (≈ 8,4 + 3 × 1,3 s) e, na sala do ar, até 4 comandos de IR. Se passar da janela, o nó dorme o mínimo e o período estica; o `acordado_ms` mostra quando isso acontece.
6. **Modo demonstração:** comandos aplicados entre as amostras da rajada.

## Leitura do log com o `pipeline/stats_log.py`

- O `stats_log.py` não quebra com o `;` de `amostras_t`/`amostras_u`. Mas, como só reconhece valores numéricos, ele lê como valor da chave **apenas a primeira amostra** da lista, e ignora a lista quando ela começa por `nan`. Não use `--chave amostras_t`: as amostras brutas precisam de um leitor próprio.
- O `commit="…"` vai entre aspas de propósito: sem elas, um hash que começa por dígito viraria um número falso.
