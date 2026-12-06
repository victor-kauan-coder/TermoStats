# Previsão da temperatura · Chronos-Bolt contra as referências, e o modelo do painel

Avaliação offline do Chronos-Bolt nas duas coletas da AP3 e decisão sobre o modelo de previsão
que roda no TermoLOG. Feita em 06/12/2026.

Até aqui, o painel usava a **persistência** (a temperatura daqui a 30 min é a de agora). No
gráfico da sala, ela aparece como a curva medida deslocada 30 min para a direita, porque é isso
que ela é: uma referência, não uma previsão. O código do Chronos já estava no backend, mas a
imagem da API era construída sem ele (`COM_CHRONOS=false`) e ele nunca tinha sido avaliado
nestes dados.

| Arquivo | O que é |
|---|---|
| `dados/coleta_ap3/saida/previsao_chronos_ctx1/` | previsões e métricas dos 4 modelos na coleta 1 |
| `dados/coleta_ap3_2/saida/previsao_chronos_ctx1/` | o mesmo na coleta 2 |
| `dados/coleta_ap3/saida/previsao_chronos_tamanhos/` | os 4 tamanhos do Chronos na coleta 1, com os gráficos (seção 8) |
| `dados/coleta_ap3_2/saida/previsao_chronos_tamanhos/` | o mesmo na coleta 2 |

## 1. Como foi feito

- Script: `previsao/avaliar.py`, o mesmo das análises anteriores, que usa o código de previsão
  do backend (`termolog/backend/previsoes/`).
- Modelos: persistência, tendência (reta dos últimos 30 min), Chronos-Bolt tiny e small, sem
  treino.
- Horizonte de 30 min e contexto de 1 h, uma previsão por leitura.
- Ambiente: Python 3.13, torch 2.15.0 (CPU), chronos-forecasting 2.3.2.
- "Rápida" são os trechos em que a temperatura muda mais de 0,5 °C até o alvo; "estável", os
  outros.

O contexto de 24 h, que é o padrão do servidor, não deu para testar: as coletas têm 14,5 e 10,5 h,
e o `avaliar.py` só aceita previsões com o contexto completo.

## 2. Resultados

Erro absoluto médio (MAE) da previsão de 30 min, em °C. Entre parênteses, a razão para a
persistência (abaixo de 1 é melhor que ela).

| Modelo | Coleta 1 (797) | Coleta 2 (555) | Faixa p10–p90 contém o real | Tempo por previsão |
|---|---|---|---|---|
| Persistência | 1,03 | 2,07 | sem faixa | < 0,01 ms |
| Tendência | 1,38 (1,34) | 3,58 (1,73) | sem faixa | ~0,01 ms |
| **Chronos-Bolt tiny** | **1,16 (1,13)** | **1,99 (0,96)** | **68 % e 65 %** | **9 a 14 ms** |
| Chronos-Bolt small | 1,18 (1,14) | 1,96 (0,95) | 61 % e 73 % | 19 a 24 ms |

Por trecho:

| Modelo | C1 rápida | C1 estável | C2 rápida | C2 estável |
|---|---|---|---|---|
| Persistência | 1,19 | 0,71 | 2,05 | 2,17 |
| Tendência | 1,71 | 0,75 | 3,83 | 2,24 |
| Chronos tiny | 1,36 | 0,78 | 1,95 | 2,20 |
| Chronos small | 1,38 | 0,79 | 1,93 | 2,15 |

O MAE da persistência na coleta 1 (1,03) é maior que o da 1ª análise (0,70) porque, com contexto
de 1 h, entram mais previsões, inclusive as do começo da coleta. A comparação entre os modelos é
sempre na mesma base.

## 3. O que os números dizem

1. **O Chronos empata com a persistência.** Fica 13 % pior na coleta 1 e 4 % melhor na coleta 2.
   O small não ganha do tiny.
2. **Nenhum modelo prevê o ar ligando ou desligando.** Quase todo o erro está nesses eventos, e
   nada no passado da série avisa que alguém vai apertar o botão. Todos só reagem depois que a
   mudança começa. Para avisar dessas mudanças, o painel tem o alerta de mudança brusca
   (`deteccao-analise-3.md`), não a previsão.
3. **A tendência é a pior.** Quando o ar liga, ela prolonga a queda além do ponto em que a
   temperatura estabiliza.
4. **A faixa p10–p90 do Chronos é estreita demais.** Deveria conter o real em 80 % das vezes e
   contém em ~65 %: o modelo é mais confiante do que deveria.
5. **O custo é baixo.** O tiny leva 9 a 14 ms por previsão em CPU, folgado para uma rodada a cada
   60 s.

## 4. Decisão

**O modelo de previsão do painel passa a ser o Chronos-Bolt tiny** (`PREVISAO_MODELO=chronos-bolt-tiny`,
com a imagem construída com `COM_CHRONOS=true`).

O motivo não é acertar mais: nestes dados ele empata com a persistência. É que ele faz uma
previsão própria, e não a cópia deslocada do medido, e mostra a incerteza na faixa p10–p90, que a
persistência não tem. O tiny fica no lugar do small porque erra o mesmo e é duas vezes mais
rápido.

A persistência continua como a referência das avaliações: um modelo só é melhor se ganhar dela.

## 5. Ressalvas

1. **A faixa promete 80 % e entrega ~65 %.** No painel, ela deve ser lida como "a faixa
   provável", não como uma garantia de 80 %. Se ela for usada para decidir alguma coisa, como o
   `risco` da rota `GET /salas/{id}/previsao`, convém calibrá-la antes.
2. **O contexto do servidor é diferente.** O servidor usa até 24 h de histórico, e a avaliação
   usou 1 h. Com mais contexto, o Chronos pode ver o ciclo do dia e mudar um pouco o resultado.
   Uma coleta de mais de 24 h permite conferir.
3. **Os dados são de uma sala só, dominados pelo liga e desliga do ar.** Em uma sala sem
   eventos, ou com mudanças lentas (sol, ocupação), o resultado pode ser outro.

## 6. Como reproduzir

O Chronos precisa do torch. Para não mexer no Python do sistema, use um ambiente separado:

```bash
uv venv --python 3.13 venv_chronos
uv pip install --python venv_chronos/Scripts/python.exe torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
uv pip install --python venv_chronos/Scripts/python.exe -r previsao/requirements.txt

venv_chronos/Scripts/python.exe previsao/avaliar.py dados/coleta_ap3/saida/leituras.csv \
    --modelos persistencia,tendencia,chronos-bolt-tiny,chronos-bolt-small --contexto-h 1 \
    --saida dados/coleta_ap3/saida/previsao_chronos_ctx1
venv_chronos/Scripts/python.exe previsao/avaliar.py dados/coleta_ap3_2/saida/leituras.csv \
    --modelos persistencia,tendencia,chronos-bolt-tiny,chronos-bolt-small --contexto-h 1 \
    --saida dados/coleta_ap3_2/saida/previsao_chronos_ctx1
```

## 7. Como ligar no TermoLOG

A imagem com o Chronos tem 2,12 GB (sem ele, fica do tamanho da do TermoLOG). Os pesos do tiny,
~35 MB, são baixados do Hugging Face no primeiro uso e ficam no volume `huggingface`.

```powershell
cd termolog
$env:COM_CHRONOS="true"; docker compose build backend
$env:PREVISAO_MODELO="chronos-bolt-tiny"; docker compose up -d backend
```

As variáveis de ambiente do PowerShell valem só naquele terminal. Para a escolha valer sempre,
ponha `COM_CHRONOS=true` e `PREVISAO_MODELO=chronos-bolt-tiny` no `termolog/.env`.

As previsões antigas, da persistência, continuam no banco. O gráfico da sala mostra só as do
modelo configurado, então a linha recomeça a partir da troca.

## 8. Um Chronos maior resolveria? Os quatro tamanhos

Com o tiny ligado no painel, a previsão pareceu "atrasada": no gráfico da sala, quando o ar
ligou, a linha prevista continuou alta por ~30 min enquanto a temperatura real já caía. Para saber
se um modelo maior acompanharia melhor, os quatro tamanhos do Chronos-Bolt foram avaliados do
mesmo jeito da seção 1 (contexto de 1 h, horizonte de 30 min), também em 06/12/2026.

| Modelo | Parâmetros | Coleta 1 | Coleta 2 | Faixa p10–p90 contém o real (c1 / c2) | Tempo por previsão |
|---|---|---|---|---|---|
| Persistência | 0 | 1,03 | 2,07 | sem faixa | < 0,01 ms |
| Chronos tiny | 8,7 mi | 1,16 (1,13) | 1,99 (0,96) | 68 % / 65 % | 10–11 ms |
| Chronos mini | 21 mi | 1,14 (1,11) | 1,97 (0,95) | 62 % / 69 % | 13–17 ms |
| Chronos small | 48 mi | 1,18 (1,14) | 1,96 (0,95) | 61 % / 73 % | 20–28 ms |
| Chronos base | 205 mi | 1,17 (1,14) | 2,00 (0,97) | 57 % / 67 % | 59–89 ms |

MAE em °C, com a razão para a persistência entre parênteses. Por trecho:

| Modelo | C1 rápida | C1 estável | C2 rápida | C2 estável |
|---|---|---|---|---|
| Persistência | 1,19 | 0,71 | 2,05 | 2,17 |
| Chronos tiny | 1,36 | 0,78 | 1,95 | 2,20 |
| Chronos mini | 1,32 | 0,78 | 1,93 | 2,16 |
| Chronos small | 1,38 | 0,79 | 1,93 | 2,15 |
| Chronos base | 1,36 | 0,82 | 1,98 | 2,13 |

**O tamanho não muda o resultado.** O base tem 24 vezes os parâmetros do tiny, é 6 a 9 vezes mais
lento e erra o mesmo; a faixa dele é até a mais estreita. Nos gráficos (`eventos_todos.png`), as
quatro curvas quase se sobrepõem, inclusive no atraso.

**Por que a previsão parece atrasada.** Cada ponto da linha prevista é desenhado na hora que ele
previa, não na hora em que foi feito. O valor das 13:50 foi calculado às 13:20, quando a sala
estava a ~29,5 °C e o ar ainda não tinha ligado. Nada na série de temperatura das 13:20 indica
que alguém vai ligar o ar às 13:37, e por isso todos os modelos erram juntos nos 30 min depois de
cada evento. Nos trechos sem evento (na coleta 2, das 21:30 às 22:50), todos acertam com erro
perto de zero. O que falta é informação, não capacidade do modelo.

**Decisão.** O tiny continua no painel: um modelo maior custa mais e não acerta mais.

**Caminhos que poderiam ajudar de verdade** (não testados):
1. **Dar ao modelo o estado do ar-condicionado.** O TermoLOG registra quando manda ligar ou
   desligar o ar. Um modelo que receba esse estado como entrada extra (covariável) poderia prever a
   queda logo depois do comando. O Chronos-Bolt não aceita covariáveis; o Chronos-2 aceitaria, a
   confirmar.
2. **Mudar a visualização.** Mostrar a trajetória prevista a partir de agora, para os próximos
   30 min, em vez de cada previsão na hora do alvo. Ela sai sempre da leitura atual e não parece
   atrasada. O erro é o mesmo; só não engana o olho.

Gráficos em cada pasta `previsao_chronos_tamanhos/`:
- `eventos_todos.png`: os 4 tamanhos juntos, com a faixa do tiny;
- `eventos_tiny.png`, `eventos_mini.png`, `eventos_small.png`, `eventos_base.png`: cada tamanho
  com a faixa dele e a persistência.

Para reproduzir (com o ambiente da seção 6):

```bash
venv_chronos/Scripts/python.exe previsao/avaliar.py dados/coleta_ap3_2/saida/leituras.csv \
    --modelos persistencia,chronos-bolt-tiny,chronos-bolt-mini,chronos-bolt-small,chronos-bolt-base \
    --contexto-h 1 --saida dados/coleta_ap3_2/saida/previsao_chronos_tamanhos
python previsao/grafico_eventos.py dados/coleta_ap3_2 \
    --previsoes dados/coleta_ap3_2/saida/previsao_chronos_tamanhos/previsoes.csv \
    --modelos chronos-bolt-tiny,chronos-bolt-mini,chronos-bolt-small,chronos-bolt-base \
    -o dados/coleta_ap3_2/saida/previsao_chronos_tamanhos/eventos_todos.png
```

O mesmo vale para `dados/coleta_ap3`.
