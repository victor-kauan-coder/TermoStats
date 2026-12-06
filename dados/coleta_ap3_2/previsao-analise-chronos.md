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
