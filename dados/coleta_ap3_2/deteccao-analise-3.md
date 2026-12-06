# Detecção de mudança brusca de temperatura · 3ª análise (ajuste da taxa de variação)

Continuação de `deteccao-analise-2.md`. Na 1ª coleta, a taxa de variação deu 32 alarmes falsos
com o limiar de 0,05 °C/min, todos causados pelo ciclo do compressor do ar-condicionado. Esta
análise procura parâmetros que eliminem esses alarmes sem perder eventos, nas duas coletas, e
registra a decisão da equipe sobre o detector que vai para o TermoLOG. Análise feita em 06/12/2026.

| Arquivo | O que é |
|---|---|
| `previsao/grade_taxa.py` | roda a grade de parâmetros e avalia a taxa conferindo a direção |
| `dados/coleta_ap3_2/saida/grade_taxa.csv` | resultado das 45 combinações |
| `dados/coleta_ap3/saida/deteccao_taxa017/` | os detectores na coleta 1, com a taxa em 0,17 °C/min |
| `dados/coleta_ap3_2/saida/deteccao_taxa017/` | o mesmo na coleta 2 |

Os dados são os mesmos da 2ª análise:
- coleta 1, com 3 eventos e o ciclo do compressor;
- coleta 2, com 11 eventos e sem o ciclo.

## 1. Por que dá para separar o ciclo do compressor dos eventos

| | Ciclo do compressor | Eventos (ar ligado ou desligado) |
|---|---|---|
| Amplitude da temperatura | ±0,7 °C | 5 a 7 °C |
| Duração | ~10 min por ciclo (meio ciclo ≈ 5 min) | 15 a 30 min de subida ou descida |
| Pico da taxa (Theil-Sen, 15 min) | até ±0,15 °C/min | de 0,2 a 0,37 °C/min |

O ciclo é curto e fraco, e os eventos são longos e fortes. Há três jeitos de explorar essa
diferença:
- **limiar maior:** fica acima do pico do ciclo;
- **janela maior:** com mais de dois ciclos, a subida e a descida se cancelam dentro da janela;
- **persistência:** a taxa precisa ficar acima do limiar por N leituras seguidas.

## 2. Grade de parâmetros

Foram testadas 45 combinações:
- limiar de 0,05, 0,10, 0,15, 0,17 e 0,20 °C/min;
- janela de 15, 20 e 30 min;
- persistência de 1, 3 e 5 leituras.

A avaliação confere a direção do alarme: "ar desligado" deve subir, e "ar ligado" ou "religado"
deve descer. Um evento conta como detectado quando o primeiro alarme **na direção certa** vem até
60 min depois dele.

Em toda a grade, a taxa só é calculada quando a janela tem pelo menos 8 leituras **cobrindo 80 %
dela** (12 dos 15 min, por exemplo). Essa regra entrou ao implementar o alerta no TermoLOG: logo
depois de o sensor ligar, ou de uma lacuna, uma janela curta que pega um pedaço do ciclo do
compressor dá taxa alta sem a sala estar mudando. Num teste com um ciclo sintético, a janela de
10 min no começo da série deu 0,20 °C/min, contra no máximo 0,03 com a janela cheia. A regra não
mudou a configuração escolhida. Nas outras linhas, ela tirou no máximo 1 alarme fora de evento e
somou até 0,5 min ao atraso mediano, sobretudo nas janelas de 20 e 30 min.

Seleção da grade completa (`grade_taxa.csv`), toda com persistência de 1:

| Limiar (°C/min) | Janela | Coleta 1 | Coleta 2 | Fora de evento (c1 + c2) | Atraso mediano |
|---|---|---|---|---|---|
| 0,05 (o anterior) | 15 min | 3/3 | 11/11 | 32 + 0 | 6,7 min |
| 0,05 | 30 min | 3/3 | 11/11 | 5 + 0 | 12,3 min |
| 0,10 | 15 min | 3/3 | 11/11 | 11 + 0 | 7,4 min |
| 0,10 | 20 min | 3/3 | 11/11 | 3 + 0 | 9,8 min |
| 0,10 | 30 min | 3/3 | 11/11 | 0 + 0 | 14,8 min |
| 0,15 | 15 min | 3/3 | 11/11 | 2 + 0 | 8,7 min |
| 0,15 | 20 min | 3/3 | 11/11 | 0 + 0 | 11,1 min |
| **0,17** | **15 min** | **3/3** | **11/11** | **0 + 0** | **9,0 min** |
| 0,20 | 15 min | 3/3 | 11/11 | 0 + 0 | 9,9 min |
| 0,15 | 30 min | 2/3 | 9/11 | 0 + 0 | 18,7 min |
| 0,17 | 30 min | 2/3 | 3/11 | 0 + 0 | 17,8 min |
| 0,20 | 20 min | 2/3 | 9/11 | 0 + 0 | 12,9 min |

O que a grade mostra:

- **O limiar e a janela fazem o trabalho.** Com limiar de 0,15 ou mais, ou com janela de 30 min,
  os alarmes do compressor somem.
- **Mas há um limite: janela longa com limiar alto perde eventos.** A inclinação média de uma
  janela longa nunca chega a um limiar alto, por isso o 0,17 com 30 min detecta só 3 dos 11
  eventos da coleta 2.
- **A persistência não ajudou.** Exigir 3 ou 5 leituras seguidas quase não reduziu os alarmes
  falsos e somou ~2 min de atraso por leitura exigida. Exemplos com janela de 15 min:
  - 0,05 com persistência 5 ainda dá 21 alarmes fora de evento na coleta 1;
  - 0,17 com persistência 3 e 5 tem atraso mediano de 11,0 e 12,9 min.

## 3. A configuração escolhida: limiar de 0,17 °C/min, janela de 15 min, persistência de 1

Com essa configuração, saíram **14 alarmes nas duas coletas, um por evento, todos na direção certa,
e nenhum alarme fora de evento**:

| Coleta | Evento | Alarme | Atraso | Taxa no alarme |
|---|---|---|---|---|
| 1 | 30/11 20:23 ar desligado | ▲ 20:30:39 | 7,4 min | 0,173 |
| 1 | 30/11 21:32 ar religado | ▼ 21:40:56 | 8,9 min | −0,192 |
| 1 | 01/12 06:01 ar desligado | ▲ 06:11:47 | 10,1 min | 0,186 |
| 2 | 05/12 14:07 ar ligado | ▼ 14:16:35 | 8,8 min | −0,225 |
| 2 | 14:48 ar desligado | ▲ 14:57:10 | 9,1 min | 0,203 |
| 2 | 15:08 ar ligado | ▼ 15:17:57 | 9,4 min | −0,186 |
| 2 | 15:48 ar desligado | ▲ 15:57:34 | 9,0 min | 0,202 |
| 2 | 16:08 ar ligado | ▼ 16:19:20 | 10,4 min | −0,203 |
| 2 | 16:57 ar desligado | ▲ 17:05:52 | 8,8 min | 0,182 |
| 2 | 17:36 ar ligado | ▼ 17:45:29 | 9,0 min | −0,175 |
| 2 | 18:29 ar desligado | ▲ 18:37:57 | 8,7 min | 0,188 |
| 2 | 19:14 ar ligado | ▼ 19:23:29 | 8,6 min | −0,184 |
| 2 | 19:44 ar desligado | ▲ 19:54:10 | 9,4 min | 0,187 |
| 2 | 22:51 ar ligado | ▼ 22:59:19 | 7,9 min | −0,214 |

O atraso vai de 7,4 a 10,4 min, com mediana de 9,0 min. Comparação com os outros detectores nas
mesmas duas coletas:

| Detector | Eventos na direção certa | Fora de evento | Atraso mediano |
|---|---|---|---|
| **Taxa, 0,17 °C/min, 15 min** | **14/14** | **0** | **9,0 min** |
| Taxa, 0,05 °C/min, 15 min (o anterior) | 14/14 | 32 | 6,7 min |
| Page-Hinkley (δ = 1, λ = 5) | 14/14 | 2 | ~12 min |

## 4. Ressalvas

1. **O limiar foi escolhido com os mesmos 14 eventos em que foi avaliado.** Isso é sobreajuste, e
   o desempenho fora destes dados tende a ser pior. Para confirmar, é preciso uma coleta nova
   avaliada com o limiar já fixado em 0,17, sem mexer nele depois de ver os resultados.
2. **A folga é pequena.** Dois alarmes dispararam com a taxa em 0,173 e 0,175 °C/min, logo acima
   do limiar. Um ar-condicionado mais fraco, uma sala maior ou o sensor mais longe do aparelho pode
   deixar um evento abaixo de 0,17. Nestes dados, o 0,15 com janela de 20 min também acertou tudo,
   com mais margem e 2 min a mais de atraso.
3. **A taxa com 0,17 só vê mudanças fortes.**
   - Os dois alarmes do Page-Hinkley fora de evento eram mudanças reais não anotadas (seção 4 da
     2ª análise), e a taxa com 0,17 não alarmou em nenhum dos dois.
   - O degrau das 07:47 da coleta 1, de 26,8 para 28,3 °C, chegou a só ~0,11 °C/min.
   - Isso é aceitável se o objetivo é avisar de mudanças como o ar ligado ou desligado. Não é, se
     mudanças moderadas também importam.
4. **Todos os 14 eventos são do mesmo tipo.** Outros tipos de mudança, como porta aberta, pessoas
   na sala ou sol, não foram testados.

## 5. Decisão

**O detector que vai para o TermoLOG é a taxa de variação:**
- inclinação de Theil-Sen das leituras dos últimos 15 min;
- alarme quando |taxa| > 0,17 °C/min, um por episódio, com a direção (sobe ou desce).

O Page-Hinkley fica registrado como alternativa para quando mudanças moderadas também importarem.

## 6. Como reproduzir

```bash
python previsao/grade_taxa.py
python previsao/detectar.py dados/coleta_ap3 --mu0 23 --taxa-limiar 0.17 \
    --previsoes dados/coleta_ap3/saida/previsao_ctx1/previsoes.csv -o dados/coleta_ap3/saida/deteccao_taxa017
python previsao/detectar.py dados/coleta_ap3_2 --mu0 23 --taxa-limiar 0.17 \
    -o dados/coleta_ap3_2/saida/deteccao_taxa017
```

A janela de 15 min e a persistência de 1 são os valores padrão do `detectar.py`.
