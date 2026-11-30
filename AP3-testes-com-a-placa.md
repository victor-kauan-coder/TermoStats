# Testes que faltam: guia para quem testa com a placa

Este é o documento de trabalho de quem vai fazer os testes. Ele junta, num lugar só, **tudo o que falta testar desde a AP1** e os testes da AP3. Os detalhes e o porquê de cada teste estão em `AP3-roteiro-de-testes.md` (seção 4) e em `AP3-varredura-e-plano-de-testes.md` (seções 2 e 6). Aqui fica só o necessário para executar.

> **Testes que o professor pedir para a AP3:** quando as instruções saírem na plataforma do aluno, copie-as para a [seção 6](#6-testes-pedidos-pelo-professor-na-ap3) e marque o que já está coberto pelos testes daqui.

Os limiares em *itálico* são propostas da equipe, não regras da disciplina.

---

## 1. Regras para todo teste

1. **Grave o log serial inteiro, com a hora do computador.** O nó de borda não tem relógio, e a hora que vale é a do PC.

   ```bash
   pio device monitor -p COMx -f time | tee log_CTxx.txt
   ```

2. **Anote o commit gravado.** Compile com `-D COMMIT=\"<hash>\"` e confira a linha `[E] evento=firmware commit=…` no boot. O hash sai de `git rev-parse --short HEAD`.
3. **Guarde a evidência** em `dados/teste_bancada/CTxx/`: o log, as capturas, a planilha e as fotos. Na coleta, a pasta é `dados/coleta_ap3/`.
4. **Falha também é resultado.** Anote o que aconteceu, a causa provável e o próximo passo. Nunca apague um teste que deu errado.
5. **Veredito de cada teste**, com uma frase de motivo:

   | Veredito | Quando |
   |---|---|
   | *atende* | o critério numérico foi cumprido e a evidência está guardada |
   | *atende em parte* | cumpriu com alguma condição, que deve ser declarada |
   | *não atende* | não cumpriu |
   | *não executado* | não foi feito |

6. **Uma taxa por sensor.** Não misture 60 s e 600 s no mesmo sensor durante a coleta.

## 2. Preparação (uma vez)

### Material
- 2 ESP32 com módulo LoRa SX1276 e **antena**. Nunca ligue o rádio sem antena.
- DHT22 no nó de borda (GPIO 22). **Não use o DHT11.**
- Cabos USB. Na coleta a 60 s, o nó de borda fica no **USB**, não na bateria.
- Para o CT-07R: bateria, multímetro ou medidor de corrente **na linha da bateria**.
- Para o CT-RNF04: um termômetro de referência.
- Um notebook com Docker Desktop e PlatformIO.

### Subir o servidor (a cópia do TermoLOG em `termolog/`)

```bash
cd termolog
cp .env.example .env          # preencher TELEGRAM_BOT_TOKEN e SMTP_* para os testes de notificação
docker compose up -d --build
docker compose run --rm -w /code/backend backend alembic upgrade head
```

Depois, no painel:
1. cadastre uma sala com faixa de temperatura, um gateway e um sensor;
2. anote o `GATEWAY_ID`, a chave de API do gateway (ela só aparece no cadastro) e o `SENSOR_ID`;
3. vincule o seu Telegram e o seu e-mail em **Meu perfil**.

O passo a passo completo está em `termolog/README.md`.

### Gravar os nós (firmware em `termolog/firmware/termolog/`)

1. **Nó central:** copie `no_central/segredos.exemplo.h` para `segredos.h` e preencha o Wi-Fi, a `API_URL`, o `GATEWAY_ID` e a `CHAVE_API_GATEWAY`. O `segredos.h` **não vai para o git**.
2. **Nó de borda:** em `no_borda/platformio.ini`, ponha o `-D SENSOR_ID=<id do painel>` no ambiente da placa.
3. **Grave as duas placas.** Na pasta de cada sketch:

   ```bash
   pio run -e sensor_1 -t upload --upload-port COMx
   ```

**Qual período gravar:**

| Uso | Período | Como compilar |
|---|---|---|
| Coleta da AP3, apresentação e a maioria dos testes | **60 s** (tempo de teste) | é o padrão do firmware: não precisa de flag |
| Caso real: CT-01R e CT-07R | **600 s** (10 min) | acrescente `-D JANELA_ENVIO_S=600` no `build_flags` |
| Apresentação mais rápida (opcional) | 20 s | `-D JANELA_ENVIO_S=20`. Nesse caso, use previsão de 10 min (`PREVISAO_HORIZONTE_MIN=10`) |

**Confira que está tudo funcionando:**
- no boot, as linhas `[E] evento=boot` e `[E] evento=firmware`;
- no nó de borda, uma linha `[C]` por janela, com `ack=1`;
- no nó central, uma linha `[R]` por pacote;
- a leitura aparecendo no painel.

---

## 3. Lista de testes

**P0** = obrigatório; **P1** = importante; **P2** = se der tempo.

| ✓ | ID | O que testa | Vem de | Pri. | Período |
|---|---|---|---|---|---|
| ☐ | **CT-45** | **coleta contínua**: o caminho crítico, comece primeiro | AP3 | P0 | 60 s |
| ☐ | CT-39 | 24 h sem reinício (sai da própria coleta) | AP3 | P0 | 60 s |
| ☐ | CT-47 | enlace LoRa: perda e RSSI/SNR (sai da própria coleta) | AP2 (N3) | P1 | 60 s |
| ☐ | CT-43 | previsão funcionando no servidor (durante a coleta) | AP3 | P0 | 60 s |
| ☐ | CT-02R | trocar a faixa pelo painel, sem recompilar | AP1 (H1) | P0 | 60 s |
| ☐ | CT-03R | notificação de saída de faixa (Telegram e e-mail) | AP1 (H2) | P0 | 60 s |
| ☐ | CT-04R | volta à faixa e encerramento do alerta | AP1 (H3) | P1 | 60 s |
| ☐ | CT-05R | sensor desconectado: sem laço de reinício | AP1 (H4, H9, H10) | P0 | 60 s |
| ☐ | CT-40 | Wi-Fi cai: nenhuma leitura perdida | AP3 | P0 | 60 s |
| ☐ | CT-41 | reset e corte de energia nos dois nós | AP3 | P1 | 60 s |
| ☐ | CT-44 | com a previsão ligada, as notificações não mudam | AP3 | P1 | 60 s |
| ☐ | CT-48 | **ensaio da apresentação** | AP3 | P1 | 60 s |
| ☐ | CT-01R | período real de 10 min | AP1 (H8) | P1 | **600 s** |
| ☐ | CT-07R | autonomia do nó de borda (corrente medida) | AP1 (H5) | P0 | **600 s** e 60 s |
| ☐ | CT-RNF05 | interferência do compressor do ar-condicionado | AP1 (H7, H10) | P1 | 60 s |
| ☐ | CT-RNF04 | DHT22 nos extremos, contra o termômetro | AP1 (H6) | P2 | 60 s |
| ☐ | CT-46 | HTTPS com certificado errado (opcional) | AP3 | P2 | 60 s |
| ☐ | N8 / CT-16 | `ponte_api.py` contra o servidor copiado (só computador) | AP2 | P1 | — |

**Ordem sugerida:**
1. Grave os nós a 60 s e **comece o CT-45 já**. Ele precisa de *≥ 2 dias* corridos.
2. Faça os testes de bancada (CT-02R a CT-05R, CT-40, CT-41, CT-44, CT-RNF05 e CT-RNF04) com **outro sensor** cadastrado, ou seja, outra placa de nó de borda, para não sujar a série da coleta.
3. Faça o CT-01R e o CT-07R num build a 600 s.
4. Por último, o CT-48 (ensaio).

---

## 4. Como fazer cada teste

### CT-45 · coleta contínua (P0, comece primeiro)
- **Fazer:**
  - deixe o nó de borda (a 60 s, no USB), o nó central e o servidor ligados por *≥ 2 dias*, com a sala em uso normal;
  - grave o log do nó central (`logs/central_D1.txt`) por pelo menos 1 dia;
  - mantenha um `diario.md` com o início, as quedas de energia e as mudanças de posição dos nós.
- **Todo dia,** exporte as leituras da API:

  ```bash
  python integracao/importar_api.py --api http://localhost:8000 --email EMAIL --sensor ID \
      --inicio "AAAA-MM-DD HH:MM:SS" --fim "AAAA-MM-DD HH:MM:SS" --sala SALA --janela 60 dados/coleta_ap3
  ```

- **Passa se:** cerca de 1440 leituras por dia e completude *≥ 95 %* por dia (`python pipeline/sincronizar.py dados/coleta_ap3 --periodo 60`).
- **Entregar:** `dados/coleta_ap3/` (CSV diários, logs e diário).

### CT-39 · sem reinício em 24 h (P0)
- **Fazer:** sai do log do nó de borda durante a coleta.
- **Passa se:** 0 reinícios espúrios. O contador `boot` não muda, e não aparece `rst:` no log.
- **Olhar:**

  ```bash
  python pipeline/stats_log.py logs/borda.txt --reinicios boot
  ```

### CT-47 · enlace LoRa (P1)
- **Fazer:** sai da coleta, com os nós na distância real em que vão ficar.
- **Olhar:**
  - perda = janelas com `ack=0` ÷ total de janelas, no `[C]` do nó de borda;
  - RSSI e SNR do `[R]` do nó central:

    ```bash
    python pipeline/stats_log.py logs/central_D1.txt --linha "[R]" --chave rssi --chave snr
    ```

- **Passa se:** perda *≤ 1 %*, com o RSSI e o SNR anotados (p10 e mediana).

### CT-43 · previsão no servidor (P0)
- **Fazer:** durante a coleta, deixe a previsão ligada. Para o Chronos, use `COM_CHRONOS=true` no build da imagem e `PREVISAO_MODELO=chronos-bolt-tiny` no `.env`.
- **Olhar:**
  - `GET /salas/{id}/previsao` mostra a previsão;
  - `GET /sensores/{id}/previsoes` traz o previsto × o real e o `resumo` do erro.
- **Passa se:** *≥ 95 %* das leituras têm previsão, e o `resumo.mae` aparece ao lado do `resumo.mae_persistencia`.
- **Entregar:** a resposta JSON das duas rotas (salve o arquivo).

### CT-02R · trocar a faixa sem recompilar (P0)
- **Fazer:** 10 trocas da faixa da sala **pelo painel**, cada uma com valores diferentes.
  - Depois de cada troca, confira em `GET /salas/{id}` e espere a leitura seguinte.
  - No fim, rode `docker compose restart` e confira de novo.
- **Passa se:** 10/10 trocas persistem, e a leitura seguinte é classificada pela faixa nova.
- **Entregar:** as capturas e as respostas da API.

### CT-03R · notificação de saída de faixa (P0)
- **Fazer:** provoque 10 saídas de faixa, aquecendo o sensor com a mão ou um secador a distância, ou baixando o máximo da faixa no painel. Em cada uma, anote:

  | Marco | O que é |
  |---|---|
  | **t0** | hora do `[C]` que saiu da faixa (log do nó de borda) |
  | **t1** | `data_hora` do alerta na API |
  | **t2** | chegada da mensagem no Telegram |
  | **t3** | chegada do e-mail |

- **Passa se:** 10/10 nos dois canais, com atraso máximo (t2 − t0 e t3 − t0) ≤ janela + ciclo do nó central + *60 s*.
- **Entregar:** a planilha de 10 linhas e as capturas.

### CT-04R · volta à faixa (P1)
- **Fazer:** depois de um CT-03R, tire a fonte de calor.
- **Passa se:** os três itens abaixo acontecem.
  - A sala volta a "ok" na primeira leitura dentro da faixa.
  - Não chega notificação nova enquanto o alerta está pendente.
  - Ao encerrar o alerta pelo painel, ficam registrados quem encerrou e quando.

### CT-05R · sensor desconectado (P0)
- **Fazer:** com o **DHT22**, solte o fio de dados e deixe 10 min.
- **Olhar:**
  - o `boot` não muda, e não aparece `rst:` (0 laços de reinício);
  - aparece `[E] evento=falha_dht` a cada janela, e `falha_dht_persistente` depois de algumas;
  - o servidor para de receber leituras.
- **Passa se:** 0 reinícios e as falhas registradas no log. Ainda não existe aviso ao usuário de "sensor mudo" (é uma issue no TermoStats), então o veredito esperado hoje é ***atende em parte***.

### CT-40 · Wi-Fi cai (P0)
- **Fazer:** desligue o roteador, ou o Wi-Fi do nó central, por 2 min e religue.
- **Olhar:** compare as linhas `[C]` com `ack=1` desse intervalo com as leituras que aparecem na API (`importar_api.py --inicio --fim`).
- **Passa se:** 0 leituras perdidas. O nó central guarda as leituras na fila e reenvia.

### CT-41 · reset e corte de energia (P1)
- **Fazer:** aperte o botão EN e depois tire a energia, primeiro no nó de borda e depois no nó central.
- **Passa se:**
  - no nó de borda, o `boot` sobe e o `[E] evento=boot` mostra o motivo;
  - no nó central, as leituras que estavam na fila chegam depois, sem duplicar.

### CT-44 · previsão não muda as notificações (P1)
- **Fazer:** com a previsão ligada, repita 10 saídas de faixa (como no CT-03R) e depois deixe 1 h estável.
- **Passa se:** 10/10 notificadas e 0 notificações falsas.

### CT-48 · ensaio da apresentação (P1)
- **Fazer:** a 60 s, siga o roteiro da apresentação de ponta a ponta, cronometrando:
  1. leitura no log;
  2. leitura no painel;
  3. previsão em `GET /salas/{id}/previsao`;
  4. provocar uma saída de faixa;
  5. notificação no Telegram.
- **Passa se:** o roteiro roda sem falha.
- **Anotar:** o tempo de cada etapa. A leitura chega ao painel em até cerca de 30 s depois de medida, porque o nó central envia a cada 30 s.

### CT-01R · período real de 10 min (P1, build a 600 s)
- **Fazer:** grave o nó de borda com `-D JANELA_ENVIO_S=600`, com deep sleep de verdade, e deixe ≥ 25 ciclos (cerca de 4 h 10 min) com o log aberto.
- **Olhar:**

  ```bash
  python pipeline/stats_log.py log.txt --linha "[C]" --intervalos t_ms --esperado 600000 --tolerancia 0.10
  ```

- **Passa se:** ≥ 20 intervalos **seguidos** dentro de 600 s ± 10 %.
- **Atenção:** o `t_ms` segue o relógio interno do ESP32, que pode errar alguns por cento no sono. Confira os mesmos intervalos pela hora do PC no log, ou pelas `data_hora` da API.

### CT-07R · autonomia do nó de borda (P0)
- **Fazer:** com o medidor **na linha da bateria** do nó de borda (não no USB de 5 V), meça ≥ 3 ciclos. Anote a corrente e a duração de cada fase:
  - sono;
  - rajada de 5 leituras (cerca de 8,4 s);
  - rádio (envio e espera do ack).

  Faça isso no build a 600 s e repita a 60 s. O nó central fica na tomada e não entra na conta.
- **Conta:**
  - I_média = Σ(I · Δt) ÷ Σ Δt;
  - mAh/dia = I_média × 24;
  - autonomia (dias) = capacidade × 0,8 ÷ mAh/dia.
- **Passa se:** *≥ 30 dias* a 600 s, ou o déficit declarado com a conta.
- **Entregar:** a planilha e uma foto da montagem.

### CT-RNF05 · interferência do compressor do ar-condicionado (P1)
- **Fazer:** com o nó de borda perto do compressor ou da saída do ar-condicionado, grave o log com o ar ligado e depois desligado (*≥ 30 min* cada), usando o DHT22.
- **O que importa:** o `[C]` traz as 5 amostras brutas de cada leitura (`amostras_t` e `amostras_u`). Guarde o log inteiro.
- **Passa se:** nenhum pico na mediana enviada.
  - Pico é uma amostra a mais de *0,5 °C* da mediana da própria rajada.
  - A contagem dos picos é feita depois, no computador. O leitor das amostras ainda falta.

### CT-RNF04 · extremos do DHT22 (P2)
- **Fazer:** em ≥ 2 situações fora do comum (ambiente frio e quente), deixe o termômetro de referência ao lado do DHT22 e anote os dois valores várias vezes.
- **Passa se:** |DHT22 − referência| ≤ 0,5 °C. Anote o erro médio e o erro máximo.

### CT-46 · HTTPS com certificado errado (P2, opcional)
- **Fazer:** com a API em `https://`, ponha um certificado errado no `API_CA_CERT` do nó central.
- **Passa se:** o nó central recusa a conexão e mantém a fila.

### N8 / CT-16 · lote com vários desvios (P1, só computador)
- **Fazer:** com o servidor da cópia no ar, envie o CSV da campanha da AP2, como no CT-16 da AP2:

  ```bash
  python integracao/ponte_api.py dados/campanha_24-10-26/mensagens.csv --gateway ID --chave CHAVE --sensor ID
  ```

- **Passa se:** nenhum lote é derrubado com HTTP 500.

---

## 5. Depois da coleta (no computador)

Esta parte não precisa da placa e pode ficar com outra pessoa. Os comandos estão no `AP3-roteiro-de-testes.md`, seções 2.4 e 4.B a 4.D.

```bash
python pipeline/limpar.py dados/coleta_ap3
python pipeline/sincronizar.py dados/coleta_ap3 --periodo 60
python previsao/avaliar.py dados/coleta_ap3/saida/leituras.csv --validacao-ate "AAAA-MM-DD HH:MM"
```

**Regra do corte:** a data do `--validacao-ate` (validação no 1º dia, teste no 2º) é escolhida **antes** de olhar o resultado do teste.

## 6. Testes pedidos pelo professor na AP3

> Ainda não publicados. Quando saírem na plataforma do aluno, cole aqui o texto ou o resumo, ligue cada item a um teste da seção 3 (ou crie um novo) e avise a equipe.

| Pedido do professor | Teste correspondente | ✓ |
|---|---|---|
| | | ☐ |
