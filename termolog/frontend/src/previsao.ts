import type { ItemDoHistoricoDePrevisoes } from './api';
import type { Ponto } from './historico.ts';

// Previsão da temperatura no gráfico da sala (AP3): sem React, para testar no Node.
//
// Cada previsão é desenhada no instante que ela prevê (o alvo, 30 min depois da leitura
// em que foi feita), no mesmo intervalo do gráfico: dá para comparar a linha prevista
// com a temperatura que aconteceu, e a parte mais nova avança no futuro.
// No Ponto, `media` é o p50 e `min`/`max` são o p10 e o p90 (a faixa de 80 %).

/** Diferença abaixo da qual p10 e p90 são o mesmo número (a persistência não tem faixa). */
const SEM_LARGURA = 0.01;

/**
 * As previsões de todos os sensores da sala reunidas nos intervalos do gráfico, pelo alvo.
 * Os intervalos começam na época (UTC), como os do histórico. Cada valor é a média das
 * previsões do intervalo; `quantidade` diz quantas foram.
 */
export function pontosDaPrevisao(
  itens: ItemDoHistoricoDePrevisoes[],
  intervaloMs: number,
): Ponto[] {
  const somas = new Map<number, { p50: number; p10: number; p90: number; n: number }>();
  for (const item of itens) {
    const t = Math.floor(Date.parse(item.alvo_data_hora) / intervaloMs) * intervaloMs;
    const s = somas.get(t) ?? { p50: 0, p10: 0, p90: 0, n: 0 };
    s.p50 += item.temperatura_prevista;
    s.p10 += item.intervalo.p10;
    s.p90 += item.intervalo.p90;
    s.n += 1;
    somas.set(t, s);
  }
  return [...somas.entries()]
    .sort(([a], [b]) => a - b)
    .map(([t, s]) => ({
      t,
      quantidade: s.n,
      media: s.p50 / s.n,
      min: s.p10 / s.n,
      max: s.p90 / s.n,
    }));
}

/** Se a faixa p10–p90 tem largura em algum ponto: com a persistência, p10 = p90 = p50. */
export const temFaixa = (pontos: Ponto[]) => pontos.some((p) => p.max - p.min > SEM_LARGURA);

/** Fim do eixo do tempo: o fim da janela, ou o fim do último intervalo previsto, se for depois. */
export function fimComPrevisao(fimMs: number, pontos: Ponto[], intervaloMs: number) {
  const ultimo = pontos.at(-1);
  return ultimo ? Math.max(fimMs, ultimo.t + intervaloMs) : fimMs;
}

/** O ponto previsto para o mesmo intervalo de um ponto medido, se houver. */
export const previstoEm = (pontos: Ponto[], t: number) => pontos.find((p) => p.t === t) ?? null;
