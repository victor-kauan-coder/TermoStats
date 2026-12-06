import assert from 'node:assert/strict';
import { test } from 'node:test';

import type { ItemDoHistoricoDePrevisoes } from './api.ts';
import { fimComPrevisao, pontosDaPrevisao, previstoEm, temFaixa } from './previsao.ts';

const CINCO_MIN = 5 * 60_000;

const item = (alvo: string, p50: number, p10 = p50, p90 = p50): ItemDoHistoricoDePrevisoes => ({
  base_data_hora: new Date(Date.parse(alvo) - 30 * 60_000).toISOString(),
  alvo_data_hora: alvo,
  temperatura_prevista: p50,
  intervalo: { p10, p90 },
  temperatura_real: null,
});

test('a previsão cai no intervalo do alvo, com a média das previsões dele', () => {
  const pontos = pontosDaPrevisao(
    [
      item('2026-12-06T12:01:00Z', 22, 21, 23),
      item('2026-12-06T12:04:00Z', 24, 23, 25),
      item('2026-12-06T12:05:00Z', 25, 24, 27),
    ],
    CINCO_MIN,
  );
  assert.deepEqual(pontos, [
    { t: Date.parse('2026-12-06T12:00:00Z'), quantidade: 2, media: 23, min: 22, max: 24 },
    { t: Date.parse('2026-12-06T12:05:00Z'), quantidade: 1, media: 25, min: 24, max: 27 },
  ]);
});

test('os sensores da sala entram juntos e a ordem é a do tempo', () => {
  const pontos = pontosDaPrevisao(
    [
      item('2026-12-06T12:12:00Z', 20),
      item('2026-12-06T12:02:00Z', 22),
      item('2026-12-06T12:03:00Z', 24),
    ],
    CINCO_MIN,
  );
  assert.deepEqual(
    pontos.map((p) => [new Date(p.t).toISOString(), p.media]),
    [
      ['2026-12-06T12:00:00.000Z', 23],
      ['2026-12-06T12:10:00.000Z', 20],
    ],
  );
});

test('sem previsões, sem pontos', () => {
  assert.deepEqual(pontosDaPrevisao([], CINCO_MIN), []);
});

test('a persistência não tem faixa; o Chronos tem', () => {
  const persistencia = pontosDaPrevisao([item('2026-12-06T12:00:00Z', 22)], CINCO_MIN);
  const chronos = pontosDaPrevisao([item('2026-12-06T12:00:00Z', 22, 21.4, 22.9)], CINCO_MIN);
  assert.equal(temFaixa(persistencia), false);
  assert.equal(temFaixa(chronos), true);
  assert.equal(temFaixa([]), false);
});

test('o eixo vai até o fim do último intervalo previsto, se passar da janela', () => {
  const fim = Date.parse('2026-12-06T12:00:00Z');
  const futuro = pontosDaPrevisao([item('2026-12-06T12:27:00Z', 22)], CINCO_MIN);
  const passado = pontosDaPrevisao([item('2026-12-06T11:20:00Z', 22)], CINCO_MIN);
  assert.equal(fimComPrevisao(fim, futuro, CINCO_MIN), Date.parse('2026-12-06T12:30:00Z'));
  assert.equal(fimComPrevisao(fim, passado, CINCO_MIN), fim);
  assert.equal(fimComPrevisao(fim, [], CINCO_MIN), fim);
});

test('previstoEm acha o ponto do mesmo intervalo', () => {
  const pontos = pontosDaPrevisao([item('2026-12-06T12:01:00Z', 22)], CINCO_MIN);
  assert.equal(previstoEm(pontos, Date.parse('2026-12-06T12:00:00Z'))?.media, 22);
  assert.equal(previstoEm(pontos, Date.parse('2026-12-06T12:05:00Z')), null);
});
