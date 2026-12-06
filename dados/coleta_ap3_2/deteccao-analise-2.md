# Detecção de mudança brusca de temperatura · 2ª análise (as duas coletas, com o Page-Hinkley)

Continuação de `dados/coleta_ap3/deteccao-analise-1.md`. Esta análise faz três coisas:
- repete os três detectores da 1ª análise numa coleta nova, com 11 eventos;
- acrescenta um quarto detector, o **Page-Hinkley**, e roda os quatro nas duas coletas;
- confere se a suspensão do computador afetou os dados.

Todos os detectores são sem treino (DP-17) e só informativos: não mexem nos alertas nem no
ar-condicionado. Análise feita em 06/12/2026.

| Arquivo | O que é |
|---|---|
| `dados/coleta_ap3_2/saida/leituras.csv` | série limpa da coleta 2, sha256 `81eca38557e0f720…` |
| `dados/coleta_ap3_2/eventos_manual.csv` | os 11 eventos da coleta 2 e o fim da coleta |
| `dados/coleta_ap3_2/saida/previsao/` | previsões da coleta 2 (`avaliar.py`, contexto 1 h) e `eventos.png` |
| `dados/coleta_ap3_2/saida/deteccao/` | os quatro detectores na coleta 2: `deteccao.png`, `alarmes.csv`, `avaliacao.csv` |
| `dados/coleta_ap3/saida/deteccao_ph/` | os quatro detectores na coleta 1 (a pasta `deteccao/` ficou com os arquivos da 1ª análise) |

## 1. As duas coletas

| | Coleta 1 | Coleta 2 |
|---|---|---|
| Pasta | `dados/coleta_ap3` | `dados/coleta_ap3_2` |
| Janela | 30/11 18:54 a 01/12 09:21 (14,5 h) | 05/12 14:01 a 06/12 00:29 (10,5 h) |
| Leituras válidas | 877 | 636 |
| Lacunas maiores que 90 s | nenhuma | nenhuma |
| Faixa medida | 21,1 a 29,4 °C | 21,9 a 30,4 °C |
| Eventos no gabarito | 3 | 11 |
| Ciclo do compressor (±0,7 °C a cada ~10 min) | **sim**, com o ar ligado | **não** |

Nas duas coletas foi usado o mesmo sensor 1, a 60 s, com o mesmo firmware (commit `b87328f`). Na
coleta 2, a API ficou desligada a coleta inteira: as leituras ficaram na fila da flash do nó
central e foram entregues às 00:26, quando o Docker subiu. Foram 8 lotes, todos aceitos, sem
rejeição.

### Eventos da coleta 2

Todos foram anotados com erro de 0 s.

| Hora | Evento | Hora | Evento |
|---|---|---|---|
| 14:07:47 | ar ligado | 17:36:28 | ar ligado |
| 14:48:06 | ar desligado | 18:29:14 | ar desligado |
| 15:08:31 | ar ligado | 19:14:51 | ar ligado |
| 15:48:34 | ar desligado | 19:44:48 | ar desligado |
| 16:08:54 | ar ligado | 22:51:25 | ar ligado |
| 16:57:04 | ar desligado | 06/12 00:19:48 | fim da coleta (não entra no gabarito) |

## 2. O Page-Hinkley

O Page-Hinkley é o CUSUM com a **referência adaptativa**. O CUSUM compara cada leitura com um μ0
fixo (23 °C). O Page-Hinkley compara cada leitura com a média das leituras desde o último alarme:

```
x_med = média das leituras desde o último alarme
m+ = m+ + (x − x_med − δ)    alarme de subida  quando  m+ − min(m+) > λ
m− = m− + (x − x_med + δ)    alarme de descida quando  max(m−) − m− > λ
```

No alarme, tudo recomeça (a média, as somas, o mínimo e o máximo). Com isso, a sala que se estabiliza
num patamar novo deixa de alarmar, e ele só dispara de novo quando a temperatura sai desse patamar.
Os parâmetros foram δ = 1 °C e λ = 5, os mesmos valores do k e do h do CUSUM.

Os outros três métodos têm os mesmos parâmetros da 1ª análise:

| Método | Parâmetros |
|---|---|
| Taxa | janela de 15 min, limiar de 0,05 °C/min |
| Surpresa | persistência, faixa empírica com os quantis de 10 % e 90 %, 3 alvos seguidos fora |
| CUSUM | μ0 = 23 °C, k = 1, h = 5, com reset no alarme |

## 3. Resultado

A direção do alarme foi conferida à mão no `alarmes.csv`: um alarme na direção errada não conta
como detecção. O critério automático do script aceita qualquer alarme até 60 min depois do evento,
e ainda não confere a direção.

| Método | Coleta 1 (3 eventos, com ciclo do compressor) | Coleta 2 (11 eventos, sem ciclo) |
|---|---|---|
| **Page-Hinkley** | **3/3** na direção certa · 7 a 16 min · **1** alarme fora de evento | **11/11** na direção certa · 8 a 14 min · **1** alarme fora de evento |
| Taxa | 3/3 · 1,5 a 9 min · **32** fora de evento | **11/11** · 5,7 a 7,5 min · **0** fora de evento |
| Surpresa | 2/3 · 5 a 8 min · 21 fora de evento | 5/8 avaliáveis · 19 a 26 min · 2 fora de evento |
| CUSUM (μ0 = 23) | 2/3 · 10 a 19 min · 84 fora de evento | 5/11 · 130 fora de evento (240 alarmes) |

Detalhes da coleta 2:

- **Page-Hinkley:** o primeiro alarme veio de 7,9 a 14,4 min depois do evento, sempre na direção
  certa: ▼ nos eventos de ar ligado e ▲ nos de ar desligado. O único alarme fora de evento foi às
  22:25 (▲).
- **Taxa:** o primeiro alarme, sempre na direção certa, veio de 5,7 a 7,5 min depois. Esse atraso
  quase constante vem da janela de 15 min: a inclinação só muda de sinal quando metade da janela
  já pegou a tendência nova.
- **Surpresa:**
  - os 3 primeiros eventos ficaram sem previsão, por causa do contexto de 1 h;
  - nos 8 eventos avaliáveis, ela errou a direção às 16:08 e não alarmou às 19:44 nem às 22:51.
  - Como a temperatura muda o tempo todo nesta coleta, o MAE da persistência fica em 2,1 °C. A
    faixa montada com esses erros fica larga demais, e a surpresa só dispara ~20 min depois.
- **CUSUM:** a sala passou quase toda a coleta acima de 23 °C, então ele alarmou sem parar. Ele
  marcou "sobe" em todos os 11 eventos, inclusive nos 6 de ar ligado, quando a temperatura caía.

## 4. A suspensão do computador

**Suspeita:** a mudança brusca das 07:47 na coleta 1 (o alarme do Page-Hinkley fora de evento)
teria sido causada pela suspensão do computador, que parou de gravar.

**O que os dados mostram:**

1. **O computador suspendeu, sim.** Os dois logs seriais da coleta 1 param juntos duas vezes:
   - de 00:37 a 01:27 (50 min);
   - de 04:27 a 06:00 (93 min).

   Na coleta 2, aconteceu uma vez, de 22:46 a 22:51 (5 min).
2. **A série não perdeu nada com isso.** O `leituras.csv` das duas coletas não tem nenhuma lacuna
   maior que 90 s. As placas continuaram ligadas pela USB durante a suspensão. Como a API também
   roda no computador, o nó central recebeu `connection refused`, guardou as leituras na flash e as
   enviou ao acordar: um lote de 50 leituras às 01:27 e um de 93 às 06:00. A hora de cada leitura
   vem do NTP do nó central, então as leituras entraram com a hora da medição. **O que se perdeu foi
   só o log serial desses intervalos**, ou seja, as linhas `[C]` e `[R]`. Isso afeta os testes
   que leem o log, como o CT-39 e o CT-47, mas não a série.
3. **O degrau das 07:47 não tem relação com a suspensão.** Nesse horário, os logs estão contínuos
   desde 06:00:
   - nenhum reinício: o `boot=2` não muda, e só aparecem os despertares do deep sleep;
   - todas as leituras com `ack=1`;
   - um lote confirmado pela API por minuto.

   A subida é real e gradual: 26,8 °C às 07:35, 27,4 °C às 07:41, 28,1 °C às 07:45 e 28,3 °C às
   07:49, com +0,1 a +0,2 °C por leitura. A umidade também saltou de 42,2 % para 46,9 % entre
   07:33 e 07:38. A temperatura e a umidade subindo juntas apontam para algo no ambiente que não
   foi anotado, como uma pessoa entrando, a porta aberta ou o sol batendo. A causa não pode ser
   determinada com estes dados.
4. **O alarme das 22:25 na coleta 2 também não vem da suspensão,** que só começou às 22:46. Ele
   coincide com a subida lenta da sala até 30,3 °C antes de o ar ser ligado às 22:51.

**Conclusão:** os dois alarmes do Page-Hinkley fora de evento parecem mudanças reais que não foram
anotadas, e não falhas da coleta. Mesmo assim, eles continuam contados como "fora de evento",
porque não há registro que os explique.

## 5. Leitura

1. **O Page-Hinkley foi o único método que se saiu bem nas duas coletas.**
   - Ele detectou os 14 eventos na direção certa, com 1 alarme fora de evento em cada coleta.
   - Ele não se deixa enganar pelo ciclo do compressor: a oscilação de ±0,7 °C fica dentro da
     folga δ = 1 e não acumula soma.
   - O custo é o atraso, de ~12 min, porque ele precisa acumular desvio antes de disparar.
2. **A taxa de variação é a mais rápida (~6 min) e foi perfeita na coleta 2, mas depende do
   cenário.** Com o ciclo do compressor (coleta 1), ela deu ~2 alarmes falsos por hora.
3. **A surpresa com a persistência não serve como detector.** Ela é lenta, perde eventos e erra a
   direção. Uma faixa de verdade, como a do Chronos, ainda não foi testada.
4. **O CUSUM contra a média da faixa é um alarme de nível (sala fora de 23 ± 2 °C), e não um
   detector de mudança.** As duas coletas confirmam isso.

**Conclusão que se sustenta com estes dados:**

> Em 14 eventos de liga e desliga do ar-condicionado, distribuídos em duas coletas (25 h no total),
> o Page-Hinkley (δ = 1 °C, λ = 5) detectou todos na direção certa, com atraso de 7 a 16 min e 2
> alarmes fora de evento, ambos coincidindo com mudanças reais não anotadas. A taxa de variação
> (Theil-Sen, 15 min) também detectou os 14, com metade do atraso (~6 min), mas gerou cerca de 2
> alarmes falsos por hora quando o compressor do ar-condicionado estava ciclando. Os eventos são
> todos do mesmo tipo (ar ligado ou desligado). Outros tipos de mudança não foram testados.

## 6. Próximos passos

1. **Conferir a direção na avaliação automática**, com um mapa de evento para direção
   (`ar desligado → sobe`, `ar ligado → desce`), para o script não depender da conferência à mão.
2. **Taxa com janela menor** (10 min), para reduzir o atraso, e conferir se os alarmes falsos com o
   compressor aumentam.
3. **Ajuste do λ do Page-Hinkley**, para ver quanto atraso se ganha baixando o λ sem aumentar os
   alarmes falsos.
4. **Evitar a suspensão do computador nas próximas coletas**, para não perder o log serial. A série
   não é afetada, mas os testes que leem o log são.
5. **Outros tipos de evento**, como porta aberta, pessoas na sala e sol, para ver se o desempenho se
   mantém fora do liga e desliga do ar.

## 7. Como reproduzir

```bash
# coleta 2 (a exportação pede a senha do painel)
python integracao/importar_api.py --api http://localhost:8000 --email EMAIL --sensor 1 --sala 1 \
    --inicio "2026-12-05 14:01:00" dados/coleta_ap3_2
python pipeline/limpar.py dados/coleta_ap3_2
python previsao/avaliar.py dados/coleta_ap3_2/saida/leituras.csv --modelos persistencia,tendencia --contexto-h 1
python previsao/grafico_eventos.py dados/coleta_ap3_2
python previsao/detectar.py dados/coleta_ap3_2 --mu0 23

# coleta 1 (os quatro métodos, numa pasta separada da 1ª análise)
python previsao/detectar.py dados/coleta_ap3 --mu0 23 \
    --previsoes dados/coleta_ap3/saida/previsao_ctx1/previsoes.csv -o dados/coleta_ap3/saida/deteccao_ph
```

Os valores padrão do `detectar.py` são os desta análise: k = 1, h = 5, δ = 1, λ = 5, taxa com
15 min e 0,05 °C/min, surpresa com 3 alvos seguidos.
