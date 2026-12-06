# Detecção de mudança brusca de temperatura · 1ª análise (coleta de 30/11 a 01/12/2026)

Primeira comparação de três detectores, todos sem treino (DP-17), contra os eventos anotados
durante a coleta. O detector é só informativo: não mexe nos alertas nem no ar-condicionado.
Análise feita em 05/12/2026.

| Arquivo | O que é |
|---|---|
| `saida/leituras.csv` | série limpa (`pipeline/limpar.py`), sha256 `a215f873ba625b21…` |
| `eventos_manual.csv` | eventos anotados com `gravador/evento.py --pasta dados/coleta_ap3` |
| `saida/previsao_ctx1/previsoes.csv` | previsões usadas pela surpresa (`previsao/avaliar.py`, contexto 1 h) |
| `saida/deteccao/deteccao.png` | gráfico: temperatura, eventos e alarmes de cada método; taxa; CUSUM |
| `saida/deteccao/alarmes.csv` | todos os alarmes, com a direção e a indicação de que caíram perto de um evento |
| `saida/deteccao/avaliacao.csv` | um par evento × método por linha, com o atraso |
| `saida/deteccao_sem_reset/` | o mesmo, com o CUSUM sem reset |

## 1. Dados

| Item | Valor |
|---|---|
| Sensor | `s1` (sensor 1 da "Sala teste"), nó de borda a 60 s, no USB |
| Janela | 30/11 18:54 a 01/12 09:21 (14,5 h) |
| Leituras válidas | 877 |
| Faixa medida | 21,1 a 29,4 °C |

### Eventos (o gabarito)

| Hora | Evento | Incerteza da hora | Efeito na série |
|---|---|---|---|
| 30/11 20:23:14 | ar desligado | 50 s (anotado depois) | sobe de ~23 para 28,6 °C em ~70 min |
| 30/11 21:32:01 | ar religado | 50 s (anotado depois) | cai rápido para ~23 °C em ~30 min e chega a ~21,5 °C por volta de 23:00 |
| 01/12 06:01:39 | ar desligado | 0 s | sobe para ~29 °C até o fim |
| 01/12 09:22:38 | fim da coleta | — | não entra no gabarito |

Com o ar ligado, a temperatura oscila cerca de ±0,7 °C em torno de 22,5 °C, num ciclo de cerca de
10 minutos. Essa oscilação é o ciclo do compressor, e não foi anotada como evento.

## 2. Métodos e parâmetros

Os três métodos usam só o passado de cada instante. O código está em `previsao/detectar.py`.

| Método | Como alarma | Parâmetros desta análise |
|---|---|---|
| **Taxa de variação** | inclinação de Theil-Sen das leituras da janela; alarme quando \|taxa\| passa do limiar, um por episódio | janela de 15 min, limiar de 0,05 °C/min (3 °C/h), mínimo de 8 leituras |
| **Surpresa** | a leitura real cai fora da faixa prevista 30 min antes; alarme com N alvos seguidos fora, um por episódio | modelo persistência; faixa = p50 + quantis 10 % e 90 % dos últimos 60 erros já conhecidos no instante da previsão (a persistência não tem faixa própria); N = 3 |
| **CUSUM** | S+ = max(0, S+ + x − μ0 − k), S− = max(0, S− + μ0 − k − x); alarme quando S > h | μ0 = 23 °C (média da faixa), k = 1 (mudança de 2 °C), h = 5; com reset no alarme (o clássico) e sem reset |

**Avaliação:** um evento conta como detectado quando o método alarma entre `t − incerteza` e
`t + 60 min`. Um alarme fora dessa janela, para todos os eventos, conta como alarme fora de evento.

## 3. Resultado

### 3.1 Pelo critério automático (qualquer alarme na janela)

| Método | Eventos detectados | Atraso mediano | Alarmes | Fora de evento | Fora de evento por hora |
|---|---|---|---|---|---|
| Taxa | 3/3 | 2,2 min | 37 | 32 | 2,2 |
| Surpresa | 2/3 | 6,4 min | 23 | 21 | 1,4 |
| CUSUM com reset | 3/3 | 10,4 min | 126 | 84 | 5,8 |
| CUSUM sem reset | 2/3 | 14,8 min | 5 | 3 | 0,2 |

### 3.2 Conferido à mão: primeiro alarme **na direção certa**

O critério automático não confere a direção do alarme. Por isso, cada evento foi conferido no
`alarmes.csv`.

| Evento | Taxa | Surpresa | CUSUM com reset | CUSUM sem reset |
|---|---|---|---|---|
| 20:23, ar desligado (deve subir) | ▲ +1,5 min | **nenhum alarme** | ▲ +10,4 min | ▲ +10,4 min |
| 21:32, ar religado (deve descer) | ▼ +7,0 min | ▼ +4,8 min | **não** (o +1,0 min é ▲, repetição do alarme anterior) | não |
| 06:01, ar desligado (deve subir) | ▲ +9,1 min (o 1º alarme, ▼ +2,2 min, foi de um ciclo do compressor) | ▲ +8,0 min | ▲ +19,1 min | ▲ +19,1 min |
| **Na direção certa** | **3/3** | **2/3** | **2/3** | **2/3** |

## 4. Leitura

1. **Nenhum método acertou tudo sem erro.** A taxa detectou os três eventos na direção certa, com
   atraso de 1,5 a 9 min, mas deu cerca de 2 alarmes por hora fora de eventos. A surpresa perdeu o
   primeiro evento, a maior subida da coleta, e deu cerca de 1,4 alarme por hora fora de eventos.
2. **Os alarmes fora de evento da taxa e da surpresa vêm do ciclo do compressor.** No ciclo, a taxa
   chega a ±0,15 °C/min, e nos eventos passa de 0,2 °C/min (o religamento chega a −0,3 °C/min). Só
   olhando os alarmes, não se distingue um evento de um ciclo: a surpresa chegou a alarmar às 05:53,
   8 min antes do ar desligado das 06:01.
3. **O CUSUM com μ0 fixo mede a distância da sala até 23 °C, e não a mudança.**
   - Com reset, o alarme se repete a cada poucos minutos enquanto a sala fica acima de 24 °C, o
     que dá 126 alarmes.
   - Sem reset, ele vira um alarme limpo de "sala fora do nível por um tempo", com 5 alarmes.
   - Nas duas versões, ele não detecta o religamento: voltar de 28 para 21,5 °C é voltar ao normal,
     e não uma queda de 2 °C abaixo de μ0.
4. **A amostra é pequena demais para comparar os métodos.** Com 3 eventos, cada acerto ou erro muda
   a taxa de detecção em 33 pontos percentuais.

**Conclusão que se sustenta com estes dados:**

> Nos 3 eventos anotados, a taxa de variação detectou os três na direção certa, com atraso de 1,5
> a 9 min, e a surpresa detectou dois, com atraso de 5 a 8 min. Os dois métodos geram de 1,5 a 2
> alarmes falsos por hora, causados pelo ciclo do compressor do ar-condicionado, e a amostra de
> eventos é pequena demais para comparar os métodos. O CUSUM contra a média da faixa funciona
> como um alarme de nível (sala fora de 23 ± 2 °C), e não como detector de mudança.

## 5. Próximos passos

1. **Mais eventos anotados**, pelo menos uns 10 (ligar e desligar o ar, abrir a porta, entrar
   gente), para os números deixarem de depender de um evento só.
2. **Reduzir os alarmes do compressor:**
   - subir o limiar da taxa para cerca de 0,17 °C/min;
   - na surpresa, exigir mais leituras seguidas fora da faixa;
   - conferir se os eventos continuam sendo detectados.
3. **CUSUM com μ0 acompanhando o nível recente**, para ele detectar mudança em qualquer direção, e
   não só a distância até 23 °C.
4. **Conferir a direção na avaliação automática**, para não contar como detecção um alarme na
   direção errada.
5. **Surpresa com o Chronos:** usar a faixa p10–p90 do próprio modelo, que não depende dos erros
   passados da persistência.

## 6. Como reproduzir

```bash
python integracao/importar_api.py --api http://localhost:8000 --email EMAIL --sensor 1 --sala 1 \
    --inicio "2026-11-30 18:54:00" dados/coleta_ap3
python pipeline/limpar.py dados/coleta_ap3
python previsao/avaliar.py dados/coleta_ap3/saida/leituras.csv --modelos persistencia,tendencia \
    --contexto-h 1 --saida dados/coleta_ap3/saida/previsao_ctx1
python previsao/detectar.py dados/coleta_ap3 --mu0 23 --k 1 --h 5 \
    --previsoes dados/coleta_ap3/saida/previsao_ctx1/previsoes.csv
python previsao/detectar.py dados/coleta_ap3 --mu0 23 --k 1 --h 5 \
    --previsoes dados/coleta_ap3/saida/previsao_ctx1/previsoes.csv \
    --cusum-sem-reset -o dados/coleta_ap3/saida/deteccao_sem_reset
```
